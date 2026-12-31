#!/usr/bin/env python3
"""Los árboles y la hamaca con viento (paso 8): la escena compuesta en varios instantes seguidos, recortada en cada
vivo, en una hoja (filas: instantes; columnas: vivos) y un GIF de la zona de la hamaca.

  LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so XDG_STATE_HOME=$(mktemp -d) python3 pruebas/hoja_viento.py SALIDA.png \
      [--tiempo "0 0 0 40 270 rachas=65"] [--fecha 2026-12-03] [--hora 13:00] [--n 8] [--cada 0.25]

Con OUTER_FRAMES=…/frames_nuevo usa esos fotogramas. Imprime también cuánto se ha movido la copa de cada uno.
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
ap.add_argument("--fecha", default="2026-12-03")
ap.add_argument("--hora", default="13:00")
ap.add_argument("--tiempo", default="0 0 0 40 270 rachas=65")
ap.add_argument("--n", type=int, default=8)
ap.add_argument("--cada", type=float, default=0.25)
args = ap.parse_args()
sys.argv = [sys.argv[0]]
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

import restos  # noqa: E402
import generate as g  # noqa: E402


def main():
    import tiempo as tiempo_
    tiempo_.ESTADO.mkdir(parents=True, exist_ok=True)
    tiempo_.PRUEBA.write_text(args.tiempo)
    v, c, real = restos.nueva()
    Z = ZoneInfo("Europe/Madrid")
    hh, mm = map(int, args.hora.split(":"))
    hora = dt.datetime.combine(dt.date.fromisoformat(args.fecha), dt.time(hh, mm), Z).timestamp()
    t0 = time.time() // g.SEGUNDOS_CICLO * g.SEGUNDOS_CICLO + 700
    for i in range(3):
        restos.foto((v, c, real), t0 + i * 0.1, hora)
    mu = next(iter(v.mundos.values()))
    viv = mu.vivos
    cajas = [(int(o["x0"]) - 12, int(o["y0"]) - 6, int(o["x0"] + o["w"]) + 12, int(o["y0"] + o["h"])) for o in viv.obj]
    filas, gif, ss_ = [], [], []
    for i in range(args.n):
        t = t0 + 1 + i * args.cada
        img = restos.foto((v, c, real), t, hora)
        ss_.append([round(o["s"], 2) for o in viv.obj])
        u8 = (img * 255 + 0.5).astype(np.uint8)
        filas.append([u8[b:d, a:e] for a, b, e, d in cajas])
        o = viv.obj[viv.indice["t1"]]
        gif.append(Image.fromarray(u8[int(o["y0"]) - 10 : int(o["y0"] + o["h"]) + 20, int(o["x0"]) - 30 : int(o["x0"]) + 330]))
    W = sum(f.shape[1] for f in filas[0]) + 4 * len(cajas)
    H = sum(max(f.shape[0] for f in fila) for fila in filas[:1]) * len(filas)
    hoja = Image.new("RGB", (W, H), (20, 20, 20))
    y = 0
    for fila in filas:
        x = 0
        for f in fila:
            hoja.paste(Image.fromarray(f), (x, y))
            x += f.shape[1] + 4
        y += max(f.shape[0] for f in fila)
    hoja.save(args.salida)
    gif[0].save(Path(args.salida).with_suffix(".gif"), save_all=True, append_images=gif[1:], duration=int(args.cada * 1000), loop=0)
    print("vivos:", [o["nombre"] for o in viv.obj])
    for i, s in enumerate(ss_):
        print(f"  t+{1 + i * args.cada:.2f} s  s =", s)
    print(args.salida)


if __name__ == "__main__":
    main()
