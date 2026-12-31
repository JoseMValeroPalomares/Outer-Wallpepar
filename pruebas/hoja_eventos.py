#!/usr/bin/env python3
"""Fase J: hoja de contacto de los eventos del cielo (cielo.EVENTOS) en distintas condiciones, para comparar antes y
después. Cada caso, dos fotos: la escena entera (para ver cuánto ilumina el suelo) y un recorte donde pasa.

  LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so OUTER_FRAMES=…/frames_k63 XDG_STATE_HOME=$(mktemp -d) \
      python3 pruebas/hoja_eventos.py CARPETA [CONDICIÓN…] [--otros] [--momento S] [--hora HH:MM] [--solo EVENTO…]

--otros: en vez de los del cielo, los demás casos de pruebas/restos.py (avisos, celebraciones, aniversario, búho…).

Condiciones: noche (despejada, sin luna), nubes (noche, 55 % de nubes medias), lluvia (noche, lloviendo), charcos (recién
llovido y despejado), nieve (4 cm en el suelo, despejado), dia.
Salida: CARPETA/<condición>/<evento>.png (entera), CARPETA/hoja_<condición>.jpg.
"""
import datetime as dt
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo

AQUI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AQUI / "pruebas"))
sys.path.insert(0, str(AQUI / "src"))
argv = sys.argv[1:]
otros = "--otros" in argv
argv = [a for a in argv if a != "--otros"]
momento = None
if "--momento" in argv:  # a los S segundos de empezar, todos
    i = argv.index("--momento")
    momento = float(argv[i + 1])
    del argv[i:i + 2]
a_las = None
if "--hora" in argv:  # en vez de la de cada condición (el agujero negro no siempre está sobre el horizonte)
    i = argv.index("--hora")
    a_las = argv[i + 1]
    del argv[i:i + 2]
solo = []
if "--solo" in argv:
    i = argv.index("--solo")
    solo, argv = argv[i + 1:], argv[:i]
salida = Path(argv[0])
condiciones = argv[1:] or ["noche", "nubes", "lluvia", "dia"]
sys.argv = [sys.argv[0]]
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

import cielo as cl  # noqa: E402
import generate as g  # noqa: E402
import restos  # noqa: E402
import tiempo  # noqa: E402

Z = ZoneInfo("Europe/Madrid")
T_FIJO = 1_790_000_000 // g.SEGUNDOS_CICLO * g.SEGUNDOS_CICLO + 700  # (el momento del ciclo de siempre: paso 23)
FECHA = "2026-12-14"  # (futura; la Luna, casi nueva y bajo el horizonte a las 22:30)
COND = {  # hora, tiempo de prueba (bajas medias altas viento dirección [claves])
    "noche": ("22:30", "0 0 0 5 250"),
    "nubes": ("22:30", "10 55 10 12 250"),
    "lluvia": ("22:30", "60 40 10 15 250 lluvia=1.5"),
    "charcos": ("22:30", "0 0 0 5 250"),
    "nieve": ("22:30", "0 0 0 5 250 temp=-2"),
    "dia": ("12:30", "0 0 0 5 250"),
}
MOMENTO = {  # cuántos segundos lleva cuando se hace la foto (su mejor momento); lo demás, a la mitad
    "fugaz": lambda e: e.vuelo * 0.6, "bolido": lambda e: e.vuelo * 0.5, "cme": lambda e: e.dur * 0.25,
    "aurora": lambda e: e.dur * 0.45, "lluvia": lambda e: e.dur * 0.35, "llamarada": lambda e: e.dur * 0.3,
    "constelacion": lambda e: e.dur * 0.55, "bolido_bajo": lambda e: e.vuelo * e.parte + 0.1,  # (recién roto)
}


def asentar(v, c, real, t, h):
    for i in range(3):  # que se asienten las cachés (y las nubes, que se hacen en otro hilo)
        restos.foto((v, c, real), t + 0.1 * i, h)
        for m in v.mundos.values():
            if m.nubes_r.hilo is not None:
                m.nubes_r.hilo.join()
            m.nubes_r.t_fundido = 0.0


def recorte(im, img, base):
    d = np.abs(img - base).max(axis=2) > 0.03
    ys, xs = np.nonzero(d)
    if not len(xs):
        return im.copy()
    # lo que más cambia (no la luz suave sobre el suelo): el 2 % de los píxeles que más cambian
    dd = np.abs(img - base).max(axis=2)
    umbral = max(0.03, float(np.quantile(dd[d], 0.8)))
    ys, xs = np.nonzero(dd >= umbral)
    cx, cy = (np.quantile(xs, 0.02) + np.quantile(xs, 0.98)) / 2, (np.quantile(ys, 0.02) + np.quantile(ys, 0.98)) / 2
    w = max(320, (np.quantile(xs, 0.98) - np.quantile(xs, 0.02)) * 1.4,
            (np.quantile(ys, 0.98) - np.quantile(ys, 0.02)) * 1.4 * 16 / 9)
    W_, H_ = im.size
    w = min(w, W_, H_ * 16 / 9)
    hh = w * 9 / 16
    x0 = int(min(max(cx - w / 2, 0), W_ - w))
    y0 = int(min(max(cy - hh / 2, 0), H_ - hh))
    return im.crop((x0, y0, int(x0 + w), int(y0 + hh)))


def main():
    tiempo.ESTADO.mkdir(parents=True, exist_ok=True)
    (tiempo.ESTADO / "ajustes.json").write_text('{"tiempo": {"activo": true}}')
    for cond in condiciones:
        hora, tmp = COND[cond]
        hora = a_las or hora
        tiempo.PRUEBA.write_text(tmp)
        carpeta = salida / (cond + ("_otros" if otros else ""))
        carpeta.mkdir(parents=True, exist_ok=True)
        v, c, real = restos.nueva()
        hh, mm = map(int, hora.split(":"))
        h = dt.datetime.combine(dt.date.fromisoformat(FECHA), dt.time(hh, mm), Z).timestamp()
        t = T_FIJO  # (siempre el mismo instante: las nubes, igual en cada tanda, para comparar antes y después)
        restos.foto((v, c, real), T_FIJO - 1, h)  # (para que existan los mundos)
        for m in v.mundos.values():  # el suelo, empapado (recién llovido) o con 4 cm de nieve
            m.clima.mojado_real = 1.0 if cond == "charcos" else 0.0
            m.clima.acum = 4.0 if cond == "nieve" else 0.0
        v.plan[real].eventos = []
        v.vivas(real)  # (sin ellas, «constelacion» no tiene figuras que dibujar y sale vacía)
        asentar(v, c, real, t, h)
        base = restos.foto((v, c, real), t + 0.5, h)
        Image.fromarray((base * 255 + 0.5).astype(np.uint8)).save(carpeta / "_sin_evento.png")
        filas = []
        if otros:
            casos = {n: f for n, f in restos.casos(c).items() if n not in cl.EVENTOS}

            def bolido_bajo(t0):  # uno que se rompe detrás del árbol de la hamaca, junto a la loma (J2: el filo)
                b = cl.Bolido(c, np.random.default_rng(3), t0)
                b.ang, b.largo = 2.4, 400 * c.k
                d = cl.dirv(b.ang)
                fin = (float(c.arbol_hamaca[0]) + 70 * c.k, float(c.arbol_hamaca[1]) - 150 * c.k)
                b.P0 = (fin[0] - d[0] * b.largo * b.parte, fin[1] - d[1] * b.largo * b.parte)
                return [b]
            casos["bolido_bajo"] = bolido_bajo
        else:
            casos = {n: (lambda t0, n=n: [cl.EVENTOS[n](c, np.random.default_rng(3), t0)]) for n in cl.EVENTOS}
        for nombre, crear in casos.items():
            if solo and nombre not in solo:
                continue
            evs = crear(t)
            if not evs:
                continue
            e = evs[0]
            cuanto = momento if momento is not None else MOMENTO.get(nombre, lambda e: e.dur * 0.5)(e)
            d_ = t + 0.5 - cuanto - e.t0
            for x in evs:
                x.t0 += d_
                for s_ in getattr(x, "fugaces", []) + getattr(x, "peonias", []):  # (sus partes, con su propio reloj)
                    s_.t0 += d_
            v.plan[real].eventos = list(evs)
            asentar(v, c, real, t, h)
            img = restos.foto((v, c, real), t + 0.5, h)
            im = Image.fromarray((img * 255 + 0.5).astype(np.uint8))
            im.save(carpeta / f"{nombre}.png")
            # cuánto ilumina el suelo: la media de lo de debajo del horizonte, frente a sin evento
            suelo = float((img[c.y0:] - base[c.y0:]).mean() * 255)
            ent = im.resize((960, 540))
            rec = recorte(im, img, base).resize((960, 540))
            for x, txt in ((ent, f"{nombre} · {cond} · suelo +{suelo:.2f}"), (rec, "recorte")):
                d = ImageDraw.Draw(x)
                d.rectangle((6, 4, 330, 22), fill=(0, 0, 0))
                d.text((10, 8), txt, fill=(255, 255, 255))
            fila = Image.new("RGB", (1920, 540))
            fila.paste(ent, (0, 0))
            fila.paste(rec, (960, 0))
            filas.append(fila)
            print(cond, nombre, f"suelo +{suelo:.2f}", flush=True)
        hoja = Image.new("RGB", (1920, 540 * len(filas)))
        for i, f in enumerate(filas):
            hoja.paste(f, (0, 540 * i))
        hoja.save(salida / f"hoja_{carpeta.name}.jpg", quality=85)
        print("→", salida / f"hoja_{carpeta.name}.jpg", flush=True)
        v.plan[real].eventos = []
        restos.soltar((v, c, real))
    tiempo.PRUEBA.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
