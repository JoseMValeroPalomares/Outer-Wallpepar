"""Lo justo de OpenGL para pintar con shaders desde Python, con ctypes sobre libOpenGL.so.0 (glvnd): sin dependencias
nuevas. Todas las llamadas necesitan un contexto GL actual (el de GTK: Gdk.GLContext.make_current()).

Uso: import gl; gl.cargar() (una vez); gl.programa(vert, frag) → id; gl.Destino(w, h) (textura + FBO); gl.textura(arr)
→ id de textura con un array de numpy; gl.dibujar() pinta un triángulo que cubre el destino.
"""
import ctypes as C

import numpy as np

_lib = None

# constantes de GL (las que se usan)
TEXTURE_2D = 0x0DE1
TEXTURE0 = 0x84C0
TEXTURE_MIN_FILTER, TEXTURE_MAG_FILTER = 0x2801, 0x2800
TEXTURE_WRAP_S, TEXTURE_WRAP_T = 0x2802, 0x2803
TEXTURE_3D, TEXTURE_WRAP_R = 0x806F, 0x8072
RGB8 = 0x8051
LINEAR, NEAREST, CLAMP_TO_EDGE, REPEAT = 0x2601, 0x2600, 0x812F, 0x2901
LINEAR_MIPMAP_LINEAR = 0x2703
RGBA, RGB, RED, RG = 0x1908, 0x1907, 0x1903, 0x8227
RGBA8, RGBA16F, RGB16F, R16F, R8, RG16F, R32F, RGBA32F = 0x8058, 0x881A, 0x881B, 0x822D, 0x8229, 0x822F, 0x822E, 0x8814
UNSIGNED_BYTE, FLOAT, HALF_FLOAT, SHORT = 0x1401, 0x1406, 0x140B, 0x1402
FRAMEBUFFER, COLOR_ATTACHMENT0, FRAMEBUFFER_COMPLETE = 0x8D40, 0x8CE0, 0x8CD5
VERTEX_SHADER, FRAGMENT_SHADER = 0x8B31, 0x8B30
COMPILE_STATUS, LINK_STATUS, INFO_LOG_LENGTH = 0x8B81, 0x8B82, 0x8B84
TRIANGLES, POINTS = 0x0004, 0x0000
ZERO, ONE = 0, 1
SYNC_GPU_COMMANDS_COMPLETE = 0x9117
SYNC_FLUSH_COMMANDS_BIT = 0x00000001
UNPACK_ALIGNMENT, PACK_ALIGNMENT = 0x0CF5, 0x0D05
BLEND, DEPTH_TEST, SCISSOR_TEST = 0x0BE2, 0x0B71, 0x0C11
COLOR_BUFFER_BIT = 0x00004000
VERSION, RENDERER, VENDOR = 0x1F02, 0x1F01, 0x1F00

_FIRMAS = {
    "glGetError": (C.c_uint, []),
    "glGetString": (C.c_char_p, [C.c_uint]),
    "glCreateShader": (C.c_uint, [C.c_uint]),
    "glShaderSource": (None, [C.c_uint, C.c_int, C.POINTER(C.c_char_p), C.c_void_p]),
    "glCompileShader": (None, [C.c_uint]),
    "glGetShaderiv": (None, [C.c_uint, C.c_uint, C.POINTER(C.c_int)]),
    "glGetShaderInfoLog": (None, [C.c_uint, C.c_int, C.c_void_p, C.c_char_p]),
    "glDeleteShader": (None, [C.c_uint]),
    "glCreateProgram": (C.c_uint, []),
    "glAttachShader": (None, [C.c_uint, C.c_uint]),
    "glLinkProgram": (None, [C.c_uint]),
    "glGetProgramiv": (None, [C.c_uint, C.c_uint, C.POINTER(C.c_int)]),
    "glGetProgramInfoLog": (None, [C.c_uint, C.c_int, C.c_void_p, C.c_char_p]),
    "glUseProgram": (None, [C.c_uint]),
    "glDeleteProgram": (None, [C.c_uint]),
    "glGetUniformLocation": (C.c_int, [C.c_uint, C.c_char_p]),
    "glUniform1i": (None, [C.c_int, C.c_int]),
    "glUniform2i": (None, [C.c_int, C.c_int, C.c_int]),
    "glUniform1f": (None, [C.c_int, C.c_float]),
    "glUniform2f": (None, [C.c_int, C.c_float, C.c_float]),
    "glUniform3f": (None, [C.c_int, C.c_float, C.c_float, C.c_float]),
    "glUniform4f": (None, [C.c_int, C.c_float, C.c_float, C.c_float, C.c_float]),
    "glUniform1fv": (None, [C.c_int, C.c_int, C.c_void_p]),
    "glUniform3fv": (None, [C.c_int, C.c_int, C.c_void_p]),
    "glUniform4fv": (None, [C.c_int, C.c_int, C.c_void_p]),
    "glGenTextures": (None, [C.c_int, C.POINTER(C.c_uint)]),
    "glDeleteTextures": (None, [C.c_int, C.POINTER(C.c_uint)]),
    "glBindTexture": (None, [C.c_uint, C.c_uint]),
    "glActiveTexture": (None, [C.c_uint]),
    "glTexParameteri": (None, [C.c_uint, C.c_uint, C.c_int]),
    "glTexImage2D": (None, [C.c_uint, C.c_int, C.c_int, C.c_int, C.c_int, C.c_int, C.c_uint, C.c_uint, C.c_void_p]),
    "glGenerateMipmap": (None, [C.c_uint]),
    "glTexImage3D": (None, [C.c_uint, C.c_int, C.c_int, C.c_int, C.c_int, C.c_int, C.c_int, C.c_uint, C.c_uint, C.c_void_p]),
    "glTexSubImage2D": (None, [C.c_uint, C.c_int, C.c_int, C.c_int, C.c_int, C.c_int, C.c_uint, C.c_uint, C.c_void_p]),
    "glPixelStorei": (None, [C.c_uint, C.c_int]),
    "glGenFramebuffers": (None, [C.c_int, C.POINTER(C.c_uint)]),
    "glDeleteFramebuffers": (None, [C.c_int, C.POINTER(C.c_uint)]),
    "glBindFramebuffer": (None, [C.c_uint, C.c_uint]),
    "glFramebufferTexture2D": (None, [C.c_uint, C.c_uint, C.c_uint, C.c_uint, C.c_int]),
    "glCheckFramebufferStatus": (C.c_uint, [C.c_uint]),
    "glGenVertexArrays": (None, [C.c_int, C.POINTER(C.c_uint)]),
    "glBindVertexArray": (None, [C.c_uint]),
    "glDrawArrays": (None, [C.c_uint, C.c_int, C.c_int]),
    "glViewport": (None, [C.c_int, C.c_int, C.c_int, C.c_int]),
    "glScissor": (None, [C.c_int, C.c_int, C.c_int, C.c_int]),
    "glBlitFramebuffer": (None, [C.c_int] * 8 + [C.c_uint, C.c_uint]),
    "glEnable": (None, [C.c_uint]),
    "glDisable": (None, [C.c_uint]),
    "glBlendFunc": (None, [C.c_uint, C.c_uint]),
    "glClearColor": (None, [C.c_float, C.c_float, C.c_float, C.c_float]),
    "glClear": (None, [C.c_uint]),
    "glFlush": (None, []),
    "glFinish": (None, []),
    "glFenceSync": (C.c_void_p, [C.c_uint, C.c_uint]),
    "glDeleteSync": (None, [C.c_void_p]),
    "glClientWaitSync": (C.c_uint, [C.c_void_p, C.c_uint, C.c_uint64]),
    "glReadPixels": (None, [C.c_int, C.c_int, C.c_int, C.c_int, C.c_uint, C.c_uint, C.c_void_p]),
}


class ErrorGL(RuntimeError):
    pass


def cargar():
    """Carga libOpenGL y deja las funciones como gl.glAlgo. Lanza OSError si no hay GL."""
    global _lib
    if _lib is not None:
        return
    lib = C.CDLL("libOpenGL.so.0")
    for nombre, (res, args) in _FIRMAS.items():
        f = getattr(lib, nombre)
        f.restype, f.argtypes = res, args
        globals()[nombre] = f
    _lib = lib


def error(donde=""):
    """Lanza ErrorGL si GL apuntó algún error desde la última vez."""
    e = glGetError()  # noqa: F821
    if e:
        while glGetError():  # noqa: F821
            pass
        raise ErrorGL(f"error de GL 0x{e:04x} {donde}".strip())


def info():
    return {k: (glGetString(v) or b"").decode() for k, v in (("version", VERSION), ("renderer", RENDERER), ("vendor", VENDOR))}  # noqa: F821


def _compilar(tipo, fuente):
    s = glCreateShader(tipo)  # noqa: F821
    b = fuente.encode()
    glShaderSource(s, 1, C.byref(C.c_char_p(b)), None)  # noqa: F821
    glCompileShader(s)  # noqa: F821
    ok = C.c_int()
    glGetShaderiv(s, COMPILE_STATUS, C.byref(ok))  # noqa: F821
    if not ok.value:
        n = C.c_int()
        glGetShaderiv(s, INFO_LOG_LENGTH, C.byref(n))  # noqa: F821
        log = C.create_string_buffer(max(1, n.value))
        glGetShaderInfoLog(s, n.value, None, log)  # noqa: F821
        glDeleteShader(s)  # noqa: F821
        raise ErrorGL("shader que no compila:\n" + log.value.decode(errors="replace"))
    return s


VERT_PANTALLA = """#version 330 core
out vec2 uv;
// un triángulo que cubre todo el destino; uv: (0,0) arriba a la izquierda, (1,1) abajo a la derecha. GTK toma la
// fila 0 de una textura GL (la de y = -1 en el FBO) como la de arriba: uv.y = 0 va ahí, y nadie tiene que voltear nada
void main() {
    vec2 p = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2);  // (0,0), (2,0), (0,2): el triángulo tapa todo [0,1]²
    uv = p;
    gl_Position = vec4(p * 2.0 - 1.0, 0.0, 1.0);
}
"""


def programa(frag, vert=VERT_PANTALLA):
    """Compila y enlaza; devuelve un Programa (con caché de uniformes)."""
    vs, fs = _compilar(VERTEX_SHADER, vert), _compilar(FRAGMENT_SHADER, frag)
    p = glCreateProgram()  # noqa: F821
    glAttachShader(p, vs)  # noqa: F821
    glAttachShader(p, fs)  # noqa: F821
    glLinkProgram(p)  # noqa: F821
    glDeleteShader(vs)  # noqa: F821
    glDeleteShader(fs)  # noqa: F821
    ok = C.c_int()
    glGetProgramiv(p, LINK_STATUS, C.byref(ok))  # noqa: F821
    if not ok.value:
        n = C.c_int()
        glGetProgramiv(p, INFO_LOG_LENGTH, C.byref(n))  # noqa: F821
        log = C.create_string_buffer(max(1, n.value))
        glGetProgramInfoLog(p, n.value, None, log)  # noqa: F821
        raise ErrorGL("programa que no enlaza:\n" + log.value.decode(errors="replace"))
    return Programa(p)


class Programa:
    def __init__(self, pid):
        self.id = pid
        self.locs = {}

    def usar(self):
        glUseProgram(self.id)  # noqa: F821

    def loc(self, nombre):
        if nombre not in self.locs:
            self.locs[nombre] = glGetUniformLocation(self.id, nombre.encode())  # noqa: F821
        return self.locs[nombre]

    def u(self, nombre, *v):
        """Uniforme float (1–4 componentes), o un array de numpy float32 (vec3/vec4 en filas, o floats)."""
        l_ = self.loc(nombre)
        if l_ < 0:
            return
        if len(v) == 1 and isinstance(v[0], np.ndarray):
            a = np.ascontiguousarray(v[0], np.float32)
            n = a.shape[-1] if a.ndim == 2 else 1
            f = {1: glUniform1fv, 3: glUniform3fv, 4: glUniform4fv}[n]  # noqa: F821
            f(l_, a.size // n, a.ctypes.data)
            return
        f = (glUniform1f, glUniform2f, glUniform3f, glUniform4f)[len(v) - 1]  # noqa: F821
        f(l_, *map(float, v))

    def tex3(self, nombre, unidad, tid):
        """Textura 3D tid en la unidad indicada, como sampler3D `nombre`."""
        glActiveTexture(TEXTURE0 + unidad)  # noqa: F821
        glBindTexture(TEXTURE_3D, tid)  # noqa: F821
        l_ = self.loc(nombre)
        if l_ >= 0:
            glUniform1i(l_, unidad)  # noqa: F821

    def tex(self, nombre, unidad, tid):
        """Textura tid en la unidad indicada, como sampler2D `nombre`."""
        glActiveTexture(TEXTURE0 + unidad)  # noqa: F821
        glBindTexture(TEXTURE_2D, tid)  # noqa: F821
        l_ = self.loc(nombre)
        if l_ >= 0:
            glUniform1i(l_, unidad)  # noqa: F821


_FORMATOS = {  # (dtype, canales) → (formato interno, formato, tipo)
    (np.dtype(np.uint8), 1): (R8, RED, UNSIGNED_BYTE),
    (np.dtype(np.uint8), 3): (RGB8, RGB, UNSIGNED_BYTE),
    (np.dtype(np.uint8), 4): (RGBA8, RGBA, UNSIGNED_BYTE),
    (np.dtype(np.float16), 1): (R16F, RED, HALF_FLOAT),
    (np.dtype(np.float16), 2): (RG16F, RG, HALF_FLOAT),
    (np.dtype(np.float16), 3): (RGB16F, RGB, HALF_FLOAT),
    (np.dtype(np.float16), 4): (RGBA16F, RGBA, HALF_FLOAT),
    (np.dtype(np.float32), 1): (R32F, RED, FLOAT),
    (np.dtype(np.float32), 4): (RGBA32F, RGBA, FLOAT),
}


def textura(arr, filtro=LINEAR, envolver=CLAMP_TO_EDGE, tid=None):
    """Sube un array (h, w) o (h, w, c) a una textura (nueva, o tid si se da) y devuelve su id."""
    a = np.ascontiguousarray(arr)
    if a.dtype == np.float64:
        a = a.astype(np.float32)
    if a.dtype == np.int16:
        a = a.astype(np.float32)
    h, w = a.shape[:2]
    c_ = 1 if a.ndim == 2 else a.shape[2]
    fi, fo, ti = _FORMATOS[(a.dtype, c_)]
    if tid is None:
        t = C.c_uint()
        glGenTextures(1, C.byref(t))  # noqa: F821
        tid = t.value
    glBindTexture(TEXTURE_2D, tid)  # noqa: F821
    glPixelStorei(UNPACK_ALIGNMENT, 1)  # noqa: F821
    glTexImage2D(TEXTURE_2D, 0, fi, w, h, 0, fo, ti, a.ctypes.data)  # noqa: F821
    for p_, v in ((TEXTURE_MIN_FILTER, filtro), (TEXTURE_MAG_FILTER, filtro), (TEXTURE_WRAP_S, envolver), (TEXTURE_WRAP_T, envolver)):
        glTexParameteri(TEXTURE_2D, p_, v)  # noqa: F821
    return tid


def rellenar(d, arr):
    """Copia un array RGBA de 8 bits en un Destino de su mismo tamaño."""
    a = np.ascontiguousarray(arr)
    assert a.shape == (d.h, d.w, 4) and a.dtype == np.uint8
    glBindTexture(TEXTURE_2D, d.tex)  # noqa: F821
    glPixelStorei(UNPACK_ALIGNMENT, 1)  # noqa: F821
    glTexSubImage2D(TEXTURE_2D, 0, 0, 0, d.w, d.h, RGBA, UNSIGNED_BYTE, a.ctypes.data)  # noqa: F821


BLOQUE = 16  # px (y en gpu.BLOQUES_GLSL)


def en_bloques(arr):
    """(M1) Un mapa grande y con muchos huecos, guardado por bloques de 16 × 16 px: solo los distintos (los vacíos y los repetidos,
    una vez), con su índice en las primeras filas de la misma textura (dos téxeles por bloque: columna y fila de la baldosa). En el
    shader se lee con bloque(s, p) en vez de texelFetch(s, p, 0): el mismo valor, sin redondear nada."""
    B = BLOQUE
    a = np.asarray(arr)
    a = a[..., None] if a.ndim == 2 else a
    if a.shape[2] == 3:  # (la gráfica no tiene RGB de 16 bits: lo guarda como RGBA de todas formas)
        a = np.concatenate([a, np.zeros(a.shape[:2] + (1,), a.dtype)], -1)
    h, w, n = a.shape
    nby, nbx = -(-h // B), -(-w // B)
    donde, sitio, idx = {}, [np.zeros((B, B, n), a.dtype)], np.zeros((nby, nbx), np.int64)
    for j in range(nby):  # por filas de bloques: sin otra copia entera del mapa
        fila = a[j * B : (j + 1) * B]
        if fila.shape[0] < B or w % B:
            f2 = np.zeros((B, nbx * B, n), a.dtype)
            f2[: fila.shape[0], :w] = fila
            fila = f2
        bl = fila.reshape(B, nbx, B, n).swapaxes(0, 1)
        for i in np.nonzero(bl.any(axis=(1, 2, 3)))[0]:
            clave = bl[i].tobytes()
            k = donde.get(clave)
            if k is None:
                k = donde[clave] = len(sitio)
                sitio.append(bl[i].copy())
            idx[j, i] = k
    cols = max(-(-2 * nbx // B), int(np.ceil(np.sqrt(len(sitio)))))
    cab = -(-nby // B)  # filas de baldosas que ocupa el índice
    filas = cab + -(-len(sitio) // cols)
    if max(cols, filas) > 2048:  # (un float16 no llega más allá sin redondear)
        raise ValueError(f"demasiados bloques: {len(sitio)}")
    out = np.zeros((filas * B, cols * B, n), a.dtype)
    for k, b in enumerate(sitio):
        y, x = (cab + k // cols) * B, (k % cols) * B
        out[y : y + B, x : x + B] = b
    out[: nby, 0 : 2 * nbx : 2, 0] = idx % cols
    out[: nby, 1 : 2 * nbx : 2, 0] = cab + idx // cols
    return out if n > 1 else out[..., 0]


def textura3d(arr, filtro=LINEAR, envolver=REPEAT):
    """Sube un array (d, h, w, c) a una textura 3D (nueva), con sus mipmaps (lo lejano, sin parpadeo: textureLod), y
    devuelve su id (K2 bis: el ruido de las nubes)."""
    a = np.ascontiguousarray(arr)
    d, h, w = a.shape[:3]
    c_ = 1 if a.ndim == 3 else a.shape[3]
    fi, fo, ti = _FORMATOS[(a.dtype, c_)]
    t = C.c_uint()
    glGenTextures(1, C.byref(t))  # noqa: F821
    glBindTexture(TEXTURE_3D, t.value)  # noqa: F821
    glPixelStorei(UNPACK_ALIGNMENT, 1)  # noqa: F821
    glTexImage3D(TEXTURE_3D, 0, fi, w, h, d, 0, fo, ti, a.ctypes.data)  # noqa: F821
    glGenerateMipmap(TEXTURE_3D)  # noqa: F821
    for p_, v in ((TEXTURE_MIN_FILTER, LINEAR_MIPMAP_LINEAR if filtro == LINEAR else filtro), (TEXTURE_MAG_FILTER, filtro),
                  (TEXTURE_WRAP_S, envolver), (TEXTURE_WRAP_T, envolver), (TEXTURE_WRAP_R, envolver)):
        glTexParameteri(TEXTURE_3D, p_, v)  # noqa: F821
    return t.value


def borrar_textura(tid):
    t = C.c_uint(tid)
    glDeleteTextures(1, C.byref(t))  # noqa: F821


class Destino:
    """Una textura RGBA8 con su FBO: el shader pinta aquí y GTK la usa como Gdk.GLTexture."""

    def __init__(self, w, h, formato=RGBA8):
        self.w, self.h = w, h
        self.tex = C.c_uint()
        glGenTextures(1, C.byref(self.tex))  # noqa: F821
        glBindTexture(TEXTURE_2D, self.tex)  # noqa: F821
        tipo = UNSIGNED_BYTE if formato == RGBA8 else HALF_FLOAT
        glTexImage2D(TEXTURE_2D, 0, formato, w, h, 0, RGBA, tipo, None)  # noqa: F821
        for p_, v in ((TEXTURE_MIN_FILTER, LINEAR), (TEXTURE_MAG_FILTER, LINEAR), (TEXTURE_WRAP_S, CLAMP_TO_EDGE), (TEXTURE_WRAP_T, CLAMP_TO_EDGE)):
            glTexParameteri(TEXTURE_2D, p_, v)  # noqa: F821
        self.fbo = C.c_uint()
        glGenFramebuffers(1, C.byref(self.fbo))  # noqa: F821
        glBindFramebuffer(FRAMEBUFFER, self.fbo)  # noqa: F821
        glFramebufferTexture2D(FRAMEBUFFER, COLOR_ATTACHMENT0, TEXTURE_2D, self.tex, 0)  # noqa: F821
        st = glCheckFramebufferStatus(FRAMEBUFFER)  # noqa: F821
        glBindFramebuffer(FRAMEBUFFER, 0)  # noqa: F821
        if st != FRAMEBUFFER_COMPLETE:
            self.borrar()
            raise ErrorGL(f"FBO incompleto (0x{st:04x})")

    def activar(self):
        glBindFramebuffer(FRAMEBUFFER, self.fbo)  # noqa: F821
        glViewport(0, 0, self.w, self.h)  # noqa: F821

    def leer(self):
        """Lo pintado, como array (h, w, 4) uint8, fila 0 arriba como lo ve GTK (para las pruebas)."""
        glBindFramebuffer(FRAMEBUFFER, self.fbo)  # noqa: F821
        glPixelStorei(PACK_ALIGNMENT, 1)  # noqa: F821
        out = np.empty((self.h, self.w, 4), np.uint8)
        glReadPixels(0, 0, self.w, self.h, RGBA, UNSIGNED_BYTE, out.ctypes.data)  # noqa: F821
        glBindFramebuffer(FRAMEBUFFER, 0)  # noqa: F821
        return out

    def borrar(self):
        glDeleteFramebuffers(1, C.byref(self.fbo))  # noqa: F821
        glDeleteTextures(1, C.byref(self.tex))  # noqa: F821


_vao = None


def _vacio():
    global _vao
    if _vao is None:
        v = C.c_uint()
        glGenVertexArrays(1, C.byref(v))  # noqa: F821
        _vao = v.value
    glDisable(DEPTH_TEST)  # noqa: F821
    glDisable(SCISSOR_TEST)  # noqa: F821
    glBindVertexArray(_vao)  # noqa: F821


def dibujar(franjas=None):
    """Pinta el triángulo que cubre el destino activo con el programa en uso (sin mezcla: el shader decide todo). franjas: (ancho, alto,
    cuántas), lo mismo en varios dibujos: entre uno y otro la gráfica atiende al compositor (con uno de 10 ms, el escritorio da tirones)."""
    _vacio()
    glDisable(BLEND)  # noqa: F821
    if franjas is None:
        glDrawArrays(TRIANGLES, 0, 3)  # noqa: F821
    else:
        w, h, n = franjas
        paso = max(2, -(-h // n) + 1 & ~1)  # (par: las derivadas del shader van de dos en dos filas)
        glEnable(SCISSOR_TEST)  # noqa: F821
        try:
            for y in range(0, h, paso):
                glScissor(0, y, w, min(paso, h - y))  # noqa: F821
                glDrawArrays(TRIANGLES, 0, 3)  # noqa: F821
                glFlush()  # noqa: F821
        finally:
            glDisable(SCISSOR_TEST)  # noqa: F821
    glBindVertexArray(0)  # noqa: F821


def sumar_puntos(n):
    """n puntos de 1 px (el vértice los coloca con gl_VertexID), sumados encima de lo que haya (mezcla ONE, ONE)."""
    _vacio()
    glEnable(BLEND)  # noqa: F821
    glBlendFunc(ONE, ONE)  # noqa: F821
    glDrawArrays(POINTS, 0, n)  # noqa: F821
    glDisable(BLEND)  # noqa: F821
    glBindVertexArray(0)  # noqa: F821


def sumar_encima(prog, tid, rect, op, primero=False):
    """La textura tid en ese rectángulo (x, y, ancho, alto en px del destino activo), encima de lo que haya (premultiplicada).
    El programa, en uso, con «pieza» y «op» (laguna_copia.frag)."""
    _vacio()
    x, y, w, h = rect
    x0, y0 = int(round(x)), int(round(y))
    glViewport(x0, y0, max(1, int(round(x + w)) - x0), max(1, int(round(y + h)) - y0))  # noqa: F821
    prog.tex("pieza", 0, tid)
    prog.u("op", op)
    if primero:
        glDisable(BLEND)  # noqa: F821
    else:
        glEnable(BLEND)  # noqa: F821
        glBlendFunc(ONE, 0x0303)  # noqa: F821 (ONE_MINUS_SRC_ALPHA)
    glDrawArrays(TRIANGLES, 0, 3)  # noqa: F821
    glDisable(BLEND)  # noqa: F821
    glBindVertexArray(0)  # noqa: F821


def copiar(de, a, rect, zona, alto=None):
    """Lo pintado en el destino `de` (que va en rect: x, y, ancho, alto) en la zona del destino `a` (que la cubre entera), a su
    tamaño; lo de fuera, a cero. Por framebuffer y no como textura: una que GTK ya exportó una vez se escribe bien, pero al
    muestrearla sale troceada, aunque se acabe de pintar otra vez.
    alto: el de `de` si no estuviera recortado por abajo (el cielo); lo que le falta lo recorta GL, sin mover la escala."""
    a.activar()
    limpiar()
    x0, y0, x1, y1 = max(rect[0], zona[0]), max(rect[1], zona[1]), min(rect[0] + rect[2], zona[0] + zona[2]), min(rect[1] + rect[3], zona[1] + zona[3])
    if x1 > x0 and y1 > y0:
        ex, zx, zy = de.w / rect[2], a.w / zona[2], a.h / zona[3]
        ey = (alto or de.h) / rect[3]
        glBindFramebuffer(0x8CA8, de.fbo)  # noqa: F821 (READ_FRAMEBUFFER)
        glBindFramebuffer(0x8CA9, a.fbo)  # noqa: F821 (DRAW_FRAMEBUFFER)
        glBlitFramebuffer(*(int(round(v)) for v in ((x0 - rect[0]) * ex, (y0 - rect[1]) * ey, (x1 - rect[0]) * ex, (y1 - rect[1]) * ey,  # noqa: F821
                                                    (x0 - zona[0]) * zx, (y0 - zona[1]) * zy, (x1 - zona[0]) * zx, (y1 - zona[1]) * zy)),
                          COLOR_BUFFER_BIT, LINEAR)
    glBindFramebuffer(FRAMEBUFFER, 0)  # noqa: F821


def limpiar():
    """El destino activo, a cero."""
    glClearColor(0.0, 0.0, 0.0, 0.0)  # noqa: F821
    glClear(COLOR_BUFFER_BIT)  # noqa: F821
