#!/usr/bin/env python3
"""K3: hoja de la composición, antes y después (o varias etiquetas), en un monitor y en la panorámica (en la mesa).

  python3 pruebas/hoja_k3.py SALIDA antes v1 [--hora 1330]

pruebas/salidas/k3/SALIDA_HHMM.png: por etiqueta, una fila con un monitor (izquierda) y la panorámica (derecha), al
mismo alto. Las fotos, de pruebas/k3_vista.sh (o las de partida, en k3/antes).
"""
import argparse
from pathlib import Path

from PIL import Image, ImageDraw

K3 = Path(__file__).resolve().parent / "salidas" / "k3"
ap = argparse.ArgumentParser()
ap.add_argument("salida")
ap.add_argument("etiquetas", nargs="+")
ap.add_argument("--hora", nargs="+", default=["1330", "1725"])
ap.add_argument("--alto", type=int, default=520)
args = ap.parse_args()

for h in args.hora:
    filas = []
    for et in args.etiquetas:
        u = Image.open(K3 / et / f"uno_{h}.png").convert("RGB")
        p = Image.open(K3 / et / f"pano_{h}.png").convert("RGB")
        a = args.alto
        u = u.resize((round(u.width * a / u.height), a), Image.LANCZOS)
        p = p.resize((round(p.width * a / p.height), a), Image.LANCZOS)
        f = Image.new("RGB", (u.width + 12 + p.width, a + 22))
        ImageDraw.Draw(f).text((6, 4), f"{et} · un monitor | panorámica (en la mesa)", fill=(255, 255, 255))
        f.paste(u, (0, 22))
        f.paste(p, (u.width + 12, 22))
        filas.append(f)
    hoja = Image.new("RGB", (max(f.width for f in filas), sum(f.height + 6 for f in filas)))
    y = 0
    for f in filas:
        hoja.paste(f, (0, y))
        y += f.height + 6
    ruta = K3 / f"{args.salida}_{h}.png"
    hoja.save(ruta)
    print(ruta)
