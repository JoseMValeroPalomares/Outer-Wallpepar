#!/usr/bin/env python3
"""¿Dejan restos las animaciones de temporada? Como restos.py: dos capas, una con la animación; al acabar, iguales.
(Lo que se queda a propósito —el regalo de Papá Noel, el muñeco, los regalos de Reyes— no cuenta: se aparta.)"""
import datetime as dt
import sys
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AQUI / "pruebas"))
sys.path.insert(0, str(AQUI / "src"))
SOLO = sys.argv[1:]  # nombres de eventos (o horas HH:MM); nada: todos
sys.argv = [sys.argv[0]]
import numpy as np  # noqa: E402

import generate as g  # noqa: E402
import restos  # noqa: E402
import temporada_eventos as te  # noqa: E402

A, B = restos.nueva(), restos.nueva()
for v in (A[0], B[0]):
    v.prueba_estacion = 3
t = time.time() // g.SEGUNDOS_CICLO * g.SEGUNDOS_CICLO + 600
malos = []
for hora in [x for x in SOLO if ":" in x] or ("21:30", "12:00"):
    h = dt.datetime.combine(dt.date(2026, 12, 20), dt.time(*map(int, hora.split(":")))).timestamp()
    for nombre in [x for x in SOLO if x in te.CLASES] or te.CLASES:
        restos.foto(A, t, h, mirar=False)
        restos.foto(B, t, h, mirar=False)
        mu = B[0].mundos[B[2]]
        mu.eventos_t.dejar = lambda que: None  # lo que se queda, fuera de esta prueba
        ev = mu.eventos_t.empezar(nombre, t + 1, dt.date(2026, 12, 20), [dict(nombre="Prueba")])
        dur = ev.dur + 7
        for x in (0.5, 1 + dur * 0.4, 1 + dur + 1.5):
            fin = x > 1 + dur  # (lo que se compara: cuando ya ha acabado)
            fa, fb = restos.foto(A, t + x, h, fin), restos.foto(B, t + x, h, fin)
        r = float(np.abs(fb - fa).max() * 255)
        print(f"{hora} · {nombre:<22} restos al acabar {r:4.1f}/255", flush=True)
        if r > 0.5:
            ys, xs = np.nonzero(np.abs(fb - fa).max(axis=2) * 255 > 0.5)
            malos.append(f"{hora} · {nombre}: {r:.1f}/255 en x {xs.min()}–{xs.max()}, y {ys.min()}–{ys.max()}")
        mu.eventos_t.eventos = []
        t += dur + 5
print("\nCON RESTOS:" if malos else "\nNinguna animación deja restos.", *malos, sep="\n")
