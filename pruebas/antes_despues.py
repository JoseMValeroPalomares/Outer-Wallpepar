#!/usr/bin/env python3
"""Comparativa antes/después: para cada PNG que esté en las dos carpetas, una imagen con el antes arriba y el después
abajo (rotuladas), y recortes al 100 % de una zona si se pide.

  python3 pruebas/antes_despues.py ANTES/ DESPUES/ SALIDA/ [--ancho 1920] [--recorte x0,y0,x1,y1 …]

Salida: SALIDA/<nombre>.jpg (y SALIDA/<nombre>_recorte<i>.jpg: antes a la izquierda, después a la derecha).
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

args = sys.argv[1:]
ANCHO = int(args[args.index("--ancho") + 1]) if "--ancho" in args else 1920
RECORTES = []
if "--recorte" in args:
    i = args.index("--recorte") + 1
    while i < len(args) and not args[i].startswith("--"):
        RECORTES.append(tuple(int(v) for v in args[i].split(",")))
        i += 1
pos = [a for a in args if not a.startswith("--") and "," not in a and not a.isdigit()]
antes, despues, sal = (Path(p) for p in pos[:3])
sal.mkdir(parents=True, exist_ok=True)
try:
    FUENTE = ImageFont.truetype("/usr/share/fonts/noto/NotoSans-Regular.ttf", 22)
except OSError:
    FUENTE = ImageFont.load_default()


def rotulo(im, texto):
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, d.textlength(texto, font=FUENTE) + 16, 32), fill=(0, 0, 0))
    d.text((8, 3), texto, fill=(255, 240, 210), font=FUENTE)
    return im


for a in sorted(antes.glob("*.png")):
    b = despues / a.name
    if not b.exists():
        continue
    ia, ib = Image.open(a).convert("RGB"), Image.open(b).convert("RGB")
    ra = ia.resize((ANCHO, int(ANCHO * ia.height / ia.width)), Image.LANCZOS)
    rb = ib.resize((ANCHO, int(ANCHO * ib.height / ib.width)), Image.LANCZOS)
    hoja = Image.new("RGB", (ANCHO, ra.height + rb.height + 6), (20, 20, 20))
    hoja.paste(rotulo(ra, f"ANTES · {a.stem}"), (0, 0))
    hoja.paste(rotulo(rb, f"DESPUÉS · {a.stem}"), (0, ra.height + 6))
    hoja.save(sal / f"{a.stem}.jpg", quality=88)
    for i, (x0, y0, x1, y1) in enumerate(RECORTES):
        ca, cb = ia.crop((x0, y0, x1, y1)), ib.crop((x0, y0, x1, y1))
        r = Image.new("RGB", (ca.width * 2 + 6, ca.height), (20, 20, 20))
        r.paste(rotulo(ca, "ANTES (100 %)"), (0, 0))
        r.paste(rotulo(cb, "DESPUÉS (100 %)"), (ca.width + 6, 0))
        r.save(sal / f"{a.stem}_recorte{i}.jpg", quality=90)
    print(a.stem, flush=True)
