#!/usr/bin/env python3
"""K6.2: comprueba la lógica de los mensajes sin pantalla (con los fotogramas de prueba de pruebas/k62_vista.sh):
la roca se enciende con el nivel, la constelación sale tras el rato fijado y se deshace al dejar de contemplar, y las
luciérnagas escriben como mucho una vez por contemplación, solo de noche.
  OUTER_FRAMES=pruebas/salidas/tmp_k6/frames_k62 python3 pruebas/k62_mensajes.py"""
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AQUI / "src"))
sys.argv = sys.argv[:1]
import numpy as np  # noqa: E402

import cielo as cl  # noqa: E402
import generate as g  # noqa: E402
import mensajes as ms  # noqa: E402

c = cl.cargar_cielo(Path(__import__("os").environ["OUTER_FRAMES"]) / "uno/eDP-1") if hasattr(cl, "cargar_cielo") else None
if c is None:
    import cielo_vivo as cv
    c = cv.CieloVivo(None).cielo_de("eDP-1")[0]
fallos = 0


def ok(cond, que):
    global fallos
    print(("ok   " if cond else "FALLO ") + que)
    fallos += not cond


cons, escr = c.mensajes()
T0 = ms.ajuste("estrellas_tras_min") * 60
n = len(cons.xy)
ok(n > 30, f"la constelación tiene {n} estrellas y {len(cons.segs)} líneas")
ok(c.grabado_luz(0.1) is None, "la roca, apagada con el nivel bajo")
ok(c.grabado_luz(1.0) is not None and c.grabado_luz(1.0).arr[..., :3].max() > 0.05, "la roca, encendida despierta")
a, b = c.grabado_luz(0.6).arr[..., :3].sum(), c.grabado_luz(1.0).arr[..., :3].sum()
ok(0 < a < b, f"la luz recorre la frase (a medias {a:.0f} < entera {b:.0f})")
ok(cons.sprite(1.0, T0 - 5) is None, "sin estrellas antes del rato")
s1 = cons.sprite(1.0, T0 + 10)
s2 = cons.sprite(1.0, T0 + n * cons.CADA + 10)
ok(s1 is not None and s2 is not None and s1.arr.sum() < s2.arr.sum(), "se encienden una a una")
ok(cons.sprite(1.0, T0 + 999, noche=0.0) is None, "de día no se ven")
cons.sprite(1.0, T0 + 999)
vistos = [cons.sprite(nv, None) for nv in (0.9, 0.5, 0.2, 0.0)]
sumas = [0 if v is None else float(v.arr.sum()) for v in vistos]
ok(all(x >= y for x, y in zip(sumas, sumas[1:])) and sumas[-1] == 0, f"se deshacen al volver ({[round(x) for x in sumas]})")
ok(cons.sprite(0.0, None) is None, "y no vuelven solas")
# las luciérnagas: cada contemplación decide; de las que pasan, una sola vez y solo de noche
pasan, veces = 0, 0
for ini in range(1000, 1000 + 200 * 997, 997):
    escr.sesion = None
    cu = escr.momento(ini)
    if cu is None:
        continue
    pasan += 1
    vis = [escr.en_curso(0, d, ini, 1.0) is not None for d in np.arange(0, 1200, 1.0)]
    veces += sum(1 for i in range(1, len(vis)) if vis[i] and not vis[i - 1])
ok(0.35 < pasan / 200 < 0.65, f"pasa en {pasan} de 200 contemplaciones (prob {ms.ajuste('luciernagas_prob')})")
ok(veces == pasan, "como mucho una vez por contemplación")
escr.sesion = None
ini = next(i for i in range(1000, 99999, 997) if (escr.__setattr__("sesion", None) or escr.momento(i)) is not None)
cu = escr.momento(ini)
ok(escr.en_curso(0, cu + 1, ini, 0.3) is None and escr.en_curso(0, cu + 5, ini, 1.0) is None, "de día no (y esa vez se pierde)")
sp = escr.sprite(0, None, None, 1.0)
escr.prueba = 11.0
sp = escr.sprite(100.0, None, None, 1.0)
ok(sp is not None and sp.arr[..., :3].max() > 0.3, f"escriben la frase ({len(escr.objetivos)} luciérnagas)")
print(f"\n{fallos} fallos")
sys.exit(1 if fallos else 0)
