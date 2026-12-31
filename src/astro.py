#!/usr/bin/env python3
"""
El cielo real visto desde Jaén (o el lugar de ajustes.toml, [lugar]) (Fase 8, bloque 4, y Fase 9, eventos astronómicos), sin red.

Skyfield (en recursos/vendor/) y las efemérides de421 de la NASA (en recursos/efemerides/, descargadas una vez). El cálculo es pesado,
así que se hace aparte (`astro.py --calcular`, con baja prioridad) y deja una caché:
  astro.npz   cada 10 min durante los próximos 400 días: altura y acimut del Sol, la Luna y los planetas brillantes,
              fase, ángulo local del limbo y del polo y distancia de la Luna. Ventana extra para la prueba de totalidad.
  astro.json  los eventos: lunas llenas y nuevas, superlunas, eclipses (de Sol desde el lugar y de Luna a cinco años),
              equinoccios y solsticios, conjunciones de planetas brillantes y lluvias de estrellas
La capa en vivo solo lee la caché (sin cargar Skyfield) y la renueva sola cuando le quedan menos de 60 días.

  astro.py --calcular      rehace la caché
  astro.py --proximas [N]  las próximas N fechas (por defecto 20)
"""

import json
import os
import sys
import zipfile
import time
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
import eclipses_luna
import rutas  # noqa: E402

CACHE_NPZ, CACHE_JSON = rutas.ASTRO_NPZ, rutas.ASTRO_JSON
JAEN = dict(lat=37.7796, lon=-3.7849, alt=574, nombre="Jaén")  # se puede cambiar en config/ajustes.toml, [lugar]


def lugar():
    try:
        import tomllib
        with open(rutas.AJUSTES, "rb") as f:
            return {**JAEN, **tomllib.load(f).get("lugar", {})}
    except (OSError, ValueError):
        return JAEN


def galactico_a_ecuatorial(l, b):
    """(l, b) galácticas en grados → (AR en horas, Dec en grados), J2000."""
    l, b = np.radians(l), np.radians(b)
    a_ngp, d_ngp, l_ncp = np.radians(192.85948), np.radians(27.12825), np.radians(122.93192)
    sd = np.sin(d_ngp) * np.sin(b) + np.cos(d_ngp) * np.cos(b) * np.cos(l_ncp - l)
    ar = a_ngp + np.arctan2(np.cos(b) * np.sin(l_ncp - l), np.cos(d_ngp) * np.sin(b) - np.sin(d_ngp) * np.cos(b) * np.cos(l_ncp - l))
    return (np.degrees(ar) % 360) / 15, np.degrees(np.arcsin(sd))
PASO = 600  # s entre muestras
DIAS = 400
PLANETAS = {"venus": "Venus", "mars": "Marte", "jupiter barycenter": "Júpiter", "saturn barycenter": "Saturno"}
MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]


def fecha_es(t, hora=False):
    lt = time.localtime(t)
    s = f"{lt.tm_mday} {MESES[lt.tm_mon - 1]}"
    return f"{s} {lt.tm_hour:02d}:{lt.tm_min:02d}" if hora else s


# ─────────────────────────── el cálculo (pesado, aparte) ───────────────────────────


def calcular(desde=None, dias=DIAS):
    sys.path.insert(0, str(rutas.VENDOR))
    from skyfield import almanac
    from skyfield.api import Loader, load_file, wgs84

    carga = Loader(str(rutas.EFEMERIDES), verbose=False)
    ts = carga.timescale(builtin=True)
    eph = load_file(str(rutas.EFEMERIDES / "de421.bsp"))
    tierra, sol, luna = eph["earth"], eph["sun"], eph["moon"]
    L = lugar()
    sitio = wgs84.latlon(L["lat"], L["lon"], elevation_m=L["alt"])
    obs = tierra + sitio
    t0 = ((desde or time.time()) - 86400) // PASO * PASO  # desde ayer: hoy entero está en la caché
    n = int(dias * 86400 / PASO)
    seg = t0 + np.arange(n) * PASO
    T = ts.from_datetimes([__import__("datetime").datetime.fromtimestamp(float(s), __import__("datetime").timezone.utc)
                           for s in seg[[0, -1]]])
    T = ts.tt_jd(np.linspace(T[0].tt, T[1].tt, n))
    ini, fin = T[0], T[-1]
    ev = eclipses_luna.calcular(ts, eph, obs, sitio, ini, ts.tt_jd(ini.tt + 5 * 365.25), L["nombre"])
    # Una segunda ventana solo para la prueba manual. No hace falta extender a años
    # la caché de 10 minutos ni falsear la posición de la Luna o la hora del cielo.
    muestra = next((e["muestra"] for e in ev if e["muestra"]), None)
    datos = dict(t0=np.float64(t0), paso=np.float64(PASO), normales=n, muestra=muestra or 0)
    if muestra:
        inicio = muestra - 86400
        datos["extra"] = inicio
        T = ts.tt_jd(np.r_[T.tt, ini.tt + (inicio - t0 + np.arange(2 * 86400 // PASO) * PASO) / 86400])

    def altaz(cuerpo, lunar=False):
        a = obs.at(T).observe(cuerpo)
        if lunar:
            datos["luna_fase"] = a.fraction_illuminated(sol).astype(np.float32)
        alt, az, dist = a.apparent().altaz()
        return alt.degrees.astype(np.float32), az.degrees.astype(np.float32), dist.km

    datos["sol_alt"], datos["sol_az"], _ = altaz(sol)
    datos["luna_alt"], datos["luna_az"], dl = altaz(luna, True)
    datos["luna_dist"] = dl.astype(np.float32)
    # Ángulo de la luz en el plano tangente local. Incluye la rotación paraláctica.
    h, a, hs, azs = (np.radians(datos[k].astype(float)) for k in ("luna_alt", "luna_az", "sol_alt", "sol_az"))
    x, y = eclipses_luna.tangente(h, a, (np.cos(hs)*np.cos(azs), np.cos(hs)*np.sin(azs), np.sin(hs)))
    datos["luna_limbo"] = np.degrees(np.arctan2(y, x)).astype(np.float32)
    # Polo lunar medio J2000 para orientar los mares (sin libración).
    ar, dec = np.radians([269.995, 66.539])
    polo = [np.cos(dec)*np.cos(ar), np.cos(dec)*np.sin(ar), np.sin(dec)]
    x, y = eclipses_luna.tangente(h, a, np.einsum("ijt,j->it", sitio.rotation_at(T), polo))
    datos["luna_polo"] = np.degrees(np.arctan2(x, y)).astype(np.float32)
    elong = almanac.moon_phase(eph, T).degrees
    datos["luna_creciente"] = (elong < 180).astype(np.uint8)
    datos["luna_elongacion"] = elong.astype(np.float32)
    for clave in PLANETAS:
        a, z, _ = altaz(eph[clave])
        datos[f"{clave.split()[0]}_alt"], datos[f"{clave.split()[0]}_az"] = a, z

    def unix(tt):
        return float(tt.utc_datetime().timestamp())

    # fases de la Luna y superlunas
    tf, yf = almanac.find_discrete(ini, fin, almanac.moon_phases(eph))
    for tt, y in zip(tf, yf):
        if y == 2:
            d = tierra.at(tt).observe(luna).distance().km
            if d < 360000:
                ev.append(dict(t=unix(tt), tipo="superluna", titulo="Superluna",
                               que=f"la luna se ve más grande y brillante ({d:,.0f} km)".replace(",", ".")))
            else:
                ev.append(dict(t=unix(tt), tipo="luna_llena", titulo="Luna llena", que="la luna, redonda y brillante"))
        elif y == 0:
            ev.append(dict(t=unix(tt), tipo="luna_nueva", titulo="Luna nueva", que="sin luna: el cielo más oscuro"))
    # equinoccios y solsticios
    tf, yf = almanac.find_discrete(ini, fin, almanac.seasons(eph))
    nombres = ["Equinoccio de primavera", "Solsticio de verano", "Equinoccio de otoño", "Solsticio de invierno"]
    ques = ["empieza la primavera: flores en el campamento", "la noche más corta del año",
            "empieza el otoño: caen hojas de los árboles", "la noche más larga del año; empieza la nieve"]
    for tt, y in zip(tf, yf):
        ev.append(dict(t=unix(tt), tipo="estacion", estacion=int(y), titulo=nombres[y], que=ques[y]))
    # eclipses de Sol vistos desde el lugar: en cada luna nueva, cuánto tapa la Luna al Sol (paso de 2 min)
    for e in [x for x in ev if x["tipo"] == "luna_nueva"]:
        tt = ts.tt_jd(ts.from_datetime(__import__("datetime").datetime.fromtimestamp(e["t"], __import__("datetime").timezone.utc)).tt
                      + np.arange(-180, 181) * 2 / 1440)
        s_ = obs.at(tt).observe(sol).apparent()
        l_ = obs.at(tt).observe(luna).apparent()
        sep = s_.separation_from(l_).degrees
        rs = np.degrees(np.arcsin(696000 / s_.distance().km))
        rl = np.degrees(np.arcsin(1737.4 / l_.distance().km))
        alt_s = s_.altaz()[0].degrees
        tapa = np.clip((rs + rl - sep) / (2 * rs), 0, 1) * (alt_s > -0.5)
        if tapa.max() > 0.01:
            i = int(np.argmax(tapa))
            dentro = np.nonzero(tapa > 0)[0]
            ev.append(dict(t=unix(tt[i]), ini=unix(tt[dentro[0]]), fin=unix(tt[dentro[-1]]), tipo="eclipse_sol",
                           magnitud=float(tapa.max()), titulo=f"Eclipse de Sol ({tapa.max() * 100:.0f} % desde {L['nombre']})",
                           que="el día se oscurece y vuelve la noche un rato" + ("; los pájaros se callan" if tapa.max() > 0.8 else "")))
    # conjunciones de planetas brillantes (y con la Luna): mínimos de separación < 2,5° (1,5° con la Luna)
    cuerpos = {k.split()[0]: eph[k] for k in PLANETAS} | {"luna": luna}
    td = ts.tt_jd(np.arange(ini.tt, fin.tt, 0.25))
    pos = {k: tierra.at(td).observe(v).apparent() for k, v in cuerpos.items()}
    elon = {k: pos[k].separation_from(tierra.at(td).observe(sol).apparent()).degrees for k in cuerpos}
    claves = list(cuerpos)
    for i, a in enumerate(claves):
        for b in claves[i + 1:]:
            sep = pos[a].separation_from(pos[b]).degrees
            lim = 1.5 if "luna" in (a, b) else 2.5
            for j in range(1, len(sep) - 1):
                if sep[j] < lim and sep[j] <= sep[j - 1] and sep[j] < sep[j + 1] and min(elon[a][j], elon[b][j]) > 18:
                    x, y = (b, a) if b == "luna" else (a, b)  # la Luna, delante
                    na = "la Luna" if x == "luna" else PLANETAS[[k for k in PLANETAS if k.startswith(x)][0]]
                    nb = PLANETAS[[k for k in PLANETAS if k.startswith(y)][0]]
                    ev.append(dict(t=unix(td[j]), tipo="conjuncion", cuerpos=[x, y], sep=float(sep[j]),
                                   titulo=f"{na[0].upper() + na[1:]} y {nb}", que=f"dos puntos brillantes muy juntos ({sep[j]:.1f}°)"))
    # salida y puesta del Sol (al minuto), para la agenda y para comprobar la luz
    ts_, ys_ = almanac.find_discrete(ini, fin, almanac.sunrise_sunset(eph, sitio))
    soles = [dict(t=unix(tt), sale=bool(y)) for tt, y in zip(ts_, ys_)]
    ev.sort(key=lambda e: e["t"])
    CACHE_NPZ.parent.mkdir(parents=True, exist_ok=True)
    tmp = CACHE_NPZ.with_suffix(f".{os.getpid()}.tmp.npz")  # (de este proceso: dos a la vez se lo pisaban)
    np.savez_compressed(tmp, **datos)
    tmp.replace(CACHE_NPZ)
    tmpj = CACHE_JSON.with_suffix(".tmp")
    tmpj.write_text(json.dumps(dict(generado=time.time(), desde=float(t0), hasta=float(seg[-1]), eventos=ev, soles=soles,
                                    lugar=L),
                               ensure_ascii=False, indent=1))
    tmpj.replace(CACHE_JSON)
    return ev


# ─────────────────────────── la lectura (barata, en la capa) ───────────────────────────


class Astro:
    """Lee la caché y responde «qué pasa en el cielo real ahora». Si falta o caduca, pide recalcularla aparte."""

    def __init__(self):
        self.d, self.eventos, self.hasta = None, [], 0.0
        self.mtime = None
        self.calculando = None
        self.cargar()

    def cargar(self):
        try:
            m = CACHE_NPZ.stat().st_mtime
            if m == self.mtime:
                return
            self.d = dict(np.load(CACHE_NPZ))
            j = json.loads(CACHE_JSON.read_text())
            self.eventos, self.hasta, self.mtime = j["eventos"], j["hasta"], m
        except (OSError, ValueError, KeyError, EOFError, zipfile.BadZipFile):  # (a medio escribir o rota: se rehace)
            self.d = None

    def revisar(self, t):
        """Llamar de vez en cuando: si quedan < 60 días de caché, la rehace en segundo plano (nice 19)."""
        if self.calculando is not None:
            if self.calculando.poll() is None:
                return
            self.calculando = None
            self.cargar()
        if self.d is None or "luna_limbo" not in self.d or self.hasta - t < 60 * 86400:
            import subprocess
            import tope
            self.calculando = subprocess.Popen(tope.orden(["nice", "-n", "19", "ionice", "-c", "3", sys.executable,
                                                           str(AQUI / "astro.py"), "--calcular"], "astro"),
                                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def _i(self, t):
        if self.d is None:
            return None
        f = (t - float(self.d["t0"])) / float(self.d["paso"])
        n = int(self.d.get("normales", len(self.d["sol_alt"])))
        if 0 <= f < n - 1:
            return int(f), f - int(f)
        if "extra" in self.d:
            f = (t - float(self.d["extra"])) / float(self.d["paso"])
            if 0 <= f < len(self.d["sol_alt"]) - n - 1:
                return n + int(f), f - int(f)
        return None

    def valor(self, clave, t, angulo=False):
        p = self._i(t)
        if p is None:
            return None
        i, f = p
        a, b = float(self.d[clave][i]), float(self.d[clave][i + 1])
        if angulo and abs(b - a) > 180:
            b += 360 if b < a else -360
        return (a + (b - a) * f) % 360 if angulo else a + (b - a) * f

    def sol(self, t):
        return self.valor("sol_alt", t), self.valor("sol_az", t, True)

    def luna(self, t):
        """Cómo está la Luna en t. Se pide varias veces por fotograma con la misma hora: se calcula una (y cada cual, su copia)."""
        hecha = self.__dict__.get("_luna")
        if hecha is None or hecha[0] != t or hecha[1] is not self.d:
            hecha = self._luna = (t, self.d, self._calcular_luna(t))
        return None if hecha[2] is None else dict(hecha[2])

    def _calcular_luna(self, t):
        p = self._i(t)
        if p is None:
            return None
        creciente = (self.valor("luna_elongacion", t, True) < 180 if "luna_elongacion" in self.d
                     else bool(self.d["luna_creciente"][p[0]]))
        sombra, luz, rojo = None, 1., 0.
        for e in self.en_curso(t, "eclipse_luna"):
            if "trayectoria" in e:
                sombra, luz, rojo = eclipses_luna.sombra(e, t)
        fase = self.valor("luna_fase", t)
        return dict(alt=self.valor("luna_alt", t), az=self.valor("luna_az", t, True), fase=fase,
                    creciente=creciente, dist=self.valor("luna_dist", t), sombra=sombra, brillo=fase*luz, rojo=rojo,
                    limbo=self.valor("luna_limbo", t, True) if "luna_limbo" in self.d else (0 if creciente else 180),
                    polo=self.valor("luna_polo", t, True) if "luna_polo" in self.d else 0)

    def planeta(self, nombre, t):
        if self._i(t) is None:
            return None
        return self.valor(f"{nombre}_alt", t), self.valor(f"{nombre}_az", t, True)

    def de_tipo(self, *tipos):
        """Los eventos de esos tipos, en su orden (R5: apartados una vez por lectura, no en cada fotograma)."""
        if self.__dict__.get("_de_tipo", (None,))[0] is not self.eventos:
            self._de_tipo = (self.eventos, {})
        mem = self._de_tipo[1]
        if tipos not in mem:
            mem[tipos] = [e for e in self.eventos if e["tipo"] in tipos]
        return mem[tipos]

    def en_curso(self, t, tipo, margen=0.0):
        """Eventos de ese tipo que están pasando ahora (eclipses: su duración; el resto: ± margen)."""
        out = []
        for e in self.de_tipo(tipo):
            ini = e.get("ini", e["t"] - e.get("dur", 0) / 2 - margen)
            fin = e.get("fin", e["t"] + e.get("dur", 0) / 2 + margen)
            if ini <= t <= fin:
                out.append(e)
        return out

    def estacion(self, t):
        """0 primavera, 1 verano, 2 otoño, 3 invierno (astronómicas). Sin caché: por meses."""
        ult = None
        for e in self.eventos:
            if e["tipo"] == "estacion" and e["t"] <= t:
                ult = e["estacion"]
        if ult is not None:
            return ult
        primeros = [e for e in self.eventos if e["tipo"] == "estacion"]
        if primeros:
            return (primeros[0]["estacion"] - 1) % 4
        return [3, 3, 0, 0, 0, 1, 1, 1, 2, 2, 2, 3][time.localtime(t).tm_mon - 1]


def proximas(n=20, t=None):
    t = t or time.time()
    j = json.loads(CACHE_JSON.read_text())
    return [e for e in j["eventos"] if e["t"] >= t - 86400][:n]


if __name__ == "__main__":
    if "--calcular" in sys.argv:
        os.nice(0)
        a = time.time()
        ev = calcular()
        print(f"{len(ev)} eventos en {time.time() - a:.0f} s → {CACHE_JSON}")
    elif "--proximas" in sys.argv:
        i = sys.argv.index("--proximas")
        n = int(sys.argv[i + 1]) if len(sys.argv) > i + 1 else 20
        for e in proximas(n):
            print(f"  {fecha_es(e['t'], e['tipo'].startswith('eclipse')):>14} · {e['titulo']} · {e['que']}")
    else:
        print(__doc__)
