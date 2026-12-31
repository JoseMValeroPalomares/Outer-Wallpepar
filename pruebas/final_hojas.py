#!/usr/bin/env python3
"""Verificación final: de las 24 fotos de la mesa (pruebas/final.sh dia), la hoja del día entero y los recortes a tamaño
real (sin escalar) del terreno de cada monitor y de la unión entre los dos.

  python3 pruebas/final_hojas.py CARPETA [título]   → CARPETA/hoja_dia.jpg y CARPETA/recortes_HH.png
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

AQUI = Path(__file__).resolve().parent.parent
ANCHO, COLUMNAS, RW, RH = 960, 4, 960, 540
HORAS_RECORTE = ("08", "13", "18", "23")


def rotular(im, texto):
    ImageDraw.Draw(im).text((10, 8), texto, fill=(255, 255, 255), stroke_width=2, stroke_fill=(0, 0, 0))
    return im


def recortes(im, rect):
    """Abajo y en el centro de cada monitor (el terreno), y a la altura del terreno entre cada dos."""
    cajas = []
    orden = sorted(rect.items(), key=lambda r: r[1][0])
    for nombre, (x, y, z, w, h) in orden:
        cajas.append((f"terreno {nombre}", x + w * z / 2, y + h * z - RH / 2))
    for (a, ra), (b, rb) in zip(orden, orden[1:]):
        junta = (ra[0] + ra[3] * ra[2] + rb[0]) / 2
        bajo = min(ra[1] + ra[4] * ra[2], rb[1] + rb[4] * rb[2])
        cajas.append((f"unión {a} | {b}", junta, bajo - RH / 2))
    out = []
    for nombre, cx, cy in cajas:
        x0 = int(min(max(cx - RW / 2, 0), im.width - RW))
        y0 = int(min(max(cy - RH / 2, 0), im.height - RH))
        out.append(rotular(im.crop((x0, y0, x0 + RW, y0 + RH)), nombre))
    return out


def main():
    carpeta, titulo = Path(sys.argv[1]), (sys.argv[2:] or [""])[0]
    fotos = sorted(carpeta.glob("h_????.png"))
    if not fotos:
        sys.exit(f"no hay fotos en {carpeta}")
    minis = []
    for f in fotos:
        im = Image.open(f).convert("RGB")
        hora = f.stem[2:4]
        if hora in HORAS_RECORTE:
            rect = json.loads((AQUI / "cache/frames/pano/disposicion.json").read_text())["rect"]
            rs = recortes(im, rect)
            tira = Image.new("RGB", (RW * len(rs), RH))
            for i, r in enumerate(rs):
                tira.paste(r, (i * RW, 0))
            tira.save(carpeta / f"recortes_{hora}.png")
        minis.append(rotular(im.resize((ANCHO, round(ANCHO * im.height / im.width)), Image.LANCZOS), f"{titulo} {hora}:00"))
    alto = minis[0].height
    hoja = Image.new("RGB", (ANCHO * COLUMNAS, alto * -(-len(minis) // COLUMNAS)))
    for i, m in enumerate(minis):
        hoja.paste(m, (i % COLUMNAS * ANCHO, i // COLUMNAS * alto))
    hoja.save(carpeta / "hoja_dia.jpg", quality=90)
    print("→", carpeta / "hoja_dia.jpg")


if __name__ == "__main__":
    main()
