#!/usr/bin/env python3
"""(L5) El prado en movimiento: varios fotogramas seguidos de un trozo de la loma a tamaño real, uno debajo de otro, y un GIF.
  … python3 pruebas/l5_mueve.py SALIDA "2027-05-12 13:00" "10 0 0 45 270 rachas=70" [x0 y0 x1 y1 desde la hoguera] [pasos] [s entre pasos]"""
import datetime as dt
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo

AQUI = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(AQUI / "pruebas"), str(AQUI / "src")]
a = sys.argv[1:]
sys.argv = [sys.argv[0]]
salida, cuando, tmp = Path(a[0]), a[1], a[2]
zona = tuple(map(float, a[3:7])) if len(a) >= 7 else (1950, -60, 2650, 220)
n, cada = int(a[7]) if len(a) > 7 else 4, float(a[8]) if len(a) > 8 else 0.4
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

import cielo as cl  # noqa: E402
import generate as g  # noqa: E402
import restos  # noqa: E402
import tiempo  # noqa: E402

tiempo.ESTADO.mkdir(parents=True, exist_ok=True)
tiempo.PRUEBA.write_text(tmp)
(tiempo.ESTADO / "prueba_fecha").write_text(cuando[5:10])
T, comp, si = [0, 0, 1, 1], restos.componer, [False]


def componer(nodos, bg):
    if not si[0]:
        return bg
    x0, y0, x1, y1 = T
    mov = []
    for q in nodos:
        q = list(q)
        q[1], q[2] = q[1] - x0, q[2] - y0
        if len(q) > 6 and q[6]:
            q[6] = [(b[0] - y0, b[1] - y0, *b[2:]) for b in q[6]]
        mov.append(q)
    return comp(mov, bg[y0:y1, x0:x1])


restos.componer = componer
png, fijo = cl.png_paso, {}
cl.png_paso = lambda *q: fijo[q] if q in fijo else fijo.setdefault(q, png(*q))
vv = restos.nueva()
v, c, real = vv
T[:] = [int(c.fx + zona[0]), int(c.fy + zona[1]), min(c.W, int(c.fx + zona[2])), min(c.H, int(c.fy + zona[3]))]
t = time.time() // g.SEGUNDOS_CICLO * g.SEGUNDOS_CICLO + 700
h = dt.datetime.fromisoformat(cuando).replace(tzinfo=ZoneInfo("Europe/Madrid")).timestamp()
for i in range(4):
    v.plan[real].eventos = []
    restos.foto(vv, t + i * 0.5, h + i * 0.5)
si[0], ims = True, []
for i in range(n):
    im = restos.foto(vv, t + 2 + i * cada, h + 2 + i * cada)
    ims.append(Image.fromarray((np.clip(im, 0, 1) * 255).astype(np.uint8)))
o = Image.new("RGB", (ims[0].width, sum(i.height + 4 for i in ims)))
for i, im in enumerate(ims):
    o.paste(im, (0, i * (im.height + 4)))
o.save(salida)
ims[0].save(salida.with_suffix(".gif"), save_all=True, append_images=ims[1:], duration=int(cada * 1000), loop=0)
d = [float(np.abs(np.asarray(p, np.int16) - np.asarray(q, np.int16)).mean()) for p, q in zip(ims, ims[1:])]
print("diferencia media entre pasos:", [round(x, 2) for x in d], flush=True)
import os  # noqa: E402
os._exit(0)
