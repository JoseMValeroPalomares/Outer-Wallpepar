#!/usr/bin/env python3
"""(L4) Hoja de contacto con la capa de verdad: la persona, los animales, el granizo y el polvo, a varias horas y con varios tiempos.
Solo compone el trozo que hace falta de cada caso. Repartible en varios procesos.

  LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so XDG_STATE_HOME=<temporal> python3 pruebas/l4_hoja.py SALIDA.png CASO…   (sin casos, la lista)
"""
import datetime as dt
import os
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo

AQUI = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(AQUI / "pruebas"), str(AQUI / "src")]
salida, quiero = (Path(sys.argv[1]) if len(sys.argv) > 1 else None), sys.argv[2:]
sys.argv = [sys.argv[0]]
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

import cielo as cl  # noqa: E402
import generate as g  # noqa: E402
import restos  # noqa: E402
import tiempo  # noqa: E402

D = "10 0 0 8 270"
FUEGO, VALLA, LOMA, TODO, DERECHA = (-100, -160, 420, 90), (850, -170, 1370, 80), (1900, -170, 2720, 210), None, "derecha"
CASOS = {  # fecha y hora, tiempo, zona (desde la hoguera), evento, segundos
    "toca": ("2027-05-12 20:00", D, FUEGO, None, 0), "toca_noche": ("2026-12-28 20:10", D, FUEGO, None, 0),
    "cena": ("2027-05-12 21:40", D, FUEGO, None, 0), "comida": ("2027-05-12 14:30", D, FUEGO, None, 0),
    "lee": ("2027-05-12 17:30", D, FUEGO, None, 0), "mira": ("2027-05-12 23:40", D, FUEGO, None, 0),
    "hamaca": ("2027-05-12 12:00", D, FUEGO, None, 0), "anda": ("2027-05-12 12:00", D, FUEGO, "guitarra", 5.0),
    "llueve": ("2027-05-12 20:00", "90 70 40 15 250 lluvia=3 codigo=63", FUEGO, None, 0),
    "zorro": ("2027-02-12 22:20", D, (-240, -150, 280, 100), "zorro", 20.0), "zorro_anda": ("2027-02-12 22:20", D, (-440, -150, 80, 100), "zorro", 6.0),
    "conejos": ("2027-05-12 21:05", D, VALLA, "conejos", 24.0), "conejos_salta": ("2027-05-12 21:05", D, VALLA, "conejos", 4.2),
    "erizo": ("2027-05-12 23:30", D, FUEGO, "erizo", 22.0),
    "ciervos": ("2027-05-12 21:00", D, LOMA, "ciervos", 50.0), "ciervos_alba": ("2026-10-10 08:20", D, LOMA, "ciervos", 56.0),
    "ciervos_andan": ("2026-12-26 17:50", D, (1330, -170, 2150, 210), "ciervos", 17.0),
    "granizo": ("2027-05-12 16:30", "95 85 40 25 250 granizo=1 lluvia=3 codigo=96 temp=11", FUEGO, None, 0),
    "granizo_noche": ("2027-05-12 23:30", "95 85 40 25 250 granizo=1 lluvia=3 codigo=96 temp=11", FUEGO, None, 0),
    "polvo": ("2027-03-12 13:00", "10 10 30 25 190 polvo=1", TODO, None, 0),
    "polvo_tarde": ("2027-03-12 18:20", "10 10 30 25 190 polvo=1", TODO, None, 0),
    "polvo_suave": ("2027-03-12 13:00", "5 5 15 15 170 polvo=0.7", TODO, None, 0),
    "polvo_campamento": ("2027-03-12 13:00", "10 10 30 25 190 polvo=1", FUEGO, None, 0),
    "polvo_ocaso": ("2027-03-12 19:20", "10 10 30 25 190 polvo=1", FUEGO, None, 0),
    "sombras": ("2027-05-12 13:00", "35 15 0 20 250", TODO, None, 0), "sombras_tarde": ("2027-05-12 18:30", "35 15 0 20 250", TODO, None, 0),
    "loma": ("2027-05-12 13:00", "35 15 0 20 250", LOMA, None, 0), "viento": ("2027-05-12 13:00", "10 0 0 45 270 rachas=70", LOMA, None, 0),
    "viento_noche": ("2027-05-12 23:40", "10 0 0 45 270 rachas=70", FUEGO, None, 0), "viento_oro": ("2027-05-12 20:40", "15 0 10 30 270 rachas=45", LOMA, None, 0),
    "montaña": ("2027-01-12 12:30", "20 0 10 10 270 temp=6", (2560, -330, 4420, 150), None, 0), "montaña_nevada": ("2027-01-12 12:30", "20 0 10 10 270 temp=-1", (2560, -330, 4420, 150), None, 0),
    "montaña_tarde": ("2027-01-12 17:50", "20 0 10 10 270 temp=4", (2560, -330, 4420, 150), None, 0), "montaña_otoño": ("2026-12-26 12:30", "20 0 10 10 270 temp=13", (2560, -330, 4420, 150), None, 0), "montaña_luna": ("2027-01-22 23:30", "0 0 0 10 270 temp=0", (2560, -330, 4420, 150), None, 0),
    "polvo_noche": ("2027-03-12 23:00", "10 10 30 25 190 polvo=1", TODO, None, 0),
}
Z = ZoneInfo("Europe/Madrid")
TROZO = [0, 0, 1, 1]
SIN = [n for n in os.environ.get("SIN", "").split(",") if n]  # interruptores de [mundo] apagados (para comparar): SIN=sombras_nubes,hierba_viento
componer_, pasos = restos.componer, {}


def componer(nodos, bg):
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


componer.ya = False
restos.componer = componer
png_paso_ = cl.png_paso
cl.png_paso = lambda carpeta, paso, *a: pasos[carpeta, paso, a] if (carpeta, paso, a) in pasos else pasos.setdefault((carpeta, paso, a), png_paso_(carpeta, paso, *a))


def main():
    if not quiero:
        sys.exit("casos: " + " ".join(CASOS))
    tiempo.ESTADO.mkdir(parents=True, exist_ok=True)
    tiempo.PRUEBA.write_text(CASOS[quiero[0]][1])
    vv = restos.nueva()
    v, c, real = vv
    t = time.time() // g.SEGUNDOS_CICLO * g.SEGUNDOS_CICLO + 700
    fotos = []
    for nombre in quiero:
        cuando, tmp, zona, ev, s = CASOS[nombre]
        tiempo.PRUEBA.write_text(tmp)
        h = dt.datetime.fromisoformat(cuando).replace(tzinfo=Z).timestamp()
        t += 2 * g.SEGUNDOS_CICLO
        if zona is None:
            TROZO[:] = [0, 0, c.W, c.H]
        else:
            x0, y0, x1, y1 = zona
            TROZO[:] = [max(0, int(c.fx + x0)), int(c.fy + y0), min(c.W, int(c.fx + x1)), min(c.H, int(c.fy + y1))]
        cl.FECHA_FORZADA = v.prueba_fecha_l4 = cuando[5:10]
        (tiempo.ESTADO / "prueba_fecha").write_text(cuando[5:10])
        v.plan[real].eventos = []
        dt_ = 0.5
        antes = max(4, int(s / dt_)) if s else 4
        if ev:  # (los de la persona empiezan de verdad, andando; por eso se recorre todo)
            v.plan[real].eventos = [cl.EVENTOS[ev](c, np.random.default_rng(3), t)]
            v.plan[real].eventos[0].forzado = True
            v.plan[real].eventos[0].nocturno = 0.0
        for i in range(antes):
            componer.ya = i == antes - 1
            for m in v.mundos.values():
                m.cfg.update({n: False for n in SIN})
            im = restos.foto(vv, t + (s if componer.ya and s else i * dt_), h + i * dt_)
        componer.ya = False
        a = Image.fromarray((np.clip(im, 0, 1) * 255).astype(np.uint8))
        if zona is None:
            a = a.resize((1040, int(a.height * 1040 / a.width)), Image.LANCZOS)
        else:
            a = a.resize((1040, int(a.height * 1040 / a.width)), Image.LANCZOS)
        ImageDraw.Draw(a).text((8, 6), f"{nombre} · {cuando} · {tmp}", fill=(255, 255, 255))
        fotos.append(a)
        mu = v.mundos[real]
        print(nombre, "persona:", mu.persona.que, "andando" if mu.persona.viaje else "", "· f_dia", round(mu.f_dia, 2), "· sol", round(mu.sa, 1), flush=True)
    o = Image.new("RGB", (1040, sum(f.height + 5 for f in fotos)))
    y = 0
    for f in fotos:
        o.paste(f, (0, y))
        y += f.height + 5
    o.save(salida)


main()
import os  # noqa: E402
sys.stdout.flush()
os._exit(0)
