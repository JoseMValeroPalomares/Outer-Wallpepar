#!/usr/bin/env python3
"""K6.1: la estrella del ciclo y su sistema solos (sin el resto de la capa), a varios momentos del ciclo, en una hoja
de recortes a tamaño real sobre un cielo de noche liso. Rápido: para afinar sin hacer fotos enteras.

  python3 pruebas/k6_sistema.py [SALIDA.png] [--tc 10,150,…] [--ciclo N] [--lado PX]

--tc: segundos del ciclo (por defecto, un recorrido entero); con «+», ts de la supernova (p. ej. +1.1).
"""
import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

AQUI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AQUI / "src"))
import cielo as cl  # noqa: E402
import cielofisico as cf  # noqa: E402
import generate as g  # noqa: E402
import rutas  # noqa: E402

cf.EN_HILO = False
NOCHE = np.array((0.012, 0.016, 0.035), np.float32)
POR_DEFECTO = "20,100,150,185,199,203,215,320,700,1000,1150,1240,1285,+0.6,+1.1,+1.5,+3,+8,+20,1340,1500,2700"


def cargar():
    d = next(p for p in (rutas.FRAMES / "uno" / "eDP-1" / "cielo.npz", rutas.FRAMES / "cielo.npz") if p.exists())
    datos = dict(np.load(d))
    return cl.Cielo({k: (v.item() if v.ndim == 0 else v) for k, v in datos.items()})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("salida", nargs="?", default=str(AQUI / "pruebas/salidas/k6/sistema.png"))
    ap.add_argument("--tc", default=POR_DEFECTO)
    ap.add_argument("--ciclo", type=int, default=1_440_000)
    ap.add_argument("--lado", type=int, default=760)
    a = ap.parse_args()
    c = cargar()
    base = a.ciclo * g.SEGUNDOS_CICLO
    L = a.lado
    recortes = []
    for v in a.tc.split(","):
        t = base + (cl.FIN_ESTRELLA + float(v[1:]) if v.startswith("+") else float(v))
        img = np.zeros((c.H, c.W, 3), np.float32) + NOCHE
        spr = c.sprites(t, (), cada_estrella=0, cada_planeta=0)
        cl.componer(img, spr + c.encima)
        x0, y0 = int(c.sx - L / 2), int(c.sy - L / 2)
        x0, y0 = max(0, min(c.W - L, x0)), max(0, min(c.H - L, y0))
        r = Image.fromarray((np.clip(img[y0 : y0 + L, x0 : x0 + L], 0, 1) ** (1 / 1.0) * 255).astype(np.uint8))
        ImageDraw.Draw(r).text((6, 4), f"tc {v}", fill=(200, 200, 200))
        recortes.append(r)
    cols = 4
    filas = -(-len(recortes) // cols)
    hoja = Image.new("RGB", (cols * L, filas * L))
    for i, r in enumerate(recortes):
        hoja.paste(r, ((i % cols) * L, (i // cols) * L))
    Path(a.salida).parent.mkdir(parents=True, exist_ok=True)
    hoja.save(a.salida)
    print(a.salida)


if __name__ == "__main__":
    main()
