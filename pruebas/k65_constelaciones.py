#!/usr/bin/env python3
"""K6.5: las constelaciones que se dibujan solas, con la capa en vivo y unos fotogramas con estrellas reales.

  LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so XDG_STATE_HOME=$(mktemp -d) OUTER_FRAMES=…/frames_k63 \
      python3 pruebas/k65_constelaciones.py CARPETA [--fecha AAAA-MM-DD] [--hora HH:MM] [--figura NOMBRE] [--tiempo …]

- CARPETA/visibles.txt: las que se ven a esa hora desde Jaén (para compararlas con una app de astronomía), con su
  altura y si las tapan las nubes, y cuál elegiría.
- CARPETA/hoja_<figura>.jpg: la misma figura dibujándose paso a paso (recortes a tamaño real) y la escena entera con
  la figura completa (CARPETA/entera_<figura>.png).
"""
import argparse
import datetime as dt
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo

AQUI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AQUI / "pruebas"))
ap = argparse.ArgumentParser()
ap.add_argument("salida")
ap.add_argument("--fecha", default="2026-12-14")
ap.add_argument("--hora", default="22:00")
ap.add_argument("--figura", nargs="*", default=None, help="las que dibujar (por defecto, la que elegiría)")
ap.add_argument("--tiempo", default="0 0 0 5 250")
ap.add_argument("--momentos", nargs="*", type=float, default=None, help="s desde que empieza (por defecto, unos cuantos)")
args = ap.parse_args()
sys.argv = [sys.argv[0]]
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

import restos  # noqa: E402
import cielo as cl  # noqa: E402
import cielofisico as cf  # noqa: E402
import generate as g  # noqa: E402

cf.EN_HILO = False
Z = ZoneInfo("Europe/Madrid")


def png(img):
    return Image.fromarray((np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8))


def main():
    import tiempo as tiempo_
    tiempo_.ESTADO.mkdir(parents=True, exist_ok=True)
    tiempo_.PRUEBA.write_text(args.tiempo)
    out = Path(args.salida)
    out.mkdir(parents=True, exist_ok=True)
    v, c, real = restos.nueva()
    hh, mm = map(int, args.hora.split(":"))
    hora = dt.datetime.combine(dt.date.fromisoformat(args.fecha), dt.time(hh, mm), Z).timestamp()
    t = time.time() // g.SEGUNDOS_CICLO * g.SEGUNDOS_CICLO + 700
    for i in range(3):
        restos.foto((v, c, real), t + i * 0.1, hora)
        restos_esperar(v)
    viv = v.vivas(real)
    assert viv is not None and viv.cielo is not None, "sin estrellas reales (OUTER_FRAMES con frames_k63)"
    lista = viv.cielo.visibles(c.t_cielo, nubes=True)
    mu = v.mundos[real]
    lineas = [f"{args.fecha} {args.hora} (Jaén) · Sol {mu.sa:.1f}° · magnitud límite {mu.estrellas.lim_ahora:.1f}",
              f"se ven {len(lista)} (de {len(viv.cielo.fig)} figuras):"]
    lineas += [f"  {n:24s} {a:5.1f}°" + (f"  nubes {tp:.0%}" if tp > 0.01 else "") for n, a, tp in lista]
    rng = np.random.default_rng(5)
    lineas.append("elegiría (20 sorteos): " + ", ".join(str(viv.elegir(c.t_cielo, rng, t=t + 3600 * 5)) for _ in range(20)))
    (out / "visibles.txt").write_text("\n".join(lineas) + "\n")
    print("\n".join(lineas))
    figs = args.figura or [viv.elegir(c.t_cielo, rng, t=t + 3600 * 5)]
    for nombre in figs:
        if nombre is None:
            print("ninguna a la vista")
            continue
        hoja(v, c, real, viv, nombre, t + 5, hora + 5, out)


def restos_esperar(v):
    for mu in v.mundos.values():
        h = getattr(mu.nubes_r, "hilo", None)
        if h is not None:
            h.join()
        mu.nubes_r.t_fundido = 0.0


def hoja(v, c, real, viv, nombre, t0, h0, out):
    v.plan[real].eventos = []
    ev = viv.empezar(v.plan[real], t0, nombre)
    if ev is None:
        print(f"{nombre}: no se ve")
        return
    ev.nocturno = 0.0
    print(f"{nombre}: {ev.n} estrellas, {ev.m} líneas, dura {ev.dur:.1f} s")
    momentos = args.momentos or [0.0, 1.5, 3.0, ev.t_lineas - 0.3, ev.t_lineas + ev.m * 0.33 * 0.55,
                                 ev.t_lineas + ev.m * 0.66 * 0.55, ev.t_nombre, ev.t_nombre + 2, ev.t_apagar + 1.5,
                                 ev.t_apagar + 3.0, ev.dur + 1]
    x, y = ev.forma
    k = c.k
    x0, x1 = int(max(0, x.min() - 90 * k)), int(min(c.W, x.max() + 150 * k))
    y0, y1 = int(max(0, y.min() - 70 * k)), int(min(c.H, y.max() + 70 * k))
    recs = []
    for e in momentos:
        img = restos.foto((v, c, real), t0 + e, h0 + e)
        im = png(img)
        if abs(e - (ev.t_nombre + 2)) < 1e-6:
            im.save(out / f"entera_{nombre.replace(' ', '_')}.png")
        recs.append((e, im.crop((x0, y0, x1, y1))))
    w, h = recs[0][1].size
    cols = 4
    filas = (len(recs) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * w + (cols + 1) * 8, filas * (h + 26) + 8), (20, 20, 24))
    try:
        fuente = ImageFont.truetype("/usr/share/fonts/noto/NotoSans-Regular.ttf", 16)
    except OSError:
        fuente = ImageFont.load_default()
    d = ImageDraw.Draw(sheet)
    for i, (e, im) in enumerate(recs):
        cx, cy = 8 + (i % cols) * (w + 8), 8 + (i // cols) * (h + 26)
        sheet.paste(im, (cx, cy + 20))
        d.text((cx, cy), f"{nombre} · {e:.1f} s", fill=(220, 220, 220), font=fuente)
    ruta = out / f"hoja_{nombre.replace(' ', '_')}.jpg"
    sheet.save(ruta, quality=92)
    print(ruta)


if __name__ == "__main__":
    main()
