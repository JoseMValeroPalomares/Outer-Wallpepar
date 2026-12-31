"""K6.4: lo nuestro con coordenadas del cielo (ascensión recta y declinación J2000, en grados): la estrella del año,
el agujero negro y la constelación del conocimiento giran con las estrellas reales. Aquí, el paso de esas coordenadas
a la pantalla a la hora del cielo (la que lleva la capa: real, de prueba o manual; mundo.py la deja en c.t_cielo) y la
búsqueda de una zona sin estrellas brillantes para ponerlos."""
import math

import numpy as np

ALT_MIN = 0.0


def lugar():
    import astro
    if not hasattr(lugar, "_l"):
        lugar._l = astro.lugar()
    return lugar._l


def t_cielo(c, t):
    return getattr(c, "t_cielo", t)


def pantalla(c, ra, dec, t):
    """(x, y, altura) de (ra, dec) a la hora del cielo t (escalares o arrays)."""
    import estrellas_reales as er
    lg = lugar()
    esc = np.ndim(ra) == 0
    alt, az = er.altaz(np.atleast_1d(np.asarray(ra, float)), np.atleast_1d(np.asarray(dec, float)), float(lg["lat"]),
                       float(lg["lon"]), t)
    x, y = er.a_pantalla(c, alt, az)
    if esc:
        return float(x[0]), float(y[0]), float(alt[0])
    return x, y, alt


def visible(c, x, y, alt, margen=0.0):
    """¿Sobre el horizonte y dentro de la pantalla (con un margen en px)?"""
    return alt > ALT_MIN and -margen <= x < c.W + margen and -margen <= y < c.H + margen


def desde_tangente(ra0, dec0, este, norte):
    """El punto a (este, norte) grados de (ra0, dec0) en el plano tangente (gnomónica inversa)."""
    a0, d0 = math.radians(ra0), math.radians(dec0)
    xi, eta = np.radians(este), np.radians(norte)
    den = math.cos(d0) - eta * math.sin(d0)
    ra = a0 + np.arctan2(xi, den)
    dec = np.arctan2(math.sin(d0) + eta * math.cos(d0), np.hypot(xi, den))
    return np.degrees(ra) % 360, np.degrees(dec)


def separacion(ra1, dec1, ra2, dec2):
    a1, d1, a2, d2 = map(np.radians, (ra1, dec1, ra2, dec2))
    cs = np.sin(d1) * np.sin(d2) + np.cos(d1) * np.cos(d2) * np.cos(a1 - a2)
    return np.degrees(np.arccos(np.clip(cs, -1, 1)))


def zona_vacia(ra0, dec0, busca=12.0, mag=4.5, dec_rango=(-12.0, 8.0), evitar=()):
    """El punto cerca de (ra0, dec0) más lejos de cualquier estrella del catálogo más brillante que mag: (ra, dec,
    distancia en grados a la más cercana). evitar: [(ra, dec, radio)] donde no (lo otro nuestro)."""
    import estrellas_reales as er
    cat = er.catalogo()
    sel = cat["vmag"] < mag
    sra, sdec = cat["ra"][sel].astype(float), cat["dec"][sel].astype(float)
    mejor = None
    for dra in np.arange(-busca, busca + 0.01, 0.5):
        for dd in np.arange(dec_rango[0], dec_rango[1] + 0.01, 0.5):
            ra, dec = (ra0 + dra / max(0.2, math.cos(math.radians(dd)))) % 360, dd
            if abs(dec - dec0) > busca or any(separacion(ra, dec, a, d) < r for a, d, r in evitar):
                continue
            d = float(separacion(ra, dec, sra, sdec).min()) - 0.02 * math.hypot(dra, dec - dec0)  # (cerca de lo pedido)
            if mejor is None or d > mejor[2]:
                mejor = (float(ra), float(dec), d)
    return mejor
