#!/usr/bin/env python3
"""(L4) Todas las posturas de la persona y los animales, grandes y a plena luz, para mirarles la forma.
  python3 pruebas/l4_posturas.py SALIDA.png"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import cairo  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

import fauna as fa  # noqa: E402
import persona as pe  # noqa: E402

Z = 3.4


def dibuja(f, caja, z=Z):
    x0, y0, x1, y1 = caja
    w, h = int((x1 - x0) * z), int((y1 - y0) * z)
    s = cairo.ImageSurface(cairo.FORMAT_RGB24, w, h)
    c = cairo.Context(s)
    c.set_source_rgb(0.55, 0.66, 0.52)
    c.paint()
    c.scale(z, z)
    c.translate(-x0, -y0)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    f(c)
    s.flush()
    return np.ndarray((h, s.get_stride() // 4, 4), np.uint8, s.get_data())[:, :w, 2::-1].copy()


P = (-30, -76, 42, 18)
filas = [
    [(lambda c, f=i / 8: pe.andando(c, f), P) for i in range(8)],
    [(lambda c: pe.musico(c, 0.25), P), (lambda c: pe.musico(c, 0.75), P), (lambda c: pe.musico(c, 0, 1.0), P), (lambda c: pe.cocinero(c, 0.0), P), (lambda c: pe.cocinero(c, 0.5), P),
     (lambda c: pe.observador(c, 14, -33, 0), P), (lambda c: pe.observador(c, 14, -33, 0, 1.0), P), (lambda c: pe.observador(c, 9, -24, 0), P)],
    [(lambda c: pe.lector(c, 0), P), (lambda c: pe.lector(c, 0.4), P), (lambda c: pe.trebede(c), P)] + [(lambda c, f=i / 4: fa.zorro_anda(c, f), (-42, -76, 30, 18)) for i in range(3)]
    + [(lambda c: fa.zorro_sentado(c, 0, 0, 0), P), (lambda c: fa.zorro_sentado(c, -0.38, 3, 1), P)],
    [(lambda c: fa.conejo_come(c, 0), (-18, -32, 18, 15)), (lambda c: fa.conejo_alerta(c, 0), (-18, -32, 18, 15)), (lambda c: fa.conejo_salta(c, 0.5), (-18, -32, 18, 15)), (lambda c: fa.conejo_salta(c, 0), (-18, -32, 18, 15)),
     (lambda c: fa.erizo(c, 0.2, 0), (-18, -32, 18, 15)), (lambda c: fa.erizo(c, 0.6, 0.7), (-18, -32, 18, 15))],
    [(lambda c: fa.ciervo(c, None, 1.0, 1.0), (-34, -104, 56, 14)), (lambda c: fa.ciervo(c, None, 0.0), (-34, -104, 56, 14)), (lambda c: fa.ciervo(c, 0.2, 0.85, 0.5), (-34, -104, 56, 14)),
     (lambda c: fa.ciervo(c, 0.7, 0.85), (-34, -104, 56, 14)), (lambda c: fa.ciervo(c, None, 0.5), (-34, -104, 56, 14)), (lambda c: fa.ciervo(c, None, 0.2, 1.0), (-34, -104, 56, 14))],
]
tiras = []
for fi in filas:
    z = Z if fi[0][1][3] != 15 else 7.0
    ims = [dibuja(f, caja, z) for f, caja in fi]
    tiras.append(np.concatenate(ims, 1))
W = max(t.shape[1] for t in tiras)
Image.fromarray(np.concatenate([np.pad(t, ((0, 6), (0, W - t.shape[1]), (0, 0))) for t in tiras])).save(sys.argv[1])
