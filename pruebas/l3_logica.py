#!/usr/bin/env python3
"""(L3) La laguna por dentro: geometría en las dos vistas, dónde pinta, que la apague el menú (el valle, como antes), que un fallo
no tumbe la capa, que suelte lo suyo y lo que cuesta cada fotograma (hilo principal).

  LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so XDG_STATE_HOME=<carpeta temporal> python3 pruebas/l3_logica.py
"""
import datetime as dt
import statistics
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo

AQUI = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(AQUI / "pruebas"), str(AQUI / "src")]
sys.argv = [sys.argv[0]]
import numpy as np  # noqa: E402

import generate as g  # noqa: E402
import gl  # noqa: E402
import gpu  # noqa: E402
import restos  # noqa: E402
import tiempo  # noqa: E402

fallos = 0
reloj = time.perf_counter


def ok(que, bien, extra=""):
    global fallos
    fallos += not bien
    print(("ok    " if bien else "FALLA ") + que + (f" · {extra}" if extra else ""), flush=True)


tiempo.ESTADO.mkdir(parents=True, exist_ok=True)
tiempo.PRUEBA.write_text("30 10 20 20 270")
nodos = []
restos.componer = lambda n, bg: nodos.__setitem__(slice(None), n) or bg
png = restos.cl.png_paso
fijo = {}
restos.cl.png_paso = lambda c, p, *a: fijo.setdefault(0, png(c, 0)) if not fijo else fijo[0]
vv = restos.nueva()
v, c, real = vv
hora = lambda f: dt.datetime.fromisoformat(f).replace(tzinfo=ZoneInfo("Europe/Madrid")).timestamp()  # noqa: E731
t = time.time() // g.SEGUNDOS_CICLO * g.SEGUNDOS_CICLO + 700
restos.foto(vv, t, hora("2026-12-24 20:30"))
mu = v.mundos[real]
L = mu.laguna
q = L.geo
ok("hay sitio para la laguna", bool(q), f"{q['w']}×{q['h']} px en x {q['xa']}, y {q['ya']}")
lz = gpu.obtener().lienzos[("laguna", id(L))]
a = lz.leer()
lj = np.asarray(c.mapa("dia_lejos"), np.float32)[q["ya"] - int(c.y0) :, q["xa"] :, 0][: q["h"]]
ok("no pinta sobre la valla, la loma ni los árboles", float(a[..., 3][lj == 0].max(initial=0)) <= 0.01)
ok("no pinta nada por encima de los tejados", float(a[: 1, :, 3].max()) <= 0.01)
agua = float((a[..., 3] > 0.9).mean())
ok("hay agua", agua > 0.15, f"{agua:.0%} de su rectángulo")
orden = [i for i, n in enumerate(nodos) if hasattr(n[0], "get_width") and (n[0].get_width(), n[0].get_height()) == (q["w"], q["h"])]
ok("va una vez en la lista de nodos", len(orden) == 1)


def ventanas(f):
    vistas = {}
    antes = gl.Programa.u

    def u(self, n, *vals):
        if n.startswith("ventanas["):
            vistas[n] = vals[3]
        return antes(self, n, *vals)
    gl.Programa.u = u
    global t
    t += 5
    restos.foto(vv, t, hora(f))
    gl.Programa.u = antes
    return sum(x > 0.5 for x in vistas.values())


n = [ventanas(f"2026-12-{d}") for d in ("24 13:00", "24 20:30", "25 00:10", "25 03:30", "25 07:30")]
ok("ventanas: de día 0, de noche todas, de madrugada una, al amanecer vuelven", n[0] == 0 and n[1] == 7 and 1 < n[2] < 7 and n[3] == 1 and n[4] > 3, str(n))

antes, tardan = L.sprites, []


def medida(*a_, **k):
    t0 = reloj()
    r = antes(*a_, **k)
    tardan.append((reloj() - t0) * 1000)
    return r


for cuando in ("2026-12-24 13:00", "2026-12-24 20:30"):
    tardan.clear()
    L.sprites = medida
    for i in range(40):
        t += 0.125
        restos.foto(vv, t, hora(cuando) + i * 0.125)
    gpu.obtener().actual()
    pinta = []
    for _ in range(12):  # y lo que tarda la gráfica (esperándola)
        t += 0.125
        t0 = reloj()
        restos.foto(vv, t, hora(cuando))
        gpu.obtener().actual()
        gl.glFinish() if hasattr(gl, "glFinish") else lz.leer()
        pinta.append(tardan[-1])
    L.sprites = antes
    ok(f"cada fotograma, en el hilo principal ({cuando[11:]})", statistics.median(tardan[5:]) < 8, f"{statistics.median(tardan[5:]):.1f} ms de mediana, {max(tardan[5:]):.1f} el peor")

ok("los trozos que ya no se usan se sueltan", len(L.texs) < 60, f"{len(L.texs)} guardados")
mu.cfg["laguna"] = False
t += 1
restos.foto(vv, t, hora("2026-12-24 20:30"))
ok("apagada en el menú: fuera de la lista y de la gráfica", L.dest is None and not L.texs and not
   any(hasattr(n[0], "get_width") and (n[0].get_width(), n[0].get_height()) == (q["w"], q["h"]) for n in nodos))
mu.cfg["laguna"] = True
t += 1
restos.foto(vv, t, hora("2026-12-24 20:30"))
ok("y vuelve", L.dest is not None)
L._fuente = lambda *a: (_ for _ in ()).throw(gl.ErrorGL("de mentira"))
t += 1
restos.foto(vv, t, hora("2026-12-24 20:30"))
ok("si falla, la capa sigue y el valle queda como antes", "laguna" in gpu._estado["caidas"])
print(f"\n{fallos} fallos")
sys.exit(1 if fallos else 0)
