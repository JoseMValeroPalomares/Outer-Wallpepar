#!/usr/bin/env python3
"""Hoja de contacto del tiempo real (bloque 4): cada caso con su tiempo de prueba, a su hora.

  LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so XDG_STATE_HOME=$(mktemp -d) python3 pruebas/hoja_clima.py SALIDA.png
"""
import datetime as dt
import json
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
import tiempo  # noqa: E402

CASOS = [  # nombre, hora, tiempo de prueba, nieve acumulada (cm), rayo
    ("lluvia de día", "12:30", "90 70 40 20 250 lluvia=3 temp=11", 0, False),
    ("llovizna al atardecer", "17:50", "70 40 20 10 250 lluvia=0.3 temp=12 codigo=51", 0, False),
    ("tormenta de noche", "20:30", "100 90 50 35 250 lluvia=6 codigo=95 rachas=60", 0, True),
    ("tormenta de día", "15:00", "100 90 50 35 250 lluvia=6 codigo=95 rachas=60", 0, True),
    ("nevando, con nieve", "11:00", "100 80 30 8 20 nieve=1.2 temp=0", 4, False),
    ("nieve de noche", "22:00", "0 10 20 5 20 temp=-3", 6, False),
    ("niebla de mañana", "09:00", "60 20 0 3 250 visib=250 temp=6", 0, False),
    ("escarcha al amanecer", "08:20", "0 0 0 3 20 temp=-3", 0, False),
    ("calor y calima", "16:00", "0 0 20 12 200 temp=37 visib=9000", 0, False),
    ("viento fuerte", "13:00", "40 30 60 45 300 rachas=75", 0, False),
]
Z = ZoneInfo("Europe/Madrid")


def main():
    tiempo.ESTADO.mkdir(parents=True, exist_ok=True)
    fotos = []
    for nombre, hora, tmp, cm, rayo in CASOS:
        tiempo.PRUEBA.write_text(tmp)
        (tiempo.ESTADO / "clima.json").write_text(json.dumps(dict(nieve_cm=cm, t=0)))
        v, c, real = restos.nueva()
        hh, mm = map(int, hora.split(":"))
        h = dt.datetime.combine(dt.date(2026, 12, 12), dt.time(hh, mm), Z).timestamp()  # (una fecha futura)
        t = time.time() // g.SEGUNDOS_CICLO * g.SEGUNDOS_CICLO + 700
        for i in range(4):
            restos.foto((v, c, real), t + i * 0.2, h)
            for mu in v.mundos.values():
                if mu.nubes_r.hilo is not None:
                    mu.nubes_r.hilo.join()
                mu.nubes_r.t_fundido = 0.0
        if rayo:
            mu = v.mundos[real]
            mu.clima.rayos.forzar(h - 0.03, 1.0)  # la foto se hace a la hora h
            mu.clima.rayos.siguiente = h + 999
        img = restos.foto((v, c, real), t + 1.0, h)
        im = Image.fromarray((img * 255 + 0.5).astype(np.uint8)).resize((960, 540))
        ImageDraw.Draw(im).text((10, 8), f"{nombre} · {hora} · {tmp}", fill=(255, 255, 255))
        fotos.append(im)
        print(nombre, flush=True)
    hoja = Image.new("RGB", (1920, 540 * ((len(fotos) + 1) // 2)))
    for i, im in enumerate(fotos):
        hoja.paste(im, ((i % 2) * 960, (i // 2) * 540))
    hoja.save(salida)
    print("→", salida)


if __name__ == "__main__":
    main()
