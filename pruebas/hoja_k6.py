#!/usr/bin/env python3
"""K6: hojas para enseñar un paso: antes | después (mismo momento) y recortes del sistema a tamaño real.

  python3 pruebas/hoja_k6.py ETIQUETA   (lee pruebas/salidas/k6/ETIQUETA/*.png y las de antes de pruebas/salidas/k6/)
→ pruebas/salidas/k6/ETIQUETA/hoja_comparar.jpg, hoja_ciclo.jpg, recortes.jpg
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

AQUI = Path(__file__).resolve().parent.parent
K6 = AQUI / "pruebas" / "salidas" / "k6"
PARES = [("dia", "dia", "día"), ("crepusculo", "crepusculo", "crepúsculo"), ("noche_ciclo_medio", "noche_sin_luna", "noche sin luna"),
         (None, "noche_con_luna", "noche con luna"), ("noche_ciclo_nace", "globulo", "al nacer"),
         ("noche_ciclo_gigante", "gigante_final", "gigante roja"), ("supernova_estalla", "destello", "la supernova estalla"),
         ("supernova_onda", "onda", "la onda"), ("supernova_resto", "resto", "lo que queda (ciclo siguiente)"),
         ("contemplacion", "contemplacion", "contemplación")]
CICLO = ["globulo", "protoestrella", "ignicion", "disco", "noche_sin_luna", "gigante_empieza", "gigante_final", "colapso",
         "destello", "onda", "nebulosa", "resto"]
ANCHO = 900


def abrir(p, ancho=ANCHO):
    im = Image.open(p).convert("RGB")
    return im.resize((ancho, round(im.height * ancho / im.width)), Image.LANCZOS)


def rotular(im, txt):
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 9 * len(txt) + 12, 20), fill=(0, 0, 0))
    d.text((6, 4), txt, fill=(230, 230, 230))
    return im


def main():
    et = sys.argv[1]
    D = K6 / et
    filas = []
    for antes, despues, txt in PARES:
        if not (D / f"{despues}.png").exists():
            continue
        b = rotular(abrir(D / f"{despues}.png"), f"después · {txt}")
        a = rotular(abrir(K6 / f"{antes}.png"), f"antes · {txt}") if antes and (K6 / f"{antes}.png").exists() else Image.new("RGB", b.size)
        filas.append((a, b))
    if filas:
        h = sum(b.height for _, b in filas)
        hoja = Image.new("RGB", (2 * ANCHO + 8, h + 4 * len(filas)))
        y = 0
        for a, b in filas:
            hoja.paste(a, (0, y))
            hoja.paste(b, (ANCHO + 8, y))
            y += b.height + 4
        hoja.save(D / "hoja_comparar.jpg", quality=90)
    ims = [rotular(abrir(D / f"{n}.png", 640), n) for n in CICLO if (D / f"{n}.png").exists()]
    if ims:
        cols = 3
        w, hh = ims[0].size
        hoja = Image.new("RGB", (cols * w, -(-len(ims) // cols) * hh))
        for i, im in enumerate(ims):
            hoja.paste(im, ((i % cols) * w, (i // cols) * hh))
        hoja.save(D / "hoja_ciclo.jpg", quality=90)
    # recortes a tamaño real del sistema (la estrella: 0,74 · 0,27 de un monitor 1920×1080)
    rec = []
    for n in CICLO + ["noche_con_luna", "contemplacion", "supernova_dia"]:
        p = D / f"{n}.png"
        if p.exists():
            im = Image.open(p).convert("RGB")
            cx, cy = int(0.74 * im.width), int(0.27 * im.height)
            rec.append(rotular(im.crop((cx - 360, max(0, cy - 290), cx + 360, max(0, cy - 290) + 580)), n))
    if rec:
        cols = 3
        w, hh = rec[0].size
        hoja = Image.new("RGB", (cols * w, -(-len(rec) // cols) * hh))
        for i, im in enumerate(rec):
            hoja.paste(im, ((i % cols) * w, (i // cols) * hh))
        hoja.save(D / "recortes.jpg", quality=90)
    print(D)


if __name__ == "__main__":
    main()
