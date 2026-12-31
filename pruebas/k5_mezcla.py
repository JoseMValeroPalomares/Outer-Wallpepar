#!/usr/bin/env python3
"""K5: la mezcla de ambiente.py grabada a archivo (sin pw-play y sin esperar), para escucharla y medirla.

Escenas (pruebas/salidas/k5/mezcla/<escena>.ogg):
  lluvia      lluvia suave 100 s, con un cambio de grabación a los 40 s (el fundido largo entre dos)
  tormenta    lluvia fuerte y viento, con truenos cerca y lejos
  verano      noche de verano: grillos (campestre y arborícola), autillo y búho
  contemplar  la hoguera y la melodía (la del usuario si está; si no, la original), y dejar de contemplar
  campanadas  las doce, una por segundo

Mide en cada una: pico, RMS, saltos entre muestras (un chasquido; la hoguera los tiene de verdad: su grabación sola
da ~600 en 55 s) y si recorta.

  python3 pruebas/k5_mezcla.py [escena …]
"""
import sys
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AQUI / "src"))
import ambiente  # noqa: E402
import sonidos_reales as sr  # noqa: E402

SAL = AQUI / "pruebas" / "salidas" / "k5" / "mezcla"
VOL = 0.12


def grabar(guion, segundos):
    """guion(a, t) en cada bloque (t en s desde el principio); devuelve la mezcla (n, 2)."""
    a = ambiente.Ambiente(destino=[])
    a.volumen = VOL
    a.t_buho = 1e12
    out = []
    t0 = 1.9e9
    for i in range(int(segundos / ambiente.BLOQUE)):
        t = i * ambiente.BLOQUE
        guion(a, t, t0 + t)
        b = a.bloque(t0 + t)
        out.append(np.zeros((int(ambiente.SR * ambiente.BLOQUE), 2), np.float32) if b is None else b)
    return np.concatenate(out)


def lluvia(a, t, ahora):
    a.pedir({"lluvia_suave": 1.0} if t < 92 else {}, VOL)
    if 1 < t < 1.2:
        for b in a.bucles.values():
            b["t_cambio"] = ahora + 39


def tormenta(a, t, ahora):
    a.pedir({"lluvia_fuerte": 1.0, "lluvia_suave": 0.5, "viento": 0.7} if t < 72 else {}, VOL)
    for t_, d in ((6, 2.0), (22, 7.0), (40, 11.0), (55, 1.2)):
        if abs(t - t_) < 0.05:
            a.soltar("trueno", min(1.0, 1.6 - d / 10), sordo=float(np.clip((d - 1) / 11, 0, 1)) * 0.8)


def verano(a, t, ahora):
    a.pedir({"grillos": 0.6, "_noche": 1.0, "_mes": 7} if t < 82 else {}, VOL)
    if abs(t - 8) < 0.05:
        a.soltar("autillo", 0.45)
    if abs(t - 40) < 0.05:
        a.soltar("buho", 0.45)
    if abs(t - 30) < 0.05:  # el otro grillo, cambiando de grabación
        for b in a.bucles.values():
            b["t_cambio"] = ahora


def contemplar(a, t, ahora):
    if t < 0.05:
        a.t_melodia = ahora + 3
    a.pedir({"hoguera": 0.9, "_melodia": 1.0} if t < 55 else {}, VOL)


def campanadas(a, t, ahora):
    a.pedir({}, VOL)
    k = round(t - 1)
    if 0 <= k < 12 and abs(t - 1 - k) < 0.05:
        a.soltar("campanada", 0.8, pan=0.0)


ESCENAS = {"lluvia": (lluvia, 100), "tormenta": (tormenta, 80), "verano": (verano, 90), "contemplar": (contemplar, 64),
           "campanadas": (campanadas, 20)}


def medir(nombre, x):
    pico = 20 * np.log10(np.abs(x).max() + 1e-9)
    rms = sr.nivel_db(x[np.abs(x).max(1) > 1e-4]) if (np.abs(x).max(1) > 1e-4).any() else -99
    d = np.abs(np.diff(x, axis=0)).max(1)
    # un chasquido: un salto entre muestras mucho mayor que lo normal a su alrededor
    loc = np.convolve(d, np.ones(480) / 480, "same") + 1e-4
    clics = int(((d > 0.05) & (d > 12 * loc)).sum())
    recorta = int((np.abs(x) > 0.99).sum())
    print(f"{nombre:11s} {len(x) / ambiente.SR:5.0f} s · pico {pico:6.1f} dB · RMS {rms:6.1f} dB · chasquidos {clics} · "
          f"recortes {recorta}", flush=True)


def main():
    SAL.mkdir(parents=True, exist_ok=True)
    for nombre in sys.argv[1:] or ESCENAS:
        guion, seg = ESCENAS[nombre]
        x = grabar(guion, seg)
        medir(nombre, x)
        sr.guardar(SAL / f"{nombre}.ogg", x)
    print(SAL)


if __name__ == "__main__":
    main()
