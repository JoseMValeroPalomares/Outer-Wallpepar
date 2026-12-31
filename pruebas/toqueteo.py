#!/usr/bin/env python3
"""El menú toqueteado (2026-12-13): tormenta, otra fecha y un evento detrás de otro sin esperar, como lo hizo el usuario. La capa de
verdad a ritmo real, pintada por GTK (Vulkan) fuera de pantalla, con las órdenes en sus archivos, como las deja el menú.
  LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so XDG_STATE_HOME=<temporal> python3 pruebas/toqueteo.py SALIDA [--perfil] [--fotos] [--seg 75]
Dice cada 5 s la CPU, los fps y el fotograma más lento, y (--perfil) en qué se van los fotogramas de más de 80 ms."""
import cProfile
import io
import pstats
import subprocess
import sys
import time
from pathlib import Path

ARGS = sys.argv[1:]
SAL = Path(ARGS[0])
SAL.mkdir(parents=True, exist_ok=True)
SEG = float(ARGS[ARGS.index("--seg") + 1]) if "--seg" in ARGS else 75
sys.argv = ["cielo_vivo.py"]
RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))
import cielo_vivo as cv  # noqa: E402
import numpy as np  # noqa: E402
import rutas  # noqa: E402
from gi.repository import Gdk, Graphene, Gsk, Gtk  # noqa: E402
from PIL import Image  # noqa: E402

MON = ["eDP-1", "HDMI-A-1"]
cv.estado_monitores = lambda: {m: (False, False) for m in MON}
cv.modo = lambda: "animado"
cv.ventanas_por_monitor = lambda: {m: [] for m in MON}
Gtk.init()
render = Gsk.VulkanRenderer.new()
render.realize_for_display(Gdk.Display.get_default())
ZONA = Graphene.Rect().init(0, 0, 1920, 1080)


class Falsa(cv.Capa):
    sucia = False
    def get_width(self): return 1920  # noqa: E301, E704
    def get_height(self): return 1080  # noqa: E301, E704
    def queue_draw(self): self.sucia = True  # noqa: E301, E704


def orden(*a):
    subprocess.run([str(RAIZ / "bin" / "outer-evento"), *a], capture_output=True)


orden("--manual", "tiempo", "tormenta")
orden("--manual", "hora", "17:01")
orden("--manual", "fecha", "02-06")
v = cv.CieloVivo(None)
paso = [0.1]
v.programar = lambda s: paso.__setitem__(0, max(s, 0.015))
capas, lluvias = {m: Falsa() for m in MON}, {m: Falsa() for m in MON}
v.capa_lluvia, v.esconder_lluvia, v.rapido_vivo = lluvias.get, lambda: None, True
for m in MON:
    _, real = v.cielo_de(m)
    v.ventanas[m] = (None, capas[m], real)
GUION = [(12, ["bolido"]), (21, ["cometa"]), (25, ["--constelacion", "Cisne"]), (34, ["--aniversario"]), (38, ["--aniversario"]),
         (45, ["nave"]), (47, ["--nota-nueva"]), (49, ["--temporada-evento", "papa_noel"]), (60, ["--temporada-evento", "dragon"])]
FOTOS = (10, 23, 30, 42, 52, 58, 66, 72)


def foto(nombre):
    ims = []
    tc = time.time() % cv.g.SEGUNDOS_CICLO
    for m in MON:
        s = Gtk.Snapshot()
        f = next(q for q in (rutas.FRAMES / m / f"paso_{int(tc // (cv.g.SEGUNDOS_CICLO / cv.g.PASOS)):02d}.{e}" for e in ("png", "webp")) if q.exists())
        s.append_texture(Gdk.Texture.new_from_filename(str(f)) if f.suffix == ".png" else cv.textura(np.ascontiguousarray(np.asarray(Image.open(f).convert("RGBA")))), ZONA)
        for c in (capas[m], lluvias[m]):
            c._dibujar(s, c.nodos)
        d = Gdk.TextureDownloader.new(render.render_texture(s.to_node(), ZONA))
        d.set_format(Gdk.MemoryFormat.R8G8B8A8_PREMULTIPLIED)
        datos, fila = d.download_bytes()
        ims.append(np.frombuffer(datos.get_data(), np.uint8).reshape(1080, fila // 4, 4)[:, :1920, :3])
    Image.fromarray(np.concatenate(ims, 1).copy()).save(SAL / f"{nombre}.png")


ini = time.time()
sig = rap = ini
pend, fotos = list(GUION), list(FOTOS) if "--fotos" in ARGS else []
tramo, cpu0, n, peor, lentos, todos = ini, time.process_time(), 0, 0.0, 0, []
while time.time() - ini < SEG:
    ya = time.time()
    while pend and ya - ini >= pend[0][0]:
        orden(*pend.pop(0)[1])
    if ya >= sig:
        pr = cProfile.Profile() if "--perfil" in ARGS else None
        a = time.perf_counter()
        if pr:
            pr.enable()
        v.tic()
        if pr:
            pr.disable()
        d = time.perf_counter() - a
        sig, n, peor, lentos = time.time() + paso[0], n + 1, max(peor, d), lentos + (d > 0.08)
        if pr and (d > 0.08 or "--todo" in ARGS) and ya - ini > 14:
            todos.append((d, ya - ini, pr))
    elif v.rapidos and ya >= rap:
        v.tic_rapido()
        rap = ya + 1 / 30
    for c in (*capas.values(), *lluvias.values()):
        if c.sucia:
            c.sucia = False
            s = Gtk.Snapshot()
            c._dibujar(s, c.nodos)
            nodo = s.to_node()
            if nodo is not None:
                c.ultima = render.render_texture(nodo, ZONA)
    if fotos and ya - ini >= fotos[0]:
        foto(f"{fotos.pop(0):02d}s")
    if ya - tramo >= 5:
        viv = ",".join(e.nombre for p in v.plan.values() for e in cv.cl.activos_en(p.eventos, ya)) or "—"
        tem = ",".join(type(e).__name__ for mu in v.mundos.values() for e in mu.eventos_t.eventos) or "—"
        print(f"{ya - ini:4.0f} s · CPU {(time.process_time() - cpu0) / (ya - tramo) * 100:4.0f} % · {n / (ya - tramo):4.1f} fps · peor {peor * 1000:4.0f} ms · "
              f"{lentos} de más de 80 · {viv} · {tem}", flush=True)
        tramo, cpu0, n, peor, lentos = ya, time.process_time(), 0, 0.0, 0
    time.sleep(max(0.0005, min(sig, rap if v.rapidos else sig) - time.time()))
if todos:
    print(f"\n{len(todos)} fotogramas en el perfil (--todo: todos; si no, los de más de 80 ms) tras el arranque; los peores: " + ", ".join(f"{d * 1000:.0f} ms a los {t:.0f} s" for d, t, _ in sorted(todos, key=lambda x: -x[0])[:8]))
    st = pstats.Stats(todos[0][2])
    for _, _, p in todos[1:]:
        st.add(p)
        b = io.StringIO()
    st.stream = b
    st.strip_dirs().sort_stats("cumulative").print_callers("'read'|textura_luz|textura_en|\\(astype")
    print("\n".join(l_[:150] for l_ in b.getvalue().splitlines()[4:] if l_.strip()))
    for o, k in (("tottime", 26), ("cumulative", 45)):
        b = io.StringIO()
        st.stream = b
        st.strip_dirs().sort_stats(o).print_stats(k)
        print("\n".join(l_[:130] for l_ in b.getvalue().splitlines()[4:] if l_.strip()))
sys.stdout.flush()
import os  # noqa: E402
os._exit(0)
