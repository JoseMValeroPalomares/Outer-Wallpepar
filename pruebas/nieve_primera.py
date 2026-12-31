#!/usr/bin/env python3
"""La primera nieve que cuaja (2026-12-14): se calcula en otro hilo (antes paraba el dibujo ~220 ms) y sale idéntica. No mide nada.
  LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so XDG_STATE_HOME=<temporal> python3 pruebas/nieve_primera.py"""
import sys
import threading
import time
from pathlib import Path

import numpy as np

sys.argv = ["cielo_vivo.py"]
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import cielo_vivo as cv  # noqa: E402
import cielofisico as cf  # noqa: E402
import clima  # noqa: E402

cv.estado_monitores = lambda: {m: (False, False) for m in ("eDP-1", "HDMI-A-1")}
v = cv.CieloVivo(None)
c, real = v.cielo_de("eDP-1")
quien, de_verdad = [], clima.Manto._calcular


def espia(self, *a):
    quien.append(threading.current_thread() is threading.main_thread())
    return de_verdad(self, *a)


clima.Manto._calcular = espia
ARGS = dict(luz_col=(0.1, 0.11, 0.16), luz=0.1, fuego=1.0)
cf.EN_HILO = False
esperada = clima.Manto(c).sprites(0.02, 0.0, **ARGS)[0]
cf.EN_HILO = True
quien.clear()
m, fin = clima.Manto(c), time.time() + 60
while not (sale := m.sprites(0.02, 0.0, **ARGS)) and time.time() < fin:
    time.sleep(0.05)
fallos = 0
for que, bien in (("sale", bool(sale)), ("ninguna vez en el hilo que dibuja", quien and not any(quien)),
                  ("idéntica", bool(sale) and sale[0].y == esperada.y and np.array_equal(sale[0].arr, esperada.arr))):
    print("bien " if bien else "FALLO", que)
    fallos += not bien
quien.clear()
m.sprites(0.6, 0.0, **ARGS)  # un salto (de casi nada a mucha, otra hora): en el momento, como siempre
print("bien " if quien == [True] and m.cache[0][0] == 0.6 else "FALLO", "un salto, en el momento")
sys.exit(bool(fallos) or quien != [True])
