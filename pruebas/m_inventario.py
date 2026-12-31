#!/usr/bin/env python3
"""(M) Inventario de la capa: texturas de GL (fijas y lienzos con sus destinos), matrices de numpy vivas, memoria del proceso y de la
gráfica, y CPU por función, con el GTK de verdad fuera de pantalla y a ritmo real, en la panorámica.
  LD_PRELOAD=… XDG_STATE_HOME=<temporal> python3 pruebas/m_inventario.py "HH:MM MM-DD" "tiempo" [segundos] [--perfil] [--matrices]"""
import cProfile
import datetime as dt
import gc
import os
import pstats
import sys
import time
from pathlib import Path

args = [a for a in sys.argv[1:] if not a.startswith("--")]
OPC = {a for a in sys.argv[1:] if a.startswith("--")}
cuando, tmp = args[:2]
SEG = float(args[2]) if len(args) > 2 else 15
sys.argv = ["cielo_vivo.py"]
SRC = os.environ.get("OUTER_ARBOL") or str(Path(__file__).resolve().parent.parent)
sys.path.insert(0, SRC + "/src")
import numpy as np  # noqa: E402

import cielo_vivo as cv  # noqa: E402
import gl  # noqa: E402
import gpu  # noqa: E402
import tiempo as tiempo_  # noqa: E402
from gi.repository import Gdk, Graphene, Gsk, Gtk  # noqa: E402

MON = ["eDP-1", "HDMI-A-1"]
RELOJ, AJUSTE = time.time, 0.0
AJUSTE = (float(os.environ.get("CICLO", 700)) - RELOJ()) % cv.cl.g.SEGUNDOS_CICLO  # (siempre en el mismo segundo de la vida de la estrella)
time.time = lambda: RELOJ() + AJUSTE
cv.estado_monitores = lambda: {m: (False, False) for m in MON}
cv.modo = lambda: "animado"
cv.ventanas_por_monitor = lambda: {m: [] for m in MON}
Gtk.init()
render = Gsk.VulkanRenderer.new()
render.realize_for_display(Gdk.Display.get_default())
ZONA = Graphene.Rect().init(0, 0, 1920, 1080)
T = {"tic": 0.0, "nodos": 0.0, "vulkan": 0.0}
tam_fija = {}
tx = gl.textura


def textura(arr, *a, **k):
    t = tx(arr, *a, **k)
    tam_fija[id(t)] = (np.shape(arr), np.asarray(arr).dtype.name, np.asarray(arr).nbytes / 1e6)
    return t


gl.textura = textura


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


def proc():
    d = {l_.split(":")[0]: int(l_.split()[1]) // 1024 for l_ in open("/proc/self/status") if l_.startswith(("VmRSS", "RssAnon", "VmHWM"))}
    c, ns = {}, {}
    for f in Path("/proc/self/fdinfo").iterdir():
        try:
            x = dict(l_.split(":", 1) for l_ in f.read_text().splitlines() if l_.startswith("drm-"))
        except (OSError, ValueError):
            continue
        if "drm-resident-system0" in x:
            i = x["drm-client-id"].strip()
            c[i] = int(x["drm-resident-system0"].split()[0]) / 1024
            ns[i] = int(x["drm-engine-render"].split()[0])
    return d, sum(c.values()), sum(ns.values())


v = cv.CieloVivo(None)
tiempo_.ESTADO.mkdir(parents=True, exist_ok=True)
tiempo_.PRUEBA.write_text(tmp)
paso = [0.1]
v.programar = lambda s: paso.__setitem__(0, max(s, 0.015))
v.gestor.cumple_hoy = lambda t: []
v.leer_pruebas_mundo = lambda t: None
v.constelaciones_solas = lambda *a, **k: None
capas = {m: Falsa() for m in MON}
lluvias = {m: Falsa() for m in MON}
v.capa_lluvia, v.esconder_lluvia, v.rapido_vivo = lluvias.get, lambda: None, True
for m in MON:
    _, real = v.cielo_de(m)
    v.ventanas[m] = (None, capas[m], real)
for p in v.plan.values():
    p.actualizar = lambda *a, **k: []
hm, md = cuando.split()
mes, dia = map(int, md.split("-"))
hh, mm = map(int, hm.split(":"))
hoy = dt.date.today()
an = hoy.year + (1 if (mes, dia) < (hoy.month, hoy.day) else 0)
v.prueba_hora, v.t_prueba_hora = dt.datetime(an, mes, dia, hh, mm).timestamp(), time.time()


def correr(seg, perfil=None):
    fin, sig, rap, n = time.time() + seg, time.time(), time.time(), 0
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
            n += 1
            sig = time.time() + paso[0]
        elif v.rapidos and ya >= rap:
            v.tic_rapido()
            rap = ya + 1 / 30
        for c in (*capas.values(), *lluvias.values()):
            pinta(c)
        time.sleep(max(0.0005, min(sig, rap if v.rapidos else sig) - time.time()))
    return n


correr(12)
pr = cProfile.Profile() if "--perfil" in OPC else None
for k in T:
    T[k] = 0.0
a, (_, _, g0) = time.process_time(), proc()
n = correr(SEG, pr)
cpu = (time.process_time() - a) / SEG * 100
mem, gmem, g1 = proc()
print(f"CASO {cuando} · {tmp}")
print(f"CPU {cpu:.1f} % de un núcleo · tic {T['tic'] / SEG * 100:.1f} · nodos {T['nodos'] / SEG * 100:.1f} · vulkan {T['vulkan'] / SEG * 100:.1f} · {n / SEG:.1f} fps · "
      f"GPU {(g1 - g0) / 1e7 / SEG:.1f} % · RSS {mem['VmRSS']} (propia {mem['RssAnon']}, pico {mem['VmHWM']}) MB · gráfica {gmem:.0f} MB")
G = gpu.puesta()
filas = [(tam_fija.get(id(t), (("?",), "?", 0.0)), k) for k, t in G.fijas.items()]
print(f"— fijas: {sum(f[0][2] for f in filas):.0f} MB")
for (sh, ty, mb), k in sorted(filas, key=lambda f: -f[0][2])[:26]:
    print(f"  {mb:6.1f} MB  {k[0] if isinstance(k, tuple) else k}  {sh} {ty}")
lz = [(k, z) for k, z in G.lienzos.items()]
print(f"— lienzos: {sum(z.w * z.h * 4 * z.creados for _, z in lz) / 1e6:.0f} MB (viejos: {sum(z.w * z.h * 4 * z.creados for z in G.viejos) / 1e6:.0f})")
for k, z in sorted(lz, key=lambda q: -q[1].w * q[1].h * q[1].creados)[:26]:
    print(f"  {z.w * z.h * 4 * z.creados / 1e6:6.1f} MB  {[x for x in k if not (isinstance(x, int) and x > 99999)] if isinstance(k, tuple) else k}  {z.w}×{z.h} ×{z.creados} · pintado {z.pintados}")
if "--matrices" in OPC:
    gc.collect()
    vistos, q = set(), []
    padres = {}
    for o in gc.get_objects():
        if isinstance(o, dict):
            it = o.items()
        elif isinstance(o, (list, tuple)):
            it = enumerate(o)
        elif hasattr(o, "__dict__") and not isinstance(o, type):
            try:
                it = [(f"{type(o).__name__}.{k}", x) for k, x in vars(o).items()]
            except TypeError:
                continue
        else:
            continue
        for k, x in list(it):
            if isinstance(x, np.ndarray):
                b = x
                while isinstance(b.base, np.ndarray):
                    b = b.base
                if b.nbytes > 200000:
                    padres.setdefault(id(b), (b, set()))[1].add(str(k)[:50])
    q = sorted(padres.values(), key=lambda p: -p[0].nbytes)
    print(f"— numpy: {sum(b.nbytes for b, _ in q) / 1e6:.0f} MB en {len(q)} matrices de más de 0,2 MB")
    for b, n_ in q[:45]:
        print(f"  {b.nbytes / 1e6:6.1f} MB {b.shape} {b.dtype} propia={b.flags.owndata} {type(b.base).__name__ if b.base is not None else ''} · {', '.join(sorted(n_))[:110]}")
if pr:
    pstats.Stats(pr).strip_dirs().sort_stats("tottime").print_stats(28)
    pstats.Stats(pr).strip_dirs().sort_stats("cumulative").print_stats(50)
sys.stdout.flush()
os._exit(0)
