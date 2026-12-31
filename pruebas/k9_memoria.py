#!/usr/bin/env python3
"""La letra sonando muchos minutos, con GTK de verdad (fuera de pantalla), para ver si crecen la memoria o la CPU.
Un reproductor simulado con una canción larga (versos con marcas de palabra) que vuelve a empezar; no abre Spotify ni la red.
  LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so XDG_STATE_HOME=<temporal> python3 pruebas/k9_memoria.py [MINUTOS] [--sin-letra] [--gl]
Cada 30 s: CPU del proceso, fps, memoria (RSS y montón de glibc) y texturas nuevas por fotograma."""
import ctypes
import datetime as dt
import sys
import time
from pathlib import Path

args = sys.argv[1:]
MIN = float(next((a for a in args if not a.startswith("--")), "6"))
sys.argv = ["cielo_vivo.py"]
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import cielo_vivo as cv  # noqa: E402
import avisos  # noqa: E402
import letras  # noqa: E402
import tiempo as tiempo_  # noqa: E402
from gi.repository import Gdk, Graphene, Gsk, Gtk  # noqa: E402

MON = ["eDP-1", "HDMI-A-1"]
cv.estado_monitores = lambda: {m: (False, False) for m in MON}
cv.modo = lambda: "animado"
cv.ventanas_por_monitor = lambda: {m: [] for m in MON}
cv.HYPRLOCK.vivo = lambda: False  # (con la pantalla bloqueada la letra se esconde: aquí no hay pantalla)
Gtk.init()
render = (Gsk.GLRenderer if "--gl" in args else Gsk.VulkanRenderer).new()
render.realize_for_display(Gdk.Display.get_default())
ZONA = Graphene.Rect().init(0, 0, 1920, 1080)
N = {"tic": 0, "tex": 0, "letra": 0}

PALABRAS = ("caminos de luz que vuelven sobre el agua y la noche se queda quieta entre las ramas del olivo mientras "
            "el fuego cuenta historias viejas a las estrellas que pasan despacio por encima del monte").split()


def cancion(n=70, dur=3.6):
    filas = []
    for i in range(n):
        t = i * dur
        trozo = [PALABRAS[(i * 7 + k) % len(PALABRAS)] for k in range(5 + i % 6)]
        paso = (dur - .4) / len(trozo)
        s = "".join(f"<{int((t + k * paso) // 60):02d}:{(t + k * paso) % 60:05.2f}>{p} " for k, p in enumerate(trozo))
        filas.append(f"[{int(t // 60):02d}:{t % 60:05.2f}]{s}")
    return "\n".join(filas), n * dur + 2


class Largo:
    def __init__(self):
        lrc, self.dur = cancion()
        self.letra = letras.Letra(lrc)
        self.t0 = letras.RELOJ()
        self.vuelta = -1

    def detener(self):
        pass

    def leer(self, ahora):
        vuelta, pos = divmod(max(0., ahora - self.t0), self.dur)
        if vuelta != self.vuelta:  # cada vuelta, «otra» canción (otra pista): como pasar de tema
            self.vuelta = vuelta
            self.pista = letras.Pista(f"Prueba {int(vuelta)}", "Nadie", "Ninguno", round(self.dur))
        return letras.Lectura(self.pista, pos, True, ahora), self.letra


class Falsa(cv.Capa):
    def get_width(self): return 1920  # noqa: E704
    def get_height(self): return 1080  # noqa: E704
    def queue_draw(self): self.sucia = True  # noqa: E704


def pinta(capa):
    if getattr(capa, "sucia", False):
        capa.sucia = False
        s = Gtk.Snapshot()
        capa._dibujar(s, capa.nodos)
        capa._dibujar(s, capa.versos)
        n = s.to_node()
        if n is not None:
            capa.ultima = render.render_texture(n, ZONA)


suma = cv.textura
def textura(arr):  # noqa: E302
    N["tex"] += 1
    return suma(arr)
cv.textura = textura  # noqa: E305

ajustes = avisos.config()
avisos.config = lambda: ajustes
ajustes.setdefault("letras", {}).update(activa="--sin-letra" not in args, ubicacion="alto")
v = cv.CieloVivo(None)
tiempo_.ESTADO.mkdir(parents=True, exist_ok=True)
tiempo_.PRUEBA.write_text("0 0 0 5 270")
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
v.prueba_hora, v.t_prueba_hora = dt.datetime.combine(dt.date.today(), dt.time(23, 30)).timestamp(), time.time()
letras.Lector = Largo  # la capa crea su lector al encender la letra: el simulado


class Mallinfo2(ctypes.Structure):
    _fields_ = [(n, ctypes.c_size_t) for n in ("arena", "ordblks", "smblks", "hblks", "hblkhd", "usmblks", "fsmblks",
                                               "uordblks", "fordblks", "keepcost")]


libc = ctypes.CDLL("libc.so.6")
libc.mallinfo2.restype = Mallinfo2


def rss():
    for linea in open("/proc/self/status"):
        if linea.startswith("VmRSS"):
            return int(linea.split()[1]) / 1024
    return 0


def gpu_mb():
    """La memoria de la GPU del proceso (i915: drm-resident-system0 de cada cliente DRM): el cgroup del servicio también la cuenta."""
    vistos, total = set(), 0
    for f in Path("/proc/self/fdinfo").iterdir():
        try:
            datos = dict(l.split(":", 1) for l in f.read_text().splitlines() if ":" in l)
        except OSError:
            continue
        cid = datos.get("drm-client-id")
        if cid and cid not in vistos and "drm-resident-system0" in datos:
            vistos.add(cid)
            v_, *u = datos["drm-resident-system0"].split()
            total += int(v_) / {"KiB": 1024, "MiB": 1}.get(u[0] if u else "", 2**20)
    return total


def correr(seg):
    """Como el bucle de GTK: el tic de la escena cuando toca y, mientras haya letra que mover, su tic a FPS_MAX."""
    fin, sig, let = time.time() + seg, time.time(), time.time()
    while time.time() < fin:
        if time.time() >= sig:
            v.tic()
            N["tic"] += 1
            sig = time.time() + paso[0]
        elif getattr(v, "letra_viva", False) and time.time() >= let:
            v.tic_letra()
            N["letra"] += 1
            let = time.time() + 1 / cv.FPS_MAX
        for c in capas.values():
            pinta(c)
        prox = min(sig, let) if getattr(v, "letra_viva", False) else sig
        time.sleep(max(0.0005, prox - time.time()))


correr(20)
print(f"letra {'apagada' if '--sin-letra' in args else 'encendida'} · {'gl' if '--gl' in args else 'vulkan'}", flush=True)
for i in range(int(MIN * 2)):
    N.update(tic=0, tex=0, letra=0)
    a = time.process_time()
    correr(30)
    cpu = (time.process_time() - a) / 30 * 100
    m = libc.mallinfo2()
    print(f"{(i + 1) * 30:4d} s · CPU {cpu:5.1f} % · {N['tic'] / 30:4.1f} fps (letra {N['letra'] / 30:4.1f}) · {N['tex'] / max(1, N['tic']):4.1f} tex/fot · "
          f"RSS {rss():6.0f} MB · montón {m.uordblks / 2**20:5.0f} en uso, {m.fordblks / 2**20:5.0f} libres, "
          f"{m.hblkhd / 2**20:4.0f} mmap · GPU {gpu_mb():5.0f} MB · nodos {len(capas['eDP-1'].nodos)}", flush=True)
import os  # noqa: E402
os._exit(0)
