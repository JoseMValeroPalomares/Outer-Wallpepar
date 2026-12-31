#!/usr/bin/env python3
"""Fase J (J3): la distancia. La misma bandada de cerca y de lejos (delante y detrás de la montaña), de día y al
atardecer, la nave que despega junto a la montaña y la aurora junto al horizonte. → CARPETA/distancia.jpg
(con pruebas/j_hoja.sh: GUION=pruebas/j3_distancia.py pruebas/j_hoja.sh j3)"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hoja_eventos as he  # noqa: E402
import datetime as dt  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

import cielo as cl  # noqa: E402
import restos  # noqa: E402
import tiempo  # noqa: E402


def main():
    he.salida.mkdir(parents=True, exist_ok=True)
    tiempo.ESTADO.mkdir(parents=True, exist_ok=True)
    (tiempo.ESTADO / "ajustes.json").write_text('{"tiempo": {"activo": true}}')
    tiempo.PRUEBA.write_text("0 0 0 5 250")
    piezas = []
    for hora in ("12:30", "17:50", "22:30"):
        v, c, real = restos.nueva()
        h = dt.datetime.combine(dt.date.fromisoformat(he.FECHA), dt.time(*map(int, hora.split(":"))), he.Z).timestamp()
        t = he.T_FIJO
        v.plan[real].eventos = []
        he.asentar(v, c, real, t, h)

        def bandada(lejos):
            e = cl.Pajaros(c, np.random.default_rng(4), t)
            rng = np.random.default_rng(4)
            e.buho, e.izq, e.lejos, e.forma = False, True, lejos, "V"
            esc = 1.15 - 0.6 * lejos
            e.aves = []
            for i in range(9):
                j = (i + 1) // 2 * (1 if i % 2 else -1)
                e.aves.append(dict(off=(-abs(j) * 11 * esc, j * 7 * esc), f=3.2, fase=rng.uniform(0, 6), tam=8 * c.k * esc))
            e.altura, e.subida = (110 if lejos < 0.5 else 90) * c.k, 0.0
            e.vel, e.dur = 60.0, 60.0
            e.t0 = t + 0.5 - (1600 * c.k + 100) / 60
            return e

        def nave(lejana):
            e = cl.Nave(c, np.random.default_rng(2), t, modo="despega")
            e.x0, e.y0, e.lado, e.dur = 1560 * c.k, float(c.perfil[int(1560 * c.k)]) + 30 * c.k, 1.0, 40.0
            e.t0 = t + 0.5 - (20 if lejana else 10)
            return e
        casos = [("bandada cerca", bandada(0.0), (1400, 660)), ("bandada lejos", bandada(0.9), (1400, 660)),
                 ("nave cerca", nave(False), (1400, 620)), ("nave alejándose", nave(True), (1400, 480))]
        for nombre, e, (x, y) in casos:
            v.plan[real].eventos = [e]
            he.asentar(v, c, real, t, h)
            im = Image.fromarray((restos.foto((v, c, real), t + 0.5, h) * 255 + 0.5).astype(np.uint8))
            p = im.crop((x, y, x + 480, y + 270)).resize((960, 540), Image.LANCZOS)
            ImageDraw.Draw(p).text((10, 8), f"{nombre} · {hora}", fill=(255, 255, 255))
            piezas.append(p)
    hoja = Image.new("RGB", (4 * 960, 3 * 540))
    for i, p in enumerate(piezas):
        hoja.paste(p, (i % 4 * 960, i // 4 * 540))
    hoja.resize((1920, 810), Image.LANCZOS).save(he.salida / "distancia.jpg", quality=92)


if __name__ == "__main__":
    main()
