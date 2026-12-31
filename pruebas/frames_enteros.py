#!/usr/bin/env python3
"""Qué pasos faltan o están cortados en una carpeta de fotogramas (cuenta los cuadros de cada WebP: 60 por paso, 408 la
supernova si va en los fotogramas, OUTER_SUPERNOVA_FOTOGRAMAS=1 como en generate.py; y que esté su PNG). Imprime los números, uno por línea.   python3 pruebas/frames_enteros.py CARPETA"""
import os
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
d = Path(sys.argv[1])
PASOS, FPS, BUCLE_S, SUPERNOVA_S = 44, 12, 5.0, 34  # (los de generate.py)
for p in range(PASOS):
    w, png = d / f"paso_{p:02d}.webp", d / f"paso_{p:02d}.png"
    sn = p == PASOS - 1 and os.environ.get("OUTER_SUPERNOVA_FOTOGRAMAS", "0") == "1"
    esperado = int(SUPERNOVA_S * FPS) if sn else int(round(BUCLE_S * FPS))
    try:
        quieto = w.is_symlink() and os.readlink(w) == "quieto.png"  # (un monitor donde no se mueve nada: una sola imagen)
        bien = png.exists() and Image.open(w).n_frames == (1 if quieto else esperado)
    except OSError:
        bien = False
    if not bien:
        print(p)
