#!/usr/bin/env python3
"""Las nubes como ahora (la escena entera) y por monitor a su resolución (nubes_reales.POR_MONITOR), lado a lado: cada
monitor, pintado por GTK (Vulkan) a tamaño real, con el fotograma de awww debajo. Y lo que cuestan en la gráfica.
  LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so XDG_STATE_HOME=<temporal> python3 pruebas/nubes_monitor.py SALIDA"""
import datetime as dt
import sys
import time
from pathlib import Path

ARGS = sys.argv[1:]
sal = Path(ARGS[0])
sal.mkdir(parents=True, exist_ok=True)
sys.argv = ["cielo_vivo.py"]
RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))
import cielo_vivo as cv  # noqa: E402
import cielofisico as cf  # noqa: E402
import generate as g  # noqa: E402
import gl  # noqa: E402
import gpu  # noqa: E402
import nubes_reales as nr  # noqa: E402
import numpy as np  # noqa: E402
import rutas  # noqa: E402
import tiempo as tiempo_  # noqa: E402
from gi.repository import Gdk, Graphene, Gsk, Gtk  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

cf.EN_HILO = False
MON = ["eDP-1", "HDMI-A-1"]
cv.estado_monitores = lambda: {m: (False, False) for m in MON}
cv.modo = lambda: "animado"
cv.ventanas_por_monitor = lambda: {m: [] for m in MON}
Gtk.init()
render = Gsk.VulkanRenderer.new()
render.realize_for_display(Gdk.Display.get_default())
reloj = time.time
tiempo_.ESTADO.mkdir(parents=True, exist_ok=True)
v = cv.CieloVivo(None)
v.programar = lambda s: None
v.gestor.cumple_hoy = lambda t: []
v.leer_pruebas_mundo = lambda t: None
v.constelaciones_solas = lambda *a, **k: None


class Falsa(cv.Capa):
    def get_width(self): return 1920  # noqa: E704
    def get_height(self): return 1080  # noqa: E704
    def queue_draw(self): pass  # noqa: E704


capas = {m: Falsa() for m in MON}
for m in MON:
    _, real = v.cielo_de(m)
    v.ventanas[m] = (None, capas[m], real)
for p in v.plan.values():
    p.actualizar = lambda *a, **k: []
CASOS = {"nubes sueltas · 12:30": ((12, 30), "45 30 20 15 260"), "atardecer · 17:55": ((17, 55), "35 40 45 12 260"),
         "cubierto · 10:00": ((10, 0), "95 80 30 15 260"), "noche con nubes · 23:30": ((23, 30), "45 30 20 15 260")}
F = ImageFont.truetype("/usr/share/fonts/TTF/JetBrainsMonoNerdFont-Regular.ttf", 22) if Path("/usr/share/fonts/TTF/JetBrainsMonoNerdFont-Regular.ttf").exists() else ImageFont.load_default(22)


def foto(mon, paso):
    s = Gtk.Snapshot()
    f = np.asarray(Image.open(next(q for q in (rutas.FRAMES / mon / f"paso_{paso:02d}.{e}" for e in ("png", "webp")) if q.exists())).convert("RGBA").resize((1920, 1080)))
    s.append_texture(cv.textura(np.ascontiguousarray(f)), Graphene.Rect().init(0, 0, 1920, 1080))
    capas[mon]._dibujar(s, capas[mon].nodos)
    tex = render.render_texture(s.to_node(), Graphene.Rect().init(0, 0, 1920, 1080))
    d = Gdk.TextureDownloader.new(tex)
    d.set_format(Gdk.MemoryFormat.R8G8B8A8_PREMULTIPLIED)
    datos, fila = d.download_bytes()
    return Image.fromarray(np.frombuffer(datos.get_data(), np.uint8).reshape(1080, fila // 4, 4)[:, :1920, :3].copy())


VIDEO = {"ahora": (False, 0.0), "nuevo": (True, 0.25)}  # --video: 12 s de nubes moviéndose, a 15 fps, a tamaño real
if "--video" in ARGS:
    CASOS = {"nubes sueltas · 12:30": CASOS["nubes sueltas · 12:30"]}
T = reloj() // g.SEGUNDOS_CICLO * g.SEGUNDOS_CICLO + 700
for i, (nombre, ((hh, mm), tiempo)) in enumerate(CASOS.items()):
    T += 5 * g.SEGUNDOS_CICLO
    tiempo_.PRUEBA.write_text(tiempo)
    if hasattr(v, "tiempo"):
        v.tiempo.t_prueba = -1e18
    v.prueba_hora, v.t_prueba_hora = dt.datetime.combine(dt.date.today() + dt.timedelta(days=2), dt.time(hh, mm)).timestamp(), T
    for k in range(4):  # que las nubes estén hechas y el fundido, acabado
        cv.time.time = lambda t=T + k: t
        v.tic()
        for mu in v.mundos.values():
            if mu.nubes_r.hilo is not None:
                mu.nubes_r.hilo.join()
            mu.nubes_r.t_fundido = 0.0
    cv.time.time = lambda t=T + 5: t
    paso = int(((T + 5) % g.SEGUNDOS_CICLO) // (g.SEGUNDOS_CICLO / g.PASOS))
    if "--video" in ARGS:
        for n, (por, px) in VIDEO.items():
            nr.POR_MONITOR, nr.PASO_MIN = por, px
            mu = next(iter(v.mundos.values())).nubes_r
            mu._t_alta.clear()
            guarda = (mu.Xoff, mu.Yoff, mu.fase, mu.t_ant)
            for k_ in [k_ for k_ in gpu.puesta().lienzos if k_[0] == "nubes"]:
                gpu.puesta().viejos.append(gpu.puesta().lienzos.pop(k_))
            (sal / n).mkdir(exist_ok=True)
            for j in range(180):
                cv.time.time = lambda t=T + 5 + j / 15: t
                v.tic()
                foto("HDMI-A-1", paso).crop((1000, 60, 1800, 660)).save(sal / n / f"{j:03d}.png")
            mu.Xoff, mu.Yoff, mu.fase, mu.t_ant = guarda
        break
    im = {}
    for modo in (False, True):
        nr.POR_MONITOR = modo
        for mu in v.mundos.values():
            mu.nubes_r._t_alta.clear()
        for k_ in [k_ for k_ in gpu.puesta().lienzos if k_[0] == "nubes"]:
            gpu.puesta().viejos.append(gpu.puesta().lienzos.pop(k_))
        v.tic()
        im[modo] = {m: foto(m, paso) for m in MON}
    for m in MON:
        a, b = (np.asarray(im[q][m]).astype(int) for q in (False, True))
        d = np.abs(a - b).max(-1)
        print(f"{nombre} · {m}: media {d.mean():.2f} niveles · máx {d.max()} · con más de 6: {(d > 6).mean() * 100:.2f} %", flush=True)
        n = f"{i + 1}_{m}"
        im[False][m].save(sal / f"{n}_antes.png")
        im[True][m].save(sal / f"{n}_ahora.png")
import os  # noqa: E402
sys.stdout.flush()
os._exit(0)
