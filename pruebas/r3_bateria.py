#!/usr/bin/env python3
"""Fase R (a1, a2): con batería (modo fijo) y lluvia, la niebla y lo de delante siguen a la vista; y la memoria se
devuelve cada 5 min.   LD_PRELOAD=… XDG_STATE_HOME=<temporal> python3 pruebas/r3_bateria.py"""
import ctypes
import datetime as dt
import sys
import time
from zoneinfo import ZoneInfo

import restos  # (la capa de verdad, sin pantalla)
import cielo_vivo as cv
import generate as g
import tiempo

fallos = []


def mira(que, bien):
    print(("  bien  " if bien else "  MAL   ") + que, flush=True)
    if not bien:
        fallos.append(que)


tiempo.ESTADO.mkdir(parents=True, exist_ok=True)
tiempo.PRUEBA.write_text("90 50 20 12 270 lluvia=2 precipitacion=2 visib=700 codigo=63")
v, c, real = restos.nueva()
hora = dt.datetime.combine(dt.date.today() + dt.timedelta(days=2), dt.time(12), ZoneInfo("Europe/Madrid")).timestamp()
t = time.time() // g.SEGUNDOS_CICLO * g.SEGUNDOS_CICLO + 2 * g.SEGUNDOS_CICLO + 700
rapidos = []  # los temporizadores de la capa de lo que cae
cv.GLib.timeout_add = lambda ms, f, *a: rapidos.append(f) if f == v.tic_rapido else 1


def tics(modo, n=6):
    global t
    cv.modo = lambda: modo
    v.modo = modo
    for _ in range(n):
        t += 1.0
        img = restos.foto((v, c, real), t, hora)
        for mu in v.mundos.values():
            if mu.nubes_r.hilo is not None:
                mu.nubes_r.hilo.join()
    abajo = v.ventanas["eDP-1"][1].nodos
    encima = v.lluvias["eDP-1"][1].nodos if "eDP-1" in v.lluvias else []
    return img, len(abajo), len(encima)


mu_e = lambda: next(iter(v.mundos.values())).clima.estado  # noqa: E731
img_a, abajo_a, encima_a = tics("animado")
mira(f"llueve y hay niebla ({ {k: round(float(x), 2) for k, x in mu_e().items() if k in ('lluvia', 'niebla')} })",
     mu_e().get("lluvia", 0) > 0.02 and mu_e().get("niebla", 0) > 0.02)
mira(f"enchufado: lo de delante, en la capa de la lluvia ({abajo_a} + {encima_a} nodos)", encima_a > 0)
rapidos.clear()
img_f, abajo_f, encima_f = tics("fijo")
niebla = next(iter(v.mundos.values())).clima_delante(t, v.tiempo.ahora(t), hojas=False, partes=("niebla",))
mira(f"con batería: todo en la capa normal ({abajo_f} + {encima_f} nodos)", encima_f == 0 and abajo_f > abajo_a)
mira(f"la niebla ({len(niebla)} sprites) no desaparece", niebla and abajo_f >= abajo_a + len(niebla))
mira(f"sin temporizadores nuevos en cada tic ({len(rapidos)})", len(rapidos) == 0)
from PIL import Image  # noqa: E402
for n, im in (("enchufado", img_a), ("bateria", img_f)):
    Image.fromarray((im * 255 + 0.5).astype("uint8")).save(f"pruebas/salidas/r3_{n}.png")

veces = []
cdll = ctypes.CDLL


class Libc:
    def malloc_trim(self, n):
        veces.append(t)
        return 1


ctypes.CDLL = lambda n, *a, **k: Libc() if n == "libc.so.6" else cdll(n, *a, **k)
for _ in range(14):
    t += 60
    restos.foto((v, c, real), t, hora)
ctypes.CDLL = cdll
mira(f"en 14 min, malloc_trim {len(veces)} veces (cada 5 min)", 2 <= len(veces) <= 3)
tiempo.PRUEBA.unlink()
print("FALLOS:", len(fallos))
sys.exit(bool(fallos))
