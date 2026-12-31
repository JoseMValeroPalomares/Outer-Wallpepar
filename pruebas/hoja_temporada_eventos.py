#!/usr/bin/env python3
"""Hoja de contacto de las animaciones de temporada (bloque 5b): cada una a mitad, con su decoración y a su hora.

  LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so XDG_STATE_HOME=$(mktemp -d) python3 pruebas/hoja_temporada_eventos.py SALIDA.png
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
solo = sys.argv[2:]
sys.argv = [sys.argv[0]]
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

import generate as g  # noqa: E402
import restos  # noqa: E402
import temporada  # noqa: E402
import temporada_eventos as te  # noqa: E402
import tiempo  # noqa: E402

CASOS = [  # evento, decoración, fecha, hora, estación, en qué momento (fracción de su duración)
    ("murcielagos", "halloween", "2027-10-31", "21:00", 2, 0.4),
    ("esqueletos", "halloween", "2027-10-31", "21:30", 2, 0.4),
    ("fantasma", "halloween", "2027-10-31", "22:00", 2, 0.5),
    ("fuego_verde", "halloween", "2027-10-31", "22:30", 2, 0.4),
    ("remolino", "otoño", "2027-10-15", "12:00", 2, 0.5),
    ("ciguenas", "otoño", "2027-10-15", "11:00", 2, 0.45),
    ("papa_noel", "navidad", "2026-12-24", "22:00", 3, 0.45),
    ("melodia", "navidad", "2026-12-20", "20:00", 3, 0.3),
    ("muñeco", "navidad", "2026-12-20", "13:00", 3, 0.8),
    ("campanadas", "nochevieja", "2026-12-31", "23:59", 3, 0.25),
    ("camellos", "reyes", "2027-01-05", "18:10", 3, 0.3),
    ("corazon", "navidad", "2027-02-14", "21:00", 3, 0.45),
    ("confeti", "primavera", "2027-02-09", "17:00", 3, 0.25),
    ("mariposas", "primavera", "2027-04-20", "12:00", 0, 0.5),
    ("farolillos_san_juan", "san_juan", "2027-06-23", "23:00", 1, 0.35),
    ("tormenta_seca", "verano", "2027-07-20", "23:30", 1, None),
    ("vencejos", "verano", "2027-07-10", "20:30", 1, 0.45),
    ("velas", "primavera", "2027-03-26", "21:00", 0, 0.3),
]
Z = ZoneInfo("Europe/Madrid")


def main():
    tiempo.ESTADO.mkdir(parents=True, exist_ok=True)
    (tiempo.ESTADO / "ajustes.json").write_text('{"tiempo": {"activo": true}, "temporada": {"eventos": {"activos": false}}}')
    tiempo.PRUEBA.write_text("15 15 10 8 250")
    fotos = []
    for nombre, deco, fecha, hora, est, f in CASOS:
        if solo and nombre not in solo:
            continue
        temporada.PRUEBA.write_text(deco)
        v, c, real = restos.nueva()
        v.prueba_estacion = est
        hh, mm = map(int, hora.split(":"))
        h = dt.datetime.combine(dt.date.fromisoformat(fecha), dt.time(hh, mm), Z).timestamp()
        t = time.time() // g.SEGUNDOS_CICLO * g.SEGUNDOS_CICLO + 700
        for i in range(3):
            restos.foto((v, c, real), t + 0.1 * i, h)
            for m in v.mundos.values():
                if m.nubes_r.hilo is not None:
                    m.nubes_r.hilo.join()
                m.nubes_r.t_fundido = 0.0
        base = restos.foto((v, c, real), t + 0.5, h)  # sin el evento: para encontrar dónde pasa
        mu = v.mundos[real]
        cumple = [dict(nombre="Ana")] if nombre == "velas" else ()
        ev = mu.eventos_t.empezar(nombre, t, dt.date.fromisoformat(fecha), cumple)
        e = ev.dur * f if f is not None else (ev.rayos[0] + 0.03)
        ev.t0 = t + 0.5 - e
        for i in range(3):
            restos.foto((v, c, real), t + 0.1 * i, h)
            for m in v.mundos.values():
                if m.nubes_r.hilo is not None:
                    m.nubes_r.hilo.join()
                m.nubes_r.t_fundido = 0.0
        img = restos.foto((v, c, real), t + 0.5, h)
        im = Image.fromarray((img * 255 + 0.5).astype(np.uint8))
        im.save(salida.with_name(f"{salida.stem}_{nombre}.png"))
        d = np.abs(img - base).max(axis=2) > 0.03
        ys, xs = np.nonzero(d)
        if len(xs):  # la zona donde pasa, ampliada (con margen y en 16:9)
            cx, cy = (xs.min() + xs.max()) / 2, (ys.min() + ys.max()) / 2
            w = max(240, (xs.max() - xs.min()) * 1.3, (ys.max() - ys.min()) * 1.3 * 16 / 9)
            W_, H_ = im.size  # en la panorámica, 3840 de ancho
            w = min(w, W_, H_ * 16 / 9)
            hh_ = w * 9 / 16
            x0 = int(min(max(cx - w / 2, 0), W_ - w))
            y0 = int(min(max(cy - hh_ / 2, 0), H_ - hh_))
            im = im.crop((x0, y0, int(x0 + w), int(y0 + hh_)))
        im = im.resize((960, 540))
        ImageDraw.Draw(im).text((10, 8), f"{nombre} · {fecha} {hora}", fill=(255, 255, 255))
        fotos.append(im)
        print(nombre, flush=True)
    temporada.PRUEBA.unlink(missing_ok=True)
    hoja = Image.new("RGB", (1920, 540 * ((len(fotos) + 1) // 2)))
    for i, im in enumerate(fotos):
        hoja.paste(im, ((i % 2) * 960, (i // 2) * 540))
    hoja.save(salida)
    print("→", salida)


if __name__ == "__main__":
    main()
