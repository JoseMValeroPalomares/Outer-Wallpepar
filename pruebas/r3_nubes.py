#!/usr/bin/env python3
"""Fase R (c1, c2, c3): que las nubes no caigan a numpy al despejarse del todo y que vuelvan con su fundido.

  LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so XDG_STATE_HOME=<temporal> python3 pruebas/r3_nubes.py
"""
import sys
import time

sys.argv = [sys.argv[0]]
import gpu_vs_numpy as gv  # noqa: E402  (pone las rutas y la GPU de Mesa)
import gpu  # noqa: E402
import nubes_reales as nr  # noqa: E402

fallos = []


def mira(que, bien):
    print(("  bien  " if bien else "  MAL   ") + que)
    if not bien:
        fallos.append(que)


c = gv.cargar("uno")
n = nr.NubesReales(c)
LUZ = dict(h=30.0, xs=900.0, ys=300.0, B=0.3, luna=None, clave=0)
CON = dict(bajas=0.6, medias=0.3, altas=0.5, viento_kmh=15, viento_dir=270)
SIN = dict(bajas=0.0, medias=0.0, altas=0.0, viento_kmh=15, viento_dir=270)
T = time.time()


def tic(tiempo, dt=0.1):
    global T
    T += dt
    out = n.sprites(T, tiempo, LUZ)
    if n.hilo is not None:
        n.hilo.join()
    return out


mira("la GPU está puesta", gpu.activa("nubes"))
tic(CON)
mira("con nubes: se pintan", len(tic(CON)) == 1)
tic(SIN)
fundiendo = tic(SIN)
mira("al despejarse: las de antes se van fundiendo", len(fundiendo) == 1 and 0.9 < fundiendo[0].opacidad <= 1)
n.t_fundido -= 30
mira("fundido acabado: nada que pintar", tic(SIN) == [])
mira("y sigue en la GPU", gpu.activa("nubes"))
mira("los campos, sueltos", n.campos is None and not n.__dict__.get("_tex_gpu"))
hilo = n.hilo
tic(SIN, 600)
mira("despejado no rehace el ruido cada 8 min", n.hilo is hilo)
tic(CON)
vuelven = tic(CON)
mira("al volver: entran con su fundido, no de golpe", all(s.opacidad < 0.1 for s in vuelven))
n.t_fundido -= 30
vuelven = tic(CON)
mira("y acaban enteras", len(vuelven) == 1 and vuelven[0].opacidad == 1 and gpu.activa("nubes"))
lz = next(v for k, v in gpu.obtener().lienzos.items() if k[0] == "nubes")
en_uso = lz.creados - len(lz.libres)  # (los que tiene GTK)
try:
    lz.pintar(gpu.obtener().programas["nubes_alta"], lambda p: 1 / 0, "otra")
except ZeroDivisionError:
    pass
mira("si falla al pintar, el destino vuelve a estar libre", lz.creados - len(lz.libres) == en_uso)
print("FALLOS:", len(fallos))
sys.exit(bool(fallos))
