#!/usr/bin/env python3
"""
Cielo vivo de «Párate a mirar»: una capa transparente (GTK4 + layer-shell, entre el fondo de awww y las
ventanas, sin recibir clics) que dibuja en vivo la estrella del ciclo, sus planetas, su actividad, los
eventos raros y lo que aparece al contemplar. Lo lanza el servicio cielo-vivo.

  cielo_vivo.py                     normal
  cielo_vivo.py --evento cometa     empieza con ese evento (para verlo sin esperar)
  outer-evento nave                  fuerza eventos en la capa que ya está en marcha (outer-evento -h)
  outer-evento --contemplar          prueba dormida → despierta → dormida
  outer-version normal|contemplativa cambia de versión sin reiniciar
  MODO=fijo|animado|auto            como rotar.sh: con batería se queda casi quieta y sin eventos

Contemplación: hypridle crea ~/.local/state/outer-wallpaper/quieto cuando llevas un rato sin tocar nada y lo
borra al volver. Desde ese momento el fondo despierta poco a poco; al volver, se duerme en unos segundos.
La capa se pausa en cada monitor con una ventana a pantalla completa (se puede quitar en Ajustes), con la sesión bloqueada o con la
pantalla apagada. La luz se suma de verdad: los píxeles premultiplicados con alfa 0 se añaden a lo de debajo.

Panel Maestro (panel.py, SOLO LECTURA): avisos de exámenes, entregas… y celebraciones al completar tareas
(avisos.py; ajustes en ajustes.toml; cumpleaños en fechas.toml con outer-fecha). Se relee al cambiar brain.db
(inotify) y cada minuto; si el panel falla, el fondo sigue sin avisos y lo apunta en panel.log.
  outer-evento --aviso examen "Examen de Física" 3      outer-evento --celebrar constelaciones
  outer-discreto on|off                                sin texto (solo al compartir pantalla, ya lo hace solo)
"""

import os
import sys
from copy import copy

if "libgtk4-layer-shell" not in os.environ.get("LD_PRELOAD", ""):  # tiene que cargarse antes que GTK
    os.environ["LD_PRELOAD"] = ("/usr/lib/libgtk4-layer-shell.so " + os.environ.get("LD_PRELOAD", "")).strip()
    os.execv(sys.executable, [sys.executable] + sys.argv)

def _malloc_sin_fragmentar():
    """Los bloques de más de 4 MB (los arrays grandes de numpy: capas a pantalla completa), siempre con mmap: se
    devuelven al sistema en cuanto se liberan. Sin esto, glibc sube solo su umbral hasta 32 MB tras liberar un bloque
    grande, los siguientes van al montón, que se fragmenta y no encoge: la capa pasaba de ~0,9 a 2,4–3,7 GB en unos
    minutos de día. Ni más bajo (128 KB: cada fotograma pide páginas nuevas al núcleo y se van ~11 % de CPU en fallos de
    página) ni más alto (16 MB: vuelve a crecer). Medido (4 min simulados a las 11:00): 4 MB → 700 MB y 1,6 s de
    sistema; 128 KB → 640 MB y 10,8 s; sin umbral fijo → 2 368 MB."""
    try:
        import ctypes
        libc = ctypes.CDLL("libc.so.6")
        libc.mallopt(-3, 4 * 1024 * 1024)  # M_MMAP_THRESHOLD (fijarlo apaga el ajuste dinámico)
        libc.mallopt(-8, 1)  # M_ARENA_MAX: un solo montón (cada hilo suelto abría el suyo y no lo devolvía)
    except (OSError, AttributeError):
        pass


_malloc_sin_fragmentar()


def _solo_integrada():
    """GTK pinta en la Intel (la única con salidas: eDP-1 y HDMI-A-1 cuelgan de ella), pero el cargador de Vulkan abre
    también el controlador de NVIDIA para listar dispositivos: /dev/nvidia0 abierto todo el día y ~100 MB de
    bibliotecas suyas en memoria. Solo los controladores de Mesa (Vulkan y, si GTK cae a GL, EGL). OUTER_GPU=todas
    lo deja como estaba."""
    if os.environ.get("OUTER_GPU") == "todas":
        return
    vk = "/usr/share/vulkan/icd.d/intel_icd.json"
    egl = "/usr/share/glvnd/egl_vendor.d/50_mesa.json"
    if os.path.exists(vk):
        os.environ.setdefault("VK_DRIVER_FILES", vk)
    if os.path.exists(egl):
        os.environ.setdefault("__EGL_VENDOR_LIBRARY_FILENAMES", egl)


_solo_integrada()

import faulthandler  # noqa: E402

faulthandler.enable()  # si algo falla dentro de una biblioteca (Mesa…), la línea de Python queda en el registro

import argparse  # noqa: E402
import json  # noqa: E402
import socket  # noqa: E402
import subprocess  # noqa: E402
import threading  # noqa: E402
import time  # noqa: E402
from pathlib import Path  # noqa: E402

import cairo  # noqa: E402
import gi  # noqa: E402
import numpy as np  # noqa: E402

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("Gsk", "4.0")
gi.require_version("Graphene", "1.0")
gi.require_version("Gtk4LayerShell", "1.0")
from gi.repository import Gdk, Gio, GLib, Graphene, Gsk, Gtk  # noqa: E402
from gi.repository import Gtk4LayerShell as LS  # noqa: E402

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import agujero  # noqa: E402
import ambiente  # noqa: E402
import astro  # noqa: E402
import cuidado  # noqa: E402
import efectos  # noqa: E402
import guinos  # noqa: E402
import manual  # noqa: E402
import mundo  # noqa: E402
import letras  # noqa: E402
import avisos  # noqa: E402
import cielofisico  # noqa: E402
import fauna  # noqa: E402  (L4: los animales)
import prado  # noqa: E402  (L5: sombras de nubes y hierba)
import persona  # noqa: E402  (L4: lo que hace quien vive en el campamento)
import fisica  # noqa: E402,F401  (eventos con física real: sustituyen a los de cielo.py)
import conocimiento  # noqa: E402
import registro  # noqa: E402
import cielo as cl  # noqa: E402
import generate as g  # noqa: E402
import gpu  # noqa: E402
import panel  # noqa: E402
import unicos  # noqa: E402

import rutas  # noqa: E402
import estilo  # noqa: E402

FRAMES = rutas.FRAMES  # OUTER_FRAMES=otra carpeta: probar fotogramas nuevos
ESTADO = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local" / "state")) / "outer-wallpaper"
FPS_REPOSO = float(os.environ.get("OUTER_FPS_REPOSO", 8))  # planetas en subpíxel, la estrella fundiendo instantáneas, el humo (cambia 8 veces por segundo)
FPS_LLAMAS = 12  # de día, las llamas de la hoguera las pone la capa: a su ritmo (el de awww)
FPS_MAX = 30
CUBIERTO = 0.9  # parte del monitor tapada para contar como cubierto (en mosaico, con huecos y Waybar: 0,95)
FPS_RAPIDO = 30  # la lluvia, la nieve y los rayos, en su propia capa mientras llueve o nieva (tic_rapido)
FPS_RAPIDO_CUBIERTO = 20  # lo mismo con ventanas encima: cae igual de deprisa (va con el reloj), con menos fotogramas (la
# escena, no: a 4 fps se veía a trompicones a través del terminal; el usuario, 2026-12-22)
RAPIDO = os.environ.get("OUTER_RAPIDO", "1") != "0"  # OUTER_RAPIDO=0: lo que cae con lo demás (todo a 15 fps)


def hora():
    return time.strftime("%H:%M:%S")


def con_bateria():
    hay = False
    for f in Path("/sys/class/power_supply").glob("*"):
        try:
            if (f / "type").read_text().strip() != "Mains":
                continue
            hay = True
            if (f / "online").read_text().strip() == "1":
                return False
        except OSError:
            pass
    return hay


def modo_elegido():
    m = os.environ.get("MODO", "auto")
    try:  # el menú (Modo → estático) deja «fijo» aquí; rotar.sh lo lee igual
        m = (ESTADO / "modo").read_text().strip() or m
    except OSError:
        pass
    return m


_CORRIENTE = [None, None]  # (con_bateria(), el hilo que lo lee): /sys pasa por el ACPI, que a veces tarda (b1)


def modo():
    """Animado o fijo. En automático, según lo último leído del cargador, que se vuelve a leer en otro hilo en cada llamada
    (cada 3 s): así un controlador lento no congela un fotograma."""
    m = modo_elegido()
    if m in ("animado", "fijo"):
        _CORRIENTE[0] = None  # (al volver a automático, se lee de nuevo)
        return m
    if _CORRIENTE[0] is None:
        _CORRIENTE[0] = con_bateria()
    elif _CORRIENTE[1] is None or not _CORRIENTE[1].is_alive():
        def leer():
            _CORRIENTE[0] = con_bateria()
        _CORRIENTE[1] = threading.Thread(target=leer, daemon=True)
        _CORRIENTE[1].start()
    return "fijo" if _CORRIENTE[0] else "animado"


def version():
    try:
        v = (ESTADO / "version").read_text().strip()
    except OSError:
        v = g.VERSION
    return v if v in ("normal", "contemplativa") else g.VERSION


def _socket_hypr(nombre=".socket.sock"):
    """El socket de Hyprland (.socket.sock: órdenes; .socket2.sock: eventos): el de esta sesión o, si no, el más nuevo."""
    base = Path(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")) / "hypr"
    sig = os.environ.get("HYPRLAND_INSTANCE_SIGNATURE")
    cands = [base / sig / nombre] if sig else []
    cands += sorted(base.glob(f"*/{nombre}"), key=lambda q: q.stat().st_mtime, reverse=True)
    return next((q for q in cands if q.exists()), None)


def hypr(*args):
    """Lo mismo que «hyprctl -j …», pero por el socket de Hyprland: sin lanzar procesos (cada fork de la capa, que
    ocupa cientos de MB, costaba ~60 ms de CPU)."""
    ruta = _socket_hypr()
    if ruta is not None:
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as so:
                so.settimeout(2)
                so.connect(str(ruta))
                so.sendall(("j/" + " ".join(args)).encode())
                partes = []
                while True:
                    b = so.recv(65536)
                    if not b:
                        break
                    partes.append(b)
            return json.loads(b"".join(partes) or b"[]")
        except (OSError, ValueError):
            pass
    try:
        return json.loads(subprocess.run(["hyprctl", "-j", *args], capture_output=True, text=True, timeout=3).stdout)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return []


class Proceso:
    """¿Hay un proceso con ese nombre? Mirando /proc (sin lanzar pidof). Recuerda cuál es y, si no está, los que ya ha
    descartado: en cada llamada solo abre los nuevos (a8). Un proceso recién lanzado aún puede cambiar de nombre (exec):
    se le mira unas cuantas veces; y cada 30 s, todos otra vez."""
    VECES, TODOS_S = 5, 30.0

    def __init__(self, nombre):
        self.nombre, self.pid = nombre, None
        self.vistos, self.t = {}, -1e9  # {pid: cuántas veces mirado}
        self.visto = None  # (cuándo, qué) de reciente()

    def _es(self, pid):
        try:
            with open(f"/proc/{pid}/comm") as f:
                return f.read().strip() == self.nombre
        except OSError:
            return False

    def reciente(self, s=0.5):
        """vivo(), como mucho cada s segundos: para quien pregunta en cada fotograma (recorrer /proc cuesta ~0,4 ms)."""
        ahora = time.monotonic()
        if self.visto is None or ahora - self.visto[0] >= s:
            self.visto = (ahora, self.vivo())
        return self.visto[1]

    def vivo(self):
        if self.pid is not None and self._es(self.pid):
            return True
        self.pid = None
        ahora = time.monotonic()
        if ahora - self.t > self.TODOS_S:
            self.vistos, self.t = {}, ahora
        vistos = {}
        for d in os.listdir("/proc"):
            if not d.isdigit():
                continue
            n = self.vistos.get(d, 0)
            if n < self.VECES:
                if self._es(d):
                    self.pid = d
                    return True
                n += 1
            vistos[d] = n
        self.vistos = vistos
        return False


HYPRLOCK = Proceso("hyprlock")
_MONITORES = [None]  # la última respuesta de «monitors» (estado_monitores), para quien la pida en el mismo tic


def estado_monitores():
    """{conector: (pausado, tiene_ventanas)}: pausado = pantalla apagada, sesión bloqueada o ventana a pantalla
    completa en el escritorio que se ve (menos con «Vivo a pantalla completa», en Ajustes: detrás de una ventana transparente se ve)."""
    bloqueada = HYPRLOCK.vivo()
    sigue = avisos.config().get("general", {}).get("pantalla_completa", False)
    espacios = {w.get("id"): w for w in hypr("workspaces")}
    out = {}
    _MONITORES[0] = mons = hypr("monitors")
    for m in mons:
        w = espacios.get(m.get("activeWorkspace", {}).get("id"), {})
        pausado = bloqueada or not m.get("dpmsStatus", True) or (bool(w.get("hasfullscreen")) and not sigue)
        out[m.get("name")] = (pausado, w.get("windows", 0) > 0)
    return out


def ventanas_por_monitor():
    """{conector: [(x, y, w, h)]} de las ventanas visibles en el escritorio activo de cada monitor (relativas a él)."""
    mons, _MONITORES[0] = _MONITORES[0], None  # (la que acaba de pedir estado_monitores, que va justo antes)
    if mons is None:
        mons = hypr("monitors")
    por_id = {m.get("id"): m for m in mons}
    # por nombre: en Hyprland 0.57 los especiales no traen «id», y los escondidos contaban como a la vista
    activos = {m.get(e, {}).get("name") for m in mons for e in ("activeWorkspace", "specialWorkspace")} - {None, ""}
    out = {m.get("name"): [] for m in mons}
    for cl_ in hypr("clients"):
        m = por_id.get(cl_.get("monitor"))
        if m is None or cl_.get("hidden") or cl_.get("workspace", {}).get("name") not in activos:
            continue
        (x, y), (w, h) = cl_.get("at", (0, 0)), cl_.get("size", (0, 0))
        out[m["name"]].append((x - m.get("x", 0), y - m.get("y", 0), w, h))
    return out


def cubierta(ventanas, ancho, alto, n=(32, 18)):
    """Parte (0…1) de un monitor que tapan sus ventanas, contada en una rejilla: las que se solapan no suman dos veces."""
    x, y = (np.arange(n[0]) + 0.5) * ancho / n[0], (np.arange(n[1]) + 0.5) * alto / n[1]
    tapa = np.zeros((n[1], n[0]), bool)
    for vx, vy, vw, vh in ventanas:
        tapa |= ((y >= vy) & (y < vy + vh))[:, None] & ((x >= vx) & (x < vx + vw))
    return float(tapa.mean())


def rss_actual():
    """MB de memoria que ocupa ahora la capa (VmRSS; ru_maxrss es el pico)."""
    try:
        with open("/proc/self/status") as f:
            return next(int(l_.split()[1]) // 1024 for l_ in f if l_.startswith("VmRSS"))
    except (OSError, StopIteration, ValueError):
        return None


def monton():
    """El montón de glibc (mallinfo2), en MB: (en uso, libre sin devolver, en mmap). Para saber si un pico de RSS es
    memoria de verdad o huecos que el montón no devuelve."""
    try:
        import ctypes

        class _Mi2(ctypes.Structure):
            _fields_ = [(n, ctypes.c_size_t) for n in ("arena", "ordblks", "smblks", "hblks", "hblkhd", "usmblks",
                                                       "fsmblks", "uordblks", "fordblks", "keepcost")]
        f = ctypes.CDLL("libc.so.6").mallinfo2
        f.restype = _Mi2
        m = f()
        return m.uordblks >> 20, m.fordblks >> 20, m.hblkhd >> 20
    except (OSError, AttributeError):
        return None


def solo_en():
    """El monitor elegido en «solo en un monitor» (outer-disposicion solo MONITOR), o None."""
    try:
        return (ESTADO / "solo").read_text().strip() or None
    except OSError:
        return None


def textura(arr):
    """Sprite (float, premultiplicado) → textura, con su tramado (cielo.TRAMA); los que ya están en 8 bits, tal cual."""
    if arr.dtype == np.uint8:
        h, w = arr.shape[:2]
        return Gdk.MemoryTexture.new(w, h, Gdk.MemoryFormat.R8G8B8A8_PREMULTIPLIED, GLib.Bytes.new(arr.tobytes()), w * 4)  # (bytes: un memoryview lo recorre de uno en uno)
    return textura_franjas(arr.shape[0], arr.shape[1], lambda a, b: arr[a:b])


def textura_franjas(h, w, franja):
    """La textura de una imagen que se da por franjas: franja(a, b) → sus filas a…b (RGBA float, premultiplicado). Así no
    hace falta tenerla entera en float32 (R4)."""
    u8 = bytearray(h * w * 4)
    cl.tramar(h, w, franja, np.frombuffer(u8, np.uint8).reshape(h, w, 4))
    return Gdk.MemoryTexture.new(w, h, Gdk.MemoryFormat.R8G8B8A8_PREMULTIPLIED, GLib.Bytes.new(u8), w * 4)


def textura_luz(mapa, color, por_x=None):
    """(textura, máximo) de mapa · color (· por_x en cada columna), como luz sumada: la intensidad, partida por su máximo."""
    col = np.asarray(color, np.float32)

    def trozo(a, b):
        rgb = np.asarray(mapa[a:b], np.float32) * col
        return rgb if por_x is None else rgb * por_x[None, :, None]
    h, w = mapa.shape[:2]
    m = max((float(trozo(a, min(h, a + 64)).max()) for a in range(0, h, 64)), default=0.0) or 1.0

    def franja(a, b):
        out = np.zeros((b - a, w, 4), np.float32)
        out[..., :3] = trozo(a, b) / m
        return out
    return textura_franjas(h, w, franja), m


class Capa(Gtk.Widget):
    def __init__(self):
        super().__init__()
        self.nodos = []
        self.versos = []  # (K9) la letra, encima de la escena: la cambia tic_letra, a su ritmo, sin rehacer la escena
        self.registro, self.corte = [], None  # el aviso del registro (tic_registro) y cuántos nodos de la escena van detrás de él
        self.escala = 1.0
        self.vista = (0.0, 0.0, 1.0)  # (x, y, zoom): dónde empieza este monitor en la escena y px de escena por px suyo
        self.dibujada = False
        self._escena, self._clave_escena = None, None

    def do_snapshot(self, snap):
        self.dibujada = True  # ya tiene superficie en el compositor (revisar_capas)
        if self.versos or self.registro or self._escena is not None:
            # (2026-12-20) la escena, como un nodo de GTK que se guarda: si solo cambia la letra (30 fps), no se recorren
            # otra vez sus cientos de nodos, y GTK solo repinta lo que cambia de verdad. Con el aviso del registro, en dos
            # partes: lo de detrás y lo de delante (la niebla, las hojas, las luces…)
            corte = len(self.nodos) if self.corte is None else self.corte
            clave = (id(self.nodos), corte, self.vista, self.escala, self.get_width(), self.get_height())
            if clave != self._clave_escena:
                self._escena = []
                for parte in (self.nodos[:corte], self.nodos[corte:]):
                    s = Gtk.Snapshot()
                    self._dibujar(s, parte)
                    self._escena.append(s.to_node())
                self._clave_escena = clave
                self._lista = self.nodos  # (que su id no lo reutilice otra lista mientras sirva de clave)
            detras, delante = self._escena
            if detras is not None:
                snap.append_node(detras)
            self._dibujar(snap, self.registro)
            if delante is not None:
                snap.append_node(delante)
            self._dibujar(snap, self.versos)
            if not self.versos and not self.registro:  # sin letra ni aviso, como siempre (sin guardar nada)
                self._escena = self._clave_escena = self._lista = None
            return
        self._dibujar(snap, self.nodos)

    def _dibujar(self, snap, nodos):
        """Los nodos, en píxeles de la escena; cada monitor ve su rectángulo (vista: en la panorámica física, con su
        zoom, para que todo mida lo mismo en milímetros en los dos)."""
        ox, oy, z = self.vista
        e = self.escala * z
        filtro = Gsk.ScalingFilter.LINEAR
        px = self.escala  # píxeles del monitor por unidad de GTK
        W, H = (self.get_width() or 1e6) * e, (self.get_height() or 1e6) * e  # este monitor, en px de la escena
        for nodo in nodos:
            tex, x, y, w, h, op = nodo[:6]
            x, y = x - ox, y - oy
            # (R5) lo transparente y lo que cae entero fuera de este monitor no se manda a GTK (en la panorámica, la mitad)
            if op <= 0:
                continue
            if not (len(nodo) > 7 and nodo[7]):  # (un mosaico se repite por todo el monitor)
                m = 2 + (max(max(abs(b_[2]), abs(b_[3])) for b_ in nodo[6]) if len(nodo) > 6 and nodo[6] else 0)  # (el viento)
                if x - m > W or x + w + m < 0 or y - 2 > H or y + h + 2 < 0:
                    continue
            r = Graphene.Rect().init(x / e, y / e, w / e, h / e)
            if op < 0.999:
                snap.push_opacity(op)
            bandas = nodo[6] if len(nodo) > 6 else None
            if len(nodo) > 7 and nodo[7]:  # un mosaico: GTK repite la tesela por todo el monitor
                snap.push_repeat(Graphene.Rect().init(0, 0, self.get_width() or 1e5, self.get_height() or 1e5), r)
                snap.append_scaled_texture(tex, filtro, r)
                snap.pop()
            elif not bandas:
                snap.append_scaled_texture(tex, filtro, r)
            else:  # lo que mueve el viento: cada franja con su cizallamiento (x' = x + a + b·y), sin texturas nuevas
                # (2026-12-13) los cortes, en píxeles enteros del monitor: a medio píxel dejaban una rayita oscura entre franja y franja. Y
                # append_texture, no append_scaled_texture: con esta, GTK pinta antes la textura entera aparte, por cada franja (el doble de
                # CPU, y más borroso). pruebas/franjas.py
                for ya, yb, da, db in bandas:
                    if ya - oy > H or yb - oy < 0:
                        continue
                    m = max(abs(da), abs(db)) + 2
                    ca, cb = round((ya - oy) / e * px) / px, round((yb - oy) / e * px) / px
                    if cb <= ca:
                        continue
                    snap.push_clip(Graphene.Rect().init((x - m) / e, ca, (w + 2 * m) / e, cb - ca))
                    snap.save()
                    b = (db - da) / (yb - ya)
                    snap.transform(Gsk.Transform.new().matrix(Graphene.Matrix().init_from_2d(
                        1, 0, b, 1, (da + b * (oy - ya)) / e, 0)))
                    snap.append_texture(tex, r)
                    snap.restore()
                    snap.pop()
            if op < 0.999:
                snap.pop()


class CieloVivo:
    def __init__(self, app, forzar=None, sin_eventos=False):
        self.app, self.forzar, self.sin_eventos = app, forzar, sin_eventos
        self.cielos = {}  # carpeta real → Cielo (los monitores iguales comparten)
        self.desplaz = {}  # conector → x de la escena donde empieza (panorámica; si no, 0)
        self.anchos = {}  # conector → ancho de su trozo de la escena (panorámica, de disposicion.json)
        self.vistas = {}  # conector → (x, y, zoom) de su rectángulo en la escena (Capa.vista; fase F)
        self.rects = {}  # conector → (x, y, zoom, ancho, alto en px suyos): la panorámica física
        self.ventanas = {}  # conector → (ventana, capa, carpeta real)
        self.plan = {}
        self.texturas = {}
        self.rapidos, self.rapido_vivo = {}, False  # lo que cae, a 30 fps en su propia capa (tic_rapido)
        self.lluvias = {}  # {monitor: (ventana, Capa)}: esa capa
        self.mon_gdk = {}  # {conector: Gdk.Monitor}
        self.colas = {}  # {monitor: nodos}: lo que va detrás de lo que cae (niebla, luces, extras), en esa capa
        self.tex_lluvia = {}
        self.caen, self.t_cae = {}, -1e9  # {monitor: nodos} de lo que cae, y cuándo se pintaron
        self.fin_aniversario = -1e9
        self.bytes_peq = 0  # lo que ocupan los arrays de tex_pequeñas
        self.tex_pequeñas = {}  # id → (textura, array): las pequeñas que van y vienen (memoria LRU)
        self.t_plan = self.t_mon = self.t_modo = self.t_capas = 0.0
        self.t_creada = {}  # conector → cuándo se creó su ventana (revisar_capas)
        self.monitores = {}
        self.modo, self.version = modo(), version()
        self.estatico = modo_elegido() == "fijo"  # elegido en el menú: ni los árboles se mueven (con batería, sí)
        self.nivel, self.t_ant = 0.0, time.time()
        self.ambiente, self.t_amb = ambiente.mezcla(), 0.0  # K5: lluvia, viento, grillos, búho, hoguera y melodía
        ESTADO.mkdir(parents=True, exist_ok=True)
        self.ruta_irrev = ESTADO / "irreversible.json"
        self.irrev = cl.cargar_estado(self.ruta_irrev)  # lo que ya no tiene vuelta atrás
        self.anyo, self.unicos = {}, {}
        self.t_prueba, self._marca_manual = 0.0, None  # (manual.marca: la hora y el clima del menú, al momento)
        (ESTADO / "quieto").unlink(missing_ok=True)  # de una sesión anterior
        # Panel Maestro (solo lectura) → avisos y celebraciones
        self.gestor = avisos.Gestor(ESTADO / "avisos.json")
        self.leyendo, self.otra_lectura, self.t_lectura, self.espera_lectura = False, False, 0.0, None
        self.monitores_bd = []
        self.compartiendo, self.cast, self.discreto_ant = False, False, None
        self.farolillos, self.tex_fuego = {}, {}
        self.aviso_registro = None  # (dibujo, inicio, prueba) compartido por los monitores
        self.registro_vivo = False  # tic_registro en marcha
        self.celebrar_registro = False
        self.cono, self.racha, self.version_cono = {}, {}, -1
        self.const_vivas = {}  # (K6.5) carpeta real → constelacion_viva.Vivas
        self.prueba_agujero = None
        # el mundo real: Sol, Luna, estaciones, música y batería
        self.astro = astro.Astro()
        self.mundos, self.t_astro, self.t_bat = {}, 0.0, 0.0
        self.sin_ver = {}  # escena → desde cuándo no tiene ventana
        self.t_lienzos = time.time()
        self.t_trim = time.time() - 270  # (la primera vez, a los 30 s de arrancar)
        self.bat_obj, self.enchufado_ant = None, None
        self.prueba_hora = self.prueba_estacion = self.prueba_bateria = None
        self.t_prueba_hora, self._prueba_hora_txt = 0.0, ""
        self.manual_hora = None  # manual_hora.json (manual.py)
        self.uso = cuidado.Uso(ESTADO / "uso.json", avisos.config().get("cuidado", {}))
        self.troncos, self.madrugada, self.prueba_uso, self.quieto = {}, 0.0, None, False
        self.cuanticos, self.tapados, self.senales = {}, {}, {}
        self.vent, self.cubierto = None, False  # (mirar_ventanas)
        self.fps_reloj = FPS_RAPIDO  # al que va ahora el reloj de lo que cae (reloj_rapido)
        cfg_m = avisos.config().get("mundo", {})
        self.musica = mundo.Musica(cfg_m) if cfg_m.get("musica", True) else None
        self.lector, self.versos = None, {}
        self.letra_ctx, self.tex_letra, self.letra_viva = {}, {}, False  # (K9) tic_letra: su escena, texturas y si corre

    def cielo_de(self, conector):
        """(Cielo, clave). En la panorámica (frames/<monitor> → pano/<monitor>) los monitores comparten una sola
        escena ancha, y cada uno la dibuja desplazada (self.desplaz)."""
        d = FRAMES / conector
        real = d.resolve()
        rects = []
        if (real.parent / "disposicion.json").exists():
            disp = json.loads((real.parent / "disposicion.json").read_text())
            real = real.parent
            rects = list(disp.get("rect", {}).values())
            self.desplaz[conector] = x0 = disp["monitores"].get(conector, 0)
            if conector in disp.get("rect", {}):  # la panorámica física: su rectángulo, con su zoom
                rx, ry, z, w, h = disp["rect"][conector]
                self.rects[conector] = (rx, ry, z, w, h)
                self.vistas[conector] = (rx, ry, z)
                self.anchos[conector] = w * z
            else:
                bordes = sorted(set(disp["monitores"].values()) | {disp["ancho"]})
                self.anchos[conector] = next((b for b in bordes if b > x0), disp["ancho"]) - x0  # su trozo de la escena
                self.vistas[conector] = (float(x0), 0.0, 1.0)
                self.rects.pop(conector, None)
        else:
            self.desplaz[conector] = 0
            self.vistas[conector] = (0.0, 0.0, 1.0)
            self.rects.pop(conector, None)
        if not (real / "cielo.npz").exists():
            return None
        if real not in self.cielos:
            with np.load(real / "cielo.npz") as d:  # los mapas grandes que van a la GPU (o casi nunca se usan), sin leer:
                tarde = {k for k in d.files if k.startswith(("dia_", "via_")) or k in ("luz_cielo", "luz_fuego", "ocultos")}  # al pedirlos
                datos = cl.proyectados(real / "cielo.npz", d, ("visible", "visible_fondo"))
                datos.update({k: (v.item() if v.ndim == 0 else v) for k, v in ((k, d[k]) for k in d.files if k not in tarde and k not in datos)})
            c = cl.Cielo(datos)
            c.rects = rects  # (fase G) lo que ve cada monitor en la panorámica física: escena.a_la_vista
            c._npz = real / "cielo.npz"  # (para soltar mapas de la RAM y leerlos otra vez si hace falta)
            try:  # (K6.1) unos fotogramas de antes, con su supernova y su nebulosa: la capa no pinta las suyas
                ciclo = json.loads((rutas.FRAMES / "ciclo.json").read_text())
                c.vida.activa = int(ciclo.get("supernova", -1)) < 0
            except (OSError, ValueError):
                pass
            c._sueltos = set(tarde)  # (__getattr__ los lee del archivo la primera vez que alguien los pide)
            if estilo.SIERRA:
                import sierra
                sierra.montar(c)
            self.cielos[real] = c
            self.plan[real] = cl.Planificador(c, ESTADO / "eventos.json")
            guardar = lambda: cl.guardar_estado(self.ruta_irrev, self.irrev)  # noqa: E731
            self.anyo[real] = cl.EstrellaDelAnyo(c, self.irrev, guardar)
            self.unicos[real] = unicos.Unicos(c, self.irrev, guardar)
            cfg_an = avisos.config().get("agujero_negro", {})
            if cfg_an.get("activa", True):  # el agujero negro: crece con el tiempo real (estado irreversible)
                c.agujero = agujero.Agujero(c, cfg_an, self.irrev, guardar, real)
        return self.cielos[real], real

    def montar(self, *_):
        mons = Gdk.Display.get_default().get_monitors()
        vistos = set()
        for i in range(mons.get_n_items()):
            m = mons.get_item(i)
            con = m.get_connector()
            solo = solo_en()
            if solo and con != solo:  # «solo en un monitor»: en los demás, nada nuestro
                continue
            vistos.add(con)
            if con in self.ventanas:
                continue
            r = self.cielo_de(con)
            if not r:
                continue
            win = Gtk.Window(application=self.app)
            LS.init_for_window(win)
            LS.set_layer(win, LS.Layer.BOTTOM)
            LS.set_namespace(win, "cielo-vivo")
            for b in (LS.Edge.TOP, LS.Edge.BOTTOM, LS.Edge.LEFT, LS.Edge.RIGHT):
                LS.set_anchor(win, b, True)
            LS.set_exclusive_zone(win, -1)
            LS.set_keyboard_mode(win, LS.KeyboardMode.NONE)
            LS.set_monitor(win, m)
            capa = Capa()
            capa.escala = m.get_scale()
            win.set_child(capa)
            win.present()
            win.get_surface().set_input_region(cairo.Region())  # los clics pasan de largo
            self.ventanas[con] = (win, capa, r[1])
            self.mon_gdk[con] = m  # (la capa de lluvia va al mismo monitor)
            self.t_creada[con] = time.time()
            print(f"capa en {con}", flush=True)
        for con in list(self.ventanas):
            if con not in vistos:
                self.quitar_ventana(con)

    def quitar_ventana(self, con):
        """La capa de un monitor (y la de su lluvia, si la hay)."""
        self.ventanas.pop(con)[0].destroy()
        if con in self.lluvias:
            self.lluvias.pop(con)[0].destroy()

    SOLTAR_ESCENA = 120.0  # s sin ninguna ventana (se desconectó su monitor): se suelta

    def soltar_escenas(self, t):
        """La escena de un monitor que ya no está (si tenía la suya y hay otra a la vista): fuera de la memoria y de la GPU,
        y sus eventos dejan de planificarse. Si el monitor vuelve, se carga otra vez."""
        en_uso = {real for _, _, real in self.ventanas.values()}
        self.sin_ver = {real: self.sin_ver.get(real, t) for real in self.cielos if real not in en_uso} if en_uso else {}
        for real, desde in list(self.sin_ver.items()):
            if t - desde < self.SOLTAR_ESCENA:
                continue
            self.soltar_escena(real)
            print(f"{hora()} escena sin monitor, fuera de la memoria: {real.name}", flush=True)

    def soltar_escena(self, real):
        """Esa escena, fuera de la memoria y de la GPU."""
        mu = self.mundos.get(real)
        piezas = [self.cielos[real], mu, *(vars(mu).values() if mu is not None else ())]
        if mu is not None:
            if mu.laguna is not None:
                mu.laguna.soltar_gpu()
            mu.nubes_r.soltar_gpu()
            piezas += vars(mu.clima).values()  # (la lluvia, la niebla y el polvo: sus lienzos llevan su id)
        ids = {id(o) for o in piezas}
        for d in list(vars(self).values()):  # todo lo que se guarda por escena
            if isinstance(d, dict):
                d.pop(real, None)
        if gpu.puesta() is not None:
            gpu.puesta().olvidar(ids)

    def revisar_capas(self):
        """Al encender, Hyprland puede poner la superficie de un monitor que aún no está listo en otro (pasó con la
        panorámica: las dos capas en eDP-1, la del HDMI con su mitad de la escena encima, y el HDMI sin capa, de
        noche). Si según Hyprland a un monitor le falta su capa, se rehace esa ventana. Solo las que ya han dibujado y
        con su monitor encendido y sin pausa (con la pantalla apagada GTK no dibuja y Hyprland no las lista)."""
        if time.time() < getattr(self, "t_revisar_otra", 0):
            return
        capas = hypr("layers")
        if not isinstance(capas, dict) or not capas:
            return
        cuenta = {mon: sum(l_.get("namespace") == "cielo-vivo" for ls in v.get("levels", {}).values() for l_ in ls)
                  for mon, v in capas.items()}
        ahora = time.time()
        mal = [con for con, (win, capa, _) in self.ventanas.items()
               if con in cuenta and cuenta[con] == 0 and getattr(capa, "dibujada", False)
               and not self.monitores.get(con, (False, False))[0] and ahora - self.t_creada.get(con, 0) > 5]
        if not mal:
            self.intentos_capas = 0
            return
        self.intentos_capas = getattr(self, "intentos_capas", 0) + 1
        self.t_revisar_otra = ahora + min(300, 10 * 2 ** max(0, self.intentos_capas - 2))  # si no se arregla, más despacio
        for con in mal:
            print(f"{hora()} la capa de {con} no está en su monitor; la rehago", flush=True)
            self.quitar_ventana(con)
        self.montar()

    def arrancar(self):
        css = Gtk.CssProvider()
        css.load_from_string("window { background: transparent; }")
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), css, 800)
        self.montar()
        Gdk.Display.get_default().get_monitors().connect("items-changed", lambda *a: GLib.idle_add(self.montar))
        if self.forzar:
            for p in self.plan.values():
                print(f"{hora()} forzado: {p.empezar(self.forzar, time.time()).describir()}", flush=True)
                break
        print(f"versión {self.version}", flush=True)
        self.vigilar_panel()
        self.escuchar_hyprland()
        self.programar(0.1)

    # ─── Panel Maestro, solo lectura ───
    def vigilar_panel(self):
        """inotify sobre brain.db y su WAL: al cambiar, se relee a los 2 s (y, por si acaso, cada minuto)."""
        bd = panel.ruta_bd()
        for f in (bd, bd.with_name(bd.name + "-wal")):
            try:
                m = Gio.File.new_for_path(str(f)).monitor_file(Gio.FileMonitorFlags.NONE, None)
                m.connect("changed", lambda *a: self.pedir_lectura(2.0))
                self.monitores_bd.append(m)
            except GLib.Error as e:
                panel.log(f"no puedo vigilar {f}: {e.message}; leo cada minuto")
        self.pedir_lectura(1.0)

    def pedir_lectura(self, s):
        if self.espera_lectura is None:
            self.espera_lectura = GLib.timeout_add(int(s * 1000), self.leer_panel)

    def leer_panel(self):
        self.espera_lectura = None
        if self.leyendo:
            self.otra_lectura = True
            return False
        self.leyendo, self.t_lectura = True, time.time()
        desde = self.gestor.ultimo_id

        def hilo():
            try:
                res = avisos.Gestor.leer(desde)
            except Exception as e:  # nunca debe tumbar el fondo
                panel.log(f"error leyendo Panel Maestro: {e!r}")
                res = None
            GLib.idle_add(self.panel_leido, res)
        threading.Thread(target=hilo, daemon=True).start()
        return False

    def panel_leido(self, res):
        self.leyendo = False
        if not res:
            self.gestor.registro = (None, None)
        else:
            antes = self.gestor.registro_sabido
            for c_ in self.gestor.leido(time.time(), *res):
                print(f"{hora()} completada: {c_['texto'][:60]}", flush=True)
            nuevas = self.gestor.notas_nuevas[:5]
            if nuevas:
                print(f"{hora()} notas nuevas: {len(self.gestor.notas_nuevas)} (destello)", flush=True)
            for real, k in self.cono.items():
                if self.gestor.notas is not None:
                    k.actualizar(self.gestor.notas, self.gestor.enlaces)
                for i, id_ in enumerate(nuevas):
                    k.destello(time.time() + i * 1.5, id_)
            fecha, escrito = self.gestor.registro
            if escrito and antes == (fecha, False) and avisos.config().get("nubes", {}).get("celebrar", True):
                ultimo = self.gestor.mostrados.get("registro", 0)
                self.celebrar_registro = time.strftime("%Y-%m-%d", time.localtime(ultimo)) == fecha.isoformat()
        if self.otra_lectura:
            self.otra_lectura = False
            self.pedir_lectura(0.5)
        return False

    # ─── modo discreto: a mano (outer-discreto) o solo al compartir pantalla ───
    def escuchar_hyprland(self):
        def hilo():
            while True:
                ruta = _socket_hypr(".socket2.sock")
                if ruta:
                    try:
                        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as so:
                            so.connect(str(ruta))
                            for linea in so.makefile(encoding="utf-8", errors="replace"):
                                if linea.startswith("screencast>>"):
                                    activo = linea.split(">>", 1)[1].split(",")[0].strip() == "1"
                                    GLib.idle_add(self.al_compartir, activo)
                    except OSError:
                        pass
                GLib.idle_add(self.al_compartir, False)
                time.sleep(10)
        threading.Thread(target=hilo, daemon=True).start()

    def al_compartir(self, activo):
        """Una captura (grim) también emite «screencast», pero dura una fracción de segundo: el modo discreto
        solo entra si sigue compartiendo 1,5 s después. Al dejar de compartir, sale enseguida. La letra se queda (así lo
        pidió el usuario, 2026-12-22): solo la quitan el modo discreto puesto a mano y el bloqueo."""
        self.cast = activo
        if activo and not self.compartiendo:
            GLib.timeout_add(1500, self.confirmar_compartir)
            return False
        if not activo and self.compartiendo:
            self.compartiendo = False
            print(f"{hora()} ya no compartes pantalla", flush=True)
        return False

    def confirmar_compartir(self):
        activo = self.cast
        if activo != self.compartiendo:
            self.compartiendo = activo
            print(f"{hora()} {'compartiendo pantalla: modo discreto' if activo else 'ya no compartes pantalla'}", flush=True)
        return False

    def discreto(self):
        return bool(self.compartiendo or self.discreto_a_mano())

    def discreto_a_mano(self):
        return bool((ESTADO / "discreto").exists() or avisos.config().get("general", {}).get("discreto", False))

    def ocultar_letra(self):
        """Retirar también de las superficies pausadas, sin esperar al próximo fotograma."""
        for _, capa, _ in self.ventanas.values():
            if getattr(capa, "versos", None):
                capa.versos = []
                capa.queue_draw()
        for texto in self.versos.values():
            texto.borrar()
        self.letra_ctx, self.tex_letra = {}, {}
        if self.lector is not None:
            self.lector.detener()
            self.lector = None

    def actualizar_registro(self, t, discreto):
        prueba = cl.tomar_orden(ESTADO / "forzar_registro")
        if prueba in registro.OPCIONES:
            self.aviso_registro = ("diario" if discreto else prueba, t, True)
        if self.aviso_registro:
            nombre, inicio, forzado = self.aviso_registro
            if (t - inicio >= registro.DURACION or t < inicio or (discreto and nombre == "luciernagas")
                    or (not forzado and (self.gestor.registro[1] or not avisos.registro_activo()))):  # (None, una lectura fallida: sigue)
                self.aviso_registro = None
            else:
                return
        # Al volver de una pausa o al cambiar de hora, esperar la lectura nueva de Panel Maestro.
        if self.cubierto or self.leyendo or self.espera_lectura is not None or not 0 <= t - self.t_lectura <= 60:
            return
        nombre = self.gestor.recordar_registro(t, discreto)
        if nombre:
            self.aviso_registro = (nombre, t, False)
            print(f"{hora()} recordatorio del registro: {nombre}", flush=True)

    def avisos_y_celebraciones(self, t, nivel, discreto):
        if discreto and not self.discreto_ant:  # lo que ya estaba en pantalla con texto, fuera
            for p in self.plan.values():
                p.eventos = [e for e in p.eventos if not getattr(e, "tiene_texto", False)]
        self.discreto_ant = discreto
        if t - self.t_lectura > 60 or time.localtime(self.t_lectura).tm_hour != time.localtime(t).tm_hour:
            self.pedir_lectura(0.1)
        ocupado = any(isinstance(e, (avisos.Fuegos, avisos.Dirigible, avisos.FugazNombre)) or e.nombre in avisos.CELEBRACIONES
                      for p in self.plan.values() for e in p.eventos)
        recs = []
        self.actualizar_registro(t, discreto)
        if self.celebrar_registro:
            self.celebrar_registro = False
            recs.append(("celebración", *avisos.receta_celebracion_pequena(self.gestor)))
        cel = self.gestor.celebracion(t, discreto, ocupado)
        if cel:
            recs.append(("celebración", *cel))
            for p in self.plan.values():  # una hoguera avivada nueva sustituye a la anterior
                p.eventos = [e for e in p.eventos if e.nombre != "avivar"]
        elif not (cl.FIN_ESTRELLA - 15 < t % g.SEGUNDOS_CICLO):  # nada que distraiga de la supernova
            av = self.gestor.aviso(t, nivel, discreto, ocupado)
            if av:
                recs.append(("aviso", *av))
        if (ESTADO / "prueba_nota").exists():  # outer-evento --nota-nueva
            (ESTADO / "prueba_nota").unlink(missing_ok=True)
            for k in self.cono.values():
                if k.pos:
                    k.destello(t, list(k.pos)[int(np.random.default_rng().integers(len(k.pos)))])
            print(f"{hora()} prueba: destello de una nota", flush=True)
        orden = cl.tomar_orden(ESTADO / "forzar_aviso")
        if orden is not None:
            for linea in filter(None, orden.splitlines()):  # una orden por línea (outer-evento las añade)
                try:
                    rec = avisos.receta_forzada(json.loads(linea), discreto)
                    if rec:
                        recs.append(("forzado", *rec))
                except (ValueError, TypeError, KeyError) as e:
                    print(f"{hora()} orden de prueba ilegible: {e}", flush=True)
        semilla = int(t)
        for tipo, rec, desc in recs:
            for real, c in self.cielos.items():
                try:
                    self.plan[real].eventos += rec(c, np.random.default_rng(semilla), t)
                except Exception as e:  # una animación rota no tumba el fondo
                    panel.log(f"error creando {tipo} «{desc}»: {e!r}")
            print(f"{hora()} {tipo}: {desc}", flush=True)

    def programar(self, s):
        GLib.timeout_add(max(15, int(s * 1000)), self.tic_seguro)

    def refrescar_config(self):
        """Los interruptores del menú (ajustes.json) y ajustes.toml, sin reiniciar: cada pieza guardó al crearse el
        diccionario de su sección; si la configuración cambia, a quien tenga el viejo se le da el nuevo (siempre de
        noche, tiempo real, halo, árboles vivos, umbral de nieve…)."""
        cfg = avisos.config()
        viejo = getattr(self, "_cfg_visto", None)
        self._cfg_visto = cfg
        if viejo is None or viejo is cfg:
            return
        cambios = {id(viejo.get(sec)): cfg.get(sec, {}) for sec in ("mundo", "tiempo") if viejo.get(sec) is not None}
        if not cambios:
            return
        piezas = list(self.mundos.values()) + [getattr(self, "tiempo", None)]
        for mu in self.mundos.values():
            piezas += [v for v in vars(mu).values() if hasattr(v, "cfg")]
            piezas += [v for v in vars(mu.clima).values() if hasattr(v, "cfg")] if hasattr(mu, "clima") else []
        n = 0
        for pieza in piezas:
            if pieza is None:
                continue
            for atr in ("cfg", "cfg_tiempo"):
                nuevo = cambios.get(id(getattr(pieza, atr, None)))
                if nuevo is not None:
                    setattr(pieza, atr, nuevo)
                    n += 1
        print(f"{hora()} configuración cambiada: la aplico ({n} piezas)", flush=True)

    def tic_seguro(self):
        """Un error en un fotograma no puede dejar la capa parada para siempre: se apunta (una vez por error) y se
        sigue al cabo de un segundo."""
        try:
            return self.tic()
        except Exception as e:
            import traceback
            firma = f"{type(e).__name__}: {e}"
            vistos = self.__dict__.setdefault("errores_vistos", set())
            if firma not in vistos:
                if len(vistos) >= 100:  # un error con números que cambian no llena la memoria (ni el journal sin fin)
                    vistos.clear()
                vistos.add(firma)
                print(f"{hora()} error en un fotograma (sigo): {firma}\n{traceback.format_exc()}", flush=True)
            self.programar(1.0)
            return False

    def nivel_contemplacion(self, t):
        """0 = dormida (lo discreto de siempre) … 1 = despierta. Sube despacio desde que hypridle avisa y baja en
        unos segundos al volver a tocar algo."""
        dt, self.t_ant = t - self.t_ant, t
        c = g.CONTEMPLACION
        objetivo = 0.0
        self.cont_inicio = None  # (K6.2) cuándo empezó esta contemplación (None: no se contempla)
        if self.version == "contemplativa":
            try:
                self.cont_inicio = (ESTADO / "quieto").stat().st_mtime
                objetivo = cl.ss(0, c["despertar_s"], t - self.cont_inicio)
            except OSError:
                objetivo = 0.0
        if objetivo >= self.nivel:
            self.nivel = objetivo
        else:
            self.nivel = max(objetivo, self.nivel - dt / c["dormir_s"])
        return self.nivel

    def sonido_ambiente(self, t, puede, contemplando=False):
        """Lluvia, viento, grillos y búho según el tiempo real (ambiente.py): solo con el sonido activado y
        contemplacion.sonido_ambiente, y mientras el fondo se ve; al contemplar, la hoguera y la melodía (con el
        sonido activado). Si no, se calla con un fundido."""
        cfg_c = avisos.config().get("contemplacion", {})
        obj = {}
        if puede and cfg_c.get("sonido_ambiente", True) and self.mundos and getattr(self, "tiempo", None) is not None:
            mu = next(iter(self.mundos.values()))
            obj = ambiente.objetivo(self.tiempo.ahora(t), mu.clima.estado, getattr(mu, "sa", None), time.localtime(t).tm_mon, t)
        if puede and contemplando:
            obj["hoguera"], obj["_melodia"] = 0.9, 1.0
            ret = max((c.vida.retumbar(t) for c in self.cielos.values()), default=0.0)
            if ret > 0.01:  # (K6.1) la gigante que se hincha: un retumbar grave y lejano que crece
                obj["retumbar"] = ret
        self.ambiente.volumen = float(cfg_c.get("volumen", g.CONTEMPLACION["volumen"]))
        if obj or self.ambiente.suena():
            self.ambiente.pedir(obj, self.ambiente.volumen)

    def tic(self):
        t = time.time()
        gpu.VEZ[0] += 1
        marcas = [("inicio", time.perf_counter())]  # para saber qué parte se lleva el tiempo de un fotograma lento
        if t - self.t_capas > 10:
            self.t_capas = t
            self.revisar_capas()
            self.soltar_escenas(t)
        if t - self.t_mon > 2:
            self.t_mon, self.monitores = t, estado_monitores()
            self.mirar_ventanas()
            self.objeto_cuantico()
            marcas.append(("monitores", time.perf_counter()))
        if t - getattr(self, "t_cfg", 0) > 1:
            self.t_cfg = t
            self.refrescar_config()
        if t - self.t_modo > 3:
            self.t_modo, self.modo, nueva = t, modo(), version()
            self.estatico = modo_elegido() == "fijo"
            if nueva != self.version:
                print(f"{hora()} versión {nueva}", flush=True)
                self.version = nueva
        activos = {con: v for con, v in self.ventanas.items() if not self.monitores.get(con, (False, False))[0]}
        nivel = self.nivel_contemplacion(t)
        sonido = avisos.config().get("contemplacion", {}).get("sonido", g.CONTEMPLACION["sonido"])
        if t - self.t_amb > 1:
            self.t_amb = t
            self.sonido_ambiente(t, bool(sonido and activos), nivel > 0.5)
        if self.musica is not None:
            self.musica.pausada = not activos  # sin nadie mirando, ni se escucha el audio ni se pregunta a D-Bus
        cfg_l = avisos.config().get("letras", {})
        instante = letras.RELOJ()
        dato, letra = None, None
        if not activos or not cfg_l.get("activa", False) or self.discreto_a_mano() or HYPRLOCK.reciente():
            if self.lector is not None:
                self.ocultar_letra()
        else:
            if self.lector is None:
                self.lector = letras.Lector()
            self.lector.automatica = bool(cfg_l.get("automatica", False))  # (K9 bis) buscarla sin preguntar
            dato, letra = self.lector.leer(instante)
        if not activos:  # nadie lo ve: ni se calcula ni se dibuja
            if t - getattr(self, "t_estado", 0) > 30:  # pero el menú sigue sabiendo cómo está
                self.escribir_estado(t)
            self.programar(1.0)
            return False
        forzado = cl.tomar_orden(ESTADO / "forzar")
        if forzado is not None:
            nombres = forzado.split()  # uno o varios; «todos» = todos a la vez
            if "todos" in nombres:
                nombres = list(cl.EVENTOS)
            for nombre in nombres:
                nombre, _, cual = nombre.partition("=")  # (K6.5) «constelacion=Osa_Mayor»: esa
                if nombre == "constelacion":
                    self.forzar_constelacion(t, cual.replace("_", " ") or None)
                    continue
                if nombre in cl.EVENTOS:
                    # ya hay uno lanzado a mano en marcha: otra pulsación no pone otro encima (cada uno cuesta lo suyo)
                    if any(getattr(e, "forzado", False) and e.nombre == nombre and t <= e.fin() for p in self.plan.values() for e in p.eventos):
                        print(f"{hora()} forzado: {nombre} ya está en marcha", flush=True)
                        continue
                    for p in self.plan.values():
                        ev = p.empezar(nombre, t)
                        # lanzado a mano (menú, outer-evento): se ve también de día (los que salen solos, como de verdad:
                        # de día la luz del cielo tapa lo nocturno)
                        ev.nocturno = 0.0
                        ev.forzado = True
                        print(f"{hora()} forzado: {ev.describir()}", flush=True)
                        break
        animado = self.modo == "animado"
        marca = manual.marca()
        if t - self.t_prueba > 3 or marca != self._marca_manual:
            if marca != self._marca_manual and getattr(self, "tiempo", None) is not None:
                self.tiempo.t_prueba = 0.0  # (el clima, también ya)
            self._marca_manual = marca
            self.t_prueba = t
            self.leer_prueba_anyo()
            self.leer_prueba_agujero()
            self.leer_pruebas_mundo(t)
            self.cuidar_claro(t)
        if t - self.t_bat > 20 or (self.prueba_bateria is not None and t - self.t_bat > 3):
            self.t_bat = t
            self.leer_bateria(t)
            marcas.append(("batería", time.perf_counter()))
        if t - getattr(self, "t_estado", 0) > 30:  # para el menú: consumo y si Panel Maestro se lee bien
            self.escribir_estado(t)
        if t - self.t_trim > 30:  # devolver al sistema la memoria de los picos pasajeros (1 ms; el montón guardaba ~100 MB libres)
            self.t_trim = t
            try:
                import ctypes
                antes_t = rss_actual()
                ctypes.CDLL("libc.so.6").malloc_trim(0)
                despues_t = rss_actual()
                if antes_t and despues_t and antes_t - despues_t > 100:  # solo si devolvió mucho (no llenar el journal)
                    mo = monton()
                    print(f"{hora()} memoria devuelta: {antes_t} → {despues_t} MB"
                          + (f" · montón {mo[0]} MB en uso, {mo[1]} libres, {mo[2]} en mmap" if mo else ""), flush=True)
            except (OSError, AttributeError):
                pass
        if t - self.t_astro > 600:  # la caché astronómica: recargar y, si caduca, rehacerla aparte
            self.t_astro = t
            self.astro.revisar(t)
            self.astro.cargar()
            caducar_pruebas()
        if t - getattr(self, "t_fecha", 0) > 3:  # outer-evento --fecha: probar el calendario sin esperar (en ~3 s)
            self.t_fecha = t
            try:
                f = (ESTADO / "prueba_fecha").read_text().strip() or None
            except OSError:
                f = None
            if f is None and self.prueba_hora is None:  # la fecha de la hora manual, si la lleva
                f = manual.fecha_calendario(self.manual_hora, t)
            if f != cl.FECHA_FORZADA:
                print(f"{hora()} fecha del calendario: {f or 'la de hoy'}", flush=True)
                cl.FECHA_FORZADA = f
        if t - self.t_plan >= 1:
            self.t_plan = t
            for real in self.cielos:
                if self.anyo[real].quizas_explotar(t, nivel, True):
                    print(f"{hora()} la estrella del año ha explotado", flush=True)
                if self.unicos[real].actualizar(t, nivel):
                    print(f"{hora()} algo irrepetible está pasando", flush=True)
            if animado and not self.sin_eventos:
                self.avisos_y_celebraciones(t, nivel, self.discreto())
            self.cuidarme(t, animado)
            if animado and not self.sin_eventos and avisos.config().get("guinos", {}).get("aniversarios", True):
                self.aniversario(t, nivel)
            mult = cl.multiplicador(self.version, nivel)
            for p in self.plan.values():
                for ev in p.actualizar(t, permitir=animado and not self.sin_eventos, multiplicador=mult, nivel=nivel):
                    print(f"{hora()} {ev.describir()}", flush=True)
            self.constelaciones_solas(t, animado and not self.sin_eventos)
        marcas.append(("cada segundo", time.perf_counter()))
        fps = FPS_REPOSO if animado else 0.2
        nuevas = {}
        rapidos = {}  # {real: (mundo, tiempo)}: los que tienen lluvia o nieve (tic_rapido)
        for real, c in self.cielos.items():
            if not any(r == real for _, _, r in activos.values()):
                continue
            vivos = cl.activos_en(self.plan[real].eventos, t)
            for ev in vivos:
                fps = max(fps, min(FPS_MAX, ev.fps))
            mu0 = self.mundos.get(real)
            f_dia = mu0.f_dia if mu0 else 0.0
            atenuar = 1 - 0.82 * f_dia  # de día, la estrella del ciclo y sus planetas, tenues (como la Luna)
            if any(getattr(e, "forzado", False) and e.en_la_estrella for e in vivos):
                atenuar = max(atenuar, 0.75)  # una protuberancia o llamarada lanzada a mano: que se vea también de día
            noche = 1 - f_dia
            self.plan[real].sol_alt = getattr(mu0, "sa", -40.0) if mu0 else -40.0
            if mu0 is not None:  # (J4) qué eventos pegan con el tiempo que hace
                self.plan[real].tiempo = mu0.tiempo_eventos()
                self.gestor.evitar = avisos.celebraciones_que_no(self.plan[real].tiempo, self.plan[real].sol_alt)
            oscuro = cielofisico.a_oscuro(f_dia)  # lo oculto: de día, más oscuro que el cielo
            fondo = max(0.05, mu0.cielo.brillo * f_dia + 0.03 * (1 - f_dia)) if mu0 else 0.05
            sprites = c.sprites(t, vivos, cada_estrella=1.0 if animado else 0, cada_planeta=2.0 if animado else 0,
                                atenuar=atenuar, noche=noche, oscuro=oscuro, fondo=fondo, dia=f_dia)
            if real not in self.mundos:
                self.mundos[real] = mundo.Mundo(c, self.astro, avisos.config().get("mundo", {}), real)
            mu = self.mundos[real]
            ta = self.hora_astro(t)
            if mu.lumbre:
                # La estación manual también cambia la vegetación, sin mover el Sol ni el calendario.
                mu.doy_prueba = None
                if self.prueba_estacion is not None and mu.cfg.get("prado_estacional", True):
                    from prado_anual import DIAS_MUESTRA
                    mu.doy_prueba = DIAS_MUESTRA[self.prueba_estacion]
            if not hasattr(self, "tiempo"):
                import tiempo as tiempo_
                self.tiempo = tiempo_.Tiempo(avisos.config().get("tiempo", {}), self.astro_lugar())
            tiempo_ahora = self.tiempo.ahora(t)
            lejanos, velo = mu.fondo(ta, nivel, tiempo_ahora)
            ag = getattr(c, "agujero", None)
            agu = []
            if ag is not None:
                ag.prueba_años = self.prueba_agujero
                agu = ag.sprites(t)
            # lo más lejano (Vía Láctea y agujero negro), lo que cambia lo pintado por awww (la hoguera que baja),
            # el velo del día encima de todo eso, y después todo lo demás
            fuego_bajo = 0.55 * self.madrugada if avisos.config().get("cuidado", {}).get("fuego_madrugada", True) else 0.0
            obj_fuego = max(self.bat_obj or 0.0, fuego_bajo) if (self.bat_obj is not None or fuego_bajo) else None
            fondo_real = mu.cielo_real(ta, tiempo_ahora, t)
            luces_ev = []
            for e in vivos:  # la luz de lo nocturno (la aurora), de día, apagada como ellos
                apaga = getattr(e, "nocturno", 0.0) * (1 - noche)
                luces_ev += [(l_[0], l_[1], l_[2] * (1 - apaga)) + tuple(l_[3:]) for l_ in e.luces(t)] if apaga > 0.01 else e.luces(t)
            luces_ev += mu.luces_temporada(t)
            nubes_luz = mu.nubes_encendidas(t, luces_ev)  # (J1) los destellos encienden las nubes de alrededor
            luces_ev = [cl.luz_de_evento(c, l_, f_dia) for l_ in luces_ev]  # (J1: tras las nubes; de día, casi nada)
            luces_todas = luces_ev + mu.luces(ta, t) + c.vida.luces(t)  # (K6.1: el rojo de la gigante, el destello)
            # los árboles y la hamaca (viento.py): delante del cielo, las nubes y el halo; detrás del humo y lo demás
            tc = t % g.SEGUNDOS_CICLO
            paso = int(tc // (g.SEGUNDOS_CICLO / g.PASOS))
            if t - getattr(self, "t_brasas", 0) > 2:
                self.t_brasas, self.en_brasas = t, (ESTADO / "brasas").exists()
            mu.persona.actualizar(t, ta, self.plan[real].tiempo, self.madrugada, mu.cfg.get("persona", True),
                                  self.estatico or not animado, persona.forzada(vivos))
            mu.vivos.vaciar(not mu.persona.en_hamaca())
            self.plan[real].fauna = mu.cfg.get("fauna", True)
            c.sin_visita = mu.persona.que == "cocina" and mu.persona.viaje is None  # (están en el mismo sitio)
            arboles = mu.arboles(t, tiempo_ahora, luces_todas, paso, brasas=self.en_brasas, fuego_bajo=obj_fuego or 0.0,
                                quietos=self.estatico)
            if mu.vivos.moviendo():
                fps = max(fps, 8)
            if animado and mu.llamas.ok and mu.fuego_dia() >= 0.02:  # (como LlamasDia.sprites)
                fps = max(fps, FPS_LLAMAS)
            sprites = lejanos + agu + mu.bajo_velo(t, obj_fuego) + velo + mu.paisaje(ta, t) + sprites + fondo_real + nubes_luz
            sprites = sprites + mu.prado.sprites(t, mu, tiempo_ahora, mu.cfg.get("sombras_nubes", True), mu.cfg.get("hierba_viento", True),
                                                 self.estatico or not animado) + mu.polvo(t)  # (L5)
            if mu.prado.mueve:
                fps = max(fps, prado.FPS)
            if mu.laguna is not None:  # (L3) el agua refleja todo lo de antes; delante, los árboles y lo demás
                sprites = sprites + mu.laguna.sprites(t, ta, mu, sprites, luces_ev, self.estatico or not animado)
            if mu.lumbre:
                sprites += mu.prado.silvestre(mu)
                camino = mu.prado.camino(mu)
                if mu.prado.sendero is not None:
                    sprites += mu.flora_loma(ta)
                sprites += camino
            niebla = mu.clima_delante(t, tiempo_ahora, hojas=False, partes=("niebla",))
            if niebla and estilo.meteo(mu.cfg):
                # El banco principal se queda en el valle. La misma textura, más tenue,
                # envuelve los árboles, la tienda y las figuras que quedan por delante.
                fondo_niebla = [copy(s) for s in niebla]
                niebla = [copy(s) for s in niebla]
                for lejano, cercano in zip(fondo_niebla, niebla):
                    lejano.opacidad *= .9
                    cercano.opacidad *= .26
                sprites += fondo_niebla
            sprites = sprites + arboles + mu.humo_vivo(t, tiempo_ahora)
            fps = max(fps, self.unicos[real].fps())
            marcas.append(("cielo y fondo", time.perf_counter()))
            ini = getattr(self, "cont_inicio", None)
            fijos, extras = c.contemplacion(t, nivel, None if ini is None else t - ini, ini, noche)
            ms_ = getattr(c, "_mensajes", None)  # (K6.2) las luciérnagas que escriben, y las estrellas al encenderse
            if ms_ is not None and animado:
                fps = max(fps, 20 if getattr(ms_[1], "animando", False) else 6 if getattr(ms_[0], "animando", False) else 0)
            if mu.vivos:  # la cabeza y los brazos de quien está en la hamaca, con ella
                fijos[0].bandas = mu.vivos.bandas("hamaca", fijos[0].y, fijos[0].y + fijos[0].arr.shape[0])
                gente = mu.persona.sprites(t, mu.luz_figuras, getattr(c, "brindando", 0.0))  # (L4)
                if gente:
                    fijos = fijos[1:] + gente
                    fps = max(fps, mu.persona.fps() if animado else 0)
                fijos = fijos + fauna.sprites(vivos, t, mu.luz_figuras)
            fijos = self.anyo[real].sprites(t) + fijos + self.unicos[real].sprites(t)
            if real not in self.cono:  # constelación del conocimiento y piedras de la racha
                cfg = avisos.config()
                self.cono[real] = conocimiento.Conocimiento(c, cfg.get("conocimiento", {}))
                self.racha[real] = conocimiento.Racha(c, cfg.get("racha", {}))
                self.version_cono = -1  # (que los reciba también esta escena, aunque otra ya los tenga)
            if self.version_cono != self.gestor.version_datos:
                self.version_cono = self.gestor.version_datos
                for r_ in self.cono:
                    if self.gestor.notas is not None:
                        self.cono[r_].actualizar(self.gestor.notas, self.gestor.enlaces)
                    if self.gestor.dias is not None:
                        self.racha[r_].actualizar(self.gestor.dias, t)
            est = self.prueba_estacion if self.prueba_estacion is not None else self.astro.estacion(ta)
            pulso = self.musica.pulso(t) if self.musica else 0.0
            if pulso > 0:
                fps = max(fps, 15)
            delante = (mu.delante(t, nivel, est, pulso) + mu.decoracion(ta, t, est, any(e.grande for e in vivos), nivel)
                       + mu.cartel.sprites(mu, ta, avisos.config().get("rutina", {}))
                       + mu.cerca() + mu.efectos_delante(ta, mu.brillos_eventos(t, vivos, noche)))
            self.plan[real].bloqueo = mu.eventos_t.hay_grande(t)  # una animación grande de temporada: nada grande a la vez
            fps = max(fps, mu.eventos_t.fps(t))
            if real not in self.troncos:
                self.troncos[real] = cuidado.Tronco(c)
            minutos = self.prueba_uso if self.prueba_uso is not None else self.uso.minutos(t)
            invita = minutos >= avisos.config().get("cuidado", {}).get("pausa_tras_min", 90) and not self.quieto
            delante = self.troncos[real].sprites(t, invita) + delante
            cfg_g = avisos.config().get("guinos", {})
            if cfg_g.get("cuantico", True):
                if real not in self.cuanticos:
                    self.cuanticos[real] = guinos.Cuantico(c, cfg_g, ESTADO / "cuantico.json")
                delante = self.cuanticos[real].sprites(t) + delante
            if cfg_g.get("senal", True) and animado:
                if real not in self.senales:
                    self.senales[real] = guinos.Senal(c, cfg_g)
                delante = delante + self.senales[real].sprites(t)
            cono = self.cono[real].sprites(t, nivel)
            if oscuro > 0:  # la constelación del conocimiento: de día, más oscura que el cielo (su gemelo)
                cono = [s_ for s_ in cono if s_ is not self.cono[real].spr] if oscuro >= 1 else cono
                spr = self.cono[real].spr
                if spr is not None:
                    if getattr(self, "_cono_osc", {}).get(real, (None,))[0] is not spr.arr:
                        self.__dict__.setdefault("_cono_osc", {})[real] = (spr.arr, cielofisico.gemelo_oscuro(spr.arr / np.float32(0.3)))
                    if oscuro < 1:
                        spr.opacidad *= 1 - oscuro
                    cono = cono + [cl.Sprite(spr.x, spr.y, self._cono_osc[real][1], spr.escala, min(1.0, oscuro * 0.3 / fondo))]
            fijos = cono + fijos + self.racha[real].sprites(t) + delante
            if self.cono[real].hay_destellos():
                fps = max(fps, 15)
            corte = len(sprites) + len(fijos)  # aquí va el aviso del registro (tic_registro): delante de esto y detrás de lo demás
            i_cola = None
            if mu.clima.fps() and RAPIDO:  # llueve, nieva o hay tormenta: lo que cae, en su capa a 30 fps (tic_rapido)
                if animado:  # (con batería no cae nada: esa capa no está y lo demás se queda en esta)
                    rapidos[real] = (mu, tiempo_ahora)
                    i_cola = len(sprites) + len(fijos)  # de aquí al final, a la capa de encima (detrás de lo que cae)
                if mu.clima.estado.get("tormenta"):  # el fogonazo sobre el paisaje (luces) sigue a 15 fps
                    fps = max(fps, mu.clima.fps())
            else:  # (OUTER_RAPIDO=0: como antes, todo aquí y a 15 fps)
                fijos = fijos + mu.clima_delante(t, tiempo_ahora, hojas=False, partes=("cae",))
                fps = max(fps, mu.clima.fps())
            fijos = fijos + niebla + (mu.hojas_viento(t) if tiempo_ahora is not None else [])
            if self.gestor.cumple_hoy(t):  # farolillos encendidos junto a la hoguera todo el día
                if real not in self.farolillos:
                    self.farolillos[real] = avisos.Farolillos(c)
                fijos = fijos + self.farolillos[real].sprites(t)
            fijos = fijos + c.encima  # (K6.1) el instante en que la supernova deslumbra: encima de todo
            marcas.append(("primer plano", time.perf_counter()))
            nodos = [self.nodo(s, nuevas) for s in sprites + fijos]
            marcas.append(("texturas", time.perf_counter()))
            luces = []
            mu.luz.soltar_punto()
            for ranura, luz in enumerate(luces_todas):
                # lo que no llega a un cuarto de nivel (un evento detrás de las nubes), nada: antes iba por el camino de
                # numpy más caro, 190 ms por un destello que no se ve
                if luz[0] in ("cielo", "evento") and luz[2] <= 0.001:
                    continue
                if luz[0] in ("cielo", "evento") and gpu.activa("suelo"):
                    hecha = self.luz_suelo_gpu(mu, c, luz, ranura)
                    if hecha is not None:
                        luces += hecha
                        continue
                if luz[0] == "evento" and luz[2] > 0.002 and mu.luz.punto_listo():
                    # (J1) la de un evento: con sombras (si viene de un sitio), charcos y nieve, a media resolución
                    xq = None if len(luz) < 4 else round(float(luz[3]) / (c.W / 24)) * (c.W / 24)
                    moj = round(mu.clima.mojado, 1) if mu.cfg.get("charcos", True) else 0.0
                    nv = mu.clima.manto.nivel()
                    clave = ("evento", real, tuple(round(float(v), 2) for v in luz[1]), xq, moj, nv)
                    if clave not in self.texturas:
                        rgb = mu.luz.luz_punto(xq, moj) * np.asarray(luz[1], np.float32)
                        m = float(rgb.max()) or 1.0
                        self.texturas[clave] = (textura(np.concatenate([rgb / m, np.zeros(rgb.shape[:2] + (1,), np.float32)], -1)), m)
                    tex, m = self.texturas[clave]
                    nuevas[clave] = (tex, m)
                    luces.append((tex, 0, c.y0, c.W // 2 * 2, (c.H - c.y0) // 2 * 2, min(1.0, luz[2] * m)))
                elif luz[0] in ("cielo", "evento"):
                    # (con x: más cerca de esa columna; en pasos de 1/24 del ancho, que no se rehaga cada fotograma)
                    xq = None if len(luz) < 4 else round(float(luz[3]) / (c.W / 24)) * (c.W / 24)
                    clave = ("cielo", real, tuple(round(v, 2) for v in luz[1]), xq)
                    if clave not in self.texturas:
                        self.texturas[clave] = textura_luz(c.luz_cielo, luz[1], None if xq is None else c.cerca_x(xq))
                    tex, m = self.texturas[clave]
                    nuevas[clave] = (tex, m)
                    luces.append((tex, 0, c.y0, c.W, c.H - c.y0, min(1.0, luz[2] * m)))
                elif luz[0] == "fuego":  # la hoguera avivada aclara el campamento (de día, mucho menos)
                    luz = (luz[0], luz[1], luz[2] * (1 - 0.85 * mu.fuego_dia())) + tuple(luz[3:])
                    cual = (real, luz[1])  # (J5: la verde de Halloween, con su color)
                    if cual not in self.tex_fuego:
                        lf = cl.luz_fuego_caida(c) * cl.tinte_fuego(luz[1])  # (J1: con su caída con la distancia)
                        c.__dict__.pop("_luz_fuego_caida", None)  # (ya en la GPU: no se queda en la RAM)
                        m = float(lf.max()) or 1.0
                        self.tex_fuego[cual] = (textura(np.concatenate([lf / m, np.zeros(lf.shape[:2] + (1,), np.float32)], -1)), m, lf.shape)
                    tex, m, sh = self.tex_fuego[cual]
                    luces.append((tex, float(c.luz_fuego_x0), c.y0, sh[1], sh[0], min(1.0, luz[2] * m)))
                elif luz[0] == "borde":
                    s = cl.luz_borde(c, luz[1][0], luz[1][1], luz[2], luz[3])
                    if s:
                        luces.append((textura(s.arr), s.x, s.y, s.arr.shape[1], s.arr.shape[0], 1.0))
            extras_n = [(self.nodo(s, nuevas), s.opacidad) for s in extras]
            if letra or real in self.versos:
                # (K9) la letra va a su ritmo (tic_letra, 30 fps), encima de esta escena, que sigue al suyo (antes la
                # escena entera pasaba a 30 fps mientras sonaba: el doble de CPU)
                if real not in self.versos:
                    import versos
                    self.versos[real] = versos.Versos(c, real)
                mensaje = bool(ms_ and getattr(ms_[0], "animando", False))
                self.letra_ctx[real] = (mu, mensaje, cfg_l.get("ubicacion"), cfg_l.get("fuente", "Adwaita Sans Bold"))
            for con, (win, capa, r) in activos.items():
                if r != real:
                    continue
                despierto = 1.0 if not self.monitores.get(con, (False, False))[1] else g.CONTEMPLACION["con_ventanas"]
                todos = nodos + luces + [n[:5] + (min(1.0, op * despierto),) for n, op in extras_n]
                capa.vista = self.vistas.get(con, (0.0, 0.0, 1.0))  # (cada monitor, su rectángulo de la escena)
                if i_cola is not None:  # lloviendo: lo de después de la lluvia (niebla, luces…) va encima de ella, en
                    todos, self.colas[con] = todos[:i_cola], todos[i_cola:]  # la otra capa: el mismo orden
                capa.nodos, capa.corte = todos, corte
                capa.queue_draw()
        if self.aviso_registro and not self.registro_vivo:
            self.registro_vivo = True
            if self.tic_registro():
                GLib.timeout_add(int(1000 / registro.FPS), self.tic_registro)
        if self.letra_ctx and not self.letra_viva:
            self.tic_letra()  # (ahora mismo: si sigue habiendo letra que mover, se queda en marcha a FPS_MAX)
            if self.letra_viva:
                GLib.timeout_add(int(1000 / FPS_MAX), self.tic_letra)
        self.texturas = nuevas
        self.rapidos = rapidos
        if not rapidos:
            self.esconder_lluvia()
        else:
            self.tic_rapido(ya=t)  # la capa de encima, ahora mismo (con la cola nueva: sin un instante sin niebla)
            if not self.rapido_vivo:
                self.rapido_vivo = True
                self.fps_reloj = self.fps_rapido()
                GLib.timeout_add(int(1000 / self.fps_reloj), self.reloj_rapido)
        if t - self.t_lienzos > 60:  # lo que la GPU guarda de piezas que ya no se pintan (la lluvia, la noche…)
            self.t_lienzos = t
            if gpu.puesta() is not None:
                gpu.puesta().limpiar()
        marcas.append(("final", time.perf_counter()))
        self.vigilar_memoria(t, marcas)
        dur = time.time() - t
        if dur > 0.15:  # para cazar tirones: el primero con detalle; luego, un resumen cada 10 min (no llenar el journal)
            self.lentos = getattr(self, "lentos", []) + [dur]
            if t - getattr(self, "t_lento", 0) > 600:
                self.t_lento = t
                nombres = ", ".join(e.nombre for p in self.plan.values() for e in cl.activos_en(p.eventos, t)) or "nada"
                partes = sorted(((b[1] - a[1]) * 1000, b[0]) for a, b in zip(marcas, marcas[1:]))[::-1][:3]
                antes = self.lentos[:-1]
                resumen = f" · y {len(antes)} más en 10 min (el peor, {max(antes) * 1000:.0f} ms)" if antes else ""
                print(f"{hora()} fotograma lento: {dur * 1000:.0f} ms ({nombres}) · "
                      + ", ".join(f"{n} {ms:.0f} ms" for ms, n in partes) + resumen, flush=True)
                self.lentos = []
        self.programar(1 / fps - dur)
        return False

    def luz_suelo_gpu(self, mu, c, luz, ranura):
        """La luz de un evento (o de la estrella) sobre el suelo, pintada en la GPU: [nodo], [] si su mapa aún se está
        haciendo en otro hilo (menos de 1 s, la primera vez en un rato) o None si tiene que hacerlo numpy."""
        try:
            xq = None if len(luz) < 4 else round(float(luz[3]) / (c.W / 24)) * (c.W / 24)
            color = tuple(round(float(v), 2) for v in luz[1])
            if luz[0] == "evento":
                if not mu.luz.punto_listo():
                    return [] if mu.luz.__dict__.get("_hilo_punto") is not None and mu.luz._hilo_punto.is_alive() else None
                moj = round(mu.clima.mojado, 1) if mu.cfg.get("charcos", True) else 0.0
                hecha = mu.luz.punto_gpu(xq, moj, color, ranura, ("evento", color, xq, moj, mu.clima.manto.nivel()))
                ancho, alto = c.W // 2 * 2, (c.H - c.y0) // 2 * 2
            else:
                hecha = mu.luz.plana_gpu(xq, color, ranura, ("cielo", color, xq))
                ancho, alto = c.W, c.H - c.y0
            if not hecha:
                return [] if hecha is False else None
            return [(hecha[0], 0, c.y0, ancho, alto, min(1.0, luz[2] * hecha[1]))]
        except Exception as e:  # noqa: BLE001 (el plan B: numpy)
            gpu.caer("suelo", e)
            return None

    def capa_lluvia(self, con):
        """La superficie de lo que cae en este monitor: otra capa encima de la del cielo (se crea al empezar a llover).
        Con sus 2–3 nodos, repintarla a 30 fps cuesta poco; la escena grande sigue a su ritmo."""
        if con in self.lluvias:
            return self.lluvias[con][1]
        m = self.mon_gdk.get(con)
        if m is None:
            return None
        win = Gtk.Window(application=self.app)
        LS.init_for_window(win)
        LS.set_layer(win, LS.Layer.BOTTOM)  # la misma capa que el cielo; creada después, queda encima
        LS.set_namespace(win, "cielo-vivo-lluvia")
        for b in (LS.Edge.TOP, LS.Edge.BOTTOM, LS.Edge.LEFT, LS.Edge.RIGHT):
            LS.set_anchor(win, b, True)
        LS.set_exclusive_zone(win, -1)
        LS.set_keyboard_mode(win, LS.KeyboardMode.NONE)
        LS.set_monitor(win, m)
        capa = Capa()
        capa.escala = m.get_scale()
        win.set_child(capa)
        win.present()
        win.get_surface().set_input_region(cairo.Region())
        self.lluvias[con] = (win, capa)
        return capa

    def esconder_lluvia(self):
        for con in list(self.lluvias):
            self.lluvias.pop(con)[0].destroy()
        self.colas, self.caen = {}, {}

    def tic_letra(self):
        """(K9) La letra a FPS_MAX, sin rehacer la escena: solo sus dos versos (Versos.sprites), encima del nodo de la escena
        que guarda cada capa. Se para sola cuando no queda nada que mover (en pausa, ya fundida, o sin letra)."""
        try:
            lector = self.lector
            activos = {con: v for con, v in self.ventanas.items() if not self.monitores.get(con, (False, False))[0]}
            instante = letras.RELOJ()
            dato, letra = lector.leer(instante) if lector is not None else (None, None)
            sigue = False
            nuevas = {}
            for real, (mu, mensaje, sitio, fuente) in list(self.letra_ctx.items()):
                texto = self.versos.get(real)
                if texto is None or self.cielos.get(real) is None:
                    self.letra_ctx.pop(real, None)
                    continue
                lineas = texto.sprites(instante, dato, letra, sitio, mensaje, mu, fuente) if activos else []
                nodos = []
                for s in lineas:
                    previa = self.tex_letra.get(id(s.arr))
                    tex = previa[0] if previa and previa[1] is s.arr else textura(s.arr)  # (el segundo verso no cambia)
                    nuevas[id(s.arr)] = (tex, s.arr)
                    h, w = s.arr.shape[:2]
                    nodos.append((tex, s.x, s.y, w * s.escala, h * s.escala, s.opacidad))
                for con, (win, capa, r) in activos.items():
                    if r != real:
                        continue
                    # en la panorámica, solo el monitor donde cae la letra (el otro no se repinta por ella)
                    ox = self.vistas.get(con, (0.0, 0.0, 1.0))[0]
                    ancho = self.anchos.get(con, 1e9)  # (su trozo de la escena, en px de la escena)
                    suyos = [n for n in nodos if n[1] < ox + ancho and n[1] + n[3] > ox]
                    if suyos or capa.versos:
                        capa.versos = suyos
                        capa.queue_draw()
                sigue = sigue or bool(lineas) or bool(letra and dato and dato.sonando)
            self.tex_letra = nuevas
            self.letra_viva = sigue and bool(activos)
            return self.letra_viva
        except Exception as e:  # noqa: BLE001 (nunca tumbar la capa: la escena sigue)
            print(f"{hora()} letra: {type(e).__name__}: {e}", flush=True)
            self.letra_viva = False
            return False

    def tic_registro(self):
        """El aviso del registro a su ritmo (registro.FPS), sin rehacer la escena: cada capa guarda la suya y solo cambia esta
        textura. Se para solo al acabar, si el aviso se quita o si nadie lo ve."""
        try:
            aviso, t = self.aviso_registro, time.time()
            activos = {con: v for con, v in self.ventanas.items() if not self.monitores.get(con, (False, False))[0]}
            sigue = bool(aviso and activos) and self.modo == "animado" and not self.sin_eventos and 0 <= t - aviso[1] < registro.DURACION
            dibujo = registro.dibujar(aviso[0], t - aviso[1]) if sigue else None
            tex = textura(dibujo[0]) if dibujo else None
            por_escena = {}
            for con, (_, _, real) in activos.items():
                if tex is not None and real in self.cielos:
                    c = self.cielos[real]
                    vista = self.rects.get(con, (self.desplaz.get(con, 0), 0, 1, self.anchos.get(con, c.W), c.H))
                    s = registro.sprite(dibujo, aviso[0], vista)
                    h, w = s.arr.shape[:2]
                    por_escena.setdefault(real, set()).add((tex, s.x, s.y, w * s.escala, h * s.escala, 1.0))
            for con, (_, capa, real) in self.ventanas.items():
                suyos = list(por_escena.get(real, ())) if con in activos else []
                if suyos or capa.registro:
                    capa.registro = suyos
                    capa.queue_draw()
            self.registro_vivo = sigue
            return sigue
        except Exception as e:  # noqa: BLE001 (nunca tumbar la capa: se quita el aviso y la escena sigue)
            print(f"{hora()} aviso del registro: {type(e).__name__}: {e}", flush=True)
            self.aviso_registro, self.registro_vivo = None, False
            for _, capa, _ in self.ventanas.values():
                capa.registro = []
                capa.queue_draw()
            return False

    def fps_rapido(self):
        return FPS_RAPIDO_CUBIERTO if self.cubierto else FPS_RAPIDO

    def reloj_rapido(self):
        """El reloj de tic_rapido: si cambia el ritmo (ventanas encima o no), se para y sigue uno nuevo."""
        if not self.tic_rapido():
            return False
        if self.fps_reloj == self.fps_rapido():
            return True
        self.fps_reloj = self.fps_rapido()
        GLib.timeout_add(int(1000 / self.fps_reloj), self.reloj_rapido)
        return False

    def tic_rapido(self, ya=None):
        """La lluvia, la nieve y los rayos a fps_rapido(), en su propia capa (capa_lluvia), sin rehacer la escena. Se para
        solo cuando deja de llover o nadie lo ve."""
        try:
            t = time.time()
            activos = {con: v for con, v in self.ventanas.items() if not self.monitores.get(con, (False, False))[0]}
            if not self.rapidos or not activos or self.modo != "animado":
                if ya is None:
                    self.rapido_vivo = False
                self.esconder_lluvia()
                return False
            # la escena solo trae su cola nueva (ya): lo que cae, recién pintado, sirve. Antes se pintaba otra vez con cada
            # fotograma de la escena: con un evento a 30 fps, el doble de gráfica para la misma nieve
            valen = ya is not None and self.rapido_vivo and 0 <= t - self.t_cae < 1.5 / self.fps_rapido()
            nuevas = {}  # (lo que cae se anima con el reloj real, no con la hora astronómica: la manual puede estar congelada)
            caen = {}
            for real, (mu, tiempo_ahora) in self.rapidos.items():
                comun = None
                for con, (win, capa, r) in activos.items():
                    if r != real:
                        continue
                    cl_ = self.capa_lluvia(con)
                    if cl_ is None:
                        continue
                    nodos = self.caen.get(con) if valen else None
                    if nodos is None:
                        valen = False
                        # en la panorámica física, cada monitor lo suyo y a su resolución (clima.lienzo_vista)
                        vista = self.rects.get(con) if gpu.activa("lluvia") else None
                        if vista is not None or comun is None:
                            nodos = [self.nodo(s, nuevas, self.tex_lluvia) for s in
                                     mu.clima_delante(t, tiempo_ahora, hojas=False, partes=("cae",), vista=vista)]
                            comun = nodos if vista is None else comun
                        else:
                            nodos = comun
                    caen[con] = nodos
                    cl_.vista = self.vistas.get(con, (0.0, 0.0, 1.0))
                    cl_.nodos = nodos + self.colas.get(con, [])
                    cl_.queue_draw()
            self.caen = caen
            if not valen:
                self.t_cae = t
                self.tex_lluvia = nuevas  # (que no se suban otra vez las teselas)
            return True
        except Exception as e:  # noqa: BLE001 (nunca tumbar la capa: el tic normal sigue)
            print(f"{hora()} tic rápido: {type(e).__name__}: {e}", flush=True)
            if ya is None:
                self.rapido_vivo = False
            return False

    def vigilar_memoria(self, t, marcas):
        """Cada segundo, el pico de memoria (VmHWM): si sube más de 150 MB de golpe, se apunta qué se estaba dibujando
        (para cazar los picos de varios GB que solo pasan con la capa real)."""
        if t - getattr(self, "t_mem", 0) < 1:
            return
        self.t_mem = t
        try:
            with open("/proc/self/status") as f:
                v = {l_.split(":")[0]: int(l_.split()[1]) // 1024 for l_ in f if l_.startswith(("VmHWM", "VmRSS"))}
        except (OSError, ValueError, IndexError):
            return
        antes = getattr(self, "hwm", None)
        self.hwm = v.get("VmHWM", 0)
        if antes is not None and self.hwm - antes > 150:
            nombres = ", ".join(e.nombre for p in self.plan.values() for e in cl.activos_en(p.eventos, t)) or "nada"
            partes = sorted(((b[1] - a[1]) * 1000, b[0]) for a, b in zip(marcas, marcas[1:]))[::-1][:3]
            mo = monton()
            mo = f" · montón {mo[0]} MB en uso, {mo[1]} libres, {mo[2]} en mmap" if mo else ""
            print(f"{hora()} memoria: pico {antes} → {self.hwm} MB (ahora {v.get('VmRSS')} MB{mo}) · eventos: {nombres} · "
                  f"temporada: {', '.join(self.temporada_hoy(t)) or '—'} · "
                  + ", ".join(f"{n} {ms:.0f} ms" for ms, n in partes), flush=True)

    def mirar_ventanas(self):
        """Las ventanas de cada monitor (para la roca) y si tapan todos los que se ven: entonces lo que cae va a menos fps."""
        try:
            tam = {m.get("name"): (m.get("width", 1), m.get("height", 1), m.get("scale", 1) or 1) for m in _MONITORES[0] or []}
            self.vent = ventanas_por_monitor()
            ven = [con for con in self.ventanas if con in tam and not self.monitores.get(con, (False, False))[0]]
            self.cubierto = bool(ven) and all(
                cubierta(self.vent.get(con, []), tam[con][0] / tam[con][2], tam[con][1] / tam[con][2]) >= CUBIERTO for con in ven)
        except Exception:  # Hyprland no responde: al ritmo de siempre
            self.vent, self.cubierto = None, False

    def objeto_cuantico(self):
        """La roca salta de sitio una vez por cada rato en que nadie la ve (ventanas, pantalla apagada, bloqueo)."""
        cfg = avisos.config().get("guinos", {})
        if not cfg.get("cuantico", True) or not self.cuanticos:
            return
        vent = self.vent
        if vent is None:  # Hyprland no responde: mejor no mover nada
            return
        for real, q in self.cuanticos.items():
            mons = {con: est for con, est in self.monitores.items() if con in self.ventanas and self.ventanas[con][2] == real}
            pano = any(self.desplaz.get(con) for con in mons) or any(con in self.rects for con in mons)
            tap = guinos.tapado(q.punto(), mons, vent, self.desplaz if pano else None, self.anchos if pano else None,
                                self.rects if pano else None) if mons else True
            if tap and not self.tapados.get(real):
                q.saltar()
                print(f"{hora()} nadie la mira: la roca cambia de sitio", flush=True)
            self.tapados[real] = tap

    def aniversario(self, t, nivel):
        """Los aniversarios (fechas.toml): al pararte a mirar ese día, una vez, su celebración."""
        forzado = cl.tomar_orden(ESTADO / "forzar_aniversario") is not None
        ta = self.hora_astro(t)
        if t < self.fin_aniversario:  # ya se está celebrando: otra pulsación no pone otra encima
            if forzado:
                print(f"{hora()} aniversario: ya está en marcha", flush=True)
            return
        if not forzado:
            if nivel < 0.6 or not guinos.aniversario_hoy(ta):
                return
            hoy_ = time.strftime("%F", time.localtime(ta))
            ruta = ESTADO / "aniversario.json"
            try:
                if json.loads(ruta.read_text()).get("hecho") == hoy_:
                    return
            except (OSError, ValueError):
                pass
            try:
                cl.guardar_estado(ruta, dict(hecho=hoy_))
            except OSError:
                pass
        print(f"{hora()} aniversario: {', '.join(guinos.aniversario_hoy(ta)) or 'prueba'}", flush=True)
        for real, c in self.cielos.items():
            evs = guinos.aniversario(c, np.random.default_rng(int(t)), t)
            self.plan[real].eventos += evs
            self.fin_aniversario = max([self.fin_aniversario] + [e.fin() for e in evs])

    CLARO_ESPERA = 35.0  # s que se espera a que empiece el evento (outer-evento --claro lo pide a los 12)

    def cuidar_claro(self, t):
        """El claro que se abre para un evento desde el menú (tiempo.CLARO): cuando ya no queda ninguno de los que han salido desde
        entonces, se cierra y vuelve el tiempo que hubiera."""
        import tiempo as tiempo_
        edad = tiempo_.edad_claro()
        if edad is None:
            if tiempo_.CLARO.exists():  # (caducado)
                tiempo_.CLARO.unlink(missing_ok=True)
            return
        if edad < self.CLARO_ESPERA:
            return
        desde = t - edad
        vivos = [e for p in self.plan.values() for e in p.eventos if e.fin() >= t and e.t0 >= desde]
        vivos += [e for mu in self.mundos.values() for e in mu.eventos_t.eventos]
        if vivos:
            return
        tiempo_.CLARO.unlink(missing_ok=True)
        print(f"{hora()} se cierra el claro: vuelve el tiempo de antes", flush=True)

    def cuidarme(self, t, animado):
        """Madrugada (se duerme, baja el fuego, algún búho) y la cuenta del uso seguido (una vez por segundo)."""
        cfg = avisos.config().get("cuidado", {})
        self.quieto = (ESTADO / "quieto").exists()
        self.uso.actualizar(t, self.quieto)
        try:
            self.prueba_uso = float((ESTADO / "prueba_uso").read_text().strip())
        except (OSError, ValueError):
            self.prueba_uso = None
        m = cuidado.madrugada(self.hora_astro(t), cfg) if cfg.get("activa", True) else 0.0
        if (m > 0.5) != (self.madrugada > 0.5):
            print(f"{hora()} {'madrugada: se duerme y baja el fuego' if m > 0.5 else 'se acaba la madrugada'}", flush=True)
        self.madrugada = m
        for c in self.cielos.values():
            c.sueño = m
        if animado and m > 0.5 and not self.sin_eventos:
            hay_grande = any(e.grande for p in self.plan.values() for e in p.eventos)
            if not hay_grande and np.random.random() < 1 / (cfg.get("buho_cada_min", 25) * 60):
                print(f"{hora()} un búho cruza", flush=True)
                for real, c in self.cielos.items():
                    self.plan[real].eventos.append(cuidado.buho(c, np.random.default_rng(int(t)), t))

    def vivas(self, real):
        """(K6.5) Las constelaciones que se dibujan solas de esa escena (con su mundo ya hecho: las estrellas reales)."""
        if real not in self.const_vivas and real in self.mundos:
            import constelacion_viva
            self.const_vivas[real] = constelacion_viva.Vivas(self.cielos[real], ESTADO / "constelaciones.json")
        return self.const_vivas.get(real)

    def constelaciones_solas(self, t, permitir):
        """(K6.5) Cada cierto rato, una de las que se ven se dibuja (constelacion_viva.Vivas decide cuándo y cuál)."""
        ini = getattr(self, "cont_inicio", None)
        for real, c in self.cielos.items():
            v = self.vivas(real)
            if v is None:
                continue
            mu = self.mundos[real]
            est = getattr(mu, "estrellas", None)
            ms_ = getattr(c, "_mensajes", None)
            ev = v.actualizar(t, self.plan[real], permitir, None if ini is None else t - ini,
                              bool(ms_ and getattr(ms_[0], "_ultimo", None) is not None),
                              getattr(mu, "sa", -90.0), getattr(est, "lim_ahora", -9.0) if est else -9.0)
            if ev is not None:
                print(f"{hora()} {ev.describir()}", flush=True)

    def forzar_constelacion(self, t, cual=None):
        """(K6.5) Lanzada a mano (menú, outer-evento): esa (o una de las que se ven), también de día."""
        for real in self.cielos:
            v = self.vivas(real)
            if v is None or v.cielo is None:
                print(f"{hora()} constelación: sin estrellas reales (unos fotogramas de antes)", flush=True)
                return
            t_c = getattr(self.cielos[real], "t_cielo", t)
            if cual and cual not in v.cielo.fig:
                print(f"{hora()} constelación: no conozco «{cual}»", flush=True)
                return
            if cual and v.cielo.se_ve(v.cielo.fig[cual], t_c) is None:
                print(f"{hora()} constelación: {cual} no se ve ahora", flush=True)
                return
            ev = v.empezar(self.plan[real], t, cual)
            if ev is None:
                print(f"{hora()} constelación: ninguna a la vista", flush=True)
                return
            ev.nocturno, ev.forzado = 0.0, True
            print(f"{hora()} forzado: {ev.describir()}", flush=True)
            return

    def escribir_estado(self, t):
        import resource
        cpu = time.process_time()
        previo = getattr(self, "_cpu_ant", None)
        self._cpu_ant, self.t_estado = (cpu, t), t
        datos = dict(t=t, hora_astro=self.hora_astro(t), version=self.version, modo=self.modo, nivel=round(self.nivel, 2),
                     cpu=round((cpu - previo[0]) / max(1e-3, t - previo[1]) * 100, 1) if previo else None,
                     rss_mb=rss_actual(), rss_pico_mb=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024),
                     panel_ok=panel._ultimo_error is None, panel_error=panel._ultimo_error,
                     discreto=self.discreto(), madrugada=self.madrugada > 0.5,
                     # para el resumen del menú (outer-menu): lo que no está en ningún archivo sencillo
                     temporada=self.temporada_hoy(t),
                     arboles_moviendo=any(m.vivos.moviendo() for m in self.mundos.values() if m.vivos),
                     sonido_ambiente=self.ambiente.suena(),
                     telescopio=next((m.tel_nombre for m in self.mundos.values() if getattr(m, "tel_nombre", None)), None),
                     constelaciones=self.lista_constelaciones(t))
        try:
            tmp = ESTADO / "estado.tmp"
            tmp.write_text(json.dumps(datos))
            tmp.replace(ESTADO / "estado.json")
        except OSError:
            pass

    def lista_constelaciones(self, t):
        """(K6.5) Para el menú: las que se ven ahora ([nombre, altura, tapada por nubes]); None sin estrellas reales."""
        for real, c in self.cielos.items():
            v = self.vivas(real)
            if v is None or v.cielo is None:
                return None
            try:
                return [[n, round(a), tapa > 0.35] for n, a, tapa in v.visibles(getattr(c, "t_cielo", t))]
            except Exception as e:  # noqa: BLE001 (el estado del menú, nunca tumba la capa)
                print(f"{hora()} constelaciones visibles: {type(e).__name__}: {e}", flush=True)
                return None
        return None

    def temporada_hoy(self, t):
        """La decoración de temporada que toca (para el menú), aunque la capa aún no haya dibujado nada."""
        try:
            import temporada as temporada_
            ta = self.hora_astro(t)
            est = self.prueba_estacion if self.prueba_estacion is not None else self.astro.estacion(ta)
            return sorted(temporada_.activas(ta, est))
        except Exception:  # para el menú no merece la pena tumbar nada
            return []

    def hora_astro(self, t):
        """La hora del cielo: la de prueba (outer-evento --hora, que avanza desde ahí), si no la manual del menú (Hora y
        clima…: congelada o con el reloj corriendo), si no la real."""
        if self.prueba_hora is not None:
            return self.prueba_hora + (t - self.t_prueba_hora)
        if self.manual_hora is not None:
            return manual.hora_astro(t, self.manual_hora)
        return t

    def leer_pruebas_mundo(self, t):
        """outer-evento --hora HH:MM | --estacion N | --bateria PCT (sin tocar nada de verdad)."""
        try:
            h = (ESTADO / "prueba_hora").read_text().strip()
        except OSError:
            h = ""
        if h != self._prueba_hora_txt:
            self._prueba_hora_txt = h
            self.prueba_hora, self.t_prueba_hora = None, t
            if h:
                import datetime as dt_
                try:
                    hh, mm = map(int, h.split(":"))
                    self.prueba_hora = dt_.datetime.combine(dt_.date.today(), dt_.time(hh, mm)).timestamp()
                    print(f"{hora()} hora de prueba: {h}", flush=True)
                except ValueError:
                    pass
        mh = manual.leer_hora()  # el modo manual del menú: sin caducidad, hasta «Volver a lo real»
        if mh != self.manual_hora:
            self.manual_hora = mh
            print(f"{hora()} hora manual: {manual.texto_hora(mh) if mh else 'la real'}", flush=True)
        try:
            self.prueba_estacion = int((ESTADO / "prueba_estacion").read_text().strip()) % 4
        except (OSError, ValueError):
            self.prueba_estacion = None
        try:
            self.prueba_bateria = int((ESTADO / "prueba_bateria").read_text().strip())
        except (OSError, ValueError):
            self.prueba_bateria = None

    def astro_lugar(self):
        import astro as astro_
        return astro_.lugar()

    def leer_bateria(self, t):
        cfg = avisos.config().get("mundo", {})
        # /sys/class/power_supply pasa por el controlador ACPI, que a veces tarda más de 100 ms: se lee en otro hilo
        # (aquí se usa la lectura anterior, de hace 20 s como mucho) para no congelar un fotograma
        if not hasattr(self, "_bat_leida"):
            self._bat_leida = mundo.bateria()
            efectos.poner_bateria(self._bat_leida)  # (con batería, un nivel menos de calidad)
        elif getattr(self, "_hilo_bat", None) is None or not self._hilo_bat.is_alive():
            def leer():
                self._bat_leida = mundo.bateria()
                efectos.poner_bateria(self._bat_leida)
            self._hilo_bat = threading.Thread(target=leer, daemon=True)
            self._hilo_bat.start()
        b = self._bat_leida
        if self.prueba_bateria is not None:
            b = (self.prueba_bateria, False) if self.prueba_bateria >= 0 else (50, True)
        if b is None or not cfg.get("bateria", True) or not self.mundos:
            self.bat_obj = None
            if self.mundos:  # (sin batería o con el interruptor quitado: que los fijos no se queden en brasas)
                self.poner_brasas(False)
            return
        pct, enchufado = b
        if self.enchufado_ant is False and enchufado and any(m.brasas and m.brasas.nivel > 0.2 for m in self.mundos.values()):
            print(f"{hora()} enchufado: la hoguera revive", flush=True)  # con un chisporroteo
            for real, c in self.cielos.items():
                self.plan[real].eventos = [e for e in self.plan[real].eventos if e.nombre != "avivar"]
                self.plan[real].eventos.append(avisos.Avivar(c, np.random.default_rng(), t, minutos=1.5))
        self.enchufado_ant = enchufado
        m0 = next(iter(self.mundos.values()))
        obj = m0.brasas.objetivo(pct, enchufado) if m0.brasas else 0.0
        if obj > 0 and not self.bat_obj:
            print(f"{hora()} batería al {pct} %: la hoguera se va apagando", flush=True)
        muy_baja = obj >= 0.75
        self.poner_brasas(muy_baja)
        self.bat_obj = 0.0 if muy_baja else obj  # con los fijos en brasas, la capa no atenúa nada más

    def poner_brasas(self, muy_baja):
        """Batería muy baja: rotar.sh pone los fijos «en brasas» de cada paso (su humo y su luz de verdad, sin parches)."""
        brasas = ESTADO / "brasas"
        if muy_baja != brasas.exists():
            if muy_baja:
                brasas.touch()
            else:
                brasas.unlink(missing_ok=True)
            subprocess.run(["systemctl", "--user", "kill", "--kill-whom=main", "-s", "USR1", "outer-wallpaper"], capture_output=True)
            print(f"{hora()} {'batería muy baja: la hoguera, en brasas' if muy_baja else 'la hoguera vuelve'}", flush=True)

    def leer_prueba_agujero(self):
        """outer-evento --agujero-edad AÑOS: verlo como será (sin tocar el estado real)."""
        try:
            self.prueba_agujero = max(0.0, float((ESTADO / "prueba_agujero").read_text().strip()))
        except (OSError, ValueError):
            self.prueba_agujero = None

    def leer_prueba_anyo(self):
        """outer-evento --estrella-del-anyo: verla en cualquier momento de su vida sin tocar el estado real."""
        try:
            partes = (ESTADO / "prueba_anyo").read_text().split()
        except OSError:
            partes = []
        prueba = None
        if partes:
            if partes[0] == "explota" and len(partes) > 1:
                t0 = float(partes[1])
                prueba = lambda t: ("explota", t - t0) if t - t0 < 55 else ("resto", 0.0)  # noqa: E731
            elif partes[0] == "resto":
                prueba = lambda t: ("resto", 0.0)  # noqa: E731
            elif partes[0] == "lista":
                prueba = lambda t: ("lista", 0.0)  # noqa: E731
            else:
                try:
                    f = min(0.999, max(0.0, float(partes[0])))
                    prueba = lambda t, f=f: ("viva", f)  # noqa: E731
                except ValueError:
                    pass
        for a in self.anyo.values():
            a.prueba = prueba

    def nodo(self, s, nuevas, previas=None):
        if isinstance(s, gpu.SpriteGL):  # pintado en la GPU: ya es una textura (sin leer .arr: eso lo baja a la CPU)
            return (s.tex, s.x, s.y, s.w * s.escala, s.h * s.escala, s.opacidad)
        clave = id(s.arr)
        # (primero, las de este mismo fotograma: el humo de la hoguera y el de la chimenea son el mismo dibujo)
        previa = nuevas.get(clave) or (self.texturas if previas is None else previas).get(clave)
        if not (previa and len(previa) == 2 and previa[1] is s.arr):
            previa = self.tex_pequeñas.get(clave)  # una pequeña que volvió (una hoja, un brillo): sin subirla otra vez
        if previa and len(previa) == 2 and previa[1] is s.arr:
            tex = previa[0]  # mismo array → misma textura
        else:
            tex = textura(s.arr)
        if s.arr.shape[0] * s.arr.shape[1] <= 8192:
            peq = self.tex_pequeñas
            vieja = peq.pop(clave, None)  # (al final de la cola: se tira la que lleva más sin usarse)
            peq[clave] = (tex, s.arr)  # guarda el array: su id no se reutiliza mientras esté aquí
            self.bytes_peq += s.arr.nbytes - (vieja[1].nbytes if vieja else 0)
            while len(peq) > 512 or self.bytes_peq > 6 << 20:
                self.bytes_peq -= peq.pop(next(iter(peq)))[1].nbytes
        nuevas[clave] = (tex, s.arr)
        h, w = s.arr.shape[:2]
        if isinstance(s, cl.Mosaico):
            return (tex, s.x, s.y, w, h, s.opacidad, None, True)
        if getattr(s, "bandas", None):
            return (tex, s.x, s.y, w * s.escala, h * s.escala, s.opacidad, s.bandas)
        return (tex, s.x, s.y, w * s.escala, h * s.escala, s.opacidad)


PRUEBA_CADUCA_H = 3


def caducar_pruebas():
    """Las pruebas de outer-evento (prueba_*) no se quedan puestas para siempre: se quitan las de antes de encender el
    ordenador (otra sesión) y las de más de PRUEBA_CADUCA_H horas, menos las del menú (Escena), que se quedan hasta
    «Volver a lo real»: llevan una marca en fijas/ puesta después (menu_arbol.py). Con el reloj del sistema, no con time.time(): las
    pruebas (restos.py) lo cambian por la hora simulada, y entonces se borraban las pruebas que estaban usando."""
    ahora = time.clock_gettime(time.CLOCK_REALTIME)
    try:
        with open("/proc/uptime") as f:
            arranque = ahora - float(f.read().split()[0])
    except (OSError, ValueError, IndexError):
        arranque = 0.0
    for f in ESTADO.glob("prueba_*"):
        try:
            m = f.stat().st_mtime
            marca = ESTADO / "fijas" / f.name
            if marca.exists() and marca.stat().st_mtime >= m:
                continue
            if m < arranque or ahora - m > PRUEBA_CADUCA_H * 3600:
                f.unlink()
                print(f"{hora()} prueba caducada: {f.name}", flush=True)
        except OSError:
            pass


def main():
    if (ESTADO / "apagado").exists():  # elegiste otro fondo en SUPER+U: la capa no se pone encima
        print("apagado con outer-fondo off (otro fondo elegido); para volver: outer-fondo on", flush=True)
        return
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--evento", choices=sorted(cl.EVENTOS))
    ap.add_argument("--sin-eventos", action="store_true")
    args = ap.parse_args()
    app = Gtk.Application(application_id="es.parate.cielovivo")
    vivo = CieloVivo(app, args.evento, args.sin_eventos)
    app.connect("activate", lambda a: (a.hold(), vivo.arrancar()))
    app.run([])


if __name__ == "__main__":
    main()
