#!/usr/bin/env python3
"""Fase G: cada día señalado (src/dias.py) con su fecha de verdad. Sin --momento, la decoración (a mediodía y de noche:
la escena y un recorte de donde cambia algo respecto al mismo día sin ella); con --momento, su evento en varios instantes.

  GUION=pruebas/g_hoja.py pruebas/j_hoja.sh ../g/CARPETA [--momento] [--solo pi darwin …] [--hora HH:MM] [--f 0.2 0.5 …]
"""
import argparse
import datetime as dt
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo

AQUI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AQUI / "pruebas"))
sys.path.insert(0, str(AQUI / "src"))
ap = argparse.ArgumentParser()
ap.add_argument("carpeta")
ap.add_argument("--momento", action="store_true")
ap.add_argument("--solo", nargs="*", default=[])
ap.add_argument("--hora", nargs="*", default=None)
ap.add_argument("--f", nargs="*", type=float, default=[0.12, 0.3, 0.5, 0.7, 0.85, 0.95])
ap.add_argument("--centro", action="store_true", help="con un solo --f: que ese instante caiga en T (fotogramas con un solo paso)")
ap.add_argument("--tiempo", default="15 15 10 8 250")
args = ap.parse_args()
sys.argv = [sys.argv[0]]
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

import dias  # noqa: E402
import generate as g  # noqa: E402
import restos  # noqa: E402
import temporada  # noqa: E402
import tiempo  # noqa: E402

Z = ZoneInfo("Europe/Madrid")
T = time.time() // g.SEGUNDOS_CICLO * g.SEGUNDOS_CICLO + 700


def foto(vv, t, h):
    v = vv[0]
    for i in range(3):
        restos.foto(vv, t + 0.1 * i, h)
        for m in v.mundos.values():
            if m.nubes_r.hilo is not None:
                m.nubes_r.hilo.join()
            m.nubes_r.t_fundido = 0.0
    return restos.foto(vv, t + 0.5, h)


def una(h):
    """La foto de una escena recién montada, que se suelta al acabar (cada fecha monta cuatro)."""
    vv = restos.nueva()
    try:
        return foto(vv, T, h)
    finally:
        restos.soltar(vv)


def imagen(a):
    return Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8))


def recorte(im, d, margen=1.35, minimo=300):
    """Lo que cambia (d: dónde), ampliado y en 16:9."""
    ys, xs = np.nonzero(d)
    if not len(xs):
        return im.resize((960, 540))
    x0, x1 = np.percentile(xs, (1, 99))
    y0, y1 = np.percentile(ys, (1, 99))
    W, H = im.size
    w = min(max(minimo, (x1 - x0) * margen, (y1 - y0) * margen * 16 / 9), W, H * 16 / 9)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    xa, ya = min(max(cx - w / 2, 0), W - w), min(max(cy - w * 9 / 32, 0), H - w * 9 / 16)
    return im.crop((int(xa), int(ya), int(xa + w), int(ya + w * 9 / 16))).resize((960, 540), Image.LANCZOS)


def rotular(im, texto):
    ImageDraw.Draw(im).text((10, 8), texto, fill=(255, 255, 255), stroke_width=2, stroke_fill=(0, 0, 0))
    return im


def main():
    salida = Path(args.carpeta)
    salida.mkdir(parents=True, exist_ok=True)
    tiempo.ESTADO.mkdir(parents=True, exist_ok=True)
    (tiempo.ESTADO / "ajustes.json").write_text('{"tiempo": {"activo": true}, "temporada_eventos": {"activos": false}}')
    tiempo.PRUEBA.write_text(args.tiempo)
    for nombre, d in dias.DIAS.items():
        if args.solo and nombre not in args.solo:
            continue
        r = next(x for x in (d.cuando(a) for a in (2027, 2028)) if x and x[0] > dt.date.today())
        dia = r[1] if d.momento_el_ultimo else r[0]
        fotos = []
        if args.momento:
            if not d.momento:
                continue
            hh, mm = map(int, (args.hora or ["22:00"])[0].split(":"))
            h = dt.datetime.combine(dia, dt.time(hh, mm), Z).timestamp()
            vv = restos.nueva()
            base = foto(vv, T, h)
            mu = vv[0].mundos[vv[2]]
            t = T + 1
            if args.centro:
                import temporada_eventos as te
                t = T + 1 - args.f[0] * te.CLASES[d.momento](mu.c, np.random.default_rng(1), T, mu).dur
            ev = mu.eventos_t.empezar(d.momento, t, dia, ())
            en = [t + f * ev.dur for f in args.f]
            for n, f in zip(en, args.f):  # (avanzando, que hay eventos con memoria)
                while t < n - 0.06:
                    t = min(n, t + (0.5 if n - t > 6 else 0.05))  # (los últimos segundos, como en vivo: las estelas)
                    ev.sprites(t)
                img = restos.foto(vv, n, h)
                im = imagen(img)
                im.save(salida / f"{nombre}_{int(f * 100):02d}.png")
                fotos.append(rotular(im.resize((960, 540), Image.LANCZOS), f"{d.titulo} · {d.momento} · {dia} {hh:02d}:{mm:02d} · {f * ev.dur:.0f} de {ev.dur:.0f} s"))
                if f == args.f[len(args.f) // 2]:
                    fotos.append(recorte(im, np.abs(img - base).max(axis=2) > 0.12))
            mu = ev = None
            restos.soltar(vv)
        else:
            for hora in args.hora or ["12:30", "22:30"]:
                hh, mm = map(int, hora.split(":"))
                h = dt.datetime.combine(dia, dt.time(hh, mm), Z).timestamp()
                temporada.PRUEBA.unlink(missing_ok=True)
                con = una(h)
                temporada.PRUEBA.write_text("nada")
                sin = una(h)
                temporada.PRUEBA.unlink()
                im = imagen(con)
                im.save(salida / f"{nombre}_{hh:02d}{mm:02d}.png")
                fotos += [rotular(im.resize((960, 540), Image.LANCZOS), f"{d.titulo} · {dia} {hora}"), recorte(im, np.abs(con - sin).max(axis=2) > 0.05)]
        hoja = Image.new("RGB", (1920, 540 * ((len(fotos) + 1) // 2)))
        for i, im in enumerate(fotos):
            hoja.paste(im, ((i % 2) * 960, (i // 2) * 540))
        hoja.save(salida / f"hoja_{nombre}.jpg", quality=90)
        print("→", salida / f"hoja_{nombre}.jpg", flush=True)


if __name__ == "__main__":
    main()
