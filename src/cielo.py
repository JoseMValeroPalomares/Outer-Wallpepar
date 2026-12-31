"""
Cielo vivo: la estrella del ciclo, su sistema planetario, su actividad y los eventos raros.

Lo usan cielo_vivo.py (capa en vivo sobre awww) y generate.py (pruebas: --prueba, --evento).
Todo se dibuja como «sprites» RGBA premultiplicados: el RGB se suma a lo que haya debajo (luz) y el
alfa tapa (siluetas, discos). Los parámetros están al principio de generate.py.
"""

import datetime as dt
import json
import math
import os
import threading
import time
from pathlib import Path

import cairo
import numpy as np

import ciclo_estrella as ce
import estilo
import generate as g
import hilos
from generate import F32, LUMA, TAU, Ruido, mezcla_paradas, smoothstep, ss

PASO_S = g.SEGUNDOS_CICLO / g.PASOS
FECHA_FORZADA = None  # «MM-DD» para probar el calendario sin esperar (outer-evento --fecha)


def hoy(t):
    return FECHA_FORZADA or time.strftime("%m-%d", time.localtime(t))


def en_año(y, mm, dd):
    """El día mm-dd del año y. El 29 de febrero, en los años que no son bisiestos, se celebra el 1 de marzo."""
    try:
        return dt.date(y, mm, dd)
    except ValueError:
        return dt.date(y, 3, 1)


def proxima_fecha(mm, dd, desde):
    """La próxima vez, desde «desde» (incluido), que toca la fecha anual mm-dd (con el 29-02 bien llevado)."""
    d = en_año(desde.year, mm, dd)
    return d if d >= desde else en_año(desde.year + 1, mm, dd)


def toca_hoy(dia, t):
    """¿Toca hoy la fecha anual «mm-dd»? Un 29-02 toca el 1 de marzo de los años no bisiestos (y con la fecha forzada
    de una prueba, el día tal cual)."""
    if dia == hoy(t):
        return True
    if FECHA_FORZADA:
        return False
    mm, dd = map(int, dia.split("-"))
    return en_año(time.localtime(t).tm_year, mm, dd).strftime("%m-%d") == hoy(t)


def lluvia_real(t):
    """La lluvia de estrellas real de hoy (su configuración), si la hay."""
    d = hoy(t)
    for ll in g.LLUVIAS_REALES:
        if ll["desde"] <= d <= ll["hasta"]:
            return ll
    return None


_FECHAS = [None, []]
import rutas  # noqa: E402

CERROJO_MAPAS = threading.Lock()  # leer del archivo un mapa soltado (Cielo.__getattr__)

RUTA_FECHAS = rutas.FECHAS


def fechas_anuales():
    """Las de fechas.toml ({nombre, dia «MM-DD», tipo}); se relee solo si cambia. «dia» se escribe «DD-MM»."""
    ruta = RUTA_FECHAS
    try:
        m = ruta.stat().st_mtime
    except OSError:
        return []
    if _FECHAS[0] != m:
        import tomllib
        try:
            with open(ruta, "rb") as f:
                datos = tomllib.load(f).get("fechas", [])
        except (OSError, ValueError):
            datos = []
        out = []
        for d in datos:
            try:
                dd, mm = str(d.get("dia", "")).split("-")
                out.append(dict(nombre=str(d.get("nombre", "")), dia=f"{int(mm):02d}-{int(dd):02d}", tipo=d.get("tipo", "especial")))
            except ValueError:
                continue
        _FECHAS[:] = [m, out]
    return _FECHAS[1]


def fecha_especial(t):
    return any(f["dia"] == hoy(t) for f in fechas_anuales())
# Renacimiento al empezar cada ciclo (s del ciclo): la energía vuelve hacia el centro, se enciende la estrella
# nueva, crece, y del disco protoplanetario vuelven a formarse los planetas.
# (K6.1) la vida de la estrella del ciclo: ciclo_estrella.py
IGNICION = ce.IGNICION
CRECE = (ce.IGNICION, ce.IGNICION + 30)  # (la estrella ya encendida y asentada)
DISCO = ce.DISCO
PLANETAS_SE_FORMAN = ce.PLANETAS_SE_FORMAN
FIN_ESTRELLA = ce.FIN  # en ese segundo del ciclo empieza la supernova


class Sprite:
    __slots__ = ("x", "y", "arr", "escala", "opacidad", "clave", "bandas")

    def __init__(self, x, y, arr, escala=1, opacidad=1.0, clave=None, bandas=None):
        # x, y pueden tener decimales: la capa en vivo coloca con precisión de subpíxel (movimiento suave)
        self.x, self.y, self.arr, self.escala, self.opacidad, self.clave = float(x), float(y), arr, escala, opacidad, clave
        self.bandas = bandas  # [(y0, y1, dx0, dx1)]: franjas cizalladas (lo que mueve el viento, viento.py)


# ── lo que no cambia, en 8 bits ──
# El tramado fijo con el que un sprite pasa a su textura (cielo_vivo.textura): sin él, los degradados tenues hacen bandas.
TRAMA = (np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], F32) / 16 - 0.5) / 255


def tramar(h, w, franja, sal):
    """Deja en sal (h, w, 4) uint8 una imagen que se da por franjas: franja(a, b) → sus filas a…b (float premultiplicado)."""
    paso = max(4, min(256, (1 << 18) // max(1, w) // 4 * 4, -(-h // 4) * 4))  # (múltiplo de 4: el tramado)
    d = np.tile(TRAMA, (paso // 4, w // 4 + 1))[:, :w, None]
    for a in range(0, h, paso):
        b = min(h, a + paso)
        x = np.add(franja(a, b), d[: b - a], dtype=F32)
        x *= 255
        x += 0.5
        sal[a:b] = np.minimum(np.maximum(x, 0, out=x), 255, out=x)
    return sal


def en_8bits(arr):
    """El sprite como quedará en su textura (ya tramado): la misma imagen en la cuarta parte de memoria. Para lo que no
    se vuelve a tocar (R4)."""
    h, w = arr.shape[:2]
    return tramar(h, w, lambda a, b: arr[a:b], np.empty((h, w, 4), np.uint8))


def en_float(arr):
    return arr.astype(F32) / 255 if arr.dtype == np.uint8 else arr


def piezas(arr, hueco=32):
    """Un sprite grande y casi vacío, en trozos con lo que tiene algo: [(x, y, trozo)]. Corta solo por huecos vacíos de
    más de `hueco` px, con un margen vacío alrededor (al escalar no se notan los bordes), y en múltiplos de 4 (el mismo
    tramado que entero)."""
    hay = arr.any(axis=2) if arr.ndim == 3 else arr != 0
    H, W = hay.shape
    out = []

    def tramos(v):  # [(ini, fin)] de lo que hay, juntando lo que está a menos de `hueco`
        i = np.nonzero(v)[0]
        cortes = np.nonzero(np.diff(i) > hueco)[0]
        return list(zip(i[np.r_[0, cortes + 1]], i[np.r_[cortes, len(i) - 1]] + 1)) if len(i) else []

    def partir(y0, y1, x0, x1):
        eje = (y1 - y0) > (x1 - x0)
        for _ in range(2):  # por el lado largo; si por ahí no hay huecos, por el otro
            ts = tramos(hay[y0:y1, x0:x1].any(axis=1 if eje else 0))
            if not ts:
                return
            if len(ts) > 1:
                for a, b in ts:
                    partir(*((y0 + a, y0 + b, x0, x1) if eje else (y0, y1, x0 + a, x0 + b)))
                return
            a, b = ts[0]
            y0, y1, x0, x1 = (y0 + a, y0 + b, x0, x1) if eje else (y0, y1, x0 + a, x0 + b)
            eje = not eje
        ya, yb, xa, xb = max(0, y0 - 1) // 4 * 4, min(H, -(-(y1 + 1) // 4) * 4), max(0, x0 - 1) // 4 * 4, min(W, -(-(x1 + 1) // 4) * 4)
        out.append((int(xa), int(ya), arr[ya:yb, xa:xb].copy()))
    partir(0, H, 0, W)
    return out


class Mosaico(Sprite):
    """Una tesela que se repite por toda la pantalla, con su origen en (x, y) (la lluvia, la nieve): GTK la repite en
    un solo nodo (antes, un sprite por tesela: ~100 por capa)."""
    __slots__ = ()


def repetir(a, x, y, W, H):
    """La tesela a (h, w, 4) repetida en W × H con una de sus copias en (x, y) (como el nodo de repetición de GTK)."""
    h, w = a.shape[:2]
    iy = (np.arange(H) - int(round(y))) % h
    ix = (np.arange(W) - int(round(x))) % w
    return a[iy][:, ix]


def componer(img, sprites):
    """Compone los sprites sobre una imagen (pruebas sin pantalla)."""
    H, W = img.shape[:2]
    for s in sprites:
        if isinstance(s, Mosaico):
            s = Sprite(0, 0, repetir(s.arr, s.x, s.y, W, H), opacidad=s.opacidad)
        a = en_float(s.arr)
        if s.escala != 1:
            a = g.ndimage.zoom(a, (s.escala, s.escala, 1), order=1)  # solo en pruebas (scipy, perezoso)
        if s.opacidad != 1:
            a = a * F32(s.opacidad)
        if getattr(s, "bandas", None):
            a = cizallar(a, s.y, s.bandas)
        h, w = a.shape[:2]
        sx, sy = int(round(s.x)), int(round(s.y))
        x0, y0 = max(0, sx), max(0, sy)
        x1, y1 = min(W, sx + w), min(H, sy + h)
        if x0 >= x1 or y0 >= y1:
            continue
        p = np.nan_to_num(a[y0 - sy : y1 - sy, x0 - sx : x1 - sx])
        z = img[y0:y1, x0:x1]
        z[:] = z * (1 - p[..., 3:4]) + p[..., :3]
    return img


def cizallar(a, y0, bandas):
    """Las franjas de un sprite, cada una desplazada en x de dx0 (arriba) a dx1 (abajo), como la capa en GTK."""
    h, w = a.shape[:2]
    ys = y0 + np.arange(h) + 0.5
    dx = np.zeros(h, F32)
    for ya, yb, da, db in bandas:
        m = (ys >= ya) & (ys < yb)
        dx[m] = da + (db - da) * (ys[m] - ya) / max(1e-6, yb - ya)
    xs = np.arange(w, dtype=F32)[None, :] - dx[:, None]
    x0 = np.floor(xs).astype(int)
    f = (xs - x0)[..., None]
    rows = np.arange(h)[:, None]
    def toma(xi):
        ok = ((xi >= 0) & (xi < w))[..., None]
        return np.where(ok, a[rows, np.clip(xi, 0, w - 1)], 0)
    return (toma(x0) * (1 - f) + toma(x0 + 1) * f).astype(a.dtype)


def malla(cx, cy, medio, S):
    """Rejilla sobremuestreada centrada en (cx, cy): origen entero, tamaño y coordenadas relativas."""
    x0, y0 = int(math.floor(cx - medio)), int(math.floor(cy - medio))
    n = int(math.ceil(2 * medio)) + 2
    g_ = (np.arange(n * S, dtype=F32) + 0.5) / S
    X, Y = np.meshgrid(x0 + g_ - cx, y0 + g_ - cy)
    return x0, y0, n, X, Y


def malla_centrada(cx, cy, medio, S):
    """Como malla, pero el centro cae exactamente en (cx, cy) y el origen tiene decimales."""
    n = int(math.ceil(2 * medio)) + 2
    g_ = (np.arange(n * S, dtype=F32) + 0.5) / S - n / 2
    X, Y = np.meshgrid(g_, g_)
    return cx - n / 2, cy - n / 2, n, X, Y


def reducir(a, n, S):
    return a.reshape(n, S, n, S, *a.shape[2:]).mean(axis=(1, 3))


def rgba(rgb, alfa):
    out = np.empty(rgb.shape[:2] + (4,), F32)
    out[..., :3], out[..., 3] = rgb, alfa
    return out


def cielofisico():
    import cielofisico as cf  # perezoso: cielofisico importa este módulo
    return cf


def dirv(ang):
    return math.cos(ang), math.sin(ang)


def a_celdas(v, q, h, w, relleno=0.0, como=np.mean):
    """v (alto, ancho) a 1/q en h × w celdas, con relleno donde no llega: por franjas, sin pasar el mapa entero a
    float32 (R4: eran dos copias de 35 MB cada vez)."""
    v = v[..., 0] if v.ndim == 3 else v
    out = np.empty((h, w), F32)
    paso = max(1, 256 // q)
    for i in range(0, h, paso):
        n = min(paso, h - i)
        pad = np.full((n * q, w * q), relleno, F32)
        tr = v[i * q : (i + n) * q, : w * q]
        pad[: tr.shape[0], : tr.shape[1]] = tr
        out[i : i + n] = como(pad.reshape(n, q, w, q), axis=(1, 3))
    return out


def proyectados(npz, datos, nombres):
    """Esos mapas de cielo.npz en archivos sueltos al lado (.nombre.npy) y proyectados en memoria: los mismos valores, pero
    el sistema los puede soltar y releer cuando quiera (R4: 34 MB menos que no se pueden recuperar). Si no se puede
    escribir, en la RAM como siempre."""
    out = {}
    for n in nombres:
        if n not in datos.files:
            continue
        ruta = Path(npz).with_name(f".{n}.npy")
        try:
            if not ruta.exists() or ruta.stat().st_mtime < Path(npz).stat().st_mtime:
                tmp = ruta.with_name(f".{n}.{os.getpid()}.tmp")
                with open(tmp, "wb") as f:
                    np.save(f, datos[n])
                os.replace(tmp, ruta)
            out[n] = np.asarray(np.load(ruta, mmap_mode="c" if estilo.SIERRA else "r"))
        except (OSError, ValueError):
            out[n] = datos[n]
    return out


def visible_media(c, q):
    """Cuánto cielo se ve (visible_fondo) en cada celda de q × q px, de (H // q + 1) × (W // q + 1). Compartida: no se
    escribe en ella."""
    medias = c.__dict__.setdefault("_vis_medias", {})
    if q not in medias:
        m = a_celdas(np.asarray(c.visible_fondo), q, c.H // q + 1, c.W // q + 1)
        m.flags.writeable = False
        medias[q] = m
    return medias[q]


def visible_en(c, ys, xs, cual="visible"):
    """Cuánto cielo se ve en esos sitios (trozos o listas de índices), en float32: se elige antes de convertir."""
    v = np.asarray(getattr(c, cual))
    v = v[..., 0] if v.ndim == 3 else v
    return np.asarray(v[ys, xs], F32)


class Cielo:
    def __init__(self, datos):
        """datos: W, H, k, sx, sy (estrella), perfil (la línea que se ve contra el cielo por columna: la cúpula o una
        colina lejana), cupula (el suelo de cerca, donde se apoyan las cosas), visible (cielo no tapado),
        lum (brillo del cielo sin estrellas), luz_cielo (cómo responde la escena a una luz desde arriba, franja
        desde y0), visible_fondo (el cielo también donde están los árboles y la hamaca, que van aparte: viento.py)."""
        self.__dict__.update(datos)
        if getattr(self, "visible_fondo", None) is None:
            self.visible_fondo = self.visible
        if getattr(self, "cupula", None) is None:  # (un cielo.npz de antes de la fase E: el suelo es la línea que se ve)
            self.cupula = self.perfil
        mc = getattr(self, "marco", None)  # (fase F) dónde cae el encuadre de antes en esta escena: x0, y0, ancho, alto
        self.mx0, self.my0, self.Wr, self.Hr = (float(v) for v in mc) if mc is not None else (0.0, 0.0, float(self.W), float(self.H))
        k = self.k
        self.R_gran = Ruido(70)
        self.R_plan = [Ruido(80 + i) for i in range(len(g.PLANETAS_SISTEMA))]
        self.R_ev = Ruido(90)
        lum = self.__dict__.pop("lum", None)  # el brillo del cielo solo se consulta punto a punto: a 1/4 basta
        if lum is not None:
            L = np.asarray(lum, F32).reshape(lum.shape[0], lum.shape[1], -1)[..., 0]
            h4, w4 = -(-L.shape[0] // 4), -(-L.shape[1] // 4)
            L = np.pad(L, ((0, h4 * 4 - L.shape[0]), (0, w4 * 4 - L.shape[1])), mode="edge")
            self.lum4 = L.reshape(h4, 4, w4, 4).mean(axis=(1, 3)).astype(np.float16)
            del L, lum
        self._orbitas = None
        self._claves = {}
        self.desfase = 0.0  # (antes, s que la supernova de awww empezaba tarde; K6.1: la pinta la capa, siempre 0)
        self.vida = ce.Vida(self)
        self.encima = []  # lo que va encima de todo (el deslumbramiento de la supernova)
        self._figura = (None, None)
        self.brindis = None  # (t0, duración): quien está en la hamaca levanta el brazo
        self._cache_planetas = {}  # i → (cuándo se hizo, (sprites, x, y))
        self._planetas_aparte = hilos.Aparte("planetas")

    def borde(self, x0, x1, ya=None, yb=None):
        """El borde iluminable del terreno (la franja de los primeros px bajo el perfil) en esas columnas (y filas)."""
        k = self.k
        bajo = np.arange(self.y0 if ya is None else ya, self.H if yb is None else yb, dtype=F32)[:, None] + 0.5 - self.perfil[None, x0:x1]
        return (smoothstep(-1 * k, 1 * k, bajo) * (1 - smoothstep(1.5 * k, 5 * k, bajo))).astype(np.float16)

    # ── posiciones en fracciones del encuadre de antes (lo mismo en el portátil; en la panorámica física, en su sitio) ──
    def en_x(self, f):
        return self.mx0 + f * self.Wr

    def en_y(self, f):
        return self.my0 + f * self.Hr

    # ── memoria: mapas de cielo.npz que ya viven en la GPU ──
    def soltar(self, *nombres):
        """Quita de la RAM estos mapas de cielo.npz (los que ya están en la GPU, o que casi nunca se usan). Si algo los
        vuelve a pedir (una pieza que vuelve a numpy, una tormenta), se leen otra vez del archivo (__getattr__)."""
        npz = self.__dict__.get("_npz")
        if npz is None:  # (sin archivo, en las pruebas: se quedan)
            return
        sueltos = self.__dict__.setdefault("_sueltos", set())
        for n in nombres:
            if self.__dict__.get(n) is not None:
                sueltos.add(n)  # (antes de quitarlo, y ahí se queda: otro hilo que lo pida sabe siempre que está en el archivo)
            self.__dict__.pop(n, None)

    def tiene(self, nombre):
        """¿Hay este mapa (en memoria o soltado)? Sin leerlo."""
        return self.__dict__.get(nombre) is not None or nombre in self.__dict__.get("_sueltos", ())

    def mapa(self, nombre):
        """Un mapa de cielo.npz: el que esté en memoria o, si se soltó, leído del archivo sin quedárselo (para lo que se
        prepara de vez en cuando, como el manto de nieve). None si no está."""
        v = self.__dict__.get(nombre)
        if v is not None or nombre not in self.__dict__.get("_sueltos", ()):
            return v
        with np.load(self.__dict__["_npz"]) as d:
            return self._leer_mapa(d, nombre) if nombre in d.files else None

    def _leer_mapa(self, datos, nombre):
        v = datos[nombre]
        if nombre == "dia_lejos" and "sierra" in self.__dict__:
            ys, xs, zona = self.sierra
            v[ys, xs] = zona
        return v

    def __getattr__(self, nombre):  # solo se llama si el atributo no está: un mapa soltado
        sueltos = self.__dict__.get("_sueltos")
        if not sueltos or nombre not in sueltos:  # (lo demás, sin esperar a nadie)
            raise AttributeError(nombre)
        with CERROJO_MAPAS:  # (dos hilos que piden el mismo: el segundo espera y se lleva el que leyó el primero)
            if nombre in self.__dict__:
                return self.__dict__[nombre]
            with np.load(self.__dict__["_npz"]) as d:
                if nombre not in d.files:  # (uno que no venía del archivo: el que lo hizo lo rehace)
                    sueltos.discard(nombre)
                    raise AttributeError(nombre)
                v = self._leer_mapa(d, nombre)
            self.__dict__[nombre] = v
            return v

    # ── tiempo del ciclo ──
    def u(self, tc):
        return min(1.0, max(0.0, tc / FIN_ESTRELLA))

    def actividad(self, tc):
        a, b = g.ACTIVIDAD
        return a + (b - a) * self.u(tc) ** 2

    def radio(self, tc):
        return self.vida.radio(tc)

    def color(self, tc):
        return self.vida.color(min(tc, FIN_ESTRELLA - 1e-3))

    # ── la estrella (K6.1: ciclo_estrella.Vida) ──
    def instantanea(self, tk):
        """La gigante en tk (disco, corona y lo que pierde): (opacos, aditivos). Dos seguidas se funden (sprites)."""
        tc = tk % g.SEGUNDOS_CICLO
        ts = tc - FIN_ESTRELLA
        colapso = ss(0, ce.COLAPSO, ts) if ts > 0 else 0.0
        tg = min(tc, FIN_ESTRELLA - 1e-3)
        return self.vida.disco(tk, tg, self.vida.radio(tg), self.color(tg), self.vida.pulso(tk, tg), colapso)

    # ── planetas ──
    def posicion(self, p, t):
        a = p["a"] * self.k
        th = p["fase"] + TAU * ((t / p["periodo"]) % 1)
        x, y, z = a * math.cos(th), a * math.sin(th) * p["b"], a * math.sin(th) * math.sqrt(1 - p["b"] ** 2)
        c, s = math.cos(g.GIRO_SISTEMA), math.sin(g.GIRO_SISTEMA)
        return x * c - y * s, x * s + y * c, z

    def orbitas(self, R):
        """Las órbitas, como líneas finísimas (se rehacen solo si la estrella cambia de tamaño)."""
        if self._orbitas and abs(self._orbitas[0] - R) < 1.0 * self.k:
            return self._orbitas[1]
        k = self.k
        amax = max(p["a"] for p in g.PLANETAS_SISTEMA) * k + 6
        w = int(2 * amax)
        x0, y0 = int(self.sx - w / 2), int(self.sy - w / 2)
        if getattr(self, "_orb_lineas", None) is None:  # las líneas no cambian: solo, desde dónde se ven (R8)
            surf = cairo.ImageSurface(cairo.FORMAT_A8, w, w)
            ctx = cairo.Context(surf)
            ctx.set_line_width(0.7 * k)
            c, s = math.cos(g.GIRO_SISTEMA), math.sin(g.GIRO_SISTEMA)
            for p in g.PLANETAS_SISTEMA:
                a = p["a"] * k
                for i in range(361):
                    th = TAU * i / 360
                    x, y = a * math.cos(th), a * math.sin(th) * p["b"]
                    (ctx.move_to if i == 0 else ctx.line_to)(x * c - y * s + w / 2, x * s + y * c + w / 2)
                ctx.stroke()
            surf.flush()
            m = np.ndarray((w, surf.get_stride()), np.uint8, surf.get_data())[:, :w].astype(F32) / 255
            vis = self.visible[y0 : y0 + w, x0 : x0 + w]
            if vis.shape == m.shape:
                m *= vis
            ys, xs = np.nonzero(m)
            self._orb_lineas = (ys, xs, m[ys, xs], np.hypot(xs.astype(F32) + F32(0.5 - w / 2), ys.astype(F32) + F32(0.5 - w / 2)))
        spr = Sprite(x0, y0, en_8bits(self._orbitas_float(R, w)), clave="orbitas")
        self._orbitas = (R, spr)
        return spr

    def _orbitas_float(self, R, w):
        ys, xs, fuerza, lejos = self._orb_lineas
        m = np.zeros((w, w), F32)
        m[ys, xs] = fuerza * smoothstep(R * 1.05, R * 1.5, lejos)
        return rgba(m[..., None] * g.con_lum((0.7, 0.78, 0.95), g.CONTRASTE["orbitas"]), np.zeros_like(m))

    def planeta(self, i, p, t, tc, col_estrella, visible=1.0, extra_luz=0.0):
        k = self.k
        x, y, z = self.posicion(p, t)
        dist3 = math.sqrt(x * x + y * y + z * z)
        r = p["radio"] * k
        anillos = p["tipo"] == "anillos"
        S = 4
        medio = r * (2.5 if anillos else 1.35) + 2
        fijo = self.__dict__.setdefault("_malla_planeta", {})  # (la malla va centrada en él: siempre la misma)
        if i not in fijo:
            _, _, n, X, Y = malla_centrada(0.0, 0.0, medio, S)
            U, V = X / r, Y / r
            rho = np.hypot(U, V)
            nz = np.sqrt(np.clip(1 - rho**2, 0, 1))
            fijo[i] = (n, U, V, rho, nz, np.arctan2(U, nz + 1e-6), np.arcsin(np.clip(-V, -1, 1)))
        n, U, V, rho, nz, lon0, lat = fijo[i]
        x0, y0 = self.sx + x - n / 2, self.sy + y - n / 2
        dentro = (rho < 1).astype(F32)
        L = -np.array([x, y, z]) / dist3
        term = smoothstep(-0.12, 0.32, U * L[0] + V * L[1] + nz * L[2])
        giro = TAU * ((t / p.get("rotacion", 400)) % 1)
        lon = lon0 + giro
        Rr = self.R_plan[i]
        base = np.asarray(p["color"], F32)
        # (2026-12-20) la superficie (el ruido, lo caro) solo donde se usa: fuera de 1,5 radios el color se multiplica por
        # cero (abajo). Con anillos, el recuadro mide 2,5 radios: así se calcula menos de un tercio, y sale lo mismo.
        cerca = rho < 1.5
        donde = np.nonzero(cerca) if cerca.mean() < 0.9 else None
        lo, la = (lon, lat) if donde is None else (lon[donde], lat[donde])

        def lleno(v):  # lo calculado en `donde`, en su sitio de la malla (fuera, cero: no se ve)
            if donde is None:
                return v
            out = np.zeros(rho.shape, F32)
            out[donde] = v
            return out
        if p["tipo"] in ("gas", "anillos"):
            bandas = 0.5 + 0.5 * np.sin(la * 11 + 2.2 * Rr.fbm(lo * 1.2, la * 3, 3))
            tex = lleno(0.72 + 0.4 * (bandas - 0.5) + 0.12 * Rr.fbm(lo * 4, la * 12, 2))[..., None]
            tinte = base * (0.85 + 0.3 * lleno(bandas)[..., None] * np.array((1.05, 0.98, 0.9), F32))
        elif p["tipo"] == "hielo":
            tex = lleno(0.86 + 0.18 * Rr.fbm(lo * 3, la * 3, 3) + 0.25 * smoothstep(0.55, 0.8, np.abs(la)))[..., None]
            tinte = base
        else:
            tex = lleno(0.7 + 0.45 * Rr.fbm(lo * 2.5, la * 2.5, 4)
                        - 0.2 * smoothstep(0.2, 0.5, Rr.fbm(lo * 5, la * 5, 2)))[..., None]
            tinte = base
        lum = p["brillo"] * (0.6 + 0.4 * (60 / max(p["a"], 30)) ** 0.5)
        rgb = tinte * col_estrella * tex * term[..., None] * lum
        calor = self.u(tc) ** 3 * max(0.0, 1 - p["a"] / 160)  # los interiores enrojecen junto a la gigante
        rgb = rgb + np.array((1.0, 0.3, 0.12), F32) * (calor * 0.22 * (0.4 + 0.6 * nz))[..., None] + extra_luz
        alfa = dentro
        if p["tipo"] != "hielo":  # atmósfera fina del lado iluminado
            fuera = np.clip(rho - 1, 0, None)
            borde = np.clip((U * L[0] + V * L[1]) / (rho + 1e-6) + 0.2, 0, 1)
            atm = np.exp(-fuera / 0.08) * (1 - dentro) * borde * 0.35 * lum
            rgb = rgb + (col_estrella * np.array((0.6, 0.8, 1.0), F32) * atm[..., None])
        rgb = rgb * (rho < 1.5)[..., None]
        if anillos:
            ca, sa = math.cos(0.35), math.sin(0.35)
            ru, rv = U * ca + V * sa, -U * sa + V * ca
            q = np.hypot(ru, rv / 0.3)
            dens = (smoothstep(1.4, 1.5, q) * (1 - smoothstep(2.25, 2.35, q)) * (0.55 + 0.45 * np.sin(q * 38))
                    * (1 - 0.8 * smoothstep(1.86, 1.9, q) * (1 - smoothstep(1.94, 1.98, q))))
            dens = dens * ~((rv < 0) & (rho < 1))
            luz_a = (0.55 + 0.45 * abs(L[2])) * lum * 0.8
            rgb = rgb * (1 - 0.6 * dens[..., None]) + base * col_estrella * (dens * luz_a)[..., None]
            alfa = np.maximum(alfa, dens * 0.6)
        out = [Sprite(x0, y0, rgba(reducir(rgb * visible, n, S), reducir(alfa * visible, n, S)))]
        if p.get("luna"):
            ml = p["luna"]
            th = TAU * ((t / ml["periodo"]) % 1)
            mx_, my_, mz_ = ml["a"] * k * math.cos(th), ml["a"] * k * math.sin(th) * 0.35, ml["a"] * k * math.sin(th)
            rl = ml["radio"] * k
            lx0, ly0, ln, LX, LY = malla_centrada(self.sx + x + mx_, self.sy + y + my_, rl + 2, S)
            lr = np.hypot(LX, LY) / rl
            ld = (lr < 1).astype(F32)
            lnz = np.sqrt(np.clip(1 - lr**2, 0, 1))
            p3 = np.array([x + mx_, y + my_, z + mz_])
            Ll = -p3 / np.linalg.norm(p3)
            lt = smoothstep(-0.1, 0.3, LX / rl * Ll[0] + LY / rl * Ll[1] + lnz * Ll[2])
            lrgb = np.asarray(ml["color"], F32) * col_estrella * (lt * ld * lum * 0.9)[..., None]
            luna = Sprite(lx0, ly0, rgba(reducir(lrgb * visible, ln, S), reducir(ld * visible, ln, S)))
            out = out + [luna] if mz_ > 0 else [luna] + out
        return out, z

    def _tomar_planeta(self):
        hecho = self._planetas_aparte.tomar()
        if hecho is not None:
            i, t_h, nuevo = hecho[0]
            if self._cache_planetas.get(i, (t_h,))[0] <= t_h:
                self._cache_planetas[i] = (t_h, nuevo)

    # ── todo junto ──
    def sprites(self, t, eventos=(), cada_estrella=0.0, cada_planeta=0.0, atenuar=1.0, noche=1.0, oscuro=0.0, fondo=0.3,
                dia=0.0):
        """Lo que hay que dibujar en el segundo t (de época). cada_*: cada cuánto se rehacen la estrella y los
        planetas (0 = siempre); entre medias se reutilizan (la capa en vivo ahorra CPU así)."""
        tc = t % g.SEGUNDOS_CICLO
        ev_estrella = [e for e in eventos if e.en_la_estrella]
        ev_cielo = [e for e in eventos if not e.en_la_estrella]
        k = self.k
        traseros, delanteros = [], []
        V = self.vida
        R, col = self.radio(tc), self.color(tc)
        cuerpo, halos = [], []
        ts = tc - FIN_ESTRELLA  # segundos desde que empezó la supernova (negativo antes)
        viva = ts < ce.COLAPSO + 0.05
        existe = viva and tc >= IGNICION - 1
        if existe:
            gg = V.gig(tc)
            if gg > 0:  # la gigante: un disco que cambia (dos instantáneas seguidas que se funden)
                if cada_estrella <= 0:
                    cuerpo, halos = self.instantanea(t)
                else:
                    paso = 0.35
                    i0 = math.floor(t / paso)
                    claves = [(paso, i0), (paso, i0 + 1)]
                    for cl_ in claves:
                        if cl_ not in self._claves:
                            self._claves[cl_] = self.instantanea(cl_[1] * cl_[0])
                    for cl_ in list(self._claves):
                        if cl_ not in claves:
                            del self._claves[cl_]
                    f = t / paso - i0
                    (oA, aA), (oB, aB) = self._claves[claves[0]], self._claves[claves[1]]
                    op = lambda s_, o: Sprite(s_.x, s_.y, s_.arr, s_.escala, s_.opacidad * o)  # noqa: E731
                    cuerpo = oA + [op(s_, f) for s_ in oB]  # el disco A opaco debajo: nada se transparenta
                    halos = [op(s_, 1 - f) for s_ in aA] + [op(s_, f) for s_ in aB]
                R = R * V.pulso(t, min(tc, FIN_ESTRELLA - 1e-3)) * (1 - 0.95 * (ss(0, ce.COLAPSO, ts) if ts > 0 else 0))
            nuc, luz = V.brillo(t, tc, R, col)
            cuerpo, halos = cuerpo + nuc, halos + luz
        forma = ss(PLANETAS_SE_FORMAN[0], PLANETAS_SE_FORMAN[1], tc)  # se forman del disco al empezar el ciclo
        onda = ce.onda(ts, k) if ts > 0 else -1
        R_engulle = R if ts <= 0 else ce.R_GIGANTE * k  # (los de dentro ya no están)
        restos = []
        rehecho = False  # (como mucho un planeta por fotograma, aunque hayan caducado varios a la vez)
        self._tomar_planeta()
        for i, p in enumerate(g.PLANETAS_SISTEMA):
            if p["a"] * k < R_engulle + p["radio"] * k * 0.5 and (viva or onda >= 0):
                continue  # engullido por la gigante
            x, y, z = self.posicion(p, t)
            d = math.hypot(x, y)
            vis, extra = forma, 0.0
            if onda >= 0:  # la onda expansiva los arrasa
                restos += V.restos_planetas(int(t // g.SEGUNDOS_CICLO), i, x, y, ts)
                if onda > d + 6 * k:
                    continue
                if onda > d - 10 * k:
                    extra = 0.6 * ss(d - 10 * k, d, onda)
                    vis = 1 - ss(d, d + 6 * k, onda)
            if vis <= 0.01 or (z < 0 and d < R * 1.02 and existe):
                continue
            t_c, cache = self._cache_planetas.get(i, (None, None))
            vale = cache is not None and cada_planeta > 0 and not extra and 0 <= t - t_c < 10 * cada_planeta
            if vale and t - t_c >= cada_planeta and not rehecho:  # caducado: el nuevo, en otro hilo (20–45 ms); mientras, el de antes
                rehecho = True
                self._planetas_aparte.pedir(lambda i=i, p=p, vis=vis, x=x, y=y: (i, t, (self.planeta(i, p, t, tc, col, vis)[0], x, y)))
                self._tomar_planeta()
                t_c, cache = self._cache_planetas[i]
            if vale:
                # mismo dibujo (fase y giro cambian despacio), pero en su posición de ahora, con decimales
                spr0, x_c, y_c = cache
                spr = [Sprite(s_.x + x - x_c, s_.y + y - y_c, s_.arr) for s_ in spr0]
                z_ = z
            else:
                rehecho = True
                spr, z_ = self.planeta(i, p, t, tc, col, vis, extra)
                # la primera vez, cada uno «caduca» en un momento distinto: no se rehacen todos en el mismo fotograma
                t_g = t - (i / len(g.PLANETAS_SISTEMA)) * cada_planeta if cache is None else t
                self._cache_planetas[i] = (t_g, (spr, x, y))
            if dia > 0.02:  # de día, como la Luna: la cara oscura no tapa el cielo (solo se ve lo iluminado)
                spr = [Sprite(s_.x, s_.y, self.sin_sombra(s_.arr, dia), s_.escala, s_.opacidad) for s_ in spr]
            (delanteros if z_ > 0 else traseros).extend(spr)
        actividad = []
        if existe:
            for ev in ev_estrella:  # protuberancias y llamaradas: solo en un recorte junto al evento
                actividad += ev.sprites_estrella(self, t, R, col)
        out, orbitas = [], []
        if viva and forma > 0.02:  # lo oculto: de noche algo más claras que el cielo; de día, algo más oscuras
            orb = self.orbitas(R)
            if oscuro < 1:
                orbitas.append(Sprite(orb.x, orb.y, orb.arr, 1, forma * (1 - oscuro)))
            if oscuro > 0:
                if getattr(self, "_orb_osc", (None,))[0] is not orb.arr:
                    self._orb_osc = (orb.arr, en_8bits(cielofisico().gemelo_oscuro(self._orbitas_float(self._orbitas[0], orb.arr.shape[0]) / F32(0.3))))
                orbitas.append(Sprite(orb.x, orb.y, self._orb_osc[1], 1, min(1.0, forma * oscuro * 0.3 / max(fondo, 0.05))))
        # (K6.1) detrás de todo, las nebulosas de las supernovas de antes y sus púlsares; luego el glóbulo y el disco
        # protoplanetario; la protoestrella y la ignición, delante; y la supernova
        out += V.nebulosas(t, ts) if V.activa else []
        glob, proto = V.renacer(t, tc) if tc < IGNICION + 25 else ([], [])
        dpp = V.disco_protoplanetario(tc)
        out += glob + ([dpp] if dpp is not None else [])
        sn, self.encima = V.supernova(t, ts) if ts > 0 and V.activa else ([], [])
        out += traseros + cuerpo + actividad + delanteros + halos + proto + restos + sn
        if atenuar < 0.999:  # de día, la estrella y su sistema se ven tenues y translúcidos, como la Luna (copias)
            out = [Sprite(s_.x, s_.y, self.translucido(s_.arr, dia) if dia > 0.02 else s_.arr, s_.escala, s_.opacidad * atenuar)
                   for s_ in out]
        out = orbitas + out
        for e in ev_cielo:
            spr = e.sprites(t)
            apaga = getattr(e, "nocturno", 0.0) * (1 - noche)  # meteoros, auroras, cometas…: de día, la luz del cielo los tapa
            if apaga > 0.01:
                spr = [Sprite(s_.x, s_.y, s_.arr, s_.escala, s_.opacidad * (1 - apaga)) for s_ in spr if s_ is not None]
            if e.aire:  # (J3) lo del cielo, junto al horizonte, más tenue: su luz cruza mucho más aire
                for s_ in spr:
                    if s_ is not None and s_.arr.shape[0] * s_.escala < 0.3 * self.H:  # (lo grande lo lleva por dentro)
                        s_.opacidad *= 1 - e.aire * self.aire(s_.y + s_.arr.shape[0] * s_.escala / 2)
            out += spr
        return out

    def translucido(self, arr, dia):
        """De día deja ver el cielo a través (alfa menor, la luz igual): un disco pálido, no una mancha gris."""
        if arr.dtype == np.uint8:  # (las nebulosas: solo luz, sin alfa que quitar)
            return arr
        cache = self.__dict__.setdefault("_translucido", {})
        clave = (id(arr), round(dia, 2))
        hit = cache.get(clave)
        if hit is not None and hit[0] is arr:
            return hit[1]
        if len(cache) > 64:
            cache.clear()
        a = np.asarray(arr, F32)
        # (los halos y lo que solo suma luz no tienen alfa que quitar: el mismo, sin copiarlo ni subirlo otra vez)
        nuevo = np.concatenate([a[..., :3], a[..., 3:] * F32(1 - 0.85 * dia)], -1) if a[..., 3].any() else arr
        cache[clave] = (arr, nuevo)
        return nuevo

    def sin_sombra(self, arr, dia):
        """Un planeta de día: la luz igual y la opacidad, solo donde está iluminado (copia en caché)."""
        clave = (id(arr), round(dia, 2))
        cache = self.__dict__.setdefault("_sin_sombra", {})
        hit = cache.get(clave)
        if hit is not None and hit[0] is arr:
            return hit[1]
        if len(cache) > 48:
            cache.clear()
        a = np.asarray(arr, F32)
        lum = np.clip(a[..., :3] @ np.array((0.2126, 0.7152, 0.0722), F32), 0, 1)
        alfa = a[..., 3] * (1 - F32(0.92 * dia) * (1 - np.clip(lum * 4, 0, 1)))
        nuevo = np.concatenate([a[..., :3], alfa[..., None]], -1).astype(F32)
        cache[clave] = (arr, nuevo)
        return nuevo

    # ── contemplación: lo que aparece al pararse a mirar ──
    def figura_hamaca(self, nivel, brindis=0.0, sueño=0.0):
        """Cabeza y brazos de quien está en la hamaca. Al contemplar, gira la cabeza y señala la estrella; al
        celebrar, levanta el brazo como brindando; de madrugada se duerme (cabeza ladeada, brazo sobre el pecho)."""
        nivel = nivel * (1 - sueño)  # dormido no señala nada
        luz = tuple(round(v, 2) for v in getattr(self, "luz_dia", (0.0, 0.0, 0.0)))  # de día, con luz y color
        clave = (round(nivel, 2), round(brindis, 2), round(sueño, 2), luz)
        if self._figura[0] == clave:
            return self._figura[1]
        hx, hy, rc, hmx, hmy, cdx, cdy, mnx, mny, h2x, h2y, kk = (float(v) for v in self.figura)
        gira, alza = ss(0.45, 0.85, nivel), ss(0.55, 0.95, nivel)
        dx, dy = self.sx - h2x, self.sy - h2y
        n = math.hypot(dx, dy) or 1
        ux, uy = dx / n, dy / n
        mano = (h2x - 5 * kk + (ux * 17 * kk + 5 * kk) * alza, h2y + 17 * kk + (uy * 17 * kk - 17 * kk) * alza)
        ctrl = (h2x - 3 * kk + (ux * 8 * kk + 3 * kk) * alza, h2y + 9 * kk + (uy * 8 * kk - 4 * kk - 9 * kk) * alza)
        if sueño > 0:  # el brazo recogido sobre el pecho
            pecho, ctrl_p = (h2x + 6 * kk, h2y + 3 * kk), (h2x + 2 * kk, h2y + 6 * kk)
            mano = (mano[0] + (pecho[0] - mano[0]) * sueño, mano[1] + (pecho[1] - mano[1]) * sueño)
            ctrl = (ctrl[0] + (ctrl_p[0] - ctrl[0]) * sueño, ctrl[1] + (ctrl_p[1] - ctrl[1]) * sueño)
        if brindis > 0:  # el brazo, arriba
            arriba, ctrl_a = (h2x + 3 * kk, h2y - 15 * kk), (h2x + 4 * kk, h2y - 7 * kk)
            mano = (mano[0] + (arriba[0] - mano[0]) * brindis, mano[1] + (arriba[1] - mano[1]) * brindis)
            ctrl = (ctrl[0] + (ctrl_a[0] - ctrl[0]) * brindis, ctrl[1] + (ctrl_a[1] - ctrl[1]) * brindis)
        cx_, cy_ = hx + 1.1 * kk * gira - 0.8 * kk * sueño, hy - 0.9 * kk * gira + 1.2 * kk * sueño  # dormido: se hunde un poco
        x0, y0 = int(min(cdx, mano[0], cx_ - rc) - 6 * kk), int(min(cdy, mano[1], cy_ - rc) - 6 * kk)
        x1, y1 = int(max(hmx, mano[0], h2x, cx_ + rc) + 6 * kk), int(max(hmy, mano[1], h2y) + 6 * kk)
        S = 3
        w, h = x1 - x0, y1 - y0
        surf = cairo.ImageSurface(cairo.FORMAT_A8, w * S, h * S)
        ctx = cairo.Context(surf)
        ctx.scale(S, S)
        ctx.translate(-x0, -y0)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        ctx.set_line_width(2.5 * kk)  # el brazo bajo la cabeza
        ctx.move_to(hmx, hmy)
        ctx.curve_to(cdx + 3 * kk, cdy + 2.5 * kk, cdx, cdy - 0.5 * kk, cdx - 0.5 * kk, cdy)
        ctx.line_to(mnx, mny)
        ctx.stroke()
        ctx.set_line_width(2.3 * kk)  # el otro: cuelga hacia el fuego o, al contemplar, señala la estrella
        ctx.move_to(h2x, h2y)
        ctx.curve_to(ctrl[0], ctrl[1], ctrl[0], ctrl[1], mano[0], mano[1])
        ctx.stroke()
        ctx.arc(mano[0], mano[1], 1.5 * kk, 0, TAU)
        ctx.fill()
        ctx.save()
        ctx.translate(cx_, cy_)
        ctx.rotate(0.25 * gira - 0.45 * sueño)  # la cabeza, ladeada
        ctx.scale(1.0, 1.1)
        ctx.arc(0, 0, rc, 0, TAU)
        ctx.restore()
        ctx.fill()
        ctx.save()  # pelo
        ctx.translate(cx_ - 1.2 * kk, cy_ - 1.9 * kk)
        ctx.rotate(-0.4 + 0.25 * gira - 0.45 * sueño)
        ctx.scale(4.2 * kk, 2.8 * kk)
        ctx.arc(0, 0, 1, 0, TAU)
        ctx.restore()
        ctx.fill()
        surf.flush()
        m = np.ndarray((h * S, surf.get_stride()), np.uint8, surf.get_data())[:, : w * S].astype(F32) / 255
        m = m.reshape(h, S, w, S).mean(axis=(1, 3))
        col = np.asarray(self.figura_color, F32) + np.array((0.36, 0.3, 0.26), F32) * np.asarray(luz, F32)  # piel y ropa
        spr = Sprite(x0, y0, rgba(col * m[..., None], m))
        self._figura = (clave, spr)
        return spr

    def sentado(self, t, vida):
        """Alguien que viene a sentarse en el tronco libre, junto al fuego: silueta con el borde encendido."""
        ax, ay, kk = (float(v) for v in self.asiento)
        S = 3
        x0, y0 = int(ax - 24 * kk), int(ay - 30 * kk)
        w, h = int(32 * kk), int(44 * kk)
        surf = cairo.ImageSurface(cairo.FORMAT_A8, w * S, h * S)
        ctx = cairo.Context(surf)
        ctx.scale(S, S)
        ctx.translate(ax - x0, ay - y0)  # origen: el asiento; mira a la izquierda, hacia el fuego
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        for (a_, b_), ancho in ((((0, -0.5), (-4 * kk, -14 * kk)), 8.0 * kk), (((0, -1 * kk), (-10 * kk, -2.5 * kk)), 4.8 * kk),
                                (((-10 * kk, -2.5 * kk), (-11.5 * kk, 9 * kk)), 3.3 * kk)):
            ctx.set_line_width(ancho)
            ctx.move_to(*a_)
            ctx.line_to(*b_)
            ctx.stroke()
        ctx.set_line_width(2.1 * kk)  # el brazo sobre la rodilla
        ctx.move_to(-3.6 * kk, -12.5 * kk)
        ctx.line_to(-7.5 * kk, -6 * kk)
        ctx.line_to(-11 * kk, -4 * kk)
        ctx.stroke()
        ctx.arc(-6.8 * kk, -20.5 * kk, 3.7 * kk, 0, TAU)
        ctx.fill()
        surf.flush()
        m = np.ndarray((h * S, surf.get_stride()), np.uint8, surf.get_data())[:, : w * S].astype(F32) / 255
        m = m.reshape(h, S, w, S).mean(axis=(1, 3))
        b = m.copy()  # borde que mira al fuego: suavizado barato y su gradiente
        for _ in range(2):
            b = (b + np.roll(b, 1, 0) + np.roll(b, -1, 0) + np.roll(b, 1, 1) + np.roll(b, -1, 1)) / 5
        gy, gx = np.gradient(b)
        mag = np.hypot(gx, gy) + 1e-6
        yy, xx = np.mgrid[0:h, 0:w].astype(F32) + 0.5
        dx, dy = self.fx - (xx + x0), (self.fy - 14 * self.k) - (yy + y0)
        d = np.hypot(dx, dy) + 1e-6
        cara = np.clip((-gx * dx - gy * dy) / (mag * d), 0, 1) * np.clip(mag * 6, 0, 1)
        I = g.Escena.intensidad_fuego((t / g.BUCLE_S) % 1) * vida
        luz = (cara * 0.2 + 0.012) * m * I  # una silueta oscura con el borde encendido por el fuego
        rgb = np.asarray(g.LUZ_FUEGO, F32) * luz[..., None] + 0.006 * m[..., None]
        return Sprite(x0, y0, rgba(rgb, m * 0.9))

    def luciernagas_extra(self, t):
        if not hasattr(self, "_lucis"):
            rng = np.random.default_rng([g.SEMILLA, 36])
            k = self.k
            self._lucis = [dict(x=self.fx + rng.uniform(-240, 700) * k, dy=rng.uniform(-45, 30) * k,
                                ax=rng.uniform(12, 40) * k, ay=rng.uniform(5, 16) * k, fx_=rng.uniform(0.05, 0.15),
                                fy_=rng.uniform(0.07, 0.2), fb=rng.uniform(0.15, 0.5), p=rng.uniform(0, TAU, 3),
                                b=rng.uniform(0.3, 0.55)) for _ in range(g.CONTEMPLACION["luciernagas"])]
        k, q = self.k, 2
        x0, x1 = int(self.fx - 300 * k), int(self.fx + 780 * k)
        y0 = int(self.cupula[max(0, x0):x1].min() - 70 * k)
        y1 = int(min(self.H, self.cupula[max(0, x0):x1].max() + 60 * k))
        capa = np.zeros(((y1 - y0) // q, (x1 - x0) // q, 3), F32)
        for l_ in self._lucis:
            x = l_["x"] + l_["ax"] * math.sin(TAU * l_["fx_"] * t + l_["p"][0])
            if not 0 <= x < self.W:
                continue
            y = float(self.cupula[int(x)]) + l_["dy"] + l_["ay"] * math.sin(TAU * l_["fy_"] * t + l_["p"][1])
            env = ss(0.55, 0.9, 0.5 + 0.5 * math.sin(TAU * l_["fb"] * t + l_["p"][2]))
            if env > 0.01:
                g.gauss(capa, (x - x0) / q, (y - y0) / q, 0.55, l_["b"] * env, g.LUCIERNAGA, corte=3)
                g.gauss(capa, (x - x0) / q, (y - y0) / q, 2.4, 0.05 * env, g.LUCIERNAGA)
        return Sprite(x0, y0, rgba(capa, np.zeros(capa.shape[:2], F32)), escala=q)

    def chispas_extra(self, t, vida):
        if not hasattr(self, "_chis"):
            rng = np.random.default_rng([g.SEMILLA, 37])
            k = self.k
            self._chis = [dict(f=rng.uniform(0, 4), v=rng.uniform(0.7, 2.6), x=rng.normal(0, 6) * k,
                               vx=rng.normal(0, 9) * k, vy=-rng.uniform(40, 100) * k, wa=rng.uniform(2, 7) * k,
                               wf=rng.uniform(1.5, 4), b=rng.uniform(0.3, 0.8)) for _ in range(g.CONTEMPLACION["chispas"])]
        k = self.k
        x0, y0 = int(self.fx - 70 * k), int(self.fy - 200 * k)
        capa = np.zeros((int(200 * k), int(140 * k), 3), F32)
        cuantas = int(round(len(self._chis) * vida))
        for c_ in self._chis[:cuantas]:
            a = (t + c_["f"]) % 4.0
            if a > c_["v"]:
                continue
            x = self.fx + c_["x"] + c_["vx"] * a + c_["wa"] * math.sin(TAU * c_["wf"] * a) - x0
            y = self.fy - 8 * k + c_["vy"] * a + 16 * k * a * a - y0
            p = a / c_["v"]
            g.gauss(capa, x, y, 0.55 * k, c_["b"] * (1 - p) ** 1.5,
                    mezcla_paradas([(0, (1.0, 0.82, 0.45)), (1, (1.0, 0.32, 0.08))], p), corte=3)
        return Sprite(x0, y0, rgba(capa, np.zeros(capa.shape[:2], F32)))

    def grabado_luz(self, nivel):
        """(K6.2) Los surcos de la roca, encendidos al contemplar: una luz tenue que recorre la frase de la primera letra
        a la última (grabado_desde → grabado_hasta del nivel) y se queda; al dejar de contemplar se apaga entera."""
        C = g.CONTEMPLACION
        f = ss(C["grabado_desde"], C["grabado_hasta"], nivel)
        if f <= 0.002:
            return None
        paso = int(round(f * 80))  # (80 pasos: la textura cambia como mucho 80 veces al encenderse)
        if getattr(self, "_grab", (None,))[0] != paso:
            if not hasattr(self, "_grab_m"):
                self._grab_m = (np.asarray(self.grabado, F32) / 255, np.asarray(self.grabado_orden, F32) / 255)
            m, orden = self._grab_m
            frente = paso / 80 * 1.08  # (un poco más allá del final: la última letra, entera)
            a = m * np.clip((frente - orden) / 0.08, 0, 1)
            col = g.con_lum(g.TINTA_GRABADO, C["grabado"])
            self._grab = (paso, Sprite(float(self.grabado_xy[0]), float(self.grabado_xy[1]),
                                       rgba(a[..., None] * col, np.zeros_like(a))))
        return self._grab[1]

    def frase_legible(self):
        if not hasattr(self, "_frase"):
            m = self.frase.astype(F32) / 255
            col = g.con_lum(g.TINTA_FRASE, g.CONTEMPLACION["frase"])
            self._frase = Sprite(float(self.frase_xy[0]), float(self.frase_xy[1]),
                                 rgba(m[..., None] * col, np.zeros_like(m)), clave="frase")
        return self._frase

    def angulo_telescopio(self, t):
        """Sigue a la estrella con pequeñas correcciones; cuando ya no está (tras la supernova) busca despacio por
        el cielo, y al encenderse la nueva vuelve a centrarla."""
        mx, my = float(self.telescopio[0]), float(self.telescopio[1])
        obj = getattr(self, "objetivo_telescopio", None)  # (K6.3h) de noche, lo más interesante del cielo real
        if obj is not None:
            des = math.atan2(obj[1] - my, obj[0] - mx) + 0.008 * math.sin(TAU * (t % 71) / 71)
        else:
            des = self._angulo_estrella(t, mx, my)
        prev = getattr(self, "_tel_ang", None)  # gira despacio hacia lo nuevo (~3°/s), sin saltos
        if prev is None or not 0 <= t - prev[0] < 30:
            ang = des
        else:
            d = (des - prev[1] + math.pi) % TAU - math.pi
            paso = 0.05 * (t - prev[0])
            ang = prev[1] + max(-paso, min(paso, d))
        self._tel_ang = (t, ang)
        return ang

    def _angulo_estrella(self, t, mx, my):
        base = math.atan2(self.sy - my, self.sx - mx)
        tc = t % g.SEGUNDOS_CICLO
        ts = tc - FIN_ESTRELLA - self.desfase
        sigue = 0.012 * math.sin(TAU * (t % 71) / 71) + 0.006 * math.sin(TAU * (t % 23) / 23)
        busca = 0.24 * math.sin(TAU * (t % 46) / 46) + 0.07 * math.sin(TAU * (t % 17) / 17)
        if ts > 0:
            f = ss(6.0, 16.0, ts)  # la estrella ha desaparecido: empieza a buscar
        else:
            f = 1 - ss(IGNICION, IGNICION + 40, tc)  # la nueva se enciende: vuelve a ella
        return base + sigue * (1 - f) + busca * f

    def telescopio_spr(self, t):
        ang = self.angulo_telescopio(t)
        luz = tuple(round(v, 2) for v in getattr(self, "luz_dia", (0.0, 0.0, 0.0)))
        clave = (round(ang, 3), luz)
        if getattr(self, "_telesc", (None,))[0] == clave:
            return self._telesc[1]
        mx, my, kk = (float(v) for v in self.telescopio)
        ux, uy = math.cos(ang), math.sin(ang)
        nx_, ny_ = -uy, ux
        S = 3
        x0, y0 = int(mx - 32 * kk), int(my - 32 * kk)
        w = h = int(64 * kk)
        surf = cairo.ImageSurface(cairo.FORMAT_A8, w * S, h * S)
        ctx = cairo.Context(surf)
        ctx.scale(S, S)
        ctx.translate(-x0, -y0)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        atras, delante, r0, r1 = -14 * kk, 24 * kk, 2.3 * kk, 2.9 * kk
        ctx.move_to(mx + ux * atras + nx_ * r0, my + uy * atras + ny_ * r0)  # el tubo
        ctx.line_to(mx + ux * delante + nx_ * r1, my + uy * delante + ny_ * r1)
        ctx.line_to(mx + ux * delante - nx_ * r1, my + uy * delante - ny_ * r1)
        ctx.line_to(mx + ux * atras - nx_ * r0, my + uy * atras - ny_ * r0)
        ctx.close_path()
        ctx.fill()
        ctx.set_line_width(6.6 * kk)  # parasol
        ctx.move_to(mx + ux * (delante - 3 * kk), my + uy * (delante - 3 * kk))
        ctx.line_to(mx + ux * (delante + 1 * kk), my + uy * (delante + 1 * kk))
        ctx.stroke()
        ctx.set_line_width(1.6 * kk)  # ocular
        ex_, ey_ = mx + ux * atras, my + uy * atras
        ctx.move_to(ex_, ey_)
        ctx.line_to(ex_ + nx_ * 2 * kk - ux * 2 * kk, ey_ + ny_ * 2 * kk - uy * 2 * kk + 3 * kk)
        ctx.stroke()
        ctx.set_line_width(1.2 * kk)  # buscador
        ctx.move_to(mx - nx_ * 4.2 * kk + ux * 2 * kk, my - ny_ * 4.2 * kk + uy * 2 * kk)
        ctx.line_to(mx - nx_ * 4.2 * kk + ux * 10 * kk, my - ny_ * 4.2 * kk + uy * 10 * kk)
        ctx.stroke()
        surf.flush()
        m = np.ndarray((h * S, surf.get_stride()), np.uint8, surf.get_data())[:, : w * S].astype(F32) / 255
        m = m.reshape(h, S, w, S).mean(axis=(1, 3))
        col = np.asarray(self.telescopio_color, F32) + np.array((0.3, 0.3, 0.32), F32) * np.asarray(luz, F32)
        spr = Sprite(x0, y0, rgba(col * m[..., None], m))
        self._telesc = (clave, spr)
        return spr

    def mensajes(self):
        """(K6.2) La constelación «Párate a mirar» y las luciérnagas que escriben (mensajes.py), hechas la primera vez."""
        if not hasattr(self, "_mensajes"):
            import mensajes as ms
            txt = g.mensajes()
            self._mensajes = (ms.Constelacion(self, txt["estrellas"]), ms.Escritura(self, txt["luciernagas"]))
        return self._mensajes

    def contemplacion(self, t, nivel, desde=None, inicio=None, noche=1.0):
        """(fijos, extras): la cabeza y los brazos de la hamaca siempre; lo demás, con su opacidad según el nivel
        (la capa en vivo la multiplica por lo despierto que esté cada monitor). desde: s contemplando (None si no);
        inicio: cuándo empezó (cada contemplación, lo suyo); noche: 0 de día … 1 de noche (K6.2)."""
        b = 0.0
        if self.brindis:
            e = t - self.brindis[0]
            b = ss(0, 1.2, e) * (1 - ss(self.brindis[1] - 1.5, self.brindis[1], e))
        sueño = getattr(self, "sueño", 0.0)
        self.brindando = b  # (L4: la persona, donde esté)
        fig = self.figura_hamaca(nivel, b, sueño)
        if sueño > 0.05:  # respira despacio
            fig = Sprite(fig.x, fig.y + 0.45 * self.k * sueño * math.sin(TAU * (t % 5.5) / 5.5), fig.arr)
        fijos = [fig, self.telescopio_spr(t)]
        extras = []
        if nivel > 0.01:
            tc = t % g.SEGUNDOS_CICLO
            vida = g.vida_fuego(int(tc // PASO_S))
            if self.tiene("grabado"):  # (K6.2) la frase, en la roca
                texto = (self.grabado_luz(nivel), 1.0)
            else:  # (unos fotogramas de antes: la espiral)
                texto = (self.frase_legible(), ss(0.7, 1.0, nivel))
            for spr, op in ((self.luciernagas_extra(t), ss(0.0, 0.5, nivel)), (self.chispas_extra(t, vida), ss(0.1, 0.6, nivel)),
                            (None if getattr(self, "sin_visita", False) else self.sentado(t, vida), ss(0.35, 0.75, nivel)), texto):
                if spr is not None and op > 0.005:
                    spr.opacidad = op
                    extras.append(spr)
        if self.tiene("grabado") and (nivel > 0.01 or getattr(self, "_mensajes", None)):  # (K6.2; con la espiral, no)
            cons, escr = self.mensajes()
            for spr in (cons.sprite(nivel, desde, noche), escr.sprite(t, desde, inicio, noche)):
                if spr is not None:
                    extras.append(spr)
        return fijos, extras

    def capa_luz(self, color, intensidad, x=None):
        """La escena iluminada desde el cielo (para componer en pruebas); con x, más cerca de esa columna (cerca_x)."""
        rgb = self.luz_cielo * np.asarray(color, F32) * F32(intensidad)
        if x is not None:
            rgb = rgb * self.cerca_x(x)[None, :, None]
        return Sprite(0, self.y0, rgba(rgb.astype(F32), np.zeros(self.luz_cielo.shape[:2], F32)))

    def cerca_x(self, x):
        """Cuánto llega a cada columna la luz de algo que brilla en el cielo encima de x (un bólido, un fuego artificial;
        fase E, E8): más cerca, más; lejos, algo. De media, como la luz de siempre (sin x)."""
        xs = np.arange(self.W, dtype=F32) + F32(0.5)
        return (F32(0.4) + F32(1.0) * np.exp(-(((xs - F32(x)) / F32(0.3 * self.W)) ** 2))).astype(F32)

    def punto_de_cielo(self, rng, y_max=0.62, margen=70, x_rango=(0.04, 0.96)):
        for _ in range(400):
            x, y = rng.uniform(*x_rango) * self.W, self.en_y(rng.uniform(0.05, y_max))
            if self.visible[int(y), int(x)] > 0.5 and self.perfil[int(x)] - y > margen * self.k:
                return x, y
        return self.en_x(0.5), self.en_y(0.3)

    # ── (J3) la distancia: el aire que hay delante y lo que pasa por delante de la montaña ──
    color_aire = np.zeros(3, F32)  # el color del aire junto al horizonte (de día; de noche, negro): lo pone mundo.py

    def aire(self, y, alto=70.0):
        """Cuánto aire hay delante de algo lejano a esa altura de la pantalla: 1 en el horizonte … 0 arriba."""
        if "_hor" not in self.__dict__:
            self._hor = float(np.median(self.perfil))
        return math.exp(-max(0.0, self._hor - float(y)) / (alto * self.k))

    def vis_cerca(self, y0, y1, x0, x1):
        """Lo que no tapa el campamento ni la loma, pero sí se ve delante de la montaña y las colinas (lo que pasa cerca:
        una bandada baja, la nave que despega)."""
        v = np.asarray(self.visible[y0:y1, x0:x1], F32)
        l_ = self.__dict__.get("_lejos8")
        if l_ is None:
            m = self.mapa("dia_lejos")
            l_ = self._lejos8 = (np.zeros((0, self.W), np.uint8) if m is None else
                                 (np.clip(np.asarray(m[..., 0], F32), 0, 1) * 255 + 0.5).astype(np.uint8))
        a, b = max(y0, self.y0), min(y1, self.y0 + l_.shape[0])
        if a < b:
            v = v.copy()
            v[a - y0 : b - y0] += l_[a - self.y0 : b - self.y0, x0:x1].astype(F32) / 255
        return np.minimum(v, 1.0)

    def alfa_silueta(self, x, y, contraste):
        """Cuánto tapar para que una silueta quede `contraste` más oscura que el cielo que tiene detrás."""
        xi, yi = int(min(max(x, 0), self.W - 1)), int(min(max(y, 0), self.H - 1))
        return min(0.95, contraste / max(float(self.lum4[yi // 4, xi // 4]), contraste * 1.05))


# ─────────────────────────── piezas de dibujo ───────────────────────────


def trazo(c, P0, P1, ancho, perfil_fn, color, margen=6):
    """Raya suave de P0 a P1; perfil_fn(s) da la intensidad a lo largo (s de 0 a 1)."""
    x0 = int(max(0, min(P0[0], P1[0]) - margen * ancho - 2))
    x1 = int(min(c.W, max(P0[0], P1[0]) + margen * ancho + 3))
    y0 = int(max(0, min(P0[1], P1[1]) - margen * ancho - 2))
    y1 = int(min(c.H, max(P0[1], P1[1]) + margen * ancho + 3))
    if x0 >= x1 or y0 >= y1:
        return None
    dx, dy = P1[0] - P0[0], P1[1] - P0[1]
    # solo los píxeles junto a la raya (a más de 5,5 σ no llega a nada): una tira a lo largo de su eje largo; una diagonal
    # de 650 px eran 400.000 px por fotograma (b20)
    lejos = 5.5 * ancho + 1.5
    if abs(dx) >= abs(dy):
        m = int(lejos * math.hypot(dx, dy) / max(1e-3, abs(dx))) + 2
        xi = np.arange(x0, x1)[:, None]
        cy = P0[1] + np.clip((xi + 0.5 - P0[0]) / (dx or 1e-3), 0, 1) * dy
        yi = np.floor(cy).astype(int) + np.arange(-m, m + 1)
    else:
        m = int(lejos * math.hypot(dx, dy) / abs(dy)) + 2
        yi = np.arange(y0, y1)[:, None]
        cx = P0[0] + np.clip((yi + 0.5 - P0[1]) / dy, 0, 1) * dx
        xi = np.floor(cx).astype(int) + np.arange(-m, m + 1)
    xi, yi = np.broadcast_arrays(xi, yi)
    dentro = (xi >= x0) & (xi < x1) & (yi >= y0) & (yi < y1)
    xi, yi = xi[dentro], yi[dentro]
    xx, yy = (xi + 0.5).astype(F32), (yi + 0.5).astype(F32)
    L2 = dx * dx + dy * dy + 1e-6
    s = np.clip(((xx - P0[0]) * dx + (yy - P0[1]) * dy) / L2, 0, 1).astype(F32)
    d2 = (xx - P0[0] - s * dx) ** 2 + (yy - P0[1] - s * dy) ** 2
    v = np.nan_to_num(perfil_fn(s)) * np.exp(-d2 / (2 * ancho**2)) * visible_en(c, yi, xi)
    arr = np.zeros((y1 - y0, x1 - x0, 4), np.uint8)  # (ya en 8 bits, con su tramado: textura() no vuelve a pasar por lo vacío)
    yi, xi = yi - y0, xi - x0
    arr[yi, xi, :3] = np.clip((v[:, None] * np.asarray(color, F32) + TRAMA[yi % 4, xi % 4][:, None]) * 255 + 0.5, 0, 255)
    return Sprite(x0, y0, arr)


_GRANDES = {}  # los halos grandes de punto(), a fuerza 1
_PUNTOS = {}  # memoria de punto(): lo que no cambia de un fotograma a otro (el farol, la estrella del árbol, los halos…)


def punto(c, x, y, sigma, amp, color, tapar=True):
    """Luz puntual suave (aditiva). Si se pide lo mismo que hace poco (al centésimo de píxel), devuelve el mismo array:
    la capa en vivo reutiliza su textura en vez de hacer una nueva en cada fotograma."""
    r = 3.5 * sigma
    x0, x1 = max(0, int(x - r)), min(c.W, int(x + r) + 2)
    y0, y1 = max(0, int(y - r)), min(c.H, int(y + r) + 2)
    if x0 >= x1 or y0 >= y1 or amp <= 0:
        return None
    if (x1 - x0) * (y1 - y0) > 160 * 160:  # los grandes (halos del Sol y de la Luna): a fuerza 1 y la fuerza, en la
        base = max(1.0, float(amp))  # opacidad; al píxel (con σ > 23 px no se nota) → la misma textura mientras no se
        xr, yr = float(round(x)), float(round(y))  # muevan un píxel (antes, una nueva en cada fotograma)
        x0, x1 = max(0, int(xr - r)), min(c.W, int(xr + r) + 2)
        y0, y1 = max(0, int(yr - r)), min(c.H, int(yr + r) + 2)
        f = 4 if sigma >= 60 else 2  # a 1/2 o 1/4 (un degradado tan suave no lo nota; la capa lo escala)
        clave = (id(c), xr, yr, round(sigma, 1), round(base, 2), tuple(round(float(v), 2) for v in color), tapar)
        arr = _GRANDES.pop(clave, None)
        if arr is None:
            arr = _punto_reducido(c, xr, yr, sigma, base, color, tapar, x0, x1, y0, y1, f)
            while _GRANDES and sum(a.nbytes for a in _GRANDES.values()) + arr.nbytes > 12 << 20:  # 12 MB como mucho
                _GRANDES.pop(next(iter(_GRANDES)))
        _GRANDES[clave] = arr
        return Sprite(x0, y0, arr, escala=f, opacidad=min(1.0, float(amp) / base))
    clave = (id(c), round(x, 2), round(y, 2), round(sigma, 3), round(float(amp), 4), tuple(round(float(v), 3) for v in color), tapar)
    arr = _PUNTOS.pop(clave, None)
    if arr is None:
        arr = _punto(c, x, y, sigma, amp, color, tapar, x0, x1, y0, y1)
        if len(_PUNTOS) >= 256:
            _PUNTOS.pop(next(iter(_PUNTOS)))
    _PUNTOS[clave] = arr  # al final: lo más usado se queda
    return Sprite(x0, y0, arr)


def punto_vivo(c, x, y, sigma, tope, fuerza, color, tapar=True):
    """punto() para una luz que late en cada fotograma, de 0 a `tope`: pintada una vez a su máximo (redondeado hacia arriba) y la
    fuerza (0…1), en la opacidad. Sin una textura nueva en cada fotograma."""
    if tope * fuerza <= 0:
        return None
    alto = math.ceil(tope * 50) / 50 if tope > 0.2 else math.ceil(tope * 500) / 500
    s = punto(c, x, y, sigma, alto, color, tapar)
    if s is not None:
        s.opacidad *= tope * fuerza / alto
    return s


_CAMPANA = {}  # color → la campana de halo_que_late, a fuerza 1


def halo_que_late(c, x, y, sigma, amp, color):
    """Como punto(…, tapar=False) para un halo que cambia de tamaño en cada fotograma (la gigante, que late): una campana más
    ancha es la misma, escalada. Una sola textura para todos los tamaños, en vez de una nueva en cada fotograma (R8)."""
    if amp <= 0:
        return None
    if (7 * sigma) ** 2 <= 160 * 160:  # (pequeño: exacto, que es barato)
        return punto(c, x, y, sigma, amp, color, tapar=False)
    lado, st = 224, 32.0  # (7 σ, como punto; σ de 32 celdas: entre celdas, la recta no se separa ni 0,1 niveles)
    x, y = float(round(x)), float(round(y))  # (los grandes de punto van al píxel)
    clave = tuple(round(float(v), 2) for v in color)
    arr = _CAMPANA.get(clave)
    if arr is None:
        u = np.exp(-((np.arange(lado, dtype=F32) + F32(0.5 - lado / 2)) ** 2) / F32(2 * st**2))
        v = np.outer(u, u)
        arr = rgba(v[..., None] * np.asarray(color, F32), np.zeros_like(v))
        if len(_CAMPANA) >= 8:
            _CAMPANA.pop(next(iter(_CAMPANA)))
        _CAMPANA[clave] = arr
    e = sigma / st
    return Sprite(x - lado / 2 * e, y - lado / 2 * e, arr, escala=e, opacidad=min(1.0, float(amp)))


def _punto(c, x, y, sigma, amp, color, tapar, x0, x1, y0, y1):
    gx = np.exp(-((np.arange(x0, x1, dtype=F32) + 0.5 - x) ** 2) / (2 * sigma**2))
    gy = np.exp(-((np.arange(y0, y1, dtype=F32) + 0.5 - y) ** 2) / (2 * sigma**2))
    v = np.outer(gy, gx) * F32(amp)
    if tapar:
        v = v * c.visible[y0:y1, x0:x1]
    return rgba(v[..., None] * np.asarray(color, F32), np.zeros_like(v))


def _punto_reducido(c, x, y, sigma, amp, color, tapar, x0, x1, y0, y1, f):
    """_punto en una rejilla f veces más gruesa (cada celda, la media de lo visible en ella)."""
    w, h = -(-(x1 - x0) // f), -(-(y1 - y0) // f)
    gx = np.exp(-((x0 + (np.arange(w, dtype=F32) + 0.5) * f - x) ** 2) / (2 * sigma**2))
    gy = np.exp(-((y0 + (np.arange(h, dtype=F32) + 0.5) * f - y) ** 2) / (2 * sigma**2))
    v = np.outer(gy, gx) * F32(amp)
    if tapar:
        vis = np.zeros((h * f, w * f), F32)
        vis[: y1 - y0, : x1 - x0] = c.visible[y0:y1, x0:x1]
        v = v * vis.reshape(h, f, w, f).mean((1, 3))
    return rgba(v[..., None] * np.asarray(color, F32), np.zeros_like(v))


def luz_borde(cielo, x, y, color, intensidad, radio=45):
    """Luz cálida sobre el borde del terreno alrededor de (x, y)."""
    k = cielo.k
    r = radio * 3.5 * k
    x0, x1 = max(0, int(x - r)), min(cielo.W, int(x + r))
    if x0 >= x1:
        return None
    # solo las filas con borde (−1 a 5 k px del perfil) y con luz: fuera es cero (antes, hasta abajo de la escena)
    pf = cielo.perfil[x0:x1]
    ya = int(max(cielo.y0, math.floor(float(pf.min()) - k) - 1, y - r - k))
    yb = int(min(cielo.H, math.ceil(float(pf.max()) + 5 * k) + 2, y + r + k))
    ya = int(cielo.y0) + (ya - int(cielo.y0)) // 4 * 4  # (el mismo tramado)
    if ya >= yb:
        return None
    b = cielo.borde(x0, x1, ya, yb)
    yy, xx = np.arange(ya, yb, dtype=F32) + F32(0.5), np.arange(x0, x1, dtype=F32) + F32(0.5)
    s2 = 2 * (radio * k) ** 2  # (la campana, por separado a lo alto y a lo ancho: la misma, sin una exponencial por píxel)
    f = np.exp(-((yy - y) ** 2) / s2).astype(F32)[:, None] * np.exp(-((xx - x) ** 2) / s2).astype(F32)[None, :] * b * F32(intensidad)
    return Sprite(x0, ya, rgba(f[..., None] * np.asarray(color, F32), np.zeros_like(f)))


def png_paso(carpeta, paso, prefijo="paso"):
    """El fotograma fijo de un paso como array (alto, ancho, 3) uint8. En la panorámica (carpeta con
    disposicion.json) une las mitades de cada monitor en la escena entera."""
    from PIL import Image
    carpeta = Path(carpeta)
    nombre = f"{prefijo}_{paso:02d}.png"
    disp = carpeta / "disposicion.json"
    if disp.exists():
        d = json.loads(disp.read_text())
        out = np.zeros((d["alto"], d["ancho"], 3), np.uint8)
        for mon, x in d["monitores"].items():
            im = Image.open(carpeta / mon / nombre).convert("RGB")
            if mon in d.get("rect", {}):  # la panorámica física: su rectángulo, ampliado a la escala de la escena
                rx, ry, z, w, h = d["rect"][mon]
                x0, y0 = int(round(rx)), int(round(ry))
                a = np.asarray(im.resize((int(round(w * z)), int(round(h * z))), Image.BICUBIC))
                a = a[: d["alto"] - y0, : d["ancho"] - x0]
                out[y0 : y0 + a.shape[0], x0 : x0 + a.shape[1]] = a
                continue
            a = np.asarray(im)
            out[:, x : x + a.shape[1]] = a[:, : d["ancho"] - x]
        return out
    return np.asarray(Image.open(carpeta / nombre).convert("RGB"))


def sumar(lista):
    """Varios sprites de luz sumada (alfa 0, a su tamaño y en píxeles enteros) en uno solo, en 8 bits. None si no hay nada."""
    lista = limpiar(lista)
    if not lista:
        return None
    x0, y0 = min(int(s.x) for s in lista), min(int(s.y) for s in lista)
    x1, y1 = max(int(s.x) + s.arr.shape[1] for s in lista), max(int(s.y) + s.arr.shape[0] for s in lista)
    capa = np.zeros((y1 - y0, x1 - x0, 4), F32)
    for s in lista:
        h, w = s.arr.shape[:2]
        capa[int(s.y) - y0 : int(s.y) - y0 + h, int(s.x) - x0 : int(s.x) - x0 + w] += en_float(s.arr) * F32(s.opacidad)
    return Sprite(x0, y0, en_8bits(capa))


def limpiar(lista):
    return [s for s in lista if s is not None]


COLORES_FUGAZ = [((0.86, 0.91, 1.0), 0.58), ((0.62, 1.0, 0.66), 0.14), ((1.0, 0.72, 0.42), 0.14),
                 ((0.85, 0.66, 1.0), 0.07), ((1.0, 0.5, 0.45), 0.07)]


def color_al_azar(rng, tabla):
    cols, pesos = zip(*tabla)
    return cols[rng.choice(len(cols), p=np.array(pesos) / sum(pesos))]


# ─────────────────────────── eventos ───────────────────────────


class Evento:
    nombre = ""
    en_la_estrella = False
    fps = 12
    aire = 0.0  # (J3) cuánto se apaga junto al horizonte (lo que está más allá del aire: meteoros, satélites, cometas)

    def __init__(self, cielo, rng, t0):
        self.c, self.rng, self.t0 = cielo, rng, t0
        self.dur = 10.0
        cfg = g.EVENTOS.get(self.nombre, {})
        self.grande = cfg.get("grande", False)
        self.dura = cfg.get("dura", (10, 10))  # duración (s), de EVENTOS en generate.py

    def fin(self):
        return self.t0 + self.dur

    def sprites(self, t):
        return []

    def luces(self, t):
        """Luz sobre el paisaje: ("cielo", color, intensidad[, x[, y]]) (con x, más cerca de esa columna; con y, además
        enciende las nubes de alrededor: Mundo.nubes_encendidas) o ("borde", (x, y), color, intensidad); la de la
        hoguera, ("fuego", color o None, intensidad)."""
        return []

    def brillos(self, t):
        """(J2) Lo que deslumbra: [(x, y, σ en px, fuerza, color)]. El brillo que «se derrama» (efectos.bloom) y, si pasa
        bajo, el filo encendido de los árboles y la valla que tiene delante (efectos.filo_destello)."""
        return []

    def halo(self, t):
        return 0.0

    def en_estrella(self, t, rho, th, dentro, R, col):
        return 0.0

    def caja_estrella(self, c, R):
        """Centro y medio lado del recorte donde ocurre (eventos de la estrella)."""
        return c.sx, c.sy, R * 1.5

    def sprites_estrella(self, c, t, R, col):
        cx, cy, medio = self.caja_estrella(c, R)
        S = 2
        x0, y0, n, X, Y = malla(cx, cy, medio, S)
        Xs, Ys = X + F32(cx - c.sx), Y + F32(cy - c.sy)
        rho = np.hypot(Xs, Ys) / R
        rgb = self.en_estrella(t, rho, np.arctan2(Ys, Xs), rho < 1, R, col)
        if not isinstance(rgb, np.ndarray):
            return []
        out = [Sprite(x0, y0, rgba(reducir(rgb, n, S), np.zeros((n, n), F32)))]
        h = self.halo(t)
        if h > 0.01:
            out.append(punto(c, c.sx, c.sy, R * 2.2, 0.13 * h, col, tapar=False))
        return out

    def describir(self):
        return self.nombre


class Fugaz(Evento):
    """Estrella fugaz en cualquier dirección; a veces explota, se parte o parpadea."""
    nombre = "fugaz"
    fps = 30
    aire = 0.65

    def __init__(self, cielo, rng, t0, punto_=None, angulo=None, lenta=None, corta=False, brillo=None):
        super().__init__(cielo, rng, t0)
        k = cielo.k
        self.lenta = rng.random() < 0.35 if lenta is None else lenta
        self.vuelo = rng.uniform(1.1, 2.2) if self.lenta else rng.uniform(0.3, 0.7)
        self.persiste = rng.uniform(0.8, 1.6) if self.lenta else rng.uniform(0.15, 0.3)
        self.P0 = punto_ or cielo.punto_de_cielo(rng)
        self.ang = angulo if angulo is not None else rng.uniform(0, TAU)
        ll = lluvia_real(t0) if punto_ is None else None
        if ll and rng.random() < g.LLUVIA_REAL["desde_radiante"]:  # hoy hay lluvia real: viene del radiante
            rx, ry = cielo.en_x(ll["radiante"][0]), cielo.en_y(ll["radiante"][1])
            self.ang = math.atan2(self.P0[1] - ry, self.P0[0] - rx)
        self.largo = rng.uniform(80, 340) * k * (1.4 if self.lenta else 1) * (0.5 if corta else 1)
        self.color = color_al_azar(rng, COLORES_FUGAZ)
        self.brillo = brillo or rng.uniform(0.25, 0.8)
        self.ancho = (0.85 if self.lenta else 0.6) * k
        self.modo = "normal" if corta else str(rng.choice(["normal", "explota", "se parte", "parpadea"],
                                                           p=[0.55, 0.15, 0.15, 0.15]))
        self.parte = rng.uniform(0.6, 0.85)
        self.trozos = [(rng.normal(0, 0.35), rng.uniform(0.15, 0.35), rng.uniform(0.4, 0.8))
                       for _ in range(int(rng.integers(2, 4)))]
        self.chispas = [(rng.uniform(0, TAU), rng.uniform(8, 26) * k) for _ in range(int(rng.integers(5, 10)))]
        self.fase_p = rng.uniform(0, 100)
        self.dur = self.vuelo + self.persiste * 3 + (0.7 if self.modo == "explota" else 0)

    def describir(self):
        return f"fugaz {'lenta' if self.lenta else 'rápida'}, {self.modo}, {math.degrees(self.ang):.0f}°"

    def sprites(self, t):
        e = t - self.t0
        if e < 0:
            return []
        fin = self.parte if self.modo == "se parte" else 1.0
        p = min(fin, e / self.vuelo)
        d = dirv(self.ang)
        cab = (self.P0[0] + d[0] * self.largo * p, self.P0[1] + d[1] * self.largo * p)
        vuelo, pers, br, parp, fp = self.vuelo, self.persiste, self.brillo, self.modo == "parpadea", self.fase_p

        def perfil(s):  # cada punto se encendió al pasar la cabeza
            paso = s * p * vuelo
            curva = np.clip(np.sin(np.pi * np.clip(s * p, 0, 1)), 0, None) ** 0.6
            v = br * curva * np.exp(-np.maximum(e - paso, 0) / pers)
            if parp:
                v = v * (0.45 + 0.9 * np.clip(np.sin(s * p * 23 + fp) * np.sin(s * p * 9 + fp * 1.7), 0, 1))
            return v

        out = [trazo(self.c, self.P0, cab, self.ancho, perfil, self.color)]
        k = self.c.k
        if self.modo == "explota" and e > self.vuelo:
            q = e - self.vuelo
            out.append(punto(self.c, *cab, 2.5 * k + 6 * k * q, br * 1.2 * math.exp(-q / 0.18), self.color))
            for a, v in self.chispas:
                r = v * (1 - math.exp(-q / 0.25))
                out.append(punto(self.c, cab[0] + math.cos(a) * r, cab[1] + math.sin(a) * r, 0.6 * k,
                                 br * 0.6 * math.exp(-q / 0.35), (1.0, 0.85, 0.6)))
        if self.modo == "se parte" and e > self.vuelo * self.parte:
            q = e - self.vuelo * self.parte
            for da, largo, b in self.trozos:
                a = self.ang + da
                L = self.largo * largo * min(1, q / (self.vuelo * 0.4))
                P1 = (cab[0] + math.cos(a) * L, cab[1] + math.sin(a) * L)
                f = br * b * math.exp(-max(0, q - self.vuelo * 0.4) / pers)
                out.append(trazo(self.c, cab, P1, self.ancho * 0.8, lambda s, f=f: f * (0.3 + 0.7 * s), self.color))
        return limpiar(out)

    def brillos(self, t):
        return brillo_fugaz(self, t)


def brillo_fugaz(f, t):
    """(J2) El brillo de la cabeza de una fugaz (solo las que brillan) y el de su estallido."""
    e = t - f.t0
    if not 0 <= e <= f.fin() - f.t0:
        return []
    p = min(f.parte if f.modo == "se parte" else 1.0, e / f.vuelo)
    d, k = dirv(f.ang), f.c.k
    x, y = f.P0[0] + d[0] * f.largo * p, f.P0[1] + d[1] * f.largo * p
    a = 0.12 * max(0.0, f.brillo - 0.3) * math.sin(math.pi * min(1.0, e / f.vuelo)) ** 0.6
    out = [(x, y, 16 * k, a, f.color)]
    if f.modo == "explota" and e > f.vuelo:
        out.append((x, y, 34 * k, 0.16 * f.brillo * math.exp(-(e - f.vuelo) / 0.18), f.color))
    return out


def luz_orbita(sol_alt):
    """(J4) Cuántos de los satélites bajos (~400–600 km) que pasan están aún al sol (0…1), según la altura del Sol."""
    return 1 - ss(-24.0, -12.0, -24.0 - 12.0 - sol_alt) if sol_alt < -12 else 1.0


class Satelite(Evento):
    """Un punto que cruza despacio; a veces destella, gira (destellos periódicos) o va en pareja."""
    nombre = "satelite"
    fps = 8
    aire = 0.65

    def __init__(self, cielo, rng, t0):
        super().__init__(cielo, rng, t0)
        k = cielo.k
        self.P0 = cielo.punto_de_cielo(rng, y_max=0.7, margen=40)
        self.ang = rng.uniform(0, TAU)
        self.vel = rng.uniform(12, 30) * k
        self.dur = rng.uniform(*self.dura)
        self.brillo = rng.uniform(0.08, 0.16)
        self.modo = str(rng.choice(["fijo", "destello", "gira", "pareja"], p=[0.35, 0.3, 0.2, 0.15]))
        self.sombra = None  # (J4) cuándo entra en la sombra de la Tierra: cuanto más bajo está el Sol, más a menudo
        if rng.random() > luz_orbita(getattr(cielo, "sol_alt", -8.0)):
            self.sombra = rng.uniform(0.35, 0.8) * self.dur
        self.t_dest = rng.uniform(0.2, 0.8) * (self.sombra or self.dur)
        self.periodo = rng.uniform(1.8, 4.5)
        self.lado = rng.uniform(5, 12) * k

    def describir(self):
        return f"satélite ({self.modo})"

    def sprites(self, t):
        e = t - self.t0
        if not 0 <= e <= self.dur:
            return []
        k = self.c.k
        d = dirv(self.ang)
        x, y = self.P0[0] + d[0] * self.vel * e, self.P0[1] + d[1] * self.vel * e
        b = self.brillo * ss(0, 4, e) * (1 - ss(self.dur - 6, self.dur, e))
        if self.modo == "destello":
            b *= 1 + 6 * math.exp(-(((e - self.t_dest) / 0.6) ** 2))
        elif self.modo == "gira":
            b *= 0.6 + 2.5 * max(0.0, math.sin(TAU * e / self.periodo)) ** 8
        if self.sombra is not None:  # se apaga en unos segundos, en mitad del cielo, como los de verdad
            b *= 1 - ss(self.sombra, self.sombra + 4, e)
            if b <= 0.001:
                return []
        out = [punto(self.c, x, y, 0.65 * k, b, (0.95, 0.95, 1.0))]
        if self.modo == "pareja":
            out.append(punto(self.c, x - d[0] * self.lado * 2 + d[1] * self.lado, y - d[1] * self.lado * 2 - d[0] * self.lado,
                             0.6 * k, b * 0.8, (0.95, 0.95, 1.0)))
        if b > 0.3:
            out.append(punto(self.c, x, y, 3 * k, b * 0.15, (0.9, 0.95, 1.0)))
        return limpiar(out)


class Bolido(Evento):
    """Estrella fugaz grande que se fragmenta y deja una estela que tarda en irse; ilumina la escena."""
    nombre = "bolido"
    fps = 24
    aire = 0.45

    def __init__(self, cielo, rng, t0):
        super().__init__(cielo, rng, t0)
        k = cielo.k
        self.P0 = cielo.punto_de_cielo(rng, y_max=0.45)
        self.largo = rng.uniform(300, 650) * k
        self.vuelo = rng.uniform(2.5, 4.2)
        self.parte = rng.uniform(0.55, 0.75)
        for _ in range(60):  # (J2) que se rompa a la vista: ni fuera de la pantalla ni detrás de la loma
            self.ang = rng.uniform(0, TAU)
            x, y = self.pos(self.parte)
            if math.sin(self.ang) > -0.6 and 90 * k < x < cielo.W - 90 * k and 60 * k < y < float(cielo.perfil[int(x)]) - 60 * k:
                break
        self.color = color_al_azar(rng, [((0.6, 1.0, 0.62), 0.4), ((1.0, 0.75, 0.45), 0.3), ((0.85, 0.92, 1.0), 0.3)])
        self.trozos = [(rng.normal(0, 0.12), rng.uniform(0.25, 0.6), rng.uniform(0.3, 0.8), rng.uniform(0.8, 1.6))
                       for _ in range(int(rng.integers(3, 8)))]
        self.estela = rng.uniform(10, 18)
        self.viento = rng.uniform(-6, 6) * k
        self.dur = self.vuelo + self.estela
        self.fase = rng.uniform(0, 10)

    def pos(self, s):
        d = dirv(self.ang)
        return self.P0[0] + d[0] * self.largo * s, self.P0[1] + d[1] * self.largo * s

    def brillo_cabeza(self, e):
        p = e / self.vuelo
        if p < 0 or p > self.parte + 0.05:
            return 0.0
        return ss(0, 0.15, p) * (0.8 + 0.4 * ss(self.parte - 0.2, self.parte, p))

    def sprites(self, t):
        e = t - self.t0
        if e < 0:
            return []
        c, k = self.c, self.c.k
        p = min(self.parte, e / self.vuelo)
        cab = self.pos(p)
        out = []
        # estela: primero incandescente, luego un rastro de humo luminoso que deriva con el viento
        if p > 0:
            vuelo_hasta = min(e, self.vuelo * self.parte)

            def incandescente(s_, e=e, p=p):
                paso = s_ * vuelo_hasta
                return 0.55 * np.exp(-np.maximum(e - paso, 0) / 0.5)

            out.append(trazo(c, self.P0, cab, 1.4 * k, incandescente, self.color))
            edad = max(0.0, e - self.vuelo * 0.6)
            deriva = self.viento * edad * 0.6
            nx, ny = -math.sin(self.ang), math.cos(self.ang)
            a = (self.P0[0] + nx * deriva, self.P0[1] + ny * deriva)
            b = (cab[0] + nx * deriva * 1.6, cab[1] + ny * deriva * 1.6)
            humo = 0.07 * math.exp(-max(0.0, e - self.vuelo) / (self.estela * 0.35)) * ss(0, 1.5, e)
            out.append(trazo(c, a, b, (1.4 + 0.6 * edad) * k,
                             lambda s_, f=humo: f * (0.5 + 0.5 * np.sin(s_ * 7 + self.fase) ** 2), (0.75, 0.8, 0.85)))
        bc = self.brillo_cabeza(e)
        if bc > 0:
            out.append(punto(c, *cab, 1.6 * k, 1.0 * bc, (1.0, 1.0, 0.95)))
            out.append(punto(c, *cab, 7 * k, 0.25 * bc, self.color, tapar=False))
            out.append(punto(c, *cab, 40 * k, 0.05 * bc, self.color, tapar=False))
        q = e - self.vuelo * self.parte
        if q > 0:  # se fragmenta
            d = dirv(self.ang)
            for da, vel, b, vida in self.trozos:
                a = self.ang + da
                avance = self.largo * vel * (1 - math.exp(-q / 0.9)) * 0.5
                x, y = cab[0] + math.cos(a) * avance, cab[1] + math.sin(a) * avance
                f = b * math.exp(-q / vida)
                if f > 0.01:
                    out.append(trazo(c, (x - d[0] * 14 * k, y - d[1] * 14 * k), (x, y), 0.8 * k,
                                     lambda s, f=f: f * s, self.color))
                    out.append(punto(c, x, y, 1.0 * k, f, (1.0, 0.95, 0.85)))
            if q < 0.6:
                out.append(punto(c, *cab, 10 * k, 0.5 * (1 - q / 0.6), (1.0, 0.97, 0.9), tapar=False))
        return limpiar(out)

    def luces(self, t):
        e = t - self.t0
        bc = self.brillo_cabeza(e)
        q = e - self.vuelo * self.parte
        estallido = 0.8 * (1 - q / 0.6) if 0 < q < 0.6 else 0.0
        i = 0.22 * max(bc, estallido)
        x, y = self.pos(min(self.parte, max(0.0, e / self.vuelo)))
        return [("cielo", self.color, i, x, y)] if i > 0.005 else []  # (J1: con su altura, para encender las nubes)

    def brillos(self, t):
        e, k = t - self.t0, self.c.k
        x, y = self.pos(min(self.parte, max(0.0, e / self.vuelo)))
        out = [(x, y, 48 * k, 0.13 * self.brillo_cabeza(e), self.color)]
        q = e - self.vuelo * self.parte
        if 0 < q < 0.8:  # al romperse, un destello que deslumbra
            out.append((x, y, 110 * k, 0.26 * (1 - q / 0.8) ** 1.5, (1.0, 0.95, 0.86)))
        return out


class Pajaros(Evento):
    """Una bandada (en V, en fila o suelta) o un búho que planea, en silueta cerca del horizonte."""
    nombre = "pajaros"
    fps = 15

    def __init__(self, cielo, rng, t0):
        super().__init__(cielo, rng, t0)
        c, k = cielo, cielo.k
        # (J4) de noche vuela el búho (y alguna bandada que migra); de día, las bandadas
        noche = getattr(cielo, "sol_alt", -10.0) < -6
        self.buho = rng.random() < (0.7 if noche else 0.04) if getattr(self, "forzar_buho", None) is None else self.forzar_buho
        self.izq = rng.random() < 0.5
        self.vel = (rng.uniform(25, 40) if self.buho else rng.uniform(40, 85)) * k * (0.7 if getattr(self, "forzar_buho", None) else 1.0)
        self.dur = (c.W + 200 * k) / self.vel
        x_base = c.W * 0.5
        # (J3) lo lejos que van: las de cerca, más grandes y altas y por delante de la montaña; las de lejos, pequeñas,
        # bajas, despacio, detrás de ella y del color del aire
        self.lejos = float(rng.uniform(0, 0.25) if self.buho else rng.uniform(0, 1) ** 0.8)
        self.vel *= 1 - 0.45 * self.lejos
        self.dur = (c.W + 200 * k) / self.vel
        self.altura = rng.uniform(35, 210) * k * (1 - 0.55 * self.lejos)  # sobre el horizonte
        self.subida = rng.uniform(-30, 30) * k
        self.forma = "búho" if self.buho else str(rng.choice(["V", "fila", "suelta"]))
        n = 1 if self.buho else int(rng.integers(5, 13))
        self.aves = []
        for i in range(n):
            if self.forma == "V":
                j = (i + 1) // 2 * (1 if i % 2 else -1)
                off = (-abs(j) * 11 * k, j * 7 * k)
            elif self.forma == "fila":
                off = (-i * 13 * k, rng.normal(0, 1.5) * k)
            else:
                off = (rng.normal(0, 30) * k, rng.normal(0, 14) * k)
            esc = 1.15 - 0.6 * self.lejos
            self.aves.append(dict(off=(off[0] * esc, off[1] * esc), f=rng.uniform(2.6, 4.2) if not self.buho else 1.3,
                                  fase=rng.uniform(0, TAU), tam=(14 if self.buho else rng.uniform(6.5, 9.5)) * k * esc))
        del x_base

    def describir(self):
        return f"pájaros: {self.forma} ({len(self.aves)}), hacia la {'derecha' if self.izq else 'izquierda'}"

    def sprites(self, t):
        e = t - self.t0
        if not 0 <= e <= self.dur:
            return []
        c, k = self.c, self.c.k
        sgn = 1 if self.izq else -1
        x_lider = (-100 * k + self.vel * e) if self.izq else (c.W + 100 * k - self.vel * e)
        out = []
        for ave in self.aves:
            x = x_lider + sgn * ave["off"][0]
            if not 0 <= x < c.W:
                continue
            y = c.perfil[int(x)] - self.altura - self.subida * e / self.dur + ave["off"][1] + 2 * k * math.sin(e * 0.7)
            ala = math.sin(TAU * ave["f"] * e + ave["fase"])
            if self.buho and (e % 6) > 3.5:
                ala = 0.15  # planea
            spr = self.dibujar(x, y, ave["tam"], ala, sgn)
            if spr:
                out.append(spr)
        return out

    def dibujar(self, x, y, tam, ala, sgn):
        c = self.c
        S = 4
        lado = int(tam * 1.6) + 4
        n = lado * S
        surf = cairo.ImageSurface(cairo.FORMAT_A8, n, n)
        ctx = cairo.Context(surf)
        ctx.translate(n / 2, n / 2)
        ctx.scale(S, S)
        ctx.set_source_rgba(0, 0, 0, 1)
        w = tam / 2
        alto = -ala * tam * 0.32
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.set_line_width(max(0.7, tam * (0.11 if self.buho else 0.08)))
        for s_ in (-1, 1):  # alas en curva
            ctx.move_to(0, 0)
            ctx.curve_to(s_ * w * 0.35, alto * 0.9, s_ * w * 0.7, alto, s_ * w, alto * 0.6 + tam * 0.05)
            ctx.stroke()
        ctx.save()  # cuerpo y cola
        ctx.scale(1, 0.55)
        ctx.arc(sgn * tam * 0.05, tam * 0.05, tam * (0.16 if self.buho else 0.1), 0, TAU)
        ctx.restore()
        ctx.fill()
        if self.buho:
            ctx.arc(sgn * tam * 0.12, -tam * 0.05, tam * 0.1, 0, TAU)
            ctx.fill()
        surf.flush()
        a = np.ndarray((n, surf.get_stride()), np.uint8, surf.get_data())[:, :n].astype(F32) / 255
        a = a.reshape(lado, S, lado, S).mean(axis=(1, 3))
        x0, y0 = int(x - lado / 2), int(y - lado / 2)
        if x0 < 0 or y0 < 0 or x0 + lado > c.W or y0 + lado > c.H:
            return None
        aire = self.lejos * (0.35 + 0.65 * c.aire(y, 110))
        vis = c.visible[y0 : y0 + lado, x0 : x0 + lado] if self.lejos > 0.55 else c.vis_cerca(y0, y0 + lado, x0, x0 + lado)
        a = a * vis * c.alfa_silueta(x, y, g.CONTRASTE["siluetas"] * 1.2) * F32(1 - 0.3 * aire)
        return Sprite(x0, y0, rgba(a[..., None] * (np.asarray(c.color_aire, F32) * F32(0.65 * aire)), a))


class Nave(Evento):
    """Una nave pequeña hecha a mano: casco remendado, ventanita cálida, farol y propulsores.
    Cruza (en cualquier dirección), despega o aterriza tras una loma, o se acerca a curiosear un planeta."""
    nombre = "nave"
    fps = 20

    def __init__(self, cielo, rng, t0, modo=None):
        super().__init__(cielo, rng, t0)
        c, k = cielo, cielo.k
        self.modo = modo or str(rng.choice(["cruza", "despega", "aterriza", "curiosea"], p=[0.35, 0.25, 0.2, 0.2]))
        self.semilla = int(rng.integers(0, 1 << 30))
        if self.modo in ("cruza", "curiosea"):
            ang = rng.uniform(0, TAU)
            if math.sin(ang) > 0.5:  # no hacia el suelo
                ang = -ang
            cx, cy = c.W / 2, c.en_y(0.35)
            radio = math.hypot(c.W, c.H) * 0.55
            self.A = (cx - math.cos(ang) * radio + rng.uniform(-200, 200) * k, cy - math.sin(ang) * radio * 0.6)
            self.B = (cx + math.cos(ang) * radio + rng.uniform(-200, 200) * k, cy + math.sin(ang) * radio * 0.6)
            self.A = (self.A[0], min(self.A[1], c.en_y(0.6)))
            self.B = (self.B[0], min(self.B[1], c.en_y(0.6)))
            self.dur = rng.uniform(*self.dura)
            self.largo = rng.uniform(26, 34) * k
            if self.modo == "curiosea":  # se para junto a un planeta y sigue
                p = g.PLANETAS_SISTEMA[int(rng.integers(1, len(g.PLANETAS_SISTEMA)))]
                x, y, _ = c.posicion(p, t0 + self.dur * 0.45)
                self.M = (c.sx + x + rng.uniform(-30, 30) * k, c.sy + y - rng.uniform(25, 45) * k)
        else:
            self.dur = rng.uniform(*self.dura)
            xs = np.arange(int(c.en_x(0.42)), int(min(c.en_x(0.97), c.W - 1)))
            i = int(np.argmin(c.perfil[xs] + rng.uniform(0, 14 * k, len(xs))))  # detrás de una loma
            self.x0 = float(xs[i]) + rng.uniform(-25, 25) * k
            self.y0 = float(c.perfil[int(self.x0)]) + 30 * k
            self.lado = float(rng.choice([-1, 1]))
            self.largo = rng.uniform(32, 40) * k

    def describir(self):
        return f"nave ({self.modo})"

    def pose(self, e):
        """Posición, rumbo (radianes, 0 = derecha), escala, visibilidad y empuje en el segundo e."""
        k = self.c.k
        if self.modo == "aterriza":  # el despegue al revés, pero con el morro hacia donde va (K1.3): llega volando y
            # se endereza para bajar los últimos segundos en vertical, con la tobera hacia el suelo
            x, y, r, s, f, _ = self._despegue(self.dur - e)
            gira = ss(9, 18, self.dur - e)
            arriba = -math.pi / 2 + (TAU if self.lado > 0 else 0.0)  # el vertical más cercano por el lado bueno
            r = (r + math.pi) * gira + arriba * (1 - gira)
            return x, y, r, s, f, 0.5 + 0.5 * ss(self.dur - 12, self.dur - 3, e)
        if self.modo in ("despega",):
            return self._despegue(e)
        if self.modo == "cruza":
            p = e / self.dur
            x = self.A[0] + (self.B[0] - self.A[0]) * p
            y = self.A[1] + (self.B[1] - self.A[1]) * p + 6 * k * math.sin(e * 0.9)
            rumbo = math.atan2(self.B[1] - self.A[1], self.B[0] - self.A[0]) + 0.05 * math.sin(e * 0.9)
            return x, y, rumbo, 0.85, 1.0, 1.0
        # curiosea: llega, se queda flotando y se va
        t1, t2 = self.dur * 0.35, self.dur * 0.6
        if e < t1:
            p = ss(0, t1, e)
            x, y = self.A[0] + (self.M[0] - self.A[0]) * p, self.M[1] + (self.A[1] - self.M[1]) * (1 - p)
            rumbo = math.atan2(self.M[1] - self.A[1], self.M[0] - self.A[0])
            return x, y, rumbo, 0.8, 1.0, 1 - 0.7 * ss(t1 * 0.6, t1, e)
        quieta = (0.0 if self.M[0] >= self.A[0] else math.pi) + 0.12 * math.sin(e * 0.8)  # mirando hacia donde llegó
        if e < t2:
            return self.M[0], self.M[1] + 3 * k * math.sin(e * 1.4), quieta, 0.8, 1.0, 0.3
        p = ss(t2, self.dur, e) ** 1.4
        x, y = self.M[0] + (self.B[0] - self.M[0]) * p, self.M[1] + (self.B[1] - self.M[1]) * p
        sale = math.atan2(self.B[1] - self.M[1], self.B[0] - self.M[0])
        giro = (sale - quieta + math.pi) % TAU - math.pi  # el giro más corto, en los primeros 3 s
        return x, y, quieta + giro * ss(t2, t2 + 3, e), 0.8, 1.0, 0.4 + 0.6 * ss(t2, t2 + 3, e)

    def _despegue(self, e):
        k = self.c.k
        sube = 6 * k * e + 1.6 * k * e * e
        gira = ss(9, 18, e)
        rumbo = -math.pi / 2 + self.lado * gira * 1.15
        x = self.x0 + self.lado * (k * 3.5 * max(0, e - 9) ** 2) * gira
        y = self.y0 - sube * (1 - 0.55 * gira)
        escala = 1 - 0.7 * ss(12, self.dur, e)
        return x, y, rumbo, escala, 1 - ss(self.dur - 6, self.dur, e), 0.6 + 0.6 * ss(0, 6, e)

    def espejo_en(self, rumbo):
        """Si se dibuja en espejo (K1.3): hacia la izquierda, girada sin más, quedaría boca abajo. Al despegar y al
        aterrizar, según el lado (todo el viaje igual: empieza o acaba en vertical); si no, según hacia dónde mira."""
        if self.modo == "despega":
            return self.lado < 0
        if self.modo == "aterriza":
            return self.lado > 0
        return math.cos(rumbo) < 0

    def dibujar(self, L, llama, rng, parpadeo, rumbo=0.0, espejo=False):
        """Casco (alfa, oscuro) y luces (aditivas) en coordenadas locales: proa hacia +x (espejo: arriba y abajo
        cambiados, para ir hacia la izquierda sin ponerse boca abajo)."""
        S = 3
        lado_t = int(L * 3.3) | 1  # cabe girada, con la llama
        # el casco, la antena y los faroles no pasan de 0,74 L del centro: se dibujan en su recuadro (antes, en todo el
        # cuadro de la llama: 5 veces más píxeles, casi todos vacíos). Impar, como el grande: la misma rejilla
        lado = min(lado_t, (int(L * 1.56) + 4) | 1)
        n = lado * S
        cuerpo = cairo.ImageSurface(cairo.FORMAT_ARGB32, n, n)
        luz = cairo.ImageSurface(cairo.FORMAT_ARGB32, n, n)
        for surf in (cuerpo, luz):
            ctx = cairo.Context(surf)
            ctx.translate(n / 2, n / 2)
            ctx.scale(S, S)
            ctx.rotate(rumbo)  # se dibuja ya girada (sin scipy)
            if espejo:
                ctx.scale(1, -1)
            ctx.set_line_cap(cairo.LINE_CAP_ROUND)
            if surf is cuerpo:
                ctx.set_source_rgb(0.10, 0.085, 0.075)
                ctx.move_to(-0.48 * L, -0.12 * L)  # casco panzudo, algo asimétrico
                ctx.curve_to(-0.1 * L, -0.31 * L, 0.36 * L, -0.27 * L, 0.5 * L, -0.02 * L)
                ctx.curve_to(0.44 * L, 0.17 * L, 0.05 * L, 0.25 * L, -0.48 * L, 0.14 * L)
                ctx.close_path()
                ctx.fill()
                for sgn, largo in ((-1, 0.36), (1, 0.27)):  # aletas desiguales
                    ctx.move_to(-0.3 * L, sgn * 0.11 * L)
                    ctx.line_to(-0.6 * L, sgn * largo * L)
                    ctx.line_to(-0.52 * L, sgn * 0.06 * L)
                    ctx.close_path()
                    ctx.fill()
                ctx.rectangle(-0.62 * L, -0.08 * L, 0.16 * L, 0.16 * L)  # tobera
                ctx.fill()
                ctx.set_source_rgb(0.2, 0.15, 0.11)  # tablones y remiendos
                ctx.set_line_width(0.014 * L)
                for xx in (-0.3, -0.12, 0.06):
                    ctx.move_to(xx * L, -0.2 * L)
                    ctx.line_to(xx * L + 0.02 * L, 0.2 * L)
                    ctx.stroke()
                ctx.rectangle(-0.24 * L, 0.03 * L, 0.15 * L, 0.09 * L)
                ctx.fill()
                ctx.set_source_rgb(0.26, 0.2, 0.14)
                for xx, yy in ((-0.2, 0.05), (-0.12, 0.05), (-0.2, 0.1), (-0.12, 0.1)):  # remaches
                    ctx.arc(xx * L, yy * L, 0.008 * L, 0, TAU)
                    ctx.fill()
                ctx.set_source_rgb(0.1, 0.085, 0.075)
                ctx.set_line_width(0.02 * L)  # antena torcida y mástil del farol
                ctx.move_to(0.08 * L, -0.25 * L)
                ctx.line_to(0.0, -0.4 * L)
                ctx.line_to(-0.05 * L, -0.43 * L)
                ctx.stroke()
                ctx.move_to(0.46 * L, 0.06 * L)
                ctx.line_to(0.58 * L, 0.12 * L)
                ctx.stroke()
            else:
                ctx.set_source_rgba(1.0, 0.70, 0.36, 0.95)  # ventanita, con su marco
                ctx.arc(0.2 * L, -0.07 * L, 0.07 * L, 0, TAU)
                ctx.fill()
                ctx.set_source_rgba(1.0, 0.85, 0.55, 1.0)  # farol en la proa
                ctx.arc(0.6 * L, 0.14 * L, 0.035 * L, 0, TAU)
                ctx.fill()
                ctx.set_source_rgba(0.95, 0.35, 0.25, 0.8 * parpadeo)  # luz de posición que parpadea
                ctx.arc(-0.05 * L, -0.43 * L, 0.022 * L, 0, TAU)
                ctx.fill()
        for surf in (cuerpo, luz):
            surf.flush()
        a = [np.ndarray((n, n, 4), np.uint8, s.get_data()).astype(F32) / 255 for s in (cuerpo, luz)]
        cuerpo_a, luz_rgb = a[0][..., 3], a[1][..., [2, 1, 0]]
        ys, xs = (np.mgrid[0:n, 0:n].astype(F32) - n / 2) / S
        cr, sr = math.cos(rumbo), math.sin(rumbo)
        xx, yy = xs * cr + ys * sr, -xs * sr + ys * cr  # coordenadas de la nave
        if espejo:
            yy = -yy
        # (J5) el casco, con sus tablones y remiendos: lo alumbran el fuego de la tobera (lo de atrás y las aletas), la
        # ventanita y el farol, un poco las estrellas (más lo de arriba) y, de día, el cielo
        ej = ys[:, 0]  # (la rejilla, a lo alto y a lo ancho: la misma)

        def foco(fx, fy, r):  # (redondo: igual girado que sin girar, así que por separado a lo alto y a lo ancho)
            fx, fy = fx * L, (-fy if espejo else fy) * L
            px, py, d = fx * cr - fy * sr, fx * sr + fy * cr, F32(2 * (r * L) ** 2)
            return np.outer(np.exp(-((ej - F32(py)) ** 2) / d), np.exp(-((ej - F32(px)) ** 2) / d))[..., None]
        # el farol alumbra un poco el casco por debajo
        luz_rgb += foco(0.6, 0.14, 0.2) * (cuerpo_a * F32(0.12))[..., None] * np.array((1.0, 0.7, 0.4), F32)
        calida = np.array((1.0, 0.62, 0.32), F32)
        ilum = (foco(-0.62, 0.0, 0.2) * F32(5.5 * llama) + foco(0.2, -0.07, 0.13) * F32(2.6) + foco(0.6, 0.14, 0.22) * F32(2.2)) * calida
        arriba = np.clip(0.55 - 1.6 * (ys / L), 0, 1)[..., None]
        ilum = ilum + (0.35 + 0.75 * arriba) * np.array((0.8, 0.95, 1.25), F32)
        ilum = ilum + (0.4 + 0.6 * arriba) * np.asarray(getattr(self.c, "luz_dia", (0, 0, 0)), F32) * F32(2.2)
        luz_rgb += a[0][..., [2, 1, 0]] * ilum.astype(F32)
        red = lambda m: m.reshape(lado, S, lado, S, *m.shape[2:]).mean(axis=(1, 3))  # noqa: E731
        cuerpo_t, luz_t = np.zeros((lado_t, lado_t), F32), np.zeros((lado_t, lado_t, 3), F32)
        m = (lado_t - lado) // 2
        cuerpo_t[m : m + lado, m : m + lado], luz_t[m : m + lado, m : m + lado] = red(cuerpo_a), red(luz_rgb)
        # la llama: solo en su recuadro (de la tobera a la punta, y a lo ancho hasta donde no llega a nada)
        largo = L * (0.3 + 0.5 * llama) * rng.uniform(0.85, 1.15)
        an = 0.082 * L * 5.5
        esq = [(u * cr - w_ * sr, u * sr + w_ * cr) for u in (-0.6 * L, -0.62 * L - largo) for w_ in (-an, an)]
        xa, xb = (int(np.clip(math.floor(f_(q[0] for q in esq)) + lado_t // 2 + d, 0, lado_t)) for f_, d in ((min, -1), (max, 3)))
        ya, yb = (int(np.clip(math.floor(f_(q[1] for q in esq)) + lado_t // 2 + d, 0, lado_t)) for f_, d in ((min, -1), (max, 3)))
        if xa < xb and ya < yb:
            ys, xs = np.mgrid[ya * S : yb * S, xa * S : xb * S].astype(F32)
            ys, xs = (ys - lado_t * S / 2) / S, (xs - lado_t * S / 2) / S
            xx, yy = xs * cr + ys * sr, -xs * sr + ys * cr
            if espejo:
                yy = -yy
            ax = -0.62 * L - xx
            en = np.clip(ax / largo, 0, 1) * (ax > 0)
            ancho = 0.07 * L * (1 - en) + 0.012 * L
            v = np.exp(-(yy**2) / (2 * ancho**2)) * (1 - en) ** 1.5 * (ax > -0.02 * L) * llama
            fuego = v[..., None] * np.array((1.0, 0.62, 0.25), F32) + (v**3)[..., None] * np.array((0.0, 0.3, 0.45), F32)
            luz_t[ya:yb, xa:xb] += fuego.reshape(yb - ya, S, xb - xa, S, 3).mean(axis=(1, 3))
        return cuerpo_t, luz_t

    def sprites(self, t):
        e = t - self.t0
        if not 0 <= e <= self.dur:
            return []
        c, k = self.c, self.c.k
        rng = np.random.default_rng([self.semilla, int(t * 20)])
        x, y, rumbo, esc, fade, empuje = self.pose(e)
        L = self.largo * esc
        out = []
        for j in range(1, 26):  # estela: humo y chispas de los propulsores donde estuvo
            ea = e - j * 0.12
            if ea < 0 or ea > self.dur:
                break
            px, py, _, ea_esc, _, emp = self.pose(ea)
            f = (1 - j / 26) ** 1.6 * fade * emp
            ce = getattr(self, "color_estela", None)  # la pirueta de celebración la deja verde
            out.append(punto(c, px, py, (1.4 + 0.3 * j) * k * ea_esc, (0.12 if ce else 0.05) * f,
                             ce or ((1.0, 0.6, 0.3) if j < 6 else (0.5, 0.47, 0.45))))
        cuerpo, luz = self.dibujar(max(L, 4 * k), empuje * rng.uniform(0.8, 1.0), rng, float(int(e * 1.5) % 2), rumbo,
                                   self.espejo_en(rumbo))
        h, w = cuerpo.shape
        x0, y0 = int(x - w / 2), int(y - h / 2)
        vis = np.zeros((h, w), F32)
        X0, Y0, X1, Y1 = max(0, x0), max(0, y0), min(c.W, x0 + w), min(c.H, y0 + h)
        if X0 < X1 and Y0 < Y1:
            vis[Y0 - y0 : Y1 - y0, X0 - x0 : X1 - x0] = c.vis_cerca(Y0, Y1, X0, X1)  # (J3: delante de la montaña)
        cuerpo = np.clip(cuerpo, 0, 1) * vis * fade
        lejos = min(1.0, max(0.0, 1.15 - esc)) * (0.4 + 0.6 * c.aire(y, 160))  # al alejarse, del color del aire
        luz = np.clip(luz, 0, None) * vis[..., None] * fade * 1.3
        cuerpo_rgb = np.asarray(c.color_aire, F32) * F32(0.7 * lejos) + F32(0.025)
        out.append(Sprite(x0, y0, rgba(luz * F32(1 - 0.4 * lejos) + cuerpo[..., None] * cuerpo_rgb, cuerpo)))
        out.append(punto(c, x, y, L * 0.9, 0.025 * fade * empuje, (1.0, 0.65, 0.35)))
        return limpiar(out)

    def luces(self, t):
        e = t - self.t0
        if self.modo not in ("despega", "aterriza"):
            return []
        cerca = e if self.modo == "despega" else self.dur - e
        if not 0 <= cerca <= 14:
            return []
        x, y, *_ = self.pose(e)
        return [("borde", (x, y), (1.0, 0.6, 0.3), 0.16 * ss(0, 2, cerca) * (1 - ss(6, 14, cerca)))]


    def brillos(self, t):  # (J2) los motores
        e = t - self.t0
        if not 0 <= e <= self.dur:
            return []
        x, y, _, esc, fade, empuje = self.pose(e)
        return [(x, y, 30 * self.c.k * max(0.35, esc), 0.09 * fade * empuje, (1.0, 0.66, 0.36))]


class Cometa(Evento):
    """Cometa con cola doble (polvo curvada y gas recta), siempre en sentido contrario a la estrella."""
    nombre = "cometa"
    fps = 2

    def __init__(self, cielo, rng, t0):
        super().__init__(cielo, rng, t0)
        c, k = cielo, cielo.k
        self.dur = rng.uniform(*self.dura)
        self.A = c.punto_de_cielo(rng, y_max=0.5, margen=120)
        ang = rng.uniform(0, TAU)
        recorrido = rng.uniform(250, 600) * k
        self.B = (self.A[0] + math.cos(ang) * recorrido, self.A[1] + math.sin(ang) * recorrido * 0.6)
        self.brillo = rng.uniform(0.25, 0.4)
        self.largo = rng.uniform(110, 230) * k

    def describir(self):
        return f"cometa ({self.dur / 60:.0f} min)"

    def sprites(self, t):
        e = t - self.t0
        if not 0 <= e <= self.dur:
            return []
        c, k = self.c, self.c.k
        p = e / self.dur
        x, y = self.A[0] + (self.B[0] - self.A[0]) * p, self.A[1] + (self.B[1] - self.A[1]) * p
        f = ss(0, 40, e) * (1 - ss(self.dur - 60, self.dur, e))
        ax, ay = x - c.sx, y - c.sy  # en contra de la estrella
        n = math.hypot(ax, ay) + 1e-6
        ax, ay = ax / n, ay / n
        vx, vy = self.B[0] - self.A[0], self.B[1] - self.A[1]
        nv = math.hypot(vx, vy) + 1e-6
        vx, vy = vx / nv, vy / nv
        cerca = min(1.6, 260 * k / max(n, 120 * k)) ** 0.5  # más cerca de la estrella, más cola
        out = [punto(c, x, y, 2.4 * k, self.brillo * f, (0.85, 0.95, 1.0)),
               punto(c, x, y, 0.8 * k, self.brillo * 1.5 * f, (1.0, 1.0, 1.0)),
               punto(c, x, y, 9 * k, self.brillo * 0.12 * f, (0.6, 0.9, 1.0))]
        L = self.largo * cerca
        # cola de gas: recta, azulada, estrecha
        out.append(trazo(c, (x, y), (x + ax * L, y + ay * L), 1.6 * k,
                         lambda s: self.brillo * 0.35 * f * (1 - s) ** 1.3 * (0.6 + 0.4 * np.cos(s * 40) ** 2), (0.45, 0.7, 1.0)))
        # cola de polvo: curvada hacia atrás del movimiento, ancha y amarillenta
        dx, dy = ax * 0.8 - vx * 0.45, ay * 0.8 - vy * 0.45
        nd = math.hypot(dx, dy) + 1e-6
        dx, dy = dx / nd, dy / nd
        pasos = 14
        prev = (x, y)
        for i in range(1, pasos + 1):
            s = i / pasos
            curva = (ax * (1 - s) + dx * s, ay * (1 - s) + dy * s)
            pt = (prev[0] + curva[0] * L * 0.85 / pasos, prev[1] + curva[1] * L * 0.85 / pasos)
            out.append(trazo(c, prev, pt, (1.5 + 7 * s) * k,
                             lambda q, s=s: self.brillo * 0.16 * f * (1 - s) ** 1.2 + 0 * q, (1.0, 0.93, 0.8)))
            prev = pt
        return limpiar(out)


class Lluvia(Evento):
    """Lluvia de estrellas: muchas fugaces seguidas que salen de un mismo punto (el radiante)."""
    nombre = "lluvia"
    fps = 30

    def __init__(self, cielo, rng, t0):
        super().__init__(cielo, rng, t0)
        c, k = cielo, cielo.k
        self.dur = rng.uniform(*self.dura)
        self.radiante = c.punto_de_cielo(rng, y_max=0.35, margen=200)
        self.real = lluvia_real(t0)
        if self.real:  # la de verdad: su radiante, con un poco de margen
            self.radiante = (c.en_x(self.real["radiante"][0]) + rng.normal(0, 30) * k,
                             c.en_y(self.real["radiante"][1]) + rng.normal(0, 20) * k)
        n = int(rng.integers(20, 46))
        self.fugaces = []
        for _ in range(n):
            t_i = t0 + rng.uniform(3, self.dur - 3)
            ang = rng.uniform(0, TAU)
            r0 = rng.uniform(30, 280) * k
            P = (self.radiante[0] + math.cos(ang) * r0, self.radiante[1] + math.sin(ang) * r0)
            if not (0 < P[0] < c.W and 0 < P[1] < float(c.perfil.min()) - 78 * k):  # por encima de las lomas (fase D)
                continue
            self.fugaces.append(Fugaz(c, rng, t_i, punto_=P, angulo=ang, lenta=False, corta=True,
                                      brillo=rng.uniform(0.2, 0.6)))

    def describir(self):
        return f"lluvia de estrellas ({len(self.fugaces)})" + (f": {self.real['nombre']}" if self.real else "")

    def sprites(self, t):
        out = []
        for f in self.fugaces:
            if f.t0 <= t <= f.fin():
                out += f.sprites(t)
        return out

    def brillos(self, t):
        return sum((brillo_fugaz(f, t) for f in self.fugaces), [])


class Sonda(Evento):
    """Un punto de luz diminuto sale disparado desde un planeta (o desde detrás del horizonte) hacia la
    estrella y se pierde en su brillo."""
    nombre = "sonda"
    fps = 20
    aire = 0.65

    def __init__(self, cielo, rng, t0):
        super().__init__(cielo, rng, t0)
        c, k = cielo, cielo.k
        self.dur = rng.uniform(*self.dura)
        if rng.random() < 0.5:
            p = g.PLANETAS_SISTEMA[int(rng.integers(1, len(g.PLANETAS_SISTEMA)))]
            x, y, _ = c.posicion(p, t0)
            self.A = (c.sx + x, c.sy + y)
            self.origen = "un planeta"
        else:
            x = c.en_x(rng.uniform(0.25, 0.95))
            self.A = (x, float(c.perfil[int(x)]) + 3 * k)
            self.origen = "el horizonte"
        self.curva = rng.normal(0, 60) * k

    def describir(self):
        return f"sonda desde {self.origen}"

    def pos(self, p):
        c = self.c
        x = self.A[0] + (c.sx - self.A[0]) * p
        y = self.A[1] + (c.sy - self.A[1]) * p
        dx, dy = c.sx - self.A[0], c.sy - self.A[1]
        n = math.hypot(dx, dy) + 1e-6
        b = self.curva * math.sin(math.pi * p)
        return x - dy / n * b, y + dx / n * b

    def sprites(self, t):
        e = t - self.t0
        if not 0 <= e <= self.dur:
            return []
        c, k = self.c, self.c.k
        p = (e / self.dur) ** 1.8  # acelera
        x, y = self.pos(p)
        R = c.radio(t % g.SEGUNDOS_CICLO)
        d = math.hypot(x - c.sx, y - c.sy)
        f = ss(0, 1.5, e) * ss(R * 1.1, R * 2.5, d)
        out = [punto(c, x, y, 0.55 * k, 0.5 * f, (1.0, 0.95, 0.85))]
        for j in range(1, 10):
            pa = (max(0, e - j * 0.08) / self.dur) ** 1.8
            xa, ya = self.pos(pa)
            out.append(punto(c, xa, ya, 0.5 * k, 0.15 * f * (1 - j / 10), (1.0, 0.8, 0.6)))
        return limpiar(out)


class Llamarada(Evento):
    """Protuberancia (arco de plasma que crece y cae, a veces sale despedido) o llamarada (destello)."""
    en_la_estrella = True
    fps = 8

    def __init__(self, cielo, rng, t0, tipo="protuberancia"):
        self.nombre = tipo
        super().__init__(cielo, rng, t0)
        self.th = rng.uniform(0, TAU)
        self.R = Ruido(int(rng.integers(100, 10000)))
        if tipo == "protuberancia":
            self.dur = rng.uniform(*self.dura)
            self.ancho = rng.uniform(0.12, 0.3)
            self.alto = rng.uniform(0.3, 0.75)
            self.grosor = rng.uniform(0.05, 0.09)
            self.erupcion = rng.random() < 0.25
            self.alcance = self.alto * (2.2 if self.erupcion else 1) + 0.2
        else:
            self.fps = 12
            self.dur = rng.uniform(*self.dura)
            self.rho = rng.uniform(0.7, 0.93)
            self.pico = rng.uniform(0.5, 0.9)
            self.alcance = 0.8

    def describir(self):
        return self.nombre + (" (erupción)" if getattr(self, "erupcion", False) else "")

    def caja_estrella(self, c, R):
        if self.nombre == "protuberancia":
            d = R * (1 + self.alcance / 2)
            return c.sx + math.cos(self.th) * d, c.sy + math.sin(self.th) * d, R * (self.alcance / 2 + self.ancho * 1.3 + 0.3)
        d = R * self.rho
        return c.sx + math.cos(self.th) * d, c.sy + math.sin(self.th) * d, R * 0.45

    def nivel(self, t):
        e = (t - self.t0) / self.dur
        if self.nombre == "protuberancia":
            return ss(0, 0.4, e) * (1 - ss(0.75, 1.0, e))
        return ss(0, 0.06, e) * math.exp(-max(0, e - 0.06) * 4)

    def halo(self, t):
        return 0.6 * self.nivel(t) * self.pico if self.nombre == "llamarada" else 0.0

    def en_estrella(self, t, rho, th, dentro, R, col):
        e = (t - self.t0) / self.dur
        if not 0 <= e <= 1:
            return 0.0
        dth = (th - self.th + math.pi) % TAU - math.pi
        if self.nombre == "protuberancia":
            h = self.alto * ss(0, 0.45, e) * (1 - 0.35 * ss(0.6, 1, e))
            if self.erupcion:
                h = self.alto * (ss(0, 0.35, e) + 1.6 * ss(0.45, 1, e))
            s = (dth + self.ancho) / (2 * self.ancho)
            en = (s >= 0) & (s <= 1)
            r_arco = 1 + h * np.sin(np.pi * np.clip(s, 0, 1))
            fil = 0.6 + 0.8 * np.clip(0.5 + 0.5 * self.R.fbm(th * 9, rho * 6 - (t - self.t0) * 0.15, 3), 0, 1)
            v = np.exp(-(((rho - r_arco) / self.grosor) ** 2)) * en * fil
            cae = ss(0.55, 1, e) * (not self.erupcion)  # al caer, el plasma resbala por las patas
            v = v + cae * np.exp(-(((rho - 1 - h * 0.3) / (self.grosor * 2.5)) ** 2)) * en * (np.abs(s - 0.5) > 0.32) * 0.5
            v = v * self.nivel(t) * (1 - 0.7 * dentro)
            return np.array((1.0, 0.36, 0.42), F32) * (v * 0.75)[..., None]
        fx, fy = self.rho * math.cos(self.th), self.rho * math.sin(self.th)
        X, Y = rho * np.cos(th), rho * np.sin(th)
        d2 = (X - fx) ** 2 + (Y - fy) ** 2
        n = self.nivel(t)
        v = n * self.pico * (np.exp(-d2 / (2 * 0.07**2)) + 0.35 * np.exp(-d2 / (2 * 0.25**2)))
        lazo = np.exp(-(((np.hypot(X - fx * 1.05, Y - fy * 1.05) - 0.12) / 0.03) ** 2)) * n * 0.5
        return np.array((1.0, 0.97, 0.88), F32) * v[..., None] + np.array((1.0, 0.5, 0.45), F32) * lazo[..., None]


class CME(Evento):
    """Eyección de masa coronal: una burbuja de plasma que sale del borde y se expande. Minutos
    después, el planificador trae una aurora."""
    nombre = "cme"
    fps = 6

    def __init__(self, cielo, rng, t0):
        super().__init__(cielo, rng, t0)
        self.dur = rng.uniform(*self.dura)
        self.th = rng.uniform(0, TAU)
        self.abre = rng.uniform(0.5, 0.9)
        self.R = Ruido(int(rng.integers(100, 10000)))
        self.llamarada = Llamarada(cielo, rng, t0, "llamarada")
        self.llamarada.th = self.th
        self.llamarada.rho = 0.92

    def describir(self):
        return "eyección de masa coronal"

    def sprites(self, t):
        e = t - self.t0
        if not 0 <= e <= self.dur:
            return []
        c, k = self.c, self.c.k
        tc = t % g.SEGUNDOS_CICLO
        R = c.radio(tc)
        dist = R * (1.1 + 5.5 * (1 - math.exp(-e / (self.dur * 0.4))))
        radio = dist * self.abre * 0.55
        cx, cy = c.sx + math.cos(self.th) * dist, c.sy + math.sin(self.th) * dist
        caja = radio * 1.5 + 6
        x0, y0 = int(max(0, cx - caja)), int(max(0, cy - caja))
        x1, y1 = int(min(c.W, cx + caja)), int(min(c.H, cy + caja))
        if x0 >= x1 or y0 >= y1:
            return []
        yy, xx = np.mgrid[y0:y1, x0:x1].astype(F32) + 0.5
        r = np.hypot(xx - cx, yy - cy) / radio
        hacia = ((xx - c.sx) * math.cos(self.th) + (yy - c.sy) * math.sin(self.th)) > R  # solo hacia fuera
        tex = 0.6 + 0.8 * np.clip(0.5 + 0.5 * self.R.fbm(xx / (14 * k), yy / (14 * k), 3), 0, 1)
        v = (np.exp(-(((r - 1) / 0.12) ** 2)) * 0.8 + 0.25 * smoothstep(1.0, 0.2, r)) * tex * hacia
        f = ss(0, 6, e) * (1 - ss(self.dur * 0.5, self.dur, e)) * 0.14
        v = v * f * c.visible[y0:y1, x0:x1]
        return [Sprite(x0, y0, rgba(v[..., None] * np.array((1.0, 0.82, 0.86), F32), np.zeros_like(v)))]

    @property
    def en_la_estrella(self):  # la llamarada inicial va en el disco; la burbuja, fuera
        return False

    def subeventos(self):
        return [self.llamarada]


class Aurora(Evento):
    """Cortinas verdes y violetas que ondulan sobre el horizonte e iluminan un poco la escena."""
    nombre = "aurora"
    fps = 6

    def __init__(self, cielo, rng, t0):
        super().__init__(cielo, rng, t0)
        self.dur = rng.uniform(*self.dura)
        self.x0, self.x1 = sorted(rng.uniform(0, 1, 2))
        if self.x1 - self.x0 < 0.4:
            self.x0, self.x1 = max(0, self.x0 - 0.25), min(1, self.x1 + 0.25)
        self.fase = rng.uniform(0, 100)
        self.R = Ruido(int(rng.integers(100, 10000)))
        q = 4
        self.q = q
        c = cielo
        self.ys0 = int(max(0, c.perfil.min() - 330 * c.k))
        self.hq, self.wq = (c.H - self.ys0) // q, c.W // q
        yy, xx = np.mgrid[0 : self.hq, 0 : self.wq].astype(F32)
        self.X, self.Y = xx * q + q / 2, yy * q + q / 2 + self.ys0
        self.horiz = c.perfil[np.clip(self.X.astype(int), 0, c.W - 1)]
        self.vis = c.visible[np.clip(self.Y.astype(int), 0, c.H - 1), np.clip(self.X.astype(int), 0, c.W - 1)]

    def describir(self):
        return f"aurora ({self.dur / 60:.0f} min)"

    def nivel(self, e):
        return ss(0, 40, e) * (1 - ss(self.dur - 70, self.dur, e))

    def sprites(self, t):
        e = t - self.t0
        if not 0 <= e <= self.dur:
            return []
        c, k = self.c, self.c.k
        X, Y = self.X, self.Y
        f = self.nivel(e)
        tt = (e + self.fase) * 0.05
        base = self.horiz - (70 + 25 * np.sin(X / (190 * k) + tt * 2.1) + 18 * self.R.fbm(X / (260 * k), tt, 2)) * k
        alto = (120 + 80 * np.clip(0.5 + 0.5 * self.R.fbm(X / (150 * k) + 9, tt * 0.7, 3), 0, 1)) * k
        h = (base - Y) / alto  # 0 en el borde de abajo, 1 arriba
        rayos = 0.45 + 0.9 * np.clip(0.5 + 0.6 * self.R.fbm(X / (7 * k) + tt * 3, np.full_like(X, tt * 0.5), 2), 0, 1)
        borde = smoothstep(-0.04, 0.03, h) * (1 - smoothstep(0.15, 1.0, h))
        verde = np.exp(-((h - 0.08) / 0.12) ** 2)
        violeta = smoothstep(0.25, 0.7, h) * (1 - smoothstep(0.7, 1.05, h))
        zona = smoothstep(self.x0, self.x0 + 0.12, X / c.W) * (1 - smoothstep(self.x1 - 0.12, self.x1, X / c.W))
        v = borde * rayos * zona * self.vis * f
        rgb = (np.array((0.25, 1.0, 0.55), F32) * (verde * 0.11)[..., None]
               + np.array((0.62, 0.35, 1.0), F32) * (violeta * 0.06)[..., None]) * v[..., None]
        return [Sprite(0, self.ys0, rgba(rgb, np.zeros(rgb.shape[:2], F32)), escala=self.q)]

    def luces(self, t):
        f = self.nivel(t - self.t0)
        return [("cielo", (0.35, 1.0, 0.6), 0.045 * f)] if f > 0.01 else []


EVENTOS = {
    "fugaz": Fugaz, "satelite": Satelite, "bolido": Bolido, "pajaros": Pajaros, "nave": Nave,
    "cometa": Cometa, "lluvia": Lluvia, "sonda": Sonda, "cme": CME, "aurora": Aurora,
    "protuberancia": lambda c, r, t0: Llamarada(c, r, t0, "protuberancia"),
    "llamarada": lambda c, r, t0: Llamarada(c, r, t0, "llamarada"),
    "constelacion": lambda c, r, t0: __import__("constelacion_viva").Dibujo(c, r, t0),  # (K6.5; las solas: Vivas)
}


def activos_en(eventos, t):
    """Los eventos vivos en t, incluidos sus subeventos (la llamarada de una CME)."""
    out = []
    for e in eventos:
        if e.t0 <= t <= e.fin():
            out.append(e)
            out += [s for s in getattr(e, "subeventos", lambda: [])() if s.t0 <= t <= s.fin()]
    return out


DEL_CIELO = ("fugaz", "satelite", "lluvia", "cometa", "sonda", "disrupcion", "cme", "protuberancia", "llamarada",
             "constelacion", "aurora")


ANIMALES = ("zorro", "conejos", "erizo", "ciervos")


def fauna_():
    import fauna  # (perezoso: fauna.py importa este módulo)
    return fauna


def con_este_tiempo(nombre, tiempo):
    """(J4) Cuánto pega un evento con el tiempo que hace (0 no sale … 1 como siempre). tiempo: Mundo.tiempo_eventos()
    (cubierto, lluvia, nieve, niebla 0…1, tormenta, viento en m/s, suelo_nevado) o None. Solo para los que salen solos:
    los lanzados a mano salen siempre."""
    if not tiempo:
        return 1.0
    cub, niebla = tiempo.get("cubierto", 0.0), tiempo.get("niebla", 0.0)
    cae = max(tiempo.get("lluvia", 0.0), tiempo.get("nieve", 0.0))
    tormenta, viento = tiempo.get("tormenta", False), abs(tiempo.get("viento", 0.0))
    if nombre in DEL_CIELO:  # detrás de las nubes: con pocas, menos; tapado, nada (no gastar uno raro sin que se vea)
        return 0.0 if cub > 0.75 or niebla > 0.4 else (1 - cub) ** 1.3
    if nombre == "bolido":  # enciende las nubes por dentro: también con ellas
        return 0.0 if cub > 0.92 or niebla > 0.5 else 1.0
    if tiempo.get("eclipse", 0.0) > 0.25 and nombre in ("pajaros", "ciguenas", "vencejos", "mariposas"):
        return 0.0  # (fase G) en un eclipse de Sol profundo los pájaros se callan y se recogen
    if nombre in ("pajaros", "ciguenas", "vencejos", "murcielagos"):
        return 0.0 if cae > 0.12 or tormenta or niebla > 0.5 or viento > 14 else 1.0
    if nombre in ANIMALES:  # (L4) con lluvia fuerte, tormenta o vendaval, a cubierto; el erizo, además, con frío no sale
        if cae > (0.35 if nombre in ("zorro", "ciervos") else 0.05) or tormenta or tiempo.get("granizo", 0.0) > 0 or viento > 14 or niebla > 0.7:
            return 0.0
        return 0.0 if nombre == "erizo" and (tiempo.get("temp", 18.0) < 7 or tiempo.get("suelo_nevado", 0.0) > 0.1) else 1.0
    if nombre == "nave":
        return 0.0 if tormenta or niebla > 0.6 or cae > 0.7 else 1.0
    if nombre == "mariposas":
        return 0.0 if cae > 0.02 or tormenta or niebla > 0.3 or viento > 7 or tiempo.get("temp", 18.0) < 12 else 1 - 0.7 * cub
    if nombre == "farolillos_san_juan":
        return 0.0 if cae > 0.02 or tormenta or viento > 9 else 1.0
    if nombre in ("remolino", "confeti", "corazon"):
        return 0.0 if cae > 0.1 or tormenta or tiempo.get("suelo_nevado", 0.0) > 0.3 else 1.0
    if nombre == "tormenta_seca":
        return 0.0 if cae > 0.02 or tormenta else 1.0
    # (fase G) los momentos de los días señalados: lo del cielo, con pocas nubes; los fuegos, con el techo alto
    if nombre in ("capsula", "alunizaje", "punto_azul", "tierra"):
        return 0.0 if cub > 0.6 or niebla > 0.3 or cae > 0.02 else 1 - cub
    if nombre in ("pi", "dragon", "arbol_vida", "fuegos_andalucia", "fuegos_feria"):
        return 0.0 if cae > 0.12 or tormenta or niebla > 0.4 or viento > 16 else 1.0
    if nombre in ("paginas", "velas_flotantes"):
        return 0.0 if cae > 0.02 or tormenta or viento > 10 else 1.0
    if nombre in ("esqueletos", "fuego_verde", "fantasma"):  # junto al fuego: con un chaparrón, no
        return 0.0 if cae > 0.5 or tormenta else 1.0
    return 1.0


class Planificador:
    """Decide cuándo pasa cada evento: probabilidad, duración y espera mínima de cada tipo (EVENTOS en
    generate.py), nunca dos grandes a la vez, actividad de la estrella y aurora tras cada eyección.
    Guarda las últimas veces en disco para que reiniciar no reinicie las esperas largas."""

    def __init__(self, cielo, ruta_estado=None, rng=None):
        self.c = cielo
        self.rng = rng or np.random.default_rng()
        self.ruta = Path(ruta_estado) if ruta_estado else None
        self.ultimo, self.aurora_en, self.especial = {}, None, None
        if self.ruta and self.ruta.exists():
            try:
                d = json.loads(self.ruta.read_text())
                self.ultimo, self.aurora_en = d.get("ultimo", {}), d.get("aurora_en")
                self.especial = d.get("aurora_especial")  # el día que ya tuvo su aurora
            except (OSError, ValueError):
                pass
        self.eventos = []
        self.t_ant = None
        self.sol_alt = -40.0  # la altura del Sol real ahora (la pone la capa): de día no hay meteoros ni auroras
        self.fauna = True  # (L4) [mundo] fauna
        self.tiempo = None  # (J4) el tiempo que hace (Mundo.tiempo_eventos; lo pone la capa): ver con_este_tiempo

    def guardar(self):
        if self.ruta:
            try:
                guardar_estado(self.ruta, {"ultimo": self.ultimo, "aurora_en": self.aurora_en, "aurora_especial": self.especial})
            except OSError:
                pass

    def empezar(self, nombre, t):
        ev = EVENTOS[nombre](self.c, self.rng, t)
        self.eventos.append(ev)
        self.ultimo[nombre] = t
        if nombre == "cme":
            a, b = g.EVENTOS["aurora"]["tras_cme_min"]
            self.aurora_en = t + ev.dur + self.rng.uniform(a, b) * 60
        self.guardar()
        return ev

    def actualizar(self, t, permitir=True, multiplicador=None, nivel=0.0):
        """Llamar a menudo (≈1 vez por segundo). Devuelve los eventos nuevos."""
        dt = 1.0 if self.t_ant is None else min(10.0, max(0.0, t - self.t_ant))
        self.t_ant = t
        self.eventos = [e for e in self.eventos if t <= e.fin()]
        nuevos = []
        if not permitir:
            return nuevos
        tc = t % g.SEGUNDOS_CICLO
        hay_grande = any(e.grande for e in self.eventos) or getattr(self, "bloqueo", False)
        dia = time.strftime("%Y-", time.localtime(t)) + hoy(t) + ("*" if FECHA_FORZADA else "")  # (con el año; * = de prueba)
        if fecha_especial(t) and nivel >= 0.6 and self.especial != dia and not hay_grande and self.sol_alt < -12 \
                and con_este_tiempo("aurora", self.tiempo) > 0.3:
            self.especial = dia  # una aurora segura en las fechas especiales, al pararse a mirar
            self.guardar()
            nuevos.append(self.empezar("aurora", t))
            return nuevos
        if self.aurora_en and t >= self.aurora_en:
            if self.sol_alt > -12:  # de día la aurora no se ve: se pierde (como en la realidad)
                self.aurora_en = None
                self.guardar()
            elif con_este_tiempo("aurora", self.tiempo) < 0.3:  # (J4) tapado: espera a que abra (hasta 3 h)
                if t - self.aurora_en > 3 * 3600:
                    self.aurora_en = None
                    self.guardar()
            elif not hay_grande:
                nuevos.append(self.empezar("aurora", t))
                self.aurora_en = None
                self.guardar()
                return nuevos
        estrella_viva = tc < FIN_ESTRELLA and tc > CRECE[1]
        for nombre, cfg in g.EVENTOS.items():
            if "cada_min" not in cfg:
                continue
            if nombre in ("fugaz", "lluvia", "cometa", "sonda", "disrupcion") and self.sol_alt > -9:
                continue  # con el cielo claro no se ven
            if nombre == "satelite" and not -24 < self.sol_alt < -6:
                continue  # solo cuando les da el Sol y aquí ya es de noche: el crepúsculo y las primeras horas
            if nombre in ANIMALES and not (self.fauna and fauna_().su_hora(nombre, self.sol_alt, fauna_().mes_de(t))):
                continue
            pega = con_este_tiempo(nombre, self.tiempo)
            if pega <= 0:
                continue
            ll = lluvia_real(t)
            espera = g.LLUVIA_REAL["espera_min"] if (ll and nombre == "lluvia") else cfg["espera_min"]
            if t - self.ultimo.get(nombre, -1e12) < espera * 60:
                continue
            if cfg.get("grande") and (hay_grande or nuevos):
                continue
            tasa = 1 / (cfg["cada_min"] * 60) * (multiplicador(nombre) if multiplicador else 1.0) * pega
            if nombre == "satelite":
                tasa *= 0.3 + 0.7 * luz_orbita(self.sol_alt)
            if ll and nombre == "lluvia":
                tasa *= g.LLUVIA_REAL["lluvias"]
            elif ll and nombre == "fugaz":
                tasa *= g.LLUVIA_REAL["fugaces"]
            if cfg.get("estrella"):
                if not estrella_viva:
                    continue
                tasa *= self.c.actividad(tc)
            if self.rng.random() < 1 - math.exp(-tasa * dt):
                nuevos.append(self.empezar(nombre, t))
                hay_grande = hay_grande or nuevos[-1].grande
        return nuevos


def luces_a_sprites(cielo, luces):
    """Para pruebas: convierte las luces de los eventos en sprites."""
    out = []
    for luz in luces:
        if luz[0] in ("cielo", "evento"):
            out.append(cielo.capa_luz(luz[1], luz[2], luz[3] if len(luz) > 3 else None))
        elif luz[0] == "borde":
            out.append(luz_borde(cielo, luz[1][0], luz[1][1], luz[2], luz[3]))
        elif luz[0] == "fuego":  # la hoguera avivada ilumina más el campamento
            lf = luz_fuego_caida(cielo) * F32(luz[2]) * (tinte_fuego(luz[1]))
            out.append(Sprite(cielo.luz_fuego_x0, cielo.y0, rgba(lf, np.zeros(lf.shape[:2], F32))))
    return limpiar(out)


def luz_de_evento(cielo, luz, dia=0.0):
    """(J1) La luz de un evento sobre la escena tal como llega: la que baja del cielo («cielo»), por lo que dejan pasar
    las nubes reales (lo que más tape: las de su zona, en su columna si la trae, o lo cubierto que está el cielo, que
    es lo que hay entre el cielo y el suelo) y, de día, casi nada (con el Sol, un destello no cambia la luz del
    suelo). Las de cerca del suelo («borde», «fuego») no pasan por las nubes. Sale como «evento»: en el suelo, con
    sombras, charcos y nieve (cielofisico.LuzDia.luz_punto)."""
    if luz[0] != "cielo":
        return luz
    f = 1.0 - 0.9 * float(dia)
    tapa = getattr(cielo, "nubes_tapa", None)
    if tapa is not None and f > 0.005:
        W = cielo.W
        if len(luz) > 3:
            xs = np.clip(np.array([luz[3] - 0.08 * W, luz[3], luz[3] + 0.08 * W]), 0, W - 1)
        else:
            xs = np.linspace(0.1, 0.9, 7) * W
        X, Q = np.meshgrid(xs, (0.2, 0.45, 0.7, 0.9))  # de lo alto del cielo a junto al horizonte, en cada columna
        Y = Q * np.asarray(cielo.perfil, F32)[X.astype(np.intp)]
        try:
            cub = getattr(cielo, "nubes_cubierto", lambda: 0.0)()
            f *= 1.0 - 0.88 * max(float(np.mean(tapa(X.ravel(), Y.ravel()))), float(cub))
        except Exception:  # noqa: BLE001 (sin nubes que mirar, la luz entera: nunca tumbar la capa)
            pass
    return ("evento", luz[1], luz[2] * f) + tuple(luz[3:])


def tinte_fuego(color):
    """Por cuánto multiplicar luz_fuego_caida para una hoguera de otro color (la verde de Halloween); None: la de siempre."""
    return np.ones(3, F32) if color is None else (np.asarray(color, F32) / np.asarray(g.LUZ_FUEGO, F32)).astype(F32)


def luz_fuego_caida(cielo):
    """(J1) Lo que suma al suelo una hoguera más (la avivada, rgb en la zona que empieza en luz_fuego_x0): cómo
    responde cada punto (luz_fuego) por la caída con la distancia de los fotogramas (generate.iluminar). Sin la caída
    la luz era la misma en toda la zona y acababa en un borde recto. Con su alcance ×1,5: las llamas avivadas son
    1,45 veces más altas (generate.datos_fuego)."""
    lf = cielo.__dict__.get("_luz_fuego_caida")
    if lf is None:
        b = np.asarray(cielo.luz_fuego, F32)
        b = b[..., None] if b.ndim == 2 else b
        h, w = b.shape[:2]
        k = float(cielo.k)
        lx, ly = float(cielo.fx), float(cielo.fy) - 16 * k  # el centro de la luz, como generate (mitad de las llamas)
        xs = np.arange(w, dtype=F32) + F32(cielo.luz_fuego_x0 + 0.5)
        ys = np.arange(h, dtype=F32) + F32(cielo.y0 + 0.5)
        d2 = ((xs[None, :] - lx) ** 2 + ((ys[:, None] - ly) * 1.15) ** 2) / F32((1.5 * g.ALCANCE_LUZ * k) ** 2)
        lf = (b * np.asarray(g.LUZ_FUEGO, F32) * (F32(g.LUZ_HOGUERA) / (1 + d2))[..., None]).astype(F32)
        cielo.__dict__["_luz_fuego_caida"] = lf
        if hasattr(cielo, "soltar"):
            cielo.soltar("luz_fuego")  # (con esto basta; se vuelve a leer si hace falta)
    return lf


def ahora():
    return time.time()


def multiplicador(version, nivel):
    """Cuánto más (o menos) a menudo sale cada evento según la versión y lo despierto que esté el fondo."""
    c = g.CONTEMPLACION

    def m(nombre):
        if version != "contemplativa":
            return 1.0
        f = c["frecuencia_reposo"] if nombre in g.CLASE_EVENTO else 1.0
        if nombre == "fugaz":
            f *= 1 + (c["fugaces"] - 1) * nivel
        if g.EVENTOS.get(nombre, {}).get("estrella"):
            f *= 1 + (c["actividad"] - 1) * nivel
        return f
    return m


# ─────────────────────────── lo irreversible ───────────────────────────


def cargar_estado(ruta):
    try:
        return json.loads(Path(ruta).read_text())
    except (OSError, ValueError):
        return {}


def guardar_estado(ruta, datos):
    """Escritura atómica: un corte de luz nunca deja el estado a medias."""
    ruta = Path(ruta)
    tmp = ruta.with_suffix(".tmp")
    tmp.write_text(json.dumps(datos, indent=1))
    tmp.replace(ruta)


def tomar_orden(ruta):
    """Lee y quita de una vez un fichero de órdenes (forzar…). Primero se renombra y luego se lee: lo que escriba
    outer-evento justo a la vez va a un fichero nuevo y se lee en el siguiente fotograma (antes podía perderse entre
    leer y borrar). None si no hay orden."""
    ruta = Path(ruta)
    tmp = ruta.with_name(ruta.name + ".leyendo")
    try:
        ruta.rename(tmp)
    except OSError:
        return None
    try:
        return tmp.read_text()
    except OSError:
        return ""
    finally:
        tmp.unlink(missing_ok=True)


def nebulosa(n, semilla):
    """Nebulosa normalizada (radio 1 → n/2.6 px): cáscara irregular con filamentos de colores."""
    g_ = np.linspace(-1.3, 1.3, n, dtype=F32)
    U, V = np.meshgrid(g_, g_)
    rho, th = np.hypot(U, V), np.arctan2(V, U)
    R = Ruido(semilla)
    rr = 1 + 0.18 * R.fbm(np.cos(th) * 1.5, np.sin(th) * 1.5, 3)
    capa = np.exp(-(((rho - rr) / 0.12) ** 2))
    fil = R.cresta(U * 3.2 + 1.3 * R.fbm(U, V, 2), V * 3.2, 4) ** 4
    dentro = smoothstep(0.0, 1.0, rho / rr) * (rho < rr) * 0.3
    emis = capa * (0.15 + 1.9 * fil) + dentro * (0.3 + fil)
    m = smoothstep(-0.3, 0.3, R.fbm(U * 1.4 + 5, V * 1.4, 3))[..., None]
    col = (np.array((0.9, 0.35, 0.45), F32) * (1 - m) + np.array((0.35, 0.75, 0.95), F32) * m)
    rgb = emis[..., None] * col
    rgb *= 1.0 / max(1e-6, np.percentile(rgb @ LUMA, 99.5))
    rgb *= (1 - smoothstep(1.15, 1.3, rho))[..., None]  # que no se corte en el borde del sprite
    return rgb.astype(F32)


class EstrellaDelAnyo:
    """Otra estrella, discreta, que envejece a lo largo de un año real desde la instalación. Explota el día del
    aniversario y deja una nebulosa para siempre: esta no vuelve a nacer."""

    def __init__(self, cielo, estado, guardar):
        self.c, self.e, self.guardar = cielo, estado, guardar
        self.p = g.ESTRELLA_DEL_ANYO
        cambio = False
        if "instalado" not in estado:
            estado["instalado"] = time.time()
            cambio = True
        if "anyo" not in estado:
            estado["anyo"] = self.elegir_sitio()
            cambio = True
        if "ra" not in estado["anyo"]:  # (K6.4) su sitio en el cielo real
            estado["anyo"].update(self.sitio_cielo(estado["instalado"]))
            cambio = True
        if cambio:
            guardar()
        self.prueba = None  # para verla sin esperar un año (outer-evento --estrella-del-anyo)
        self._resto = None

    def elegir_sitio(self):
        c, k = self.c, self.c.k
        rng = np.random.default_rng([g.SEMILLA, 365])
        ex, ey = c.en_x(g.ESPIRAL_CENTRO[0]), c.en_y(g.ESPIRAL_CENTRO[1])
        for _ in range(2000):
            x, y = rng.uniform(0.05, 0.95) * c.W, c.en_y(rng.uniform(0.08, 0.45))
            if (float(c.visible[int(y), int(x)]) > 0.5 and math.hypot(x - c.sx, y - c.sy) > 380 * k
                    and math.hypot(x - ex, y - ey) > 300 * k and abs(x - c.fx) > 200 * k):
                return {"x": x / c.W, "y": y / c.H}
        return {"x": 0.25, "y": 0.2}

    def sitio_cielo(self, instalado):
        """(K6.4) Donde pasa por el sur a las 22:00 del día de su aniversario (así se ve cuando explota), a ~50° de
        altura, movida al hueco más cercano sin estrellas brillantes."""
        import datetime as dt
        import celeste
        from cielofisico import gmst_grados
        d = dt.datetime.fromtimestamp(instalado + self.p["dias"] * 86400).replace(hour=22, minute=0, second=0)
        lst = (gmst_grados(d.timestamp()) + float(celeste.lugar()["lon"])) % 360
        import conocimiento
        lejos = [(conocimiento.RA, conocimiento.DEC, 18.0)]  # (la constelación del conocimiento ocupa ~28° × 16°)
        ra, dec, _ = celeste.zona_vacia(lst, 0.0, busca=25.0, mag=4.5, dec_rango=(-6.0, 6.0), evitar=lejos)
        return {"ra": ra, "dec": dec}

    def donde(self, t):
        """(x, y, altura) ahora, a la hora del cielo; en las pruebas, si no se ve, su sitio fijo de antes."""
        import celeste
        c = self.c
        x, y, alt = celeste.pantalla(c, self.e["anyo"]["ra"], self.e["anyo"]["dec"], celeste.t_cielo(c, t))
        if self.prueba and not celeste.visible(c, x, y, alt - 5):
            return c.en_x(self.e["anyo"]["x"]), c.en_y(self.e["anyo"]["y"]), 45.0
        return x, y, alt

    def fase(self, t):
        """("viva", fracción del año) · ("lista", 0) esperando su momento · ("explota", s) · ("resto", años)."""
        if self.prueba:
            return self.prueba(t)
        a = self.e["anyo"]
        if "exploto" in a:
            te = t - a["exploto"]
            return ("explota", te) if te < 55 else ("resto", te / (365 * 86400))
        f = (t - self.e["instalado"]) / (self.p["dias"] * 86400)
        return ("viva", f) if f < 1 else ("lista", 0.0)

    def quizas_explotar(self, t, nivel, visible):
        """El día del aniversario (o el primero después en que se vea): al pararse a mirar o, si no, a la hora fijada."""
        if self.prueba or not visible or self.fase(t)[0] != "lista":
            return False
        import celeste  # (K6.4) que se vea: sobre el horizonte y de noche (pasadas tres semanas, cuando sea)
        x, y, alt = self.donde(t)
        tarde = (t - self.e["instalado"]) / 86400 - self.p["dias"] > 21
        if not tarde and (not celeste.visible(self.c, x, y, alt - 12) or getattr(self.c, "sol_alt", -90) > -8):
            return False
        if nivel > 0.5 or time.localtime(t).tm_hour >= self.p["hora_si_no_miras"]:
            self.e["anyo"]["exploto"] = t
            self.guardar()
            return True
        return False

    def sprites(self, t):
        import celeste
        c, k = self.c, self.c.k
        x, y, alt = self.donde(t)
        R = self.p["radio_resto"] * k * 2
        if not celeste.visible(c, x, y, alt + 1.0, margen=R):  # (K6.4) gira con el cielo: a veces, bajo el horizonte
            return []
        fase, v = self.fase(t)
        b = self.p["brillo"] * ss(-0.5, 6.0, alt)  # (al salir y al ponerse, más apagada: más aire)
        out = []
        if fase in ("viva", "lista"):
            f = min(1.0, max(0.0, v)) if fase == "viva" else 1.0  # si el reloj retrocede, nunca por debajo de 0
            col = mezcla_paradas(g.EVOLUCION, f**1.1)
            pul = 1.0
            if f > 0.97:  # sus últimos días: inquieta
                pul = 1 + 0.18 * ss(0.97, 1.0, f) * math.sin(TAU * (t % 9.0) / 9.0) * math.sin(TAU * (t % 3.7) / 3.7)
            out += [punto(c, x, y, (0.7 + 1.0 * f**1.5) * k * pul, (b + 0.18 * f) * pul, col),
                    punto(c, x, y, (3 + 6 * f) * k * pul, (0.03 + 0.05 * f) * pul, col)]
        elif fase == "explota":
            out += self.explosion(x, y, v)
        else:
            out.append(self.resto(x, y, 1.0, 1.0, v))
        return limpiar(out)

    def resto(self, x, y, escala, opacidad, anyos=0.0):
        k = self.c.k
        R = self.p["radio_resto"] * k * (1 + 0.04 * min(anyos, 5))  # se sigue abriendo, muy despacio
        if self._resto is None:
            n = int(2 * 1.3 * self.p["radio_resto"] * k)
            self._resto = rgba(nebulosa(n, 365) * F32(0.05), np.zeros((n, n), F32))
        n = self._resto.shape[0]
        esc = escala * (2 * 1.3 * R) / n
        return Sprite(x - n * esc / 2, y - n * esc / 2, self._resto, escala=esc, opacidad=opacidad)

    def explosion(self, x, y, te):
        c, k = self.c, self.c.k
        out = []
        col = mezcla_paradas(g.EVOLUCION, 1.0)
        if te < 2.2:  # colapso
            s = ss(0.0, 2.0, te)
            out.append(punto(c, x, y, 2.4 * k * (1 - 0.7 * s), self.p["brillo"] * 1.5 * (1 - 0.6 * s), col))
        S = ss(2.0, 2.4, te) * (0.8 * math.exp(-max(0.0, te - 2.4) / 2.0) + 0.2 * math.exp(-max(0.0, te - 2.4) / 12))
        if S > 0.005:
            blanco = (0.9, 0.93, 1.0)
            out += [punto(c, x, y, 2.0 * k, 0.9 * S, blanco), punto(c, x, y, 16 * k, 0.25 * S, blanco),
                    punto(c, x, y, 80 * k, 0.05 * S, blanco, tapar=False)]
            r = int(70 * k)
            capa = np.zeros((2 * r, 2 * r, 3), F32)
            largos = [L * k * math.sqrt(S) for L in (26, 18, 23, 15)]
            g.picos(capa, r, r, largos, 0.25 * S, blanco, 0.3, 1.1 * k)
            out.append(Sprite(x - r, y - r, rgba(capa, np.zeros((2 * r, 2 * r), F32))))
        if te > 2.2:  # la onda se abre y se queda
            crece = 1 - math.exp(-(te - 2.2) / 7)
            brillo = 1 + 1.6 * math.exp(-max(0.0, te - 3) / 9)
            out.append(self.resto(x, y, max(0.05, crece), min(1.0, brillo * ss(2.2, 3.5, te)) if brillo <= 1 else 1.0))
            if brillo > 1:  # al principio, más brillante que lo que quedará
                extra = self.resto(x, y, max(0.05, crece), min(1.0, brillo - 1))
                out.append(extra)
        return out
