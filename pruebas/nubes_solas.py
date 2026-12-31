#!/usr/bin/env python3
"""Solo la capa de las nubes reales (K2), tal como la pinta la GPU, sobre un cielo liso: para mirar su forma, su luz y su
borde a tamaño real sin el resto de la escena.

  LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so XDG_STATE_HOME=$(mktemp -d) python3 pruebas/nubes_solas.py SALIDA.png \
      [--fecha AAAA-MM-DD] [--hora HH:MM] [--tiempo "bajas medias altas viento dir"] [--sin-detalle] [--recorte x0 y0 x1 y1]
      [--seguidas N --cada S]

Guarda SALIDA.png (la capa entera, a la resolución del lienzo) y, con --recorte, SALIDA_recorte.png (ese trozo).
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
ap.add_argument("--fecha", default=None)
ap.add_argument("--hora", default="13:30")
ap.add_argument("--tiempo", default="45 40 35 12 250")
ap.add_argument("--sin-detalle", action="store_true")
ap.add_argument("--recorte", nargs=4, type=int)
ap.add_argument("--seguidas", type=int, default=0, help="además, N fotos más (del recorte), cada --cada s")
ap.add_argument("--cada", type=float, default=20.0)
ap.add_argument("--cielo", default="70 110 190", help="el color liso de detrás (sRGB)")
args = ap.parse_args()
sys.argv = [sys.argv[0]]
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

import restos  # noqa: E402
import cielofisico as cf  # noqa: E402
import generate as g  # noqa: E402
import gpu  # noqa: E402
import nubes_reales as nr  # noqa: E402

cf.EN_HILO = False
nr.DETALLE_BORDE = not args.sin_detalle
Z = ZoneInfo("Europe/Madrid")


def main():
    import tiempo as tiempo_
    tiempo_.ESTADO.mkdir(parents=True, exist_ok=True)
    tiempo_.PRUEBA.write_text(args.tiempo)
    v, c, real = restos.nueva()
    fecha = dt.date.fromisoformat(args.fecha) if args.fecha else dt.date.today() + dt.timedelta(days=1)
    t = time.time() // g.SEGUNDOS_CICLO * g.SEGUNDOS_CICLO + 700
    hh, mm = map(int, args.hora.split(":"))
    hora = dt.datetime.combine(fecha, dt.time(hh, mm), Z).timestamp()
    for i in range(4):
        restos.foto((v, c, real), t + i * 0.1, hora)
        for mu in v.mundos.values():
            if mu.nubes_r.hilo is not None:
                mu.nubes_r.hilo.join()
            mu.nubes_r.t_fundido = 0.0
    G = gpu.obtener()
    sal = Path(args.salida)
    fotos = [capa(G)]
    for i in range(args.seguidas):  # con el reloj de la escena avanzando: las nubes, con el viento
        for j in range(int(args.cada // 10)):  # (de 10 en 10 s: el viento se integra en pasos de 30 s como mucho)
            restos.foto((v, c, real), t + 1 + (i * args.cada) + (j + 1) * 10, hora + (i * args.cada) + (j + 1) * 10)
        fotos.append(capa(G))
    for i, im in enumerate(fotos):
        r = sal if i == 0 else sal.with_name(f"{sal.stem}_{i}{sal.suffix}")
        im.save(r)
        print(r, im.size, flush=True)
        if args.recorte:
            rr = r.with_name(r.stem + "_recorte" + r.suffix)
            im.crop(tuple(args.recorte)).save(rr)
            print(rr, flush=True)


def capa(G):
    capas = [lz for k, lz in G.lienzos.items() if isinstance(k, tuple) and k[0] == "nubes" and lz.ultimo is not None]
    if not capas:
        sys.exit("no hay capa de nubes en la GPU (¿OUTER_SHADERS=0 o sin nubes?)")
    arr = max(capas, key=lambda lz: lz.pintados).leer()
    fondo = np.array([float(x) for x in args.cielo.split()], np.float32) / 255
    img = fondo * (1 - arr[..., 3:4]) + arr[..., :3]
    im = Image.fromarray((np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8))
    return im.resize((im.width * (nr.QS if nr.DETALLE_BORDE else nr.Q), im.height * (nr.QS if nr.DETALLE_BORDE else nr.Q)), Image.BILINEAR)  # como GTK, al tamaño del lienzo


if __name__ == "__main__":
    main()
