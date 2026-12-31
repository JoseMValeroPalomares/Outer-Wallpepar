#!/usr/bin/env python3
"""K6.2: recortes al 100 % (y ×2) de los tres mensajes en las fotos de pruebas/k62_vista.sh.
  python3 pruebas/hoja_k62.py ETIQUETA → pruebas/salidas/k62/ETIQUETA/{recortes_roca,recortes_estrellas,recortes_luciernagas}.jpg"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

AQUI = Path(__file__).resolve().parent.parent
S = AQUI / "pruebas/salidas/k62" / sys.argv[1]
sys.path.insert(0, str(AQUI / "src"))
sys.argv = sys.argv[:1]


def hoja(nombre, nombres, caja, zoom=2):
    x0, y0, x1, y1 = caja
    w, h = (x1 - x0) * zoom, (y1 - y0) * zoom
    ims = [(n, Image.open(S / f"{n}.png").crop(caja).resize((w, h), Image.NEAREST)) for n in nombres if (S / f"{n}.png").exists()]
    cols = 2 if w < 1000 else 1
    filas = -(-len(ims) // cols)
    out = Image.new("RGB", (cols * w, filas * (h + 18)), "black")
    d = ImageDraw.Draw(out)
    for i, (n, im) in enumerate(ims):
        x, y = (i % cols) * w, (i // cols) * (h + 18)
        out.paste(im, (x, y + 18))
        d.text((x + 4, y + 3), n, fill="white")
    out.save(S / f"{nombre}.jpg", quality=92)
    print(S / f"{nombre}.jpg")


d = np.load(Path(__import__("os").environ.get("K6_FRAMES", AQUI / "pruebas/salidas/tmp_k6/frames_k62")) / "uno/eDP-1/cielo.npz")
gx, gy = map(int, d["grabado_xy"])
gh, gw = d["grabado"].shape
hoja("recortes_roca", ["noche", "noche_con_luna", "crepusculo", "dia", "roca_contemplando", "roca_contemplando_dia"],
     (gx - 70, gy - 40, gx + gw + 70, gy + gh + 30), 3)
hoja("recortes_estrellas", ["estrellas_empiezan", "estrellas_a_medias", "estrellas", "estrellas_con_luna"], (1380, 440, 1900, 620), 2)
hoja("recortes_luciernagas", ["luciernagas_llegan", "luciernagas_frase", "luciernagas_se_van"], (120, 600, 760, 960), 2)
