#!/usr/bin/env python3
"""Hoja de contacto de la decoración de temporada (bloque 5), con las referencias de Navidad delante.

  LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so XDG_STATE_HOME=$(mktemp -d) python3 pruebas/hoja_temporada.py SALIDA.png
"""
import datetime as dt
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo

AQUI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AQUI / "pruebas"))
sys.path.insert(0, str(AQUI / "src"))
salida = Path(sys.argv[1])
sys.argv = [sys.argv[0]]
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

import generate as g  # noqa: E402
import restos  # noqa: E402
import temporada  # noqa: E402
import tiempo  # noqa: E402

CASOS = [  # nombre, fecha, hora, estación (0 prim., 1 ver., 2 oto., 3 inv.), tiempo de prueba
    ("navidad", "2026-12-20", "12:30", 3, "30 30 30 8 250"),
    ("navidad", "2026-12-20", "19:30", 3, "20 30 20 8 250"),
    ("nochevieja", "2026-12-31", "23:00", 3, "0 10 10 5 250"),
    ("reyes", "2027-01-05", "21:00", 3, "0 0 10 5 250"),
    ("halloween", "2026-10-31", "21:00", 2, "10 20 10 8 250"),
    ("otoño", "2026-10-20", "17:30", 2, "20 30 20 15 250"),
    ("primavera", "2027-04-15", "13:00", 0, "25 20 30 10 250"),
    ("san_juan", "2027-06-23", "23:30", 1, "0 0 10 5 250"),
]
Z = ZoneInfo("Europe/Madrid")


def main():
    tiempo.ESTADO.mkdir(parents=True, exist_ok=True)
    (tiempo.ESTADO / "ajustes.json").write_text('{"tiempo": {"activo": true}}')  # como el de verdad (usa el de prueba)
    fotos = [Image.open(AQUI / "pruebas" / "referencia" / n).convert("RGB").resize((960, 540)) for n in ("navidad_dia.png", "navidad_anocheciendo.png")]
    for i, im in enumerate(fotos):
        ImageDraw.Draw(im).text((10, 8), ("referencia: día", "referencia: anocheciendo")[i], fill=(255, 255, 255))
    for nombre, fecha, hora, est, tmp in CASOS:
        tiempo.PRUEBA.write_text(tmp)
        temporada.PRUEBA.write_text(nombre)
        v, c, real = restos.nueva()
        v.prueba_estacion = est
        hh, mm = map(int, hora.split(":"))
        h = dt.datetime.combine(dt.date.fromisoformat(fecha), dt.time(hh, mm), Z).timestamp()
        t = time.time() // g.SEGUNDOS_CICLO * g.SEGUNDOS_CICLO + 700
        for i in range(4):
            restos.foto((v, c, real), t + i * 0.2, h)
            for mu in v.mundos.values():
                if mu.nubes_r.hilo is not None:
                    mu.nubes_r.hilo.join()
                mu.nubes_r.t_fundido = 0.0
        img = restos.foto((v, c, real), t + 1.0, h)
        im = Image.fromarray((img * 255 + 0.5).astype(np.uint8))
        if nombre in ("navidad",) and not any(f.size == (1920, 1080) for f in fotos[2:3]):
            im.save(salida.with_name(salida.stem + f"_{nombre}_{hh:02d}.png"))
        im = im.resize((960, 540))
        ImageDraw.Draw(im).text((10, 8), f"{nombre} · {fecha} {hora}", fill=(255, 255, 255))
        fotos.append(im)
        print(nombre, hora, flush=True)
    temporada.PRUEBA.unlink(missing_ok=True)
    hoja = Image.new("RGB", (1920, 540 * ((len(fotos) + 1) // 2)))
    for i, im in enumerate(fotos):
        hoja.paste(im, ((i % 2) * 960, (i // 2) * 540))
    hoja.save(salida)
    print("→", salida)


if __name__ == "__main__":
    main()
