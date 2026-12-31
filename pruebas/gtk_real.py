#!/usr/bin/env python3
"""Lo que cuesta un fotograma entero, GTK incluido: el tic, apuntar los nodos (Capa._dibujar) y pintarlos con Vulkan (subir las
texturas nuevas), fuera de pantalla y a ritmo real. Por tramos de 3 s: qué parte se lleva la CPU mientras dura un evento.
  LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so XDG_STATE_HOME=<temporal> python3 pruebas/gtk_real.py [aniversario|EVENTO|+TEMPORADA|nada]
      [--despejado|--tormenta|--tiempo "B M A V D…"] [--noche] [--gl] [--perfil]"""
import cProfile
import datetime as dt
import pstats
import subprocess
import sys
import time
from pathlib import Path

args = sys.argv[1:]
sys.argv = ["cielo_vivo.py"]
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import cielo_vivo as cv  # noqa: E402
import tiempo as tiempo_  # noqa: E402
from gi.repository import Gdk, Graphene, Gsk, Gtk  # noqa: E402

QUE = next((a for a in args if not a.startswith("--")), "aniversario")
MON = ["eDP-1", "HDMI-A-1"]
cv.estado_monitores = lambda: {m: (False, False) for m in MON}
cv.modo = lambda: "animado"
cv.ventanas_por_monitor = lambda: {m: [] for m in MON}
Gtk.init()
render = (Gsk.GLRenderer if "--gl" in args else Gsk.VulkanRenderer).new()  # (--gl: GTK compone con OpenGL, como con GSK_RENDERER=gl)
render.realize_for_display(Gdk.Display.get_default())
ZONA = Graphene.Rect().init(0, 0, 1920, 1080)
T = {"tic": 0.0, "nodos": 0.0, "vulkan": 0.0, "rapida": 0.0}
N = {"tic": 0, "tex": 0, "MB": 0.0}


class Falsa(cv.Capa):
    def get_width(self): return 1920  # noqa: E704
    def get_height(self): return 1080  # noqa: E704
    def queue_draw(self): self.sucia = True  # noqa: E704


def pinta(capa):
    if not getattr(capa, "sucia", False):
        return
    capa.sucia = False
    a = time.thread_time()
    s = Gtk.Snapshot()
    capa._dibujar(s, capa.nodos)
    n = s.to_node()
    b = time.thread_time()
    if n is not None:
        capa.ultima = render.render_texture(n, ZONA)
    T["nodos"] += b - a
    T["vulkan"] += time.thread_time() - b
    if capa in lluvias.values():  # (de eso, lo de la capa de la lluvia)
        T["rapida"] += time.thread_time() - b


suma = cv.textura
def textura(arr):  # noqa: E302
    N["tex"] += 1
    N["MB"] += arr.shape[0] * arr.shape[1] * 4 / 1e6
    return suma(arr)
cv.textura = textura  # noqa: E305
franjas = cv.textura_franjas
v = cv.CieloVivo(None)
tiempo_.ESTADO.mkdir(parents=True, exist_ok=True)
tiempo_.PRUEBA.write_text(args[args.index("--tiempo") + 1] if "--tiempo" in args else "0 0 0 5 270" if "--despejado" in args else "95 90 40 35 250 lluvia=8 codigo=95 rachas=60" if "--tormenta" in args else "95 85 40 18 0 nieve=3 codigo=75 temp=-3")
paso = [0.1]
v.programar = lambda s: paso.__setitem__(0, max(s, 0.015))
v.gestor.cumple_hoy = lambda t: []
v.leer_pruebas_mundo = lambda t: None
v.constelaciones_solas = lambda *a, **k: None
capas, lluvias = {m: Falsa() for m in MON}, {m: Falsa() for m in MON}
v.capa_lluvia, v.esconder_lluvia, v.rapido_vivo = lluvias.get, lambda: None, True
for m in MON:
    _, real = v.cielo_de(m)
    v.ventanas[m] = (None, capas[m], real)
for p in v.plan.values():
    p.actualizar = lambda *a, **k: []
v.prueba_hora, v.t_prueba_hora = dt.datetime.combine(dt.date.today(), dt.time(23, 30) if "--noche" in args else dt.time(16, 22)).timestamp(), time.time()


def correr(seg, perfil=None):
    fin, sig, rap = time.time() + seg, time.time(), time.time()
    while time.time() < fin:
        ya = time.time()
        if ya >= sig:
            a = time.thread_time()
            if perfil:
                perfil.enable()
            v.tic()
            if perfil:
                perfil.disable()
            T["tic"] += time.thread_time() - a
            N["tic"] += 1
            sig = time.time() + paso[0]
        elif v.rapidos and ya >= rap:
            a = time.thread_time()
            v.tic_rapido()
            T["tic"] += time.thread_time() - a
            rap = ya + 1 / 30
        for c in (*capas.values(), *lluvias.values()):
            pinta(c)
        time.sleep(max(0.0005, min(sig, rap if v.rapidos else sig) - time.time()))


correr(30)
if QUE == "aniversario":
    (cv.ESTADO / "forzar_aniversario").touch()
elif QUE.startswith("+"):
    subprocess.run([str(Path(__file__).resolve().parent.parent / "bin" / "outer-evento"), "--temporada-evento", QUE[1:]], capture_output=True)
elif QUE != "nada":
    (cv.ESTADO / "forzar").write_text(QUE)
pr = cProfile.Profile() if "--perfil" in args else None
for i in range(5 if QUE == "nada" else 12):
    for d in (T, N):
        d.update({k: 0 for k in d})
    a = time.process_time()
    correr(3, pr)
    cpu = (time.process_time() - a) / 3 * 100
    print(f"{i * 3:3d}–{i * 3 + 3:<3d} s · CPU {cpu:4.0f} % · tic {T['tic'] / .03:3.0f} · nodos {T['nodos'] / .03:3.0f} · {'gl' if '--gl' in args else 'vulkan'} {T['vulkan'] / .03:3.0f} (la lluvia, {T['rapida'] / .03:.0f}) · "
          f"{N['tic'] / 3:4.1f} fps · {N['tex'] / max(1, N['tic']):4.1f} texturas nuevas/fotograma ({N['MB'] / 3:5.1f} MB/s) · "
          f"{len(capas['eDP-1'].nodos)}+{len(lluvias['eDP-1'].nodos)} nodos · {sum(len(n[6]) for n in capas['eDP-1'].nodos if len(n) > 6 and n[6])} franjas", flush=True)
if pr:
    pstats.Stats(pr).strip_dirs().sort_stats("tottime").print_stats(26)
    pstats.Stats(pr).strip_dirs().sort_stats("cumulative").print_stats(45)
    sys.stdout.flush()
import os  # noqa: E402
os._exit(0)
