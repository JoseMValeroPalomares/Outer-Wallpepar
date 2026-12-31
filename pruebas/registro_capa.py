#!/usr/bin/env python3
"""El aviso del registro con el GTK de verdad, fuera de pantalla (con OUTER_ARBOL=, el código de otro árbol).
  LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so XDG_STATE_HOME=<temporal> python3 pruebas/registro_capa.py mide
      lo que cuesta: la capa a su ritmo, 10 s sin aviso y 9 s con cada uno (CPU del proceso y fotogramas)
  … python3 pruebas/registro_capa.py fotos CARPETA
      la escena compuesta con cada aviso, con el reloj parado: noche, niebla y lluvia (para comparar dos árboles)"""
import os
import random
import sys
import time
from pathlib import Path

QUE, *RESTO = sys.argv[1:]
sys.argv = ["cielo_vivo.py"]
ARBOL = os.environ.get("OUTER_ARBOL") or str(Path(__file__).resolve().parent.parent)
sys.path.insert(0, ARBOL + "/src")
import datetime as dt  # noqa: E402

import numpy as np  # noqa: E402

import cielo_vivo as cv  # noqa: E402
import cielofisico as cf  # noqa: E402
import registro  # noqa: E402
import tiempo as tiempo_  # noqa: E402
from gi.repository import Gdk, GLib, Graphene, Gsk, Gtk  # noqa: E402

MON = ["eDP-1", "HDMI-A-1"]
cv.estado_monitores = lambda: {m: (False, False) for m in MON}
cv.modo = lambda: "animado"
cv.ventanas_por_monitor = lambda: {m: [] for m in MON}
cv.panel.pendientes = lambda *a, **k: []
Gtk.init()
render = Gsk.VulkanRenderer.new()
render.realize_for_display(Gdk.Display.get_default())
ZONA = Graphene.Rect().init(0, 0, 1920, 1080)
CASOS = {"noche": "10 0 10 6 250 temp=8", "niebla": "90 50 20 3 270 visib=250 codigo=45",
         "lluvia": "95 70 20 25 250 lluvia=4 precipitacion=4 visib=4000 codigo=63"}


class Falsa(cv.Capa):
    sucia, pintadas, ultima = False, 0, None

    def get_width(self): return 1920  # noqa: E704
    def get_height(self): return 1080  # noqa: E704

    def queue_draw(self):  # (como GTK: varias peticiones seguidas, una sola vez)
        if not self.sucia:
            self.sucia = True
            GLib.idle_add(self.pinta)

    def pinta(self):
        self.sucia = False
        s = Gtk.Snapshot()
        self.do_snapshot(s)
        n = s.to_node()
        if n is not None:
            self.ultima = render.render_texture(n, ZONA)
            self.pintadas += 1
        return False


def capa(tiempo):
    tiempo_.ESTADO.mkdir(parents=True, exist_ok=True)
    tiempo_.PRUEBA.write_text(tiempo)
    v = cv.CieloVivo(None)
    v.gestor.cumple_hoy = lambda t: []
    v.gestor.recordar_registro = lambda *a: None  # (solo los que se piden aquí)
    v.gestor.aviso = v.gestor.celebracion = lambda *a, **k: None
    v.leer_pruebas_mundo = lambda t: None
    v.constelaciones_solas = lambda *a, **k: None
    for m in MON:
        v.ventanas[m] = (None, Falsa(), v.cielo_de(m)[1])
    for p in v.plan.values():
        p.actualizar = lambda *a, **k: []
    lluvias = {m: Falsa() for m in MON}
    v.capa_lluvia, v.esconder_lluvia = lluvias.get, lambda: None
    v.prueba_hora = dt.datetime.combine(dt.date.today() + dt.timedelta(days=30), dt.time(20, 30)).timestamp()
    return v


def espera(s):
    bucle = GLib.MainLoop()
    GLib.timeout_add(int(s * 1000), bucle.quit)
    bucle.run()


if QUE == "mide":
    v = capa(CASOS["noche"])
    v.t_prueba_hora = time.time()
    tics, tic = [], v.tic
    v.tic = lambda: (tics.append(1), tic())[1]
    v.programar(0.1)
    espera(14)  # (el arranque)
    for nombre in (None, *registro.OPCIONES):
        antes, n, p = time.process_time(), len(tics), sum(w[1].pintadas for w in v.ventanas.values())
        if nombre:
            v.aviso_registro = (nombre, time.time(), True)
        espera(9)
        cpu = (time.process_time() - antes) / 9 * 100
        print(f"{nombre or 'sin aviso':12s} {cpu:5.1f} % de un núcleo · escena {(len(tics) - n) / 9:4.1f} fps · "
              f"pintadas por monitor {(sum(w[1].pintadas for w in v.ventanas.values()) - p) / 9 / len(MON):4.1f}/s", flush=True)
        espera(1)
else:
    CARPETA = Path(RESTO[0])
    CARPETA.mkdir(parents=True, exist_ok=True)
    cf.EN_HILO = False
    _rng = np.random.default_rng
    np.random.default_rng = lambda semilla=None: _rng(5 if semilla is None else semilla)
    random.seed(5)
    CICLO = cv.g.SEGUNDOS_CICLO
    T0 = (1830000000 // CICLO) * CICLO + 700
    T = T0
    time.time = lambda: T
    for caso, tiempo in CASOS.items():
        T = T0
        v = capa(tiempo)
        v.programar = lambda s: None
        v.t_prueba_hora = T
        for _ in range(12):  # (lo que va en otro hilo, hecho)
            v.tic()
            T += .5
            espera(.12)
        for nombre in registro.OPCIONES:
            v.registro_vivo = False
            v.aviso_registro = (nombre, T - 5, True)
            v.tic()
            espera(.3)
            for m, (_, c, _r) in v.ventanas.items():
                c.ultima.save_to_png(str(CARPETA / f"{caso}_{nombre}_{m}.png"))
        print(caso, flush=True)
sys.stdout.flush()
os._exit(0)
