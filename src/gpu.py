"""Los shaders en la Intel (fase H): lo caro de la capa (el cielo, la luz, las nubes, el clima) se pinta con OpenGL en
texturas que GTK pone en su sitio de la lista de nodos, como cualquier otro sprite (SpriteGL). Sin copias por la CPU:
GTK (Vulkan) importa la textura GL directamente (medido en H0).

Interruptores (por pieza: «cielo», «luz», «nubes», «clima», «via»):
- OUTER_SHADERS=0: todo con numpy (como antes); OUTER_SHADERS=cielo,luz: solo esas; sin la variable, lo de ajustes.
- ajustes.json / ajustes.toml, sección [gpu]: «activa» (todo) y una clave por pieza (por defecto, las aprobadas).
Plan B: si el GL no arranca o una pieza falla (shader que no compila, error de GL), esa pieza vuelve sola a numpy y se
apunta una vez en el registro.

Todo lo de GL, en el hilo principal (el de GTK), y siempre con nuestro contexto activo (GPU.actual()): entre
fotograma y fotograma GTK activa el suyo, o ninguno; una llamada GL sin el nuestro tumba la capa dentro de Mesa.
"""
import os
import sys
import time
from pathlib import Path

import numpy as np

import cielo as cl
import gl

SHADERS = Path(__file__).resolve().parent / "shaders"
POR_DEFECTO = {"cielo": True, "luz": True, "nubes": True, "clima": True, "via": True, "lluvia": True, "onda": True, "encendidas": True, "suelo": True, "laguna": True, "prado": True}  # las piezas aprobadas (las demás, hasta que lo estén, con numpy)

VEZ = [0]  # el fotograma por el que va la capa (cielo_vivo.tic): Lienzo.fresco

_estado = {"gpu": None, "fallo": None, "caidas": set()}

BAYER_GLSL = """
const float BAYER[16] = float[16](0., 8., 2., 10., 12., 4., 14., 6., 3., 11., 1., 9., 15., 7., 13., 5.);
vec4 tramar(vec4 c) {  // el mismo tramado que cielo_vivo.textura: que los degradados tenues no hagan bandas
    ivec2 q = ivec2(gl_FragCoord.xy) & 3;
    return clamp(c + (BAYER[q.y * 4 + q.x] / 16.0 - 0.5) / 255.0, 0.0, 1.0);
}
"""


BLOQUES_GLSL = """
vec4 bloque(sampler2D s, ivec2 p) {  // un punto de un mapa guardado por bloques (gl.en_bloques): como texelFetch(s, p, 0); p, dentro del mapa
    if (p.x < 0 || p.y < 0) return vec4(0.0);
    ivec2 b = p >> 4;
    ivec2 o = ivec2(texelFetch(s, ivec2(2 * b.x, b.y), 0).r, texelFetch(s, ivec2(2 * b.x + 1, b.y), 0).r);
    return texelFetch(s, o * 16 + (p & 15), 0);
}
"""


def _log(msg):
    print(f"{time.strftime('%H:%M:%S')} gpu: {msg}", flush=True)


def _config():
    try:
        import avisos
        return avisos.config().get("gpu", {})
    except Exception:  # noqa: BLE001 (sin configuración, lo de por defecto)
        return {}


def activa(nombre):
    """¿Se pinta esta pieza con shaders? (interruptores, y que la GPU funcione)."""
    env = os.environ.get("OUTER_SHADERS")
    if env is not None:
        env = env.strip()
        if env in ("0", "no", ""):
            return False
        if env not in ("1", "si", "sí", "todo"):
            if nombre not in {p.strip() for p in env.split(",")}:
                return False
        elif nombre in _estado["caidas"]:
            return False
    else:
        cfg = _config()
        if not cfg.get("activa", True) or not cfg.get(nombre, POR_DEFECTO.get(nombre, False)):
            return False
    if nombre in _estado["caidas"]:
        return False
    return obtener() is not None


def caer(nombre, e):
    """Una pieza que falla vuelve a numpy (y se dice una vez)."""
    if nombre not in _estado["caidas"]:
        _estado["caidas"].add(nombre)
        _log(f"«{nombre}» vuelve a numpy: {type(e).__name__}: {e}")


def puesta():
    """La GPU si ya está en marcha (sin crearla)."""
    return _estado["gpu"]


def obtener():
    """La GPU (se crea la primera vez); None si no hay GL (y se dice una vez)."""
    if _estado["gpu"] is None and _estado["fallo"] is None:
        try:
            _estado["gpu"] = GPU()
        except Exception as e:  # noqa: BLE001
            _estado["fallo"] = e
            _log(f"sin GL, todo con numpy: {type(e).__name__}: {e}")
    return _estado["gpu"]


class GPU:
    def __init__(self):
        import gi
        gi.require_version("Gdk", "4.0")
        gi.require_version("Gtk", "4.0")
        from gi.repository import Gdk, Gtk
        self.Gdk = Gdk
        disp = Gdk.Display.get_default()
        if disp is None:
            Gtk.init()
            disp = Gdk.Display.get_default()
        if disp is None:
            raise RuntimeError("no hay pantalla")
        self.ctx = disp.create_gl_context()
        self.ctx.set_allowed_apis(Gdk.GLAPI.GL)
        self.ctx.realize()
        self.ctx.make_current()
        gl.cargar()
        i = gl.info()
        if self.ctx.get_use_es():
            raise RuntimeError("solo hay GLES")
        _log(f"{i['renderer']} · {i['version']}")
        self.programas = {}
        self.fijas = {}
        self.lienzos = {}
        self.viejos = []  # lienzos que cambiaron de tamaño, hasta que GTK suelte sus destinos

    def actual(self):
        self.ctx.make_current()

    def programa(self, nombre, preludio=""):
        """shaders/<nombre>.frag con el preludio (constantes de Python, escena.glsl…) delante; compilado una vez."""
        self.actual()  # GTK pinta entre fotograma y fotograma: su contexto (o ninguno) puede ser el activo
        if nombre not in self.programas:
            fuente = (SHADERS / f"{nombre}.frag").read_text()
            cab, _, resto = fuente.partition("\n")  # «#version …» tiene que ir primero
            vert = SHADERS / f"{nombre}.vert"  # si la pieza trae su propio vértice (puntos…)
            kw = {"vert": vert.read_text()} if vert.exists() else {}
            self.programas[nombre] = gl.programa(cab + "\n" + BAYER_GLSL + (BLOQUES_GLSL if "bloque(" in resto else "") + preludio + "\n" + resto, **kw)
        return self.programas[nombre]

    def fija(self, clave, hacer, bloques=False, **kw):
        """Textura que no cambia (de cielo.npz…): hacer() da el array; se sube una vez. bloques: guardada por bloques
        (gl.en_bloques), para los mapas grandes y con huecos; el shader la lee con bloque(s, p)."""
        if clave not in self.fijas:
            a = hacer()
            if bloques:
                a, kw = gl.en_bloques(a), dict(kw, filtro=gl.NEAREST)
            self.actual()
            self.fijas[clave] = gl.textura(a, **kw)
        return self.fijas[clave]

    def soltar_fijas(self, *claves):
        """Fuera de la gráfica (lo que las use las vuelve a subir con fija())."""
        self.actual()
        for k in claves:
            if k in self.fijas:
                gl.borrar_textura(self.fijas.pop(k))

    def visible_fondo(self, c):
        """Cuánto cielo se ve en cada píxel de la escena (por bloques): el cielo, las nubes y el polvo usan el mismo."""
        def plano():
            v = np.asarray(c.visible_fondo)
            return (v[..., 0] if v.ndim == 3 else v).astype(np.float16)
        return self.fija(("visible_fondo", id(c)), plano, bloques=True)

    def lienzo(self, clave, w, h):
        lz = self.lienzos.get(clave)
        if lz is None or (lz.w, lz.h) != (w, h):
            if lz is not None:
                self.viejos.append(lz)
            lz = self.lienzos[clave] = Lienzo(self, w, h)
        return lz

    def olvidar(self, ids):
        """Todo lo de esos objetos (las claves llevan su id, que Python puede volver a usar): una escena que se suelta."""
        self.actual()
        for k in [k for k in self.fijas if isinstance(k, tuple) and k[1] in ids]:
            gl.borrar_textura(self.fijas.pop(k))
        for k in [k for k in self.lienzos if isinstance(k, tuple) and k[1] in ids]:
            self.viejos.append(self.lienzos.pop(k))  # (sus destinos, cuando GTK los deje: limpiar)

    def limpiar(self, sin_uso=180.0):
        """Suelta los destinos de los lienzos que llevan sin_uso segundos sin pintarse (y de los que cambiaron de
        tamaño). Los que GTK aún tiene no se tocan: vuelven a «libres» cuando los deja, y caen en la siguiente."""
        ahora = time.monotonic()
        for lz in self.viejos + [lz for lz in self.lienzos.values() if ahora - lz.t_uso > sin_uso]:
            lz.vaciar()
        self.viejos = [lz for lz in self.viejos if lz.creados]


class Lienzo:
    """Donde pinta una pieza: un juego de destinos (textura + FBO); GTK suelta cada uno cuando ya no lo necesita.

    OJO: en cuanto GTK pinta la textura (al acabar el tic) la exporta a Vulkan y su contenido, leído desde GL, queda troceado:
    aquí solo se puede leer en el mismo fotograma en que se pintó (fresco). Quien la necesite después, que se guarde una copia
    entonces o pida que se vuelva a pintar (rehacer = True). Como laguna.py."""

    N = 3

    def __init__(self, gpu, w, h):
        self.gpu, self.w, self.h = gpu, w, h
        self.libres = []
        self.creados = 0
        self.ultimo = None  # (clave, Gdk.Texture, destino)
        self.syncs_viejos = []
        self.pintados = 0  # cuántas veces se ha pintado (y cuál es la de ahora: laguna.py)
        self.vez, self.rehacer = -1, False
        self.t_uso = time.monotonic()

    def vaciar(self):
        """Los destinos libres, fuera de la GPU (al volver a pintar se crean otra vez)."""
        if self.ultimo is not None and sys.getrefcount(self.ultimo[1]) <= 2:  # (nadie más la tiene: ni un sprite guardado)
            self.ultimo = None
        if self.libres or self.syncs_viejos:
            self.gpu.actual()
            while self.syncs_viejos:
                gl.glDeleteSync(self.syncs_viejos.pop())
            while self.libres:
                self.libres.pop().borrar()
                self.creados -= 1

    def pintar(self, prog, poner, clave=None, franjas=None):
        """Pinta con prog (poner(prog) pone los uniformes y texturas) y devuelve una Gdk.Texture. Con la misma clave
        que la última vez, devuelve la de entonces (sin pintar). franjas: en cuántos dibujos (lo que pasa de ~3 ms: gl.dibujar)."""
        self.t_uso = time.monotonic()
        if clave is not None and self.ultimo is not None and self.ultimo[0] == clave and not self.rehacer:
            return self.ultimo[1]
        Gdk = self.gpu.Gdk
        self.gpu.actual()
        for s in self.syncs_viejos:
            gl.glDeleteSync(s)
        self.syncs_viejos = []
        if self.libres:
            d = self.libres.pop()
        elif self.creados < self.N:
            d = gl.Destino(self.w, self.h)
            self.creados += 1
        else:  # GTK aún tiene todos: este fotograma se queda el anterior
            return self.ultimo[1] if self.ultimo else None
        sync = None
        try:
            if prog is None:  # (una imagen ya hecha: poner es el array RGBA de 8 bits — subir())
                gl.rellenar(d, poner)
            else:
                d.activar()
                prog.usar()
                poner(prog)
                gl.dibujar(franjas and (self.w, self.h, franjas))
            sync = gl.glFenceSync(gl.SYNC_GPU_COMMANDS_COMPLETE, 0)
            gl.glFlush()
            gl.glBindFramebuffer(gl.FRAMEBUFFER, 0)
            gl.error("al pintar")
        except Exception:  # (el destino vuelve a estar libre y el framebuffer, suelto: quien llama pasa a numpy)
            gl.glBindFramebuffer(gl.FRAMEBUFFER, 0)
            if sync:
                self.syncs_viejos.append(sync)
            self.libres.append(d)
            raise
        b = Gdk.GLTextureBuilder()
        b.set_context(self.gpu.ctx)
        b.set_id(d.tex.value)
        b.set_width(self.w)
        b.set_height(self.h)
        b.set_format(Gdk.MemoryFormat.R8G8B8A8_PREMULTIPLIED)
        b.set_sync(sync)

        def soltar(*_):  # aquí GTK puede tener su contexto activo: nada de GL (el sync se borra en el siguiente)
            self.syncs_viejos.append(sync)
            self.libres.append(d)

        tex = b.build(soltar, d.tex.value or 1)  # (GTK exige un dato no nulo con el callback)
        self.ultimo = (clave, tex, d)
        self.pintados += 1
        self.vez, self.rehacer = VEZ[0], False
        return tex

    def subir(self, arr):
        """Una imagen hecha en la CPU (h, w, 4 uint8 premultiplicado), directamente a la gráfica: sin la copia que se queda GTK en la RAM."""
        return self.pintar(None, arr)

    def fresco(self):
        """¿Se ha pintado en este fotograma? (GTK aún no la ha tocado: se puede leer desde GL)."""
        return self.ultimo is not None and self.vez == VEZ[0]

    def leer(self):
        """Lo último pintado, como float32 premultiplicado (h, w, 4): para las pruebas y las fotos."""
        if self.ultimo is None:
            return None
        self.gpu.actual()
        return self.ultimo[2].leer().astype(np.float32) / np.float32(255)


class SpriteGL(cl.Sprite):
    """Un sprite pintado en la GPU: GTK usa tex; .arr (para las fotos y las pruebas sin pantalla) lo lee de vuelta."""

    __slots__ = ("tex", "w", "h", "lienzo", "_arr", "alto")

    def __init__(self, x, y, lienzo, tex, opacidad=1.0):
        self.x, self.y, self.escala, self.opacidad, self.clave, self.bandas = float(x), float(y), 1, opacidad, None, None
        self.lienzo, self.tex, self.w, self.h = lienzo, tex, lienzo.w, lienzo.h
        self._arr = None
        self.alto = None  # el de la pieza entera, si su lienzo va recortado por abajo (el cielo: lo demás es transparente)

    @property
    def arr(self):
        if self._arr is None:
            self._arr = self.lienzo.leer()
        return self._arr

    @arr.setter
    def arr(self, v):
        self._arr = v

