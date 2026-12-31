#!/usr/bin/env python3
"""Fase G, G1: los días señalados (src/dias.py) caen cuando tocan. El Año Nuevo Chino, contra las lunas nuevas y el
solsticio de Skyfield en hora de China (el mes 11 es el que contiene el solsticio; el año empieza dos lunas después,
o tres si hay un mes bisiesto en medio), de 2026 a 2050.

  python3 pruebas/g1_fechas.py
"""
import datetime as dt
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))
sys.path.insert(0, str(RAIZ / "recursos" / "vendor"))
import dias  # noqa: E402

fallos = []


def comprobar(que, vale):
    print(("ok   " if vale else "MAL  ") + que)
    if not vale:
        fallos.append(que)


def chino():
    from skyfield import almanac
    from skyfield.api import load, load_file
    from skyfield.framelib import ecliptic_frame
    ts, eph = load.timescale(), load_file(str(RAIZ / "recursos" / "efemerides" / "de421.bsp"))
    china = dt.timezone(dt.timedelta(hours=8))
    tierra, sol = eph["earth"], eph["sun"]

    def signo(d):  # en qué tramo de 30° de longitud está el Sol al empezar ese día en China (los términos principales)
        t = ts.from_datetime(dt.datetime.combine(d, dt.time(), china))
        return int(tierra.at(t).observe(sol).apparent().frame_latlon(ecliptic_frame)[1].degrees // 30)
    for año, (m, d_) in dias.AÑO_CHINO.items():
        t0, t1 = ts.utc(año - 1, 11, 1), ts.utc(año, 4, 1)
        tt, yy = almanac.find_discrete(t0, t1, almanac.moon_phases(eph))
        nuevas = [t.utc_datetime().astimezone(china).date() for t, y in zip(tt, yy) if y == 0]
        tt, yy = almanac.find_discrete(ts.utc(año - 1, 12, 1), ts.utc(año - 1, 12, 31), almanac.seasons(eph))
        solsticio = tt[0].utc_datetime().astimezone(china).date()
        i = max(k for k, n in enumerate(nuevas) if n <= solsticio)  # el mes 11
        mes, k, queda_bisiesto = 11, i, _trece(nuevas, i, ts, eph, año, china)
        while mes != 13:  # (12 y luego el 1: el 13)
            k += 1
            if queda_bisiesto and signo(nuevas[k]) == signo(nuevas[k + 1]):
                queda_bisiesto = False  # en un año de 13 lunas, el primer mes sin término principal (solo ese: en 2034
                continue  # hay otro después) es el bisiesto y no cuenta
            mes += 1
        comprobar(f"Año Nuevo Chino {año}: {nuevas[k]}", nuevas[k] == dt.date(año, m, d_))


def _trece(nuevas, i, ts, eph, año, china):
    """¿Hay 13 lunas entre este mes 11 y el siguiente? (solo entonces hay un mes bisiesto)."""
    from skyfield import almanac
    tt, _ = almanac.find_discrete(ts.utc(año, 12, 1), ts.utc(año, 12, 31), almanac.seasons(eph))
    sol2 = tt[0].utc_datetime().astimezone(china).date()
    tt, yy = almanac.find_discrete(ts.utc(año, 11, 1), ts.utc(año + 1, 1, 5), almanac.moon_phases(eph))
    n2 = max(d for d in (t.utc_datetime().astimezone(china).date() for t, y in zip(tt, yy) if y == 0) if d <= sol2)
    return round((n2 - nuevas[i]).days / 29.53) == 13


def main():
    a = lambda *x: dias.activos(dt.datetime(*x))  # noqa: E731
    comprobar("Acción de Gracias 2026-2028: 26, 25 y 23 de noviembre",
              [dias._accion_gracias(y)[0].day for y in (2026, 2027, 2028)] == [26, 25, 23])
    comprobar("Pi, el 14-03 entero y solo ese día", "pi" in a(2027, 3, 14, 0, 0) and "pi" in a(2027, 3, 14, 23, 59)
              and "pi" not in a(2027, 3, 13, 23, 59) and "pi" not in a(2027, 3, 15, 0, 0))
    comprobar("San Antón, de las 18:00 del 16 a las 2:30 del 17", "san_anton" not in a(2027, 1, 16, 17, 59)
              and "san_anton" in a(2027, 1, 16, 18, 0) and "san_anton" in a(2027, 1, 17, 2, 29)
              and "san_anton" not in a(2027, 1, 17, 2, 30) and "san_anton" not in a(2027, 1, 16, 1, 0))
    comprobar("San Lucas, del 11 al 18-10", "san_lucas" not in a(2027, 10, 10, 12) and "san_lucas" in a(2027, 10, 11, 0)
              and "san_lucas" in a(2027, 10, 18, 23) and "san_lucas" not in a(2027, 10, 19, 0))
    comprobar("los fuegos de San Lucas, solo la última noche", dias.momento_de("san_lucas", dt.date(2027, 10, 17)) is None
              and dias.momento_de("san_lucas", dt.date(2027, 10, 18)) == "fuegos_feria")
    comprobar("apagado en ajustes: no sale ni en la agenda", "pi" not in dias.activos(dt.datetime(2027, 3, 14, 12), {"pi": {"activa": False}})
              and not any(x[2] == "Día de Pi" for x in dias.agenda(dt.date(2027, 1, 1), {"pi": {"activa": False}})))
    ag = dias.agenda(dt.date(2026, 12, 12))
    comprobar("la agenda trae los doce, todos por venir", len(ag) == len(dias.DIAS) and all((b or x) >= dt.date(2026, 12, 12) for x, b, *_ in ag))
    comprobar("fuera de la tabla china (2051), nada y sin fallar", "año_chino" not in a(2051, 2, 11, 12))
    for x in sorted(ag):
        print("   ", x[0], x[1] or "", "·", x[2])
    chino()
    print(f"\n{len(fallos)} fallos")
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
