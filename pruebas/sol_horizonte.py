#!/usr/bin/env python3
"""¿Sale y se pone el Sol de la capa a la hora oficial? Para unos días (futuros), busca con Skyfield la salida y la puesta
en Jaén (almanac: borde de arriba en el horizonte, con refracción) y, segundo a segundo alrededor, el primer y el último
instante en que asoma algo del disco de la capa (cielofisico.Sol, tapado por el terreno de cielo.npz). Solo vale si el
Sol sale o se pone dentro de la pantalla (acimut en 80°–280°).

  python3 pruebas/sol_horizonte.py [--frames CARPETA] [--fechas 2026-12-08,2027-03-20,...]

--frames: la carpeta de fotogramas (la de pano; por defecto, la de verdad).
"""
import datetime as dt
import sys
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AQUI / "src"))
import astro  # noqa: E402
import cielo as cl  # noqa: E402
import cielofisico as cf  # noqa: E402
import escena  # noqa: E402
import rutas  # noqa: E402

ARGS = sys.argv[1:]
FRAMES = Path(ARGS[ARGS.index("--frames") + 1]) if "--frames" in ARGS else rutas.FRAMES
FECHAS = (ARGS[ARGS.index("--fechas") + 1].split(",") if "--fechas" in ARGS
          else ["2026-12-08", "2027-01-20", "2027-02-15", "2027-03-20", "2027-10-15", "2027-11-10"])

sys.path.insert(0, str(rutas.VENDOR))
from skyfield import almanac  # noqa: E402
from skyfield.api import Loader, wgs84  # noqa: E402

carga = Loader(str(rutas.EFEMERIDES), verbose=False)
ts = carga.timescale(builtin=True)
eph = carga("de421.bsp")
L = astro.lugar()
sitio = wgs84.latlon(L["lat"], L["lon"], elevation_m=L["alt"])
obs = eph["earth"] + sitio

datos = dict(np.load(FRAMES / "pano" / "cielo.npz"))
c = cl.Cielo({k: (v.item() if v.ndim == 0 else v) for k, v in datos.items()})


def sol_en(t):
    a = obs.at(ts.from_datetime(dt.datetime.fromtimestamp(t, dt.timezone.utc))).observe(eph["sun"]).apparent().altaz()
    return a[0].degrees, a[1].degrees


def asoma(t):
    h, az = sol_en(t)
    s = cf.Sol(c)
    spr = s.sprites(h, az)
    n = s.cache[2] if s.cache else -1
    return any(sp.arr.shape[:2] == (n, n) for sp in spr), az  # el disco (no los halos)


peor = 0.0
print(f"terreno: {FRAMES}  ·  {L['nombre'] if 'nombre' in L else ''} ({L['lat']}, {L['lon']})")
for f in FECHAS:
    d0 = dt.datetime.fromisoformat(f).replace(tzinfo=dt.timezone.utc)
    t0, t1 = ts.from_datetime(d0), ts.from_datetime(d0 + dt.timedelta(days=1))
    tt, ev = almanac.find_discrete(t0, t1, almanac.sunrise_sunset(eph, sitio))
    for ti, sube in zip(tt, ev):
        oficial = ti.utc_datetime().timestamp()
        az = sol_en(oficial)[1]
        nombre = "salida" if sube else "puesta"
        if not (escena.AZ0 < az < escena.AZ0 + escena.AZ_RANGO):
            print(f"  {f} {nombre}: acimut {az:.0f}°, fuera de la pantalla")
            continue
        xp = int(min(max(c.W * (az - escena.AZ0) / escena.AZ_RANGO, 0), c.W - 1))
        if float(c.perfil[xp]) > c.H - 2:  # la curva del planeta: el horizonte ahí queda bajo la pantalla
            print(f"  {f} {nombre}: acimut {az:.0f}° (x {xp} px), el horizonte ahí está bajo el borde de la pantalla "
                  f"(perfil {float(c.perfil[xp]):.0f} px): el Sol sale o entra por abajo")
            continue
        # el cambio de «no asoma» a «asoma» (salida) o al revés (puesta), por bisección a 1 s
        a, b = oficial - 900, oficial + 900
        va = asoma(a)[0]
        if va == asoma(b)[0]:
            print(f"  {f} {nombre}: el disco {'siempre' if va else 'nunca'} asoma en ±15 min (acimut {az:.0f}°)")
            continue
        while b - a > 1:
            m = (a + b) / 2
            if asoma(m)[0] == va:
                a = m
            else:
                b = m
        dif = (b - oficial) / 60
        peor = max(peor, abs(dif))
        hora = dt.datetime.fromtimestamp(oficial).strftime("%H:%M:%S")
        print(f"  {f} {nombre} oficial {hora} (acimut {az:.0f}°, x {c.W * (az - escena.AZ0) / escena.AZ_RANGO:.0f} px): "
              f"en la capa {dif:+.1f} min")
print(f"peor diferencia: {peor:.1f} min ({'bien' if peor <= 1 else 'MAL'}: ±1 min)")
