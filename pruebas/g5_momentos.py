#!/usr/bin/env python3
"""Fase G: ¿sale el momento de cada día al pararse a mirar, una vez al día y no antes? ¿Se callan los pájaros en el
eclipse del 2-08-2027? ¿Mira el telescopio a la Luna el 20 de julio?

  GUION=pruebas/g5_momentos.py sh pruebas/j_hoja.sh x
"""
import datetime as dt
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo

AQUI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AQUI / "pruebas"))
sys.path.insert(0, str(AQUI / "src"))
sys.argv = [sys.argv[0]]
import cielo as cl  # noqa: E402
import dias  # noqa: E402
import generate as g  # noqa: E402
import restos  # noqa: E402
import temporada  # noqa: E402

Z = ZoneInfo("Europe/Madrid")
T = time.time() // g.SEGUNDOS_CICLO * g.SEGUNDOS_CICLO + 700
fallos = 0


def ver(ok, que):
    global fallos
    fallos += not ok
    print("ok  " if ok else "MAL ", que, flush=True)


vv = restos.nueva()
restos.foto(vv, T - 10, dt.datetime(2027, 3, 14, 22, 0, tzinfo=Z).timestamp())  # (los mundos nacen al pintar)
mu = vv[0].mundos[vv[2]]
despejado = dict(cubierto=0.1, lluvia=0.0, nieve=0.0, niebla=0.0, tormenta=False, viento=2.0, temp=15.0, suelo_nevado=0.0, eclipse=0.0)
mu.tiempo_eventos = lambda: despejado
et = mu.eventos_t
for nombre, d in dias.DIAS.items():
    if not d.momento:
        continue
    r = next(x for x in (d.cuando(a) for a in (2027, 2028)) if x and x[0] > dt.date.today())
    dia = r[1] if d.momento_el_ultimo else r[0]
    h = dt.datetime.combine(dia, dt.time(22, 15), Z).timestamp()
    cuales = temporada.activas(h, 0)
    sale = []
    for paso, nivel in ((0, 0.1), (1, 0.9), (2, 0.9)):  # sin mirar; mirando; otra vez el mismo día
        et.eventos = []
        et.actualizar(h + paso * 600, T + paso * 600, cuales, -30.0, False, nivel)
        sale.append(d.momento in [e.nombre for e in et.eventos])
    ver(sale == [False, True, False], f"{nombre}: {d.momento} sale al mirar y una sola vez {sale}")
    if d.momento_el_ultimo:
        h0 = dt.datetime.combine(r[0], dt.time(22, 15), Z).timestamp()
        ver(et.momento_del_dia(temporada.activas(h0, 0), r[0], -30.0, False) is None, f"{nombre}: el primer día, no")
et.eventos = []

del mu.tiempo_eventos
for hora, calla in (("09:00", False), ("10:49", True), ("13:30", False)):  # el eclipse (máximo, 10:49)
    h = dt.datetime.combine(dt.date(2027, 8, 2), dt.time(*map(int, hora.split(":"))), Z).timestamp()
    restos.foto(vv, T + 5000, h)
    te_ = dict(mu.tiempo_eventos())
    ecl = te_["eclipse"]
    te_ = dict(despejado, eclipse=ecl)
    ver(all((cl.con_este_tiempo(n, te_) == 0) == calla for n in ("pajaros", "vencejos")), f"eclipse {hora}: {ecl:.2f}, pájaros {'callados' if calla else 'como siempre'}")

visto = None
for a in range(2027, 2031):  # la Luna, el 20 de julio (el primer año que esté alta de noche)
    for hora in (0, 1, 2, 3, 22, 23):
        h = dt.datetime(a, 7, 20, hora, 30, tzinfo=Z).timestamp()
        luna, sol = mu.astro.luna(h), mu.astro.sol(h)[0]
        if visto is None and luna and sol is not None:
            import telescopio
            cand = sorted(telescopio.candidatos(mu.c, mu.astro, h, sol, mu.telescopio.lugar), reverse=True)
            if any(x[1] == "la Luna" for x in cand):
                visto = (a, hora, cand[0][1])
ver(visto is None or visto[2] == "la Luna", f"telescopio el 20 de julio: {visto or 'la Luna no está a la vista en las fechas de la caché'}")
print(f"\n{fallos} fallos")
sys.exit(bool(fallos))
