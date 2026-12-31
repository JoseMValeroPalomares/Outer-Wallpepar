#!/usr/bin/env python3
"""Foto de la plantilla de outer-calibrar tal como se vería en la mesa: cada monitor pintado a su resolución y puesto a
su tamaño físico (a la densidad del de referencia), con el hueco entre medias. Sin abrir nada en pantalla.

  python3 pruebas/calibrar_foto.py SALIDA.png
"""
import sys
from pathlib import Path

import cairo
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import calibracion as cb  # noqa: E402
import calibrar  # noqa: E402

disp = cb.disposicion()
x0, y0, x1, y1 = cb.caja(disp)
ref = disp[0]["mm_px"]
lienzo = Image.new("RGB", (int((x1 - x0) / ref) + 1, int((y1 - y0) / ref) + 1), (90, 80, 70))  # (la mesa)
for i, d in enumerate(disp):
    w, h = d["px"]
    sup = cairo.ImageSurface(cairo.FORMAT_RGB24, w, h)
    calibrar.dibujar(cairo.Context(sup), disp, i, 1, w, h)
    img = Image.frombuffer("RGBA", (w, h), bytes(sup.get_data()), "raw", "BGRA", 0, 1).convert("RGB")
    img = img.resize((round(d["ancho_mm"] / ref), round(d["alto_mm"] / ref)), Image.LANCZOS)
    lienzo.paste(img, (round((d["x_mm"] - x0) / ref), round((d["y_mm"] - y0) / ref)))
lienzo.save(sys.argv[1])
print(sys.argv[1], lienzo.size)
