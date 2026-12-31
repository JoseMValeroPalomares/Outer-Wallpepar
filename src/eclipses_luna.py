"""Eclipses de Luna con DE421. La sombra es geocéntrica y su orientación es local."""
import math

import numpy as np


def tangente(h, a, vector):
    """Proyección sobre derecha (acimut creciente) y arriba. Coordenadas norte, este, cenit."""
    n, e, z = vector
    return (e * np.cos(a) - n * np.sin(a),
            z * np.cos(h) - (n * np.cos(a) + e * np.sin(a)) * np.sin(h))


def contactos(seg, distancia, limite):
    """Cruces del borde en segundos Unix, interpolados entre muestras contiguas."""
    i = np.flatnonzero(distancia <= limite)
    if not len(i):
        return None

    def cruce(a, b):
        return float(seg[a] + (seg[b] - seg[a]) * (limite - distancia[a]) / (distancia[b] - distancia[a]))
    return [cruce(i[0], i[0] - 1), cruce(i[-1], i[-1] + 1)]


def calcular(ts, eph, obs, sitio, ini, fin, nombre):
    from skyfield import eclipselib
    te, ye, det = eclipselib.lunar_eclipses(ini, fin, eph)
    eventos = []
    for i, (tt, y) in enumerate(zip(te, ye)):
        maximo = tt.utc_datetime().timestamp()
        dt = np.arange(-4 * 3600, 4 * 3600 + 1, 60)
        seg = maximo + dt
        tiempos = ts.tt_jd(tt.tt + dt / 86400)
        # Como eclipselib, radios de Danjon al máximo. Eje antisolar a la distancia
        # de la Luna, en radios lunares. No invertir el Sol topocéntrico (paralaje).
        radio = det["moon_radius_radians"][i]
        umbra = float(det["umbra_radius_radians"][i] / radio)
        penumbra = float(det["penumbra_radius_radians"][i] / radio)
        tierra = eph["earth"].at(tiempos)

        def unidad(cuerpo):
            v = eph[cuerpo].at(tiempos).xyz.au - tierra.xyz.au
            return v / np.linalg.norm(v, axis=0)

        eje = (-unidad("sun") - unidad("moon")) / radio
        distancia = np.linalg.norm(eje, axis=0)
        ini_p, fin_p = contactos(seg, distancia, penumbra + 1)
        parcial = contactos(seg, distancia, umbra + 1)
        total = contactos(seg, distancia, umbra - 1)
        alt, az, _ = obs.at(tiempos).observe(eph["moon"]).apparent().altaz()
        dx, dy = tangente(alt.radians, az.radians, np.einsum("ijt,jt->it", sitio.rotation_at(tiempos), eje))
        # Incluye los extremos aunque el orto u ocaso caiga en el último minuto.
        def visible(tramo):
            if tramo is None:
                return False
            a, b = tramo
            muestras = np.r_[a, seg[(seg > a) & (seg < b)], b]
            return bool(np.max(np.interp(muestras, seg, alt.degrees)) > 0)

        local = next((fase for fase, tramo in (("total", total), ("parcial", parcial),
                                              ("penumbral", (ini_p, fin_p))) if visible(tramo)), None)
        grado = ("penumbral", "parcial", "total")[y]
        que = f"visible desde {nombre} hasta la fase {local}" if local else f"no visible desde {nombre}"
        # La prueba necesita la totalidad de noche dentro del encuadre de ambos modos.
        muestra = None
        if total:
            candidatos = np.flatnonzero((seg > total[0] + 60) & (seg < total[1] - 60) &
                                        (alt.degrees > 8) & (alt.degrees < 44) &
                                        (az.degrees > 105) & (az.degrees < 255) & (np.abs(az.degrees - 183) > 7))
            if len(candidatos):
                j = candidatos[np.argmin(np.abs(dt[candidatos]))]
                if obs.at(tiempos[j]).observe(eph["sun"]).apparent().altaz()[0].degrees < -8:
                    muestra = int(round(seg[j] / 60)) * 60
        eventos.append(dict(t=maximo, tipo="eclipse_luna", grado=grado, visible=bool(local), fase_visible=local,
                            ini=ini_p, fin=fin_p, parcial=parcial, total=total, muestra=muestra,
                            titulo=f"Eclipse {grado} de Luna", que=que, umbra=umbra, penumbra=penumbra,
                            trayectoria=np.round([dx, dy], 5).tolist()))
    return eventos


def cobertura(d, r):
    """Área de solapamiento de un disco unitario con una sombra circular mayor, como fracción."""
    if d >= r + 1:
        return 0.
    if d <= r - 1:
        return 1.
    x = (1 + d*d - r*r) / (2*d)
    return (math.acos(x) + r*r * math.acos((d-x)/r) - d * math.sqrt(1-x*x)) / math.pi


def sombra(e, t):
    """Centro, radios, luz restante y presencia del halo rojo. Solo durante el eclipse."""
    xs, ys = e["trayectoria"]
    f = (t - e["t"]) / 60 + len(xs) // 2
    j = math.floor(f)
    x, y = (v[j] + (v[j+1] - v[j]) * (f - j) for v in (xs, ys))
    d, u, p = math.hypot(x, y), e["umbra"], e["penumbra"]
    fraccion = cobertura(d, u)
    luz = (1 - 0.985 * fraccion) * (1 - 0.24 * cobertura(d, p))
    return (x, y, u, p), luz, fraccion ** 8 if e["total"] else 0.
