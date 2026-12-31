#!/usr/bin/env python3
"""(N) Horas de capa en un minuto: el reloj corre deprisa, con el GTK de verdad fuera de pantalla. Dice si la memoria viva crece de un
ciclo de la estrella al siguiente (con la hora congelada todo debería volver al mismo sitio) y qué función se lleva cada tirón.
  LD_PRELOAD=… XDG_STATE_HOME=<temporal> python3 pruebas/n_aguante.py "HH:MM MM-DD" "tiempo" [fuga|tirones] [segundos reales] [s por fotograma]
fuga: la hora congelada, todo en el mismo hilo y a saltos de 20 s (cuatro ciclos en un minuto). tirones: a ritmo real, 12 fotogramas por
segundo, y lo pesado en sus hilos, como en la capa (con pasos más largos se rehace todo a la vez: no vale).  OUTER_ARBOL=otro árbol"""
import ctypes
import datetime as dt
import gc
import os
import sys
import threading
import time
from collections import Counter
from pathlib import Path

cuando, tmp = sys.argv[1:3]
MODO = sys.argv[3] if len(sys.argv) > 3 else "fuga"
SEG = float(sys.argv[4]) if len(sys.argv) > 4 else 55
PASO = float(sys.argv[5]) if len(sys.argv) > 5 else (20.0 if MODO == "fuga" else 1 / 12)
CALIENTA = 15  # s del arranque que no cuentan como tirones
UMBRAL = float(os.environ.get("UMBRAL", 40))  # ms de CPU del hilo que dibuja
sys.argv = ["cielo_vivo.py"]
ARBOL = os.environ.get("OUTER_ARBOL") or str(Path(__file__).resolve().parent.parent)
sys.path.insert(0, ARBOL + "/src")
import numpy as np  # noqa: E402,F401

import cielo_vivo as cv  # noqa: E402
import cielofisico as cf  # noqa: E402
import gpu  # noqa: E402
import tiempo as tiempo_  # noqa: E402
from gi.repository import Gdk, GLib, Graphene, Gsk, Gtk  # noqa: E402

MON = ["eDP-1", "HDMI-A-1"]
real = time.time
CICLO = cv.cl.g.SEGUNDOS_CICLO
T = (real() // CICLO + 1) * CICLO + 700
T0 = T
time.time = lambda: T
cf.EN_HILO = MODO != "fuga"
cv.estado_monitores = lambda: {m: (False, False) for m in MON}
cv.modo = lambda: "animado"
cv.ventanas_por_monitor = lambda: {m: [] for m in MON}
Gtk.init()
render = Gsk.VulkanRenderer.new()
render.realize_for_display(Gdk.Display.get_default())
ZONA = Graphene.Rect().init(0, 0, 1920, 1080)


class Falsa(cv.Capa):
    def get_width(self): return 1920  # noqa: E704
    def get_height(self): return 1080  # noqa: E704
    def queue_draw(self): self.sucia = True  # noqa: E704


def pinta(capa):
    if getattr(capa, "sucia", False):
        capa.sucia = False
        s = Gtk.Snapshot()
        capa._dibujar(s, capa.nodos)
        n = s.to_node()
        if n is not None:
            capa.ultima = render.render_texture(n, ZONA)


tiempo_.ESTADO.mkdir(parents=True, exist_ok=True)
tiempo_.PRUEBA.write_text(tmp)
v = cv.CieloVivo(None)
v.programar = lambda s: None
v.gestor.cumple_hoy = lambda t: []
v.leer_pruebas_mundo = lambda t: None
v.astro.revisar = lambda t: None
capas, lluvias = ({m: Falsa() for m in MON} for _ in range(2))
v.capa_lluvia, v.esconder_lluvia, v.rapido_vivo = lluvias.get, lambda: None, True
for m in MON:
    v.ventanas[m] = (None, capas[m], v.cielo_de(m)[1])
if MODO == "fuga":  # (los eventos al azar no dejan comparar un ciclo con otro)
    v.constelaciones_solas = lambda *a, **k: None
    for p in v.plan.values():
        p.actualizar = lambda *a, **k: []
hm, md = cuando.split()
mes, dia = map(int, md.split("-"))
hoy = dt.date.today()
fecha = dt.datetime(hoy.year + ((mes, dia) < (hoy.month, hoy.day)), mes, dia, *map(int, hm.split(":"))).timestamp()
v.prueba_hora, v.t_prueba_hora = fecha, T
PILAS, DENTRO, YO = [], [False], threading.get_ident()


def muestrear():
    """La pila del hilo que dibuja, cada 2 ms (cProfile, en 3.14, mezcla los demás hilos y frena)."""
    while True:
        if DENTRO[0]:
            f, p = sys._current_frames().get(YO), []
            while f is not None and f.f_code.co_name != "tic":
                p.append(f"{Path(f.f_code.co_filename).stem}.{f.f_code.co_name}")
                f = f.f_back
            PILAS.append(tuple(reversed(p)) or ("tic",))
        time.sleep(0.002)


if MODO == "tirones":
    sys.setswitchinterval(0.001)
    threading.Thread(target=muestrear, daemon=True).start()
libc = ctypes.CDLL("libc.so.6")
fin, n, sig, tirones, quien, primero = real() + SEG, 0, T, [], Counter(), None
while real() < fin:
    if MODO == "fuga":
        v.t_prueba_hora = T  # congelada
    PILAS.clear()
    DENTRO[0] = True
    a, w = time.thread_time(), time.perf_counter()
    v.tic()
    ms, ms_w = (time.thread_time() - a) * 1000, (time.perf_counter() - w) * 1000
    DENTRO[0] = False
    if MODO == "tirones" and ms > UMBRAL and real() > fin - SEG + CALIENTA:
        donde = Counter(" < ".join(p[:4][::-1]) for p in PILAS).most_common(3)
        quien[" < ".join(donde[0][0].split(" < ")[-2:]) if donde else "?"] += 1
        tirones.append((ms, ms_w, dt.datetime.fromtimestamp(v.hora_astro(T)).strftime("%H:%M:%S"), [f"{q} {k * 100 // max(1, len(PILAS))} %" for q, k in donde]))
    v.tic_rapido()
    for c in (*capas.values(), *lluvias.values()):
        pinta(c)
    while GLib.MainContext.default().iteration(False):
        pass
    if MODO == "tirones":
        time.sleep(max(0.004, 1 / 12 - (time.perf_counter() - w)))
    n += 1
    T += PASO
    if MODO == "fuga" and T >= sig:
        gc.collect()
        libc.malloc_trim(0)
        mo = cv.monton()
        G = gpu.puesta()
        ahora = (mo[0] + mo[2], len(gc.get_objects()), len(G.fijas), sum(z.creados for z in G.lienzos.values()))
        primero = primero or ahora
        print(f"  ciclo {round((T - T0) / CICLO)} · {n:5d} fotogramas · vivos {ahora[0]} MB (montón {mo[0]}, mmap {mo[2]}) · RSS {cv.rss_actual()} · "
              f"objetos {ahora[1]} · fijas {ahora[2]} · destinos {ahora[3]}", flush=True)
        sig += CICLO
if MODO == "tirones":
    print(f"{cuando} · {tmp}: {n} fotogramas · {len(tirones)} de más de {UMBRAL:.0f} ms de CPU")
    for q, k in quien.most_common(12):
        print(f"  ×{k}  {q}")
    for ms, w, h, p in sorted(tirones, reverse=True)[:8]:
        print(f"  {ms:4.0f} ms ({w:.0f} de reloj) a las {h}: {', '.join(p)}")
sys.stdout.flush()
os._exit(0)
