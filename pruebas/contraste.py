#!/usr/bin/env python3
"""Contraste de lo oculto en fotos de pruebas/foto.py: diferencia de luminancia (0–1) entre sus trazos y el cielo de
alrededor (un anillo de 3–8 px). Positiva = más claro que el cielo; negativa = más oscuro.

  python3 pruebas/contraste.py FOTO.png [FOTO.png …]
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

AQUI = Path(__file__).resolve().parent.parent
d = np.load(AQUI / "cache/frames/uno/eDP-1/cielo.npz")
m = d["ocultos"].astype(np.float32) / 255
LUMA = np.array((0.2126, 0.7152, 0.0722), np.float32)
trazo = m > 0.6
cerca = ndimage.binary_dilation(m > 0.05, iterations=8) & ~ndimage.binary_dilation(m > 0.05, iterations=3)
zonas = {"constelaciones": np.s_[:, :1300], "frase y espiral": np.s_[:, 1450:]}
for f in sys.argv[1:]:
    L = np.asarray(Image.open(f).convert("RGB"), np.float32) / 255 @ LUMA
    partes = []
    for nombre, z in zonas.items():
        t_, a_ = trazo[z], cerca[z]
        dl = float(L[z][t_].mean() - L[z][a_].mean())
        partes.append(f"{nombre} {dl * 100:+5.1f} % (cielo {L[z][a_].mean():.2f})")
    print(f"{Path(f).stem:<22} " + " · ".join(partes))
