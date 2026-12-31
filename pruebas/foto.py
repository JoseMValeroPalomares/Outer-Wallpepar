#!/usr/bin/env python3
"""Foto de lo que se ve (fotograma de awww + capa en vivo, compuestos como GTK) a una hora dada, sin tocar nada real.

  LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so XDG_STATE_HOME=$(mktemp -d) python3 pruebas/foto.py SALIDA.png \
      [--fecha AAAA-MM-DD] [--hora HH:MM …] [--paso-ciclo S] [--evento …] [--contemplar] [--mesa]
      [--contemplar-s S] [--luciernagas S]

Con varias horas, una imagen por hora (SALIDA_HHMM.png). --capas guarda además cada nodo de la capa por separado
(su nombre de clase y su escala) para ver quién mete qué.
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
ap.add_argument("--hora", nargs="+", default=["13:00"])
ap.add_argument("--monitor", default="eDP-1")
ap.add_argument("--paso-ciclo", type=float, default=700, help="segundos dentro del ciclo de 22 min (la estrella)")
ap.add_argument("--evento", nargs="*", default=[])
ap.add_argument("--tiempo", help="«bajas medias altas viento_kmh dirección» (como prueba_tiempo)")
ap.add_argument("--contemplar", action="store_true", help="la capa despierta del todo (como tras parar a mirar)")
ap.add_argument("--contemplar-s", type=float, default=None, help="(K6.2) despierta y contemplando desde hace S s "
                "(la constelación de las estrellas)")
ap.add_argument("--luciernagas", type=float, default=None, help="(K6.2) a los S s de la frase de las luciérnagas")
ap.add_argument("--mesa", action="store_true", help="panorámica física: cada monitor, lo que ve a su resolución, puesto "
                "como en la mesa (pruebas/mesa.py); si no, la escena entera")
args = ap.parse_args()
sys.argv = [sys.argv[0]]
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

import restos  # noqa: E402  (las capas falsas y la composición)
import cielo as cl  # noqa: E402
import generate as g  # noqa: E402
import cielofisico as cf  # noqa: E402

cf.EN_HILO = False  # cada foto, con su luz exacta (en vivo se rehace en otro hilo)

Z = ZoneInfo("Europe/Madrid")


def esperar_nubes(v):
    for mu in v.mundos.values():
        h = getattr(mu.nubes_r, "hilo", None)
        if h is not None:
            h.join()
        mu.nubes_r.t_fundido = 0.0  # en la foto, el fundido entre formas ya ha terminado


def en_la_mesa(im, real):
    """La escena entera → lo que ve cada monitor (su rectángulo, a su resolución, como GTK), puesto donde está en la
    mesa (la escena ya va en mm, a la densidad del de referencia: cada uno, a su tamaño físico, en su rectángulo)."""
    import json
    import mesa
    d = json.loads((Path(real) / "disposicion.json").read_text())
    if "rect" not in d:
        return im
    out = Image.new("RGB", im.size, mesa.MESA)
    for nombre, (x, y, z, w, h) in d["rect"].items():
        pant = im.resize((w, h), Image.LANCZOS, box=(x, y, x + w * z, y + h * z))
        out.paste(pant.resize((round(w * z), round(h * z)), Image.LANCZOS), (round(x), round(y)))
    return out


def main():
    import tiempo as tiempo_
    tiempo_.ESTADO.mkdir(parents=True, exist_ok=True)
    if args.tiempo:
        tiempo_.PRUEBA.write_text(args.tiempo)
    else:
        tiempo_.PRUEBA.unlink(missing_ok=True)
    v, c, real = restos.nueva()
    if args.contemplar or args.contemplar_s is not None or args.luciernagas is not None:
        def nivel(t):
            v.cont_inicio = None if args.contemplar_s is None else t - args.contemplar_s
            return 1.0
        v.nivel_contemplacion = nivel
    if args.luciernagas is not None:
        c.mensajes()[1].prueba = args.luciernagas
    fecha = dt.date.fromisoformat(args.fecha) if args.fecha else dt.date.today()
    t = time.time() // g.SEGUNDOS_CICLO * g.SEGUNDOS_CICLO + args.paso_ciclo
    sal = Path(args.salida)
    for h in args.hora:
        hh, mm = map(int, h.split(":"))
        hora = dt.datetime.combine(fecha, dt.time(hh, mm), Z).timestamp()
        if args.evento:
            v.plan[real].eventos = [cl.EVENTOS[n](c, np.random.default_rng(2), t - 20) for n in args.evento]
        for i in range(3):  # que se asienten las cachés (y las nubes, que se hacen en otro hilo)
            restos.foto((v, c, real), t + i * 0.1, hora)
            esperar_nubes(v)
        img = restos.foto((v, c, real), t + 0.4, hora)
        ruta = sal if len(args.hora) == 1 else sal.with_name(f"{sal.stem}_{hh:02d}{mm:02d}{sal.suffix}")
        im = Image.fromarray((img * 255 + 0.5).astype(np.uint8))
        if args.mesa:
            im = en_la_mesa(im, real)
        im.save(ruta)
        print(ruta, flush=True)
        t += 2 * g.SEGUNDOS_CICLO  # el mismo momento del ciclo


if __name__ == "__main__":
    main()
