#!/usr/bin/env python3
"""K5: espectrogramas de los archivos de escucha (pruebas/salidas/k5/escuchar/*.ogg) en una hoja, para mirar lo que no
se oye en una lista: voces (rayas de 100–300 Hz con armónicos), coches (rumor grave), pájaros (trinos agudos), cortes
en la costura (el s 20 de los bucles, marcado) y saturación.   python3 pruebas/k5_espectros.py [patrón]"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

AQUI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AQUI / "src"))
import sonidos_reales as sr  # noqa: E402

ESC = AQUI / "pruebas" / "salidas" / "k5" / "escuchar"
SRE = 16000
ALTO, PXS = 120, 24  # px por fila, px por segundo


def espectro(x):
    n, h = 512, 160
    v = np.lib.stride_tricks.sliding_window_view(x, n)[::h] * np.hanning(n)
    s = 20 * np.log10(np.abs(np.fft.rfft(v, axis=1)) + 1e-6)
    s = np.clip((s - s.max() + 70) / 70, 0, 1)
    f = np.fft.rfftfreq(n, 1 / SRE)
    ff = np.geomspace(50, 8000, ALTO)  # (frecuencia en escala logarítmica, como se oye)
    s = np.stack([np.interp(ff, f, fila) for fila in s], 1)[::-1]
    im = Image.fromarray((s * 255).astype(np.uint8)).resize((max(1, int(len(x) / SRE * PXS)), ALTO))
    return im


def main():
    pat = sys.argv[1] if len(sys.argv) > 1 else "*"
    filas = []
    for r in sorted(ESC.glob(f"{pat}.ogg")):
        x = sr.decodificar(r, SRE, 1)[:, 0]
        im = espectro(x).convert("RGB")
        d = ImageDraw.Draw(im)
        d.text((4, 2), r.stem, fill=(255, 220, 0))
        if "_0_" not in r.stem and not any(k in r.stem for k in ("trueno", "buho", "autillo", "campanada")):
            d.line([(20 * PXS, 0), (20 * PXS, ALTO)], fill=(255, 0, 0))
        filas.append(im)
    w = max(f.width for f in filas)
    hoja = Image.new("RGB", (w, len(filas) * (ALTO + 4)))
    for i, f in enumerate(filas):
        hoja.paste(f, (0, i * (ALTO + 4)))
    ruta = ESC.parent / f"espectros_{pat.strip('*') or 'todos'}.png"
    hoja.save(ruta)
    print(ruta, hoja.size)


if __name__ == "__main__":
    main()
