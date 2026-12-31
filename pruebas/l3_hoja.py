#!/usr/bin/env python3
"""(L3) Hoja de la laguna con cada tiempo, a tamaño real (el trozo del monitor grande donde está).

  LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so XDG_STATE_HOME=<carpeta temporal> python3 pruebas/l3_hoja.py SALIDA.png CASO…
"""
import datetime as dt
import json
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo

AQUI = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(AQUI / "pruebas"), str(AQUI / "src")]
salida, quiero = Path(sys.argv[1]), sys.argv[2:]
sys.argv = [sys.argv[0]]
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

import cielo as cl  # noqa: E402
import generate as g  # noqa: E402
import restos  # noqa: E402
import tiempo  # noqa: E402

CASOS = {  # fecha y hora, tiempo de prueba, nieve (cm), evento (x0, x1 de la aurora…)
    "viento": ("2026-12-24 13:00", "40 30 60 45 300 rachas=75", 0, None),
    "cubierto": ("2026-12-24 12:00", "100 80 40 15 250", 0, None),
    "lluvia": ("2026-12-24 12:30", "90 70 40 20 250 lluvia=3 temp=11", 0, None),
    "tormenta": ("2026-12-24 20:30", "100 90 50 35 250 lluvia=6 codigo=95 rachas=60", 0, "rayo"),
    "niebla": ("2026-12-24 09:30", "60 20 0 3 250 visib=250 temp=6", 0, None),
    "dorada": ("2026-12-24 17:30", "15 0 20 8 270", 0, None),
    "azul": ("2027-06-20 22:05", "10 0 10 6 270", 0, None),
    "aurora": ("2026-12-25 21:00", "0 0 0 5 270", 0, "aurora"),
    "amanecer": ("2027-04-10 07:50", "10 0 30 5 270", 0, None),
    "sin_luna": ("2027-01-07 22:00", "0 0 0 6 270", 0, None),
    "nieve_dia": ("2026-12-24 12:00", "30 20 20 6 20 temp=0", 6, None),
    "nieve_noche": ("2026-12-24 22:00", "0 10 20 5 20 temp=-3", 6, None),
}
Z = ZoneInfo("Europe/Madrid")
TROZO = [0, 0, 1, 1]  # (x0, y0, x1, y1 en la escena) lo único que se compone
componer_, pasos = restos.componer, {}


def componer(nodos, bg):
    """Solo el trozo, y solo cuando hace falta la foto (lo demás es para que se asienten las cachés)."""
    if not componer.ya:
        return bg
    x0, y0, x1, y1 = TROZO
    movidos = []
    for n in nodos:
        n = list(n)
        n[1], n[2] = n[1] - x0, n[2] - y0
        if len(n) > 6 and n[6]:
            n[6] = [(b[0] - y0, b[1] - y0, *b[2:]) for b in n[6]]
        movidos.append(n)
    return componer_(movidos, bg[y0:y1, x0:x1])


png_paso_ = cl.png_paso
cl.png_paso = lambda carpeta, paso, *a: pasos.setdefault((carpeta, paso, a), png_paso_(carpeta, paso, *a)) if (carpeta, paso, a) not in pasos else pasos[carpeta, paso, a]
restos.componer = componer


def main():
    tiempo.ESTADO.mkdir(parents=True, exist_ok=True)
    casos = [(n, *CASOS[n]) for n in quiero]
    (tiempo.ESTADO / "clima.json").write_text(json.dumps(dict(nieve_cm=casos[0][3], t=0)))
    tiempo.PRUEBA.write_text(casos[0][2])
    vv = restos.nueva()
    v, c, real = vv
    v.nivel_contemplacion = lambda t: 1.0
    t = time.time() // g.SEGUNDOS_CICLO * g.SEGUNDOS_CICLO + 700
    fotos = []
    x, y, z, w, a = (float(r) for r in (c.rects[-1] if getattr(c, "rects", None) else (0, 0, 1, c.W, c.H)))
    TROZO[:] = [int(x + 720 * z), int(y + 640 * z), min(c.W, int(x + 1920 * z)), min(c.H, int(y + 1080 * z))]
    for nombre, cuando, tmp, _, ev in casos:
        tiempo.PRUEBA.write_text(tmp)
        h = dt.datetime.fromisoformat(cuando).replace(tzinfo=Z).timestamp()
        t += 2 * g.SEGUNDOS_CICLO
        v.plan[real].eventos = []
        if ev == "aurora":
            e = cl.EVENTOS[ev](c, np.random.default_rng(2), t - 60)
            for cz in e.cortinas:  # sobre el valle
                cz.update(x0=0.7, x1=1.6)
                cz.pop("zona", None)
            v.plan[real].eventos = [e]
        for i in range(4):
            if ev == "rayo" and i == 3:
                mu.clima.rayos.forzar(t + 0.97, 1.0)
                mu.clima.rayos.siguiente = t + 999
            componer.ya = i == 3
            img = restos.foto(vv, t + (1.0 if i == 3 else i * 0.2), h)
            mu = v.mundos[real]
            if mu.nubes_r.hilo is not None:
                mu.nubes_r.hilo.join()
            mu.nubes_r.t_fundido = 0.0
        im = Image.fromarray((img * 255 + 0.5).astype(np.uint8))
        im = im.resize((1200, 440), Image.LANCZOS)
        ImageDraw.Draw(im).text((10, 8), f"{nombre} · {cuando} · {tmp}", fill=(255, 255, 255))
        fotos.append(im)
        print(nombre, f"laguna: {v.mundos[real].laguna.geo not in (None, False)}", flush=True)
    hoja = Image.new("RGB", (1200, 444 * len(fotos)))
    for i, im in enumerate(fotos):
        hoja.paste(im, (0, i * 444))
    hoja.save(salida)


if __name__ == "__main__":
    main()
