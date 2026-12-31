"""
El tiempo real del lugar en la escena (bloque 4): lluvia, tormenta con rayos (y trueno solo con el sonido activado),
nieve que cae y se acumula, niebla y calima según la visibilidad, escarcha con frío y calima cálida con calor, y hojas
que arranca el viento. Todo con la luz de cada momento (de noche casi no se ve la lluvia, salvo junto a la hoguera).

Barato: la lluvia y la nieve son mosaicos ya dibujados que se deslizan (ninguna textura nueva por fotograma); la
niebla y la nieve del suelo se rehacen solo cuando cambian el tiempo o la luz. La nieve acumulada se guarda en
~/.local/state/outer-wallpaper/clima.json (sigue ahí al reiniciar y se derrite poco a poco).

Configuración en ajustes.toml, sección [tiempo] (todo opcional): nieve_bajo = 10 (°C: con precipitación y menos de
eso, nieva), trueno = true (además hace falta el sonido activado), niebla = true, escarcha = true, calor = 32 (°C).
"""

import functools
import json
import math
import os
import threading
import time
from pathlib import Path

import numpy as np

import cielo as cl
import cielofisico as cf
import escena
import generate as g
import gl
import gpu
from generate import F32, TAU, ss

ESTADO = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state")) / "outer-wallpaper"
GUARDADO = ESTADO / "clima.json"
import rutas  # noqa: E402

TORMENTA = (95, 96, 99)
NIEVE_COD = (71, 73, 75, 77, 85, 86)
NIEBLA_COD = (45, 48)
GRANIZO_COD = {96: 0.6, 99: 1.0}  # (L4) tormenta con granizo
FRANJAS = 6  # la lluvia y la nieve se pintan en trozos: que el compositor no tenga que esperar (gl.dibujar)


def _rgba_cairo(surf, w, h):
    surf.flush()
    px = np.ndarray((h, surf.get_stride() // 4, 4), np.uint8, surf.get_data())[:, :w].astype(F32) / 255
    return np.concatenate([px[..., [2, 1, 0]], px[..., 3:4]], -1)  # premultiplicado


def tesela_lluvia(tam, n, largo, inclinacion, grosor, semilla):
    """Un mosaico (se repite sin costuras) de trazos de lluvia inclinados: luz sumada (alfa 0) para que se vean como
    reflejos, nunca como rayas oscuras."""
    import cairo
    rng = np.random.default_rng([g.SEMILLA, semilla])
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, tam, tam)
    ctx = cairo.Context(surf)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    dx, dy = math.sin(inclinacion), math.cos(inclinacion)
    for _ in range(n):
        x, y = rng.uniform(0, tam), rng.uniform(0, tam)
        L = largo * rng.uniform(0.6, 1.3)
        a = rng.uniform(0.35, 1.0)
        for ox in (-tam, 0, tam):  # sin costuras
            for oy in (-tam, 0, tam):
                gr = cairo.LinearGradient(x + ox, y + oy, x + ox + dx * L, y + oy + dy * L)
                gr.add_color_stop_rgba(0, 1, 1, 1, 0)
                gr.add_color_stop_rgba(1, 1, 1, 1, a)
                ctx.set_source(gr)
                ctx.set_line_width(grosor)
                ctx.move_to(x + ox, y + oy)
                ctx.line_to(x + ox + dx * L, y + oy + dy * L)
                ctx.stroke()
    arr = _rgba_cairo(surf, tam, tam)
    return np.concatenate([arr[..., :3], np.zeros(arr.shape[:2] + (1,), F32)], -1)


class Lluvia:
    """Dos capas de lluvia (lejos, fina y lenta; cerca, más gruesa y rápida) inclinadas por el viento."""

    # Cantidad y longitud respecto al dibujo original. El ajuste anterior era .93 en ambas.
    FUERTE = (.93 * .90, .93 * .95)

    def __init__(self, c):
        self.c = c
        self.teselas = {}

    def _tesela(self, capa, incl, suavidad, factor):
        clave = (capa, round(incl / math.radians(5)), suavidad, factor)
        if clave not in self.teselas:
            cantidad, largo = factor
            k = self.c.k
            tam = int(360 * k)
            if capa == 0:
                arr = tesela_lluvia(tam, round(120 * cantidad), (16 - 6 * suavidad) * k * largo, incl, 0.8 * k, 70)
            else:
                arr = tesela_lluvia(tam, round(46 * cantidad), (30 - 7 * suavidad) * k * largo, incl, 1.3 * k, 71)
            if len(self.teselas) > 8:
                self.teselas.clear()
            self.teselas[clave] = arr
        return self.teselas[clave]

    def sprites(self, t, fuerza, viento_ms, luz, mojado=0.0, fuego=0.0, destello=0.0, vista=None, detalle=False,
                suavidad=1.):
        """fuerza 0…1 (llovizna … chaparrón); viento_ms hacia la derecha; luz: brillo con el que se ve (0…1); mojado:
        el suelo (para las ondas de los charcos); fuego: la hoguera (de noche, 1); destello: el del rayo."""
        if fuerza < 0.02 or luz < 0.01:
            return []
        c, k = self.c, self.c.k
        incl = math.atan2(viento_ms, 7.0)  # cae a ~7 m/s: el viento la tumba
        # 0 conserva el trazo largo, 1 usa la gota corta. Las ondas se controlan aparte.
        if not detalle:
            suavidad = 0.
        # Solo en lluvia fuerte, reducir la cantidad y la longitud sin tocar las salpicaduras.
        factor = self.FUERTE if detalle and suavidad == 0. else (1., 1.)
        if gpu.activa("lluvia"):
            try:
                return cl.limpiar([self._pintar_gpu(t, fuerza, incl, luz, mojado, fuego, destello, vista, detalle, suavidad, factor)])
            except Exception as e:  # noqa: BLE001 (el plan B: los mosaicos de numpy)
                gpu.caer("lluvia", e)
        out = []
        for capa, (vel, op) in enumerate(((520, 0.55), (900, 0.85))):
            if capa == 1 and fuerza < 0.3:
                continue  # la llovizna, solo la capa fina
            arr = self._tesela(capa, incl, suavidad, factor)
            tam = arr.shape[0]
            dy = (t * vel * k) % tam
            dx = (dy * math.tan(incl)) % tam
            o = min(1.0, op * fuerza * luz * 1.4)
            out.append(cl.Mosaico(dx, dy, arr, opacidad=o))  # GTK la repite por toda la pantalla
        return out

    def _pintar_gpu(self, t, fuerza, incl, luz, mojado, fuego, destello, vista, detalle, suavidad, factor):
        G = gpu.obtener()
        c = self.c
        fondo = fondo_en_gpu(G, c)
        if fondo is None:
            return None
        lz, vis = lienzo_vista(G, "lluvia", self, c, vista)
        prog = G.programa("lluvia")
        col = np.array((0.62, 0.66, 0.86), F32) * F32(0.45 + 0.55 * luz)  # lavanda; de noche, apenas

        def poner(p):
            p.tex("fondo", 0, fondo)
            p.u("detalle", float(detalle))
            p.u("suavidad", float(suavidad))
            p.u("factor_gotas", *factor)
            for n_, v in (("t", t % 3600.0), ("fuerza", fuerza), ("incl", incl), ("k", float(c.k)),
                          ("brillo", min(1.0, 0.35 + 0.9 * luz)), ("destello", destello), ("mojado", mojado)):
                p.u(n_, float(v))
            p.u("col", *map(float, col))
            p.u("fuego", float(c.fx), float(c.fy) - 30 * float(c.k), 170 * float(c.k), 0.55 * float(fuego))
            p.u("tam", float(c.W), float(c.H))
            p.u("vista", *vis)

        return sprite_vista(lz, vis, lz.pintar(prog, poner, None, franjas=FRANJAS))


def lienzo_vista(G, nombre, quien, c, vista):
    """(lienzo, (x, y, zoom)) de lo que cae: la escena entera o, en la panorámica física, solo lo que ve un monitor, a su
    resolución (vista: (x, y, zoom, ancho, alto)). Entera son 5068 × 1709 px para enseñar dos de 1920 × 1080."""
    if vista is None:
        return G.lienzo((nombre, id(quien)), int(c.W), int(c.H)), (0.0, 0.0, 1.0)
    x, y, z, w, h = vista
    return G.lienzo((nombre, id(quien), vista), int(w), int(h)), (float(x), float(y), float(z))


def sprite_vista(lz, vis, tex):
    spr = gpu.SpriteGL(vis[0], vis[1], lz, tex)
    spr.escala = vis[2]
    return spr


def fondo_clima(c):
    """Para los shaders de la lluvia y la nieve, a 1/2: dónde se ve el cielo, dónde hay suelo (y a qué distancia) y la
    hondura de los charcos."""
    vis = cf._plano2d(c.visible)
    H, W = vis.shape
    h2, w2 = H // 2, W // 2
    leer = c.mapa if hasattr(c, "mapa") else (lambda n: getattr(c, n, None))  # (sin dejarlos en la RAM)
    rel, su = leer("dia_relieve"), leer("dia_suelo")
    y0 = int(c.y0)
    m = cf.charcos_de(c) if rel is not None and su is not None else None
    out = np.zeros((h2, w2, 4), np.float16)
    media = lambda a: a[:, : w2 * 2].reshape(len(a) // 2, 2, w2, 2).mean((1, 3))  # noqa: E731
    for a in range(0, h2 * 2, 128):  # (R4: por franjas, sin los cuatro mapas enteros en float32)
        b = min(h2 * 2, a + 128)
        out[a // 2 : b // 2, :, 0] = media(np.asarray(vis[a:b], F32))
        if b <= y0 or rel is None or su is None:
            continue
        ya = max(a, y0)
        tr = slice(ya - y0, b - y0)
        suelo, ch = np.zeros((b - a, W), F32), np.zeros((b - a, W), F32)
        es = (np.asarray(su[tr], F32) @ np.array((0.2126, 0.7152, 0.0722), F32)) > 0.01
        suelo[ya - a :] = np.where(es, 0.05 + np.clip(np.asarray(rel[tr, :, 3], F32), 0, 1.2), 0)
        out[a // 2 : b // 2, :, 1] = media(suelo)
        if m is not None:
            ch[ya - a :] = m[tr]
            out[a // 2 : b // 2, :, 2] = media(ch)
    return out


def fondo_en_gpu(G, c):
    """fondo_clima en la GPU. La primera vez que llueve o nieva se calcula en otro hilo (R4: ~0,5 s que antes paraban el
    dibujo) y, mientras, None: la lluvia empieza medio segundo después."""
    clave = ("clima_fondo", id(c))
    if clave in G.fijas or not cf.EN_HILO:
        return G.fija(clave, lambda: fondo_clima(c))
    p = c.__dict__.get("_fondo_clima")
    if p is None:
        p = c.__dict__["_fondo_clima"] = {}

        def hacer():
            try:
                p["arr"] = fondo_clima(c)
            except Exception as e:  # noqa: BLE001 (lo dice quien lo espera, y la lluvia pasa a numpy)
                p["fallo"] = e
        threading.Thread(target=hacer, daemon=True).start()
    if "fallo" in p:
        raise p["fallo"]
    if "arr" not in p:
        return None
    del c.__dict__["_fondo_clima"]
    return G.fija(clave, lambda: p["arr"])


class Copos:
    """La nieve que cae: dos capas de mosaico que se deslizan, con el viento."""

    def __init__(self, c):
        self.c = c
        self.tam = int(420 * c.k)

    @functools.cached_property
    def capas(self):
        """Los mosaicos de numpy, al usarlos (con la GPU no hacen falta)."""
        k = self.c.k
        rng = np.random.default_rng([g.SEMILLA, 89])
        capas = []
        for n, tam, b, vel in ((110, 0.8, 0.5, 26), (50, 1.4, 0.7, 44)):
            capa = np.zeros((self.tam, self.tam, 3), F32)
            for _ in range(n):
                x, y = rng.uniform(0, self.tam), rng.uniform(0, self.tam)
                for ox in (-self.tam, 0, self.tam):
                    for oy in (-self.tam, 0, self.tam):
                        g.gauss(capa, x + ox, y + oy, tam * k * rng.uniform(0.8, 1.3), b * rng.uniform(0.6, 1.0), (0.94, 0.96, 1.0), corte=3)
            a = np.clip(capa.max(axis=2) * 0.7, 0, 1)
            capas.append((cl.rgba(capa, a.astype(F32)), vel * k))
        return capas

    def sprites(self, t, fuerza, viento_ms, luz, fuego=0.0, vista=None):
        if fuerza < 0.02:
            return []
        if gpu.activa("lluvia"):  # (la misma pieza que la lluvia: lo que cae)
            try:
                return cl.limpiar([self._pintar_gpu(t, fuerza, viento_ms, luz, fuego, vista)])
            except Exception as e:  # noqa: BLE001 (el plan B: los mosaicos)
                gpu.caer("lluvia", e)
        out = []
        for i_, (arr, vel) in enumerate(self.capas):
            if i_ == 1 and fuerza < 0.3:
                continue
            dy = (t * vel) % self.tam
            dx = (math.sin(t * 0.07 + i_) * 30 + t * vel * (0.1 + viento_ms * 0.12)) % self.tam
            o = min(1.0, fuerza * (0.35 + 0.65 * luz))
            out.append(cl.Mosaico(dx, dy, arr, opacidad=o))
        return out


    def _pintar_gpu(self, t, fuerza, viento_ms, luz, fuego, vista=None):
        """4 capas con vaivén y remolinos (shaders/nieve.frag)."""
        G = gpu.obtener()
        c = self.c
        fondo = fondo_en_gpu(G, c)
        if fondo is None:
            return None
        lz, vis = lienzo_vista(G, "nieve", self, c, vista)
        prog = G.programa("nieve")
        racha = max(0.0, math.sin(TAU * t / 47.0)) ** 6  # de vez en cuando, un remolino (~cada 47 s, unos segundos)

        def poner(p):
            p.tex("fondo", 0, fondo)
            for n_, v in (("t", t % 3600.0), ("fuerza", fuerza), ("viento", viento_ms), ("k", float(c.k)),
                          ("brillo", min(1.0, 0.45 + 0.7 * luz)), ("remolino", racha)):
                p.u(n_, float(v))
            p.u("col", 0.93, 0.95, 1.0)
            p.u("fuego", float(c.fx), float(c.fy) - 30 * float(c.k), 200 * float(c.k), 0.5 * float(fuego))
            p.u("tam", float(c.W), float(c.H))
            p.u("vista", *vis)

        return sprite_vista(lz, vis, lz.pintar(prog, poner, None, franjas=FRANJAS))


class Rayos:
    """Tormenta: un rayo cada pocos segundos (ramificado, de la base de las nubes a las lomas), el cielo que se enciende
    y, si el sonido está activado, el trueno al cabo de lo que tarda en llegar (más lejos, más tarde y más sordo)."""

    def __init__(self, c):
        self.c = c
        self.rng = np.random.default_rng()
        self.siguiente = None
        self.actual = None  # dict(t0, spr, i, pulsos, x0, y0, xs, fin): el rayo de ahora
        self.truenos = []  # (cuando, volumen)
        self.fogonazo = None
        self.proc = None
        self.hacer_luz = None  # (mundo.py) xs, mojado → lo que ilumina en el suelo (cielofisico.LuzDia.luz_punto) o None
        self.listo = None  # el rayo siguiente, ya dibujado, con su luz del suelo haciéndose en otro hilo (sin tirones)

    def _rayo(self):
        import cairo
        c, k, rng = self.c, self.c.k, self.rng
        x0 = rng.uniform(0.08, 0.92) * c.W
        y0 = c.en_y(rng.uniform(0.12, 0.3))
        xs = x0 + rng.normal(0, 60 * k)
        yf = float(c.cupula[int(min(max(xs, 0), c.W - 1))]) - 2 * k
        pts = [(x0, y0)]
        n = 24
        for i in range(1, n + 1):  # quebrado: tramos cortos con giros bruscos
            f = i / n
            pts.append((x0 + (xs - x0) * f + rng.normal(0, 14 * k), y0 + (yf - y0) * f))
        ramas = []
        for _ in range(int(rng.integers(2, 5))):
            i = int(rng.integers(3, n - 6))
            bx, by = pts[i]
            r = [(bx, by)]
            ang = rng.uniform(0.4, 1.0) * rng.choice([-1, 1])
            for j in range(int(rng.integers(4, 9))):
                bx += math.sin(ang) * 14 * k + rng.normal(0, 6 * k)
                by += math.cos(ang) * 16 * k
                r.append((bx, by))
            ramas.append(r)
        xmin = int(min(p[0] for p in pts + sum(ramas, [])) - 30 * k)
        xmax = int(max(p[0] for p in pts + sum(ramas, [])) + 30 * k)
        ymin, ymax = int(y0 - 30 * k), int(yf + 4 * k)
        w, h = xmax - xmin, ymax - ymin
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
        ctx = cairo.Context(surf)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        for ancho, a in ((10 * k, 0.08), (4.5 * k, 0.25), (1.6 * k, 1.0)):  # halo, resplandor y núcleo
            ctx.set_source_rgba(0.85, 0.85, 1.0, a)
            ctx.set_line_width(ancho)
            for linea, peso in [(pts, 1.0)] + [(r, 0.6) for r in ramas]:
                ctx.set_line_width(ancho * peso)
                ctx.move_to(*(np.array(linea[0]) - (xmin, ymin)))
                for p in linea[1:]:
                    ctx.line_to(*(np.array(p) - (xmin, ymin)))
                ctx.stroke()
        arr = _rgba_cairo(surf, w, h)
        arr = np.concatenate([arr[..., :3], np.zeros(arr.shape[:2] + (1,), F32)], -1)  # luz sumada
        vis = np.zeros((h, w), F32)  # detrás de la loma, la valla y los árboles (cae tras la cresta)
        ya, yb, xa, xb = max(0, ymin), min(c.H, ymax), max(0, xmin), min(c.W, xmax)
        if ya < yb and xa < xb:
            vis[ya - ymin : yb - ymin, xa - xmin : xb - xmin] = np.asarray(c.visible[ya:yb, xa:xb], F32)
        arr[..., :3] *= vis[..., None]
        return cl.Sprite(xmin, ymin, arr), (x0, y0, xs)

    def _fogonazo(self):
        """El cielo entero que se enciende (sobre todo cerca del horizonte y entre las nubes)."""
        if self.fogonazo is None:
            c, q = self.c, 8
            h, w = c.H // q + 1, c.W // q + 1
            y = (np.arange(h, dtype=F32) + 0.5) * q
            v = cl.visible_en(c, *np.ix_(np.clip(y.astype(int), 0, c.H - 1), np.clip(((np.arange(w) + 0.5) * q).astype(int), 0, c.W - 1)))
            perfil = float(np.median(c.perfil))
            perf = (0.45 + 0.55 * np.exp(-np.clip(perfil - y, 0, None) / (0.35 * c.Hr)))[:, None]
            rgb = (v * perf)[..., None] * np.array((0.78, 0.8, 1.0), F32)
            self.fogonazo = cl.rgba(rgb.astype(F32), np.zeros(rgb.shape[:2], F32))
        return self.fogonazo

    def actualizar(self, t, activa, sonido, volumen, mojado=0.0):
        if not activa:
            self.siguiente = self.listo = None
            return
        if self.siguiente is None:
            self.siguiente = t + self.rng.uniform(2, 10)
        if t >= self.siguiente:
            self.siguiente = t + self.rng.exponential(22) + 4
            dist_km = self.rng.uniform(1, 12)
            self.forzar(t, float(np.clip(1.4 - dist_km / 10, 0.3, 1.0)), preparado=True)
            if sonido:
                self.truenos.append((t + dist_km * 1000 / 343, min(1.0, 1.6 - dist_km / 10), dist_km))
        if self.listo is None:  # el siguiente, desde ya (la luz del suelo tarda ~0,4 s: en otro hilo)
            self._preparar(mojado)
        while self.truenos and t >= self.truenos[0][0]:
            _, vol, dist_km = self.truenos.pop(0)
            self._tronar(vol, dist_km)

    def _preparar(self, mojado):
        spr, geo = self._rayo()
        d = self.listo = dict(spr=spr, geo=geo, suelo=None, hilo=None)
        if self.hacer_luz is not None:
            def hacer():
                d["suelo"] = self._luz_suelo(geo[2], mojado)
            d["hilo"] = threading.Thread(target=hacer, daemon=True)
            d["hilo"].start()

    def _luz_suelo(self, xs, mojado):
        """El sprite de lo que ilumina el rayo en el suelo (a plena intensidad), o False."""
        try:
            rgb = self.hacer_luz(xs, mojado)
        except Exception as e:  # noqa: BLE001 (sin luz en el suelo, como antes; nunca tumbar la capa)
            print(f"rayo: luz del suelo: {type(e).__name__}: {e}", flush=True)
            return False
        if rgb is None:
            return False
        q = int(round(self.c.W / max(1, rgb.shape[1])))
        col = np.array((0.8, 0.82, 1.0), F32)
        return cl.Sprite(0, self.c.y0, cl.rgba(rgb * col, np.zeros(rgb.shape[:2], F32)), escala=q)

    def forzar(self, t, i=1.0, pulsos=None, preparado=False):
        """Un rayo que empieza en t (también para las pruebas y el menú). pulsos: ((s, fuerza)…) o al azar: 2–4 destellos
        en ~0,6 s, el primero el más fuerte, y vuelta suave a la oscuridad en ~1,5 s. preparado: el que ya estaba
        dibujado (self.listo), si lo hay."""
        listo = self.listo if preparado else None
        if listo is not None:
            self.listo = None
            spr, (x0, y0, xs) = listo["spr"], listo["geo"]
        else:
            spr, (x0, y0, xs) = self._rayo()
        if pulsos is None:
            n = int(self.rng.integers(2, 5))
            ts = np.sort(np.concatenate([[0.0], self.rng.uniform(0.08, 0.6, n - 1)]))
            amp = np.concatenate([[1.0], self.rng.uniform(0.45, 0.95, n - 1)])
            pulsos = tuple((float(a), float(b)) for a, b in zip(ts, amp))
        self.actual = dict(t0=t, spr=spr, i=float(i), pulsos=tuple(pulsos), x0=x0, y0=y0, xs=xs,
                           fin=max(p[0] for p in pulsos) + 1.6, suelo=None, preparado=listo)

    def _tronar(self, vol, dist_km=5.0):
        """El trueno real (recursos/sonido/trueno_*.ogg, K5) por la mezcla de ambiente.py: cuanto más lejos, más sordo
        (el volumen general lo pone la mezcla)."""
        try:
            import ambiente
            ambiente.mezcla().soltar("trueno", float(vol), sordo=float(np.clip((dist_km - 1) / 11, 0, 1)) * 0.8)
        except Exception as e:  # noqa: BLE001
            print(f"trueno: {type(e).__name__}: {e}", flush=True)

    def _pulsos(self, e):
        """(los destellos, el resplandor que queda) a los e s del rayo: los destellos, cortos; lo que queda, de
        cada destello, que se apaga suave (~1,5 s tras el último)."""
        a = self.actual
        p = sum(math.exp(-((e - t0) / 0.055) ** 2) * m for t0, m in a["pulsos"])
        r = sum(m * 0.22 * math.exp(-(e - t0) / 0.45) for t0, m in a["pulsos"] if e > t0)
        return min(1.0, p) * a["i"], min(0.35, r) * a["i"]

    def destello(self, t):
        """0…1: cómo de encendido está el cielo ahora (de 2 a 4 destellos y vuelta suave a la oscuridad)."""
        if self.actual is None:
            return 0.0
        e = t - self.actual["t0"]
        if e > self.actual["fin"]:
            self.actual = None
            return 0.0
        p, r = self._pulsos(e)
        return float(min(1.0, p + r))

    def info(self, t):
        """(x arriba, y arriba, x abajo, cuánto) del rayo de ahora (las nubes se encienden alrededor) o None."""
        f = self.destello(t)
        if f < 0.02:
            return None
        a = self.actual
        return a["x0"], a["y0"], a["xs"], f

    def sprites(self, t, mojado=0.0, luz=0.0):
        """luz: la de la escena (0 de noche … 1 de día): de día, el rayo apenas ilumina el suelo."""
        f = self.destello(t)
        if f < 0.02:
            return []
        a = self.actual
        p, _ = self._pulsos(t - a["t0"])
        a["spr"].opacidad = min(1.0, p * 1.3)  # el canal, solo en los destellos
        out = [cl.Sprite(0, 0, self._fogonazo(), escala=8, opacidad=min(1.0, 0.28 * f))]
        if p > 0.02:
            out.append(a["spr"])
        if a["suelo"] is None and self.hacer_luz is not None:  # lo que ilumina en el suelo (una vez por rayo)
            pre = a["preparado"]
            if pre is None:  # (uno forzado: las pruebas, el menú) ahora mismo
                a["suelo"] = self._luz_suelo(a["xs"], mojado)
            elif pre["hilo"] is None or not pre["hilo"].is_alive():  # (si aún se hace, sin luz en el suelo un momento)
                a["suelo"] = pre["suelo"] if pre["suelo"] is not None else False
        if a["suelo"]:
            a["suelo"].opacidad = min(1.0, 0.8 * f * (1 - 0.75 * luz))
            out.append(a["suelo"])
        return out



class Granizo:
    """(L4) El granizo que cae y rebota (shaders/granizo.frag). Sin GPU, los mosaicos de la nieve, mucho más deprisa."""

    def __init__(self, c, copos):
        self.c, self.copos = c, copos

    def sprites(self, t, fuerza, viento_ms, luz, fuego=0.0, vista=None):
        if fuerza < 0.02:
            return []
        if gpu.activa("lluvia"):
            try:
                return cl.limpiar([self._pintar_gpu(t, fuerza, viento_ms, luz, fuego, vista)])
            except Exception as e:  # noqa: BLE001 (el plan B)
                gpu.caer("lluvia", e)
        c, out = self.copos, []
        for arr, vel in c.capas:
            out.append(cl.Mosaico((t * vel * viento_ms * 0.3) % c.tam, (t * vel * 14) % c.tam, arr, opacidad=min(1.0, fuerza * (0.4 + 0.6 * luz))))
        return out

    def _pintar_gpu(self, t, fuerza, viento_ms, luz, fuego, vista):
        G, c = gpu.obtener(), self.c
        fondo = fondo_en_gpu(G, c)
        if fondo is None:
            return None
        lz, vis = lienzo_vista(G, "granizo", self, c, vista)

        def poner(p):
            p.tex("fondo", 0, fondo)
            for n_, v in (("t", t % 3600.0), ("fuerza", fuerza), ("viento", viento_ms), ("k", float(c.k)),
                          ("brillo", min(1.0, 0.30 + 0.75 * luz))):
                p.u(n_, float(v))
            p.u("fuego", float(c.fx), float(c.fy) - 30 * float(c.k), 200 * float(c.k), 0.5 * float(fuego))
            p.u("tam", float(c.W), float(c.H))
            p.u("vista", *vis)

        return sprite_vista(lz, vis, lz.pintar(G.programa("granizo"), poner, None))


class Polvo:
    """(L4) El polvo del Sáhara: un velo ocre delante del cielo y lo lejano (shaders/polvo.frag, a 1/2; sin GPU, a 1/6)."""
    OCRE = np.array((0.88, 0.60, 0.31), F32)
    CLARO = np.array((0.86, 0.72, 0.52), F32)

    def __init__(self, c):
        self.c = c
        self.cache = None

    def _ruido(self):
        """128 × 128, sin costuras: sumas de ondas enteras al azar."""
        rng = np.random.default_rng([g.SEMILLA, 204])
        y, x = np.mgrid[0:128, 0:128].astype(F32) * F32(TAU / 128)
        z = np.zeros((128, 128), F32)
        for _ in range(40):
            a, b = int(rng.integers(-7, 8)), int(rng.integers(-7, 8))
            z += np.sin(a * x + b * y + rng.uniform(0, TAU)).astype(F32) / (1 + math.hypot(a, b))
        return ((z - z.min()) / (z.max() - z.min())).astype(F32)

    def sprites(self, t, densa, luz, horizonte, viento_ms, sol=None):
        """luz: 0…1 (la de la escena); horizonte: el color del cielo ahí; sol: (x, y, cuánto) o None."""
        if densa < 0.02:
            self.cache = None
            return []
        # con poco, lechoso y claro; con mucho, ocre (y casi opaco siempre: el azul de debajo lo volvía morado)
        ocre = self.CLARO + (self.OCRE - self.CLARO) * F32(ss(0.6, 1.0, densa))
        densa = float(densa) ** 0.5
        h = np.asarray(horizonte, F32)
        tono = 0.6 + 0.4 * h / max(1e-3, float(h.max())) if float(h.max()) > 0.02 else np.ones(3, F32)
        base = np.round(ocre * tono * F32(0.05 + 0.95 * min(1.0, luz) ** 0.75), 3)
        sol = (0.0, 0.0, 0.0) if sol is None else (round(float(sol[0])), round(float(sol[1])), round(float(sol[2]), 2))
        # los bancos, muy despacio: un paso cada 2 s, menos de un píxel
        desliz = round(int(t / 2) * 2 * (0.4 + abs(viento_ms) * 0.12) * (-1 if viento_ms >= 0 else 1) / 1500, 5) % 1.0
        if gpu.activa("clima"):
            try:
                self.cache = None
                return [self._pintar_gpu(densa, base, sol, desliz)]
            except Exception as e:  # noqa: BLE001 (el plan B: numpy)
                gpu.caer("clima", e)
        clave = (round(densa, 2), tuple(map(float, base)), sol)
        if self.cache is None or self.cache[0] != clave:
            c, q = self.c, 6
            vis = cl.visible_media(c, q)
            H, W = vis.shape
            y, x = (np.arange(H, dtype=F32)[:, None] + 0.5) * q, (np.arange(W, dtype=F32) + 0.5) * q
            loma = np.asarray(c.perfil, F32)[np.clip(x.astype(int), 0, c.W - 1)][None]
            cielo = 0.80 + 0.13 * np.exp(-np.clip(loma - y, 0, None) / (0.33 * c.Hr))
            tierra = np.where(y < loma, 0.52, 0.17 + 0.22 * np.exp(-np.clip(y - loma, 0, None) / (70 * c.k)))
            al = np.clip(densa * (tierra * (1 - vis) + cielo * vis), 0, 0.94).astype(F32)
            d = np.hypot(x[None] - sol[0], y - sol[1]) / c.k
            brillo = 1 + sol[2] * vis * (0.32 * np.exp(-d * d / 90000) + 0.25 * np.exp(-d / 60))
            al = al * (1 - 0.45 * sol[2] * vis * np.clip((26 - d) / 10, 0, 1)).astype(F32)
            self.cache = (clave, cl.Sprite(0, 0, cl.rgba((base * (al * brillo)[..., None]).astype(F32), al), escala=q))
        return [self.cache[1]]

    def _pintar_gpu(self, densa, base, sol, desliz):
        G, c = gpu.obtener(), self.c
        vis = G.visible_fondo(c)
        perfil = G.fija(("perfil", id(c)), lambda: np.asarray(c.perfil, F32)[None, :], filtro=gl.NEAREST)
        ruido = G.fija(("polvo_ruido", 0), lambda: self._ruido().astype(np.float16), envolver=gl.REPEAT)
        lz = G.lienzo(("polvo", id(self)), c.W // 2, c.H // 2)
        clave = (round(densa, 3), tuple(map(float, base)), sol, desliz)

        def poner(p):
            p.tex("visible", 0, vis)
            p.tex("perfil", 1, perfil)
            p.tex("ruido", 2, ruido)
            for n_, v in (("densa", densa), ("desliz", desliz), ("Hr", c.Hr), ("k", c.k), ("esc", 2.0)):
                p.u(n_, float(v))
            p.u("base", *map(float, base))
            p.u("sol", *map(float, sol))
            p.u("tam", float(c.W), float(c.H))

        spr = gpu.SpriteGL(0, 0, lz, lz.pintar(G.programa("polvo"), poner, clave))
        spr.escala = 2
        return spr


class Manto:
    """Lo que se posa en el suelo: la nieve acumulada (más gruesa en lo alto de las cosas) o la escarcha (un velo
    blanco azulado con brillos). Una textura que se rehace solo cuando cambia (cada pocos minutos).

    La nieve (fase E, docs/estilo.md §2): en sombra toma el color del cielo (lavanda-azul, nunca gris), más clara en la
    cresta y más oscura y azul abajo (el mapa de profundidad de cielo.npz, `dia_relieve`); con el Sol bajo, la cresta y
    las caras que lo miran, melocotón (y más bajo él); de noche, la hoguera la calienta en un radio; destellos sueltos."""
    LAVANDA = np.array((0.60, 0.60, 1.0), F32)  # la nieve en sombra (luz del cielo), antes de la luz de la escena
    ABAJO = np.array((0.50, 0.55, 1.0), F32)  # abajo, más azul
    BLANCO = np.array((0.93, 0.95, 1.0), F32)  # con el Sol alto
    NEUTRO = np.array((0.84, 0.86, 0.95), F32)  # con el cielo gris (cubierto): casi blanca
    FUEGO = np.array((1.0, 0.55, 0.25), F32)

    SOLTAR = 900.0  # s sin nieve ni escarcha: se suelta de la memoria (~60 MB en la panorámica física)

    def __init__(self, c):
        """Lo que no cambia (máscaras, parches, profundidad) se prepara la primera vez que nieva o hiela (en otro hilo,
        con los mapas leídos del archivo sin quedárselos) y se suelta al rato sin nieve: casi nunca hace falta."""
        self.c = c
        self.ok, self.listo, self.cache, self._cubre = True, False, None, None
        self.t_uso = 0.0
        self._prep = None

    def _preparar(self):
        c = self.c
        mapa = c.mapa if hasattr(type(c), "mapa") else (lambda n: getattr(c, n, None))  # noqa: E731
        suelo = mapa("dia_suelo")
        tapa = mapa("dia_tapa")
        if suelo is None:
            self.ok = False
            return
        y0 = int(c.y0)
        s = np.asarray(suelo, F32).max(axis=2) > 0.01  # el suelo a la vista
        # las colinas lejanas también se cubren, pero la nieve deja ver su bruma (lo lejos que están)
        lj = mapa("dia_lejos")
        velo = np.ones(s.shape, F32)
        if lj is not None and np.shape(lj)[:2] == s.shape:
            lj = np.asarray(lj, F32)
            en = lj[..., 0] > 0.3
            velo[en] = 1 - 0.65 * lj[..., 1][en] / lj[..., 0][en]
            s = s | en
        tp = (np.asarray(tapa) > 76) if tapa is not None else np.zeros_like(s)
        arriba = np.zeros_like(tp)
        arriba[1:] = tp[:-1]
        bordes = tp & ~arriba  # lo de arriba de cada objeto: ahí se posa
        # cuánto hay por encima dentro del objeto (racha de píxeles de objeto desde su borde de arriba) y su altura sobre
        # la base: la caperuza cubre lo de arriba, más gruesa con más nieve y en lo grande (una roca grande, su tercio)
        racha = np.zeros(tp.shape, np.uint8)
        cur = np.zeros(tp.shape[1], np.int32)
        for y in range(tp.shape[0]):
            cur = (cur + 1) * tp[y]
            racha[y] = np.minimum(cur, 255)
        alt = mapa("dia_altura")
        alt_obj = np.minimum(np.asarray(alt if alt is not None else np.zeros(tp.shape), F32), 255).astype(np.uint8)
        filas = np.nonzero(s.any(axis=1) | bordes.any(axis=1))[0]
        self.ya, self.yb = int(filas.min()), int(filas.max()) + 1
        self.y0 = y0 + self.ya
        self.suelo = s[self.ya : self.yb].astype(F32)
        self.bordes = bordes[self.ya : self.yb]
        self.racha, self.alt_obj = racha[self.ya : self.yb], alt_obj[self.ya : self.yb]
        self.velo = velo[self.ya : self.yb]
        h, w = self.suelo.shape
        R = g.Ruido(55)
        yy, xx = np.mgrid[0:h, 0:w].astype(F32)
        self.manchas = np.clip(0.5 + 0.9 * R.fbm(xx / 40, yy / 14, 4), 0, 1).astype(F32)  # se cubre a parches
        rng = np.random.default_rng([g.SEMILLA, 56])
        self.brillos = (rng.random((h, w)) > 0.985).astype(F32)
        self.destellos = self.brillos * (rng.random((h, w)) > 0.7)  # los de la nieve, más sueltos
        # el borde de arriba del suelo (la línea de la loma): la nieve se ve más ahí
        primero = np.argmax(self.suelo > 0.5, axis=0)
        self.cresta = np.zeros_like(self.suelo)
        self.cresta[primero, np.arange(w)] = 1.0
        # la profundidad (0 cresta … 1 abajo) y hacia dónde mira cada punto (−1 este … +1 oeste); sin el mapa (un
        # cielo.npz de antes de la fase E), una rampa desde la línea de la loma
        rel = mapa("dia_relieve")
        if rel is not None and np.shape(rel)[:2] == np.shape(suelo)[:2]:
            rel = np.asarray(rel[self.ya : self.yb], F32)
            self.prof, self.lado = rel[..., 3].copy(), rel[..., 0].copy()
        else:
            self.prof = np.clip((yy - primero[None, :]) / (60 * c.k), 0, 1).astype(F32)
            self.lado = np.zeros_like(self.suelo)
        self.prof[self.bordes] = 0.0  # lo que se posa en los objetos, como la cresta
        # lo que no cambia, calculado una vez (rehacer el manto: ~30 ms en vez de ~350)
        pr = self.prof
        self.f1 = (1 - 0.15 * pr).astype(F32)  # la nieve se oscurece hacia abajo…
        self.f2 = (pr * self.f1).astype(F32)  # …y se vuelve más azul (el tono va lineal con la profundidad)
        self.cr15 = ((1 - pr) ** 1.5).astype(F32)  # la luz del Sol bajo, en la cresta
        self.lado = self.lado.astype(F32)
        self.dest = (self.destellos * (0.4 + 0.6 * pr)).astype(F32)  # destellos sueltos, más cerca
        xs = np.arange(w, dtype=F32) + 0.5
        self.xs = xs
        d_fuego = np.hypot(xs[None, :] - float(c.fx), (yy + self.y0 - float(c.fy)) * 2.2) / (230 * c.k)
        self.fuego_c = np.exp(-d_fuego ** 2).astype(F32)  # la hoguera, en un radio
        self._cubre = None
        # en memoria, a la mitad (float16) y las máscaras en bool: ~35 MB en la panorámica en vez de ~90
        H = np.float16
        for n in ("suelo", "manchas", "f1", "f2", "cr15", "lado", "dest", "fuego_c", "velo"):
            setattr(self, n, getattr(self, n).astype(H))
        self.brillos, self.cresta = self.brillos > 0, self.cresta > 0
        del self.prof, self.destellos
        del xx, yy, rel, d_fuego
        self.listo = True

    def _soltar(self):
        for n in ("suelo", "bordes", "racha", "alt_obj", "velo", "manchas", "brillos", "cresta", "lado", "f1", "f2",
                  "cr15", "dest", "xs", "fuego_c"):
            self.__dict__.pop(n, None)
        self.listo, self.cache, self._cubre = False, None, None

    def sprites(self, nieve, escarcha, luz_col, luz, sol=None, fuego=0.0, gris=0.0):
        """nieve: 0…1 (lo cubierta que está); escarcha: 0…1; luz_col: color de la luz del cielo; luz: brillo (0…1);
        sol: (altura, acimut, color · fuerza, lado) de cielofisico.LuzDia (None: sin Sol); fuego: 0 de día … 1 de noche;
        gris: 0…1, el día gris (cubierto con el Sol alto): la nieve en sombra, casi blanca en vez de lavanda.
        Se rehace en otro hilo (cielofisico.rehacer_aparte): mientras, se ve el de antes."""
        if not self.ok:
            return []
        if nieve < 0.02 and escarcha < 0.02:
            self.cache = None
            if self.listo and time.monotonic() - self.t_uso > self.SOLTAR:
                self._soltar()
            return []
        self.t_uso = time.monotonic()
        if not self.listo:  # la primera vez que nieva o hiela (o tras soltarlo): prepararlo, en otro hilo si se puede
            if not cf.EN_HILO:
                self._preparar()
            elif self._prep is None or not self._prep.is_alive():
                self._prep = threading.Thread(target=self._preparar_seguro, daemon=True)
                self._prep.start()
            if not self.listo:
                return []
            if not self.ok:
                return []
        h_s, az_s, col_s, lado = sol if sol is not None else (-90.0, 180.0, (0.0, 0.0, 0.0), 0.0)
        bajo = float(ss(-1.0, 2.0, h_s) * (1 - ss(8.0, 25.0, h_s)))  # el Sol bajo: la nieve se enciende melocotón
        x_sol = escena.a_pantalla(self.c, max(h_s, 0.0), az_s)[0] if bajo > 0.01 else 0.0
        q = lambda v, paso: round(round(float(v) / paso) * paso, 3)  # noqa: E731
        clave = (round(nieve, 2), round(escarcha, 2), tuple(round(float(v), 2) for v in luz_col), round(luz, 2),
                 q(bajo, 0.03), q(x_sol, 0.01 * self.c.Wr), tuple(q(v, 0.03) for v in col_s), q(lado, 0.1), q(fuego, 0.1),
                 q(gris, 0.05))
        salto = cf.gran_salto(self, h_s, az_s)
        if self.cache is None or self.cache[0] != clave:
            ant = self.cache[0] if self.cache is not None else None
            # el primero (empieza a cuajar, o se acaba de preparar) no tiene nada de antes que enseñar mal: en el otro hilo, y
            # sale unas décimas después. Aquí mismo paraba el dibujo ~220 ms
            salto = ant is not None and (salto or abs(ant[0] - clave[0]) > 0.1 or abs(ant[1] - clave[1]) > 0.1)
            args = (clave, nieve, escarcha, luz_col, luz, h_s, col_s, lado, bajo, x_sol, fuego, gris)
            cf.rehacer_aparte(self, salto, lambda: self._calcular(*args))
        return [self.cache[1]] if self.cache is not None else []

    def _preparar_seguro(self):
        try:
            self._preparar()
        except Exception as e:  # noqa: BLE001 (sin manto, pero la capa sigue)
            self.ok = False
            print(f"Manto: {type(e).__name__}: {e}", flush=True)

    def _cubierta(self, nieve):
        """Lo cubierto de nieve (0…1 por píxel): a parches, más en lo alto de los objetos y en la cresta."""
        nv = round(nieve, 2)
        if self._cubre is None or self._cubre[0] != nv:
            cubre = np.clip(self.manchas * F32(1.6) + F32(1.8 * nv - 1.0), 0, 1) * self.suelo * F32(nv ** 0.6)
            if nv > 0.02:  # caperuzas en lo alto de las cosas: más gruesas cuanto más nieve (hasta ~6 px, abultadas)
                r = max(1, int(round(2 * self.c.k)))
                b_ = self.bordes.astype(F32)
                alto = int(round((1 + 5 * nv) * self.c.k))
                for i_ in range(1, alto + 1):  # la nieve se apila por encima del borde
                    b_[:-i_] = np.maximum(b_[:-i_], self.bordes[i_:] * F32(1 - 0.5 * i_ / (alto + 1)))
                ra = self.racha.astype(F32)
                grueso = F32((1 + 4 * nv) * self.c.k) + F32(0.3 * nv) * (self.alt_obj.astype(F32) + ra)
                b_ = np.maximum(b_, ((ra > 0) & (ra <= grueso)).astype(F32))  # lo alto de cada cosa, cubierto
                gorro = cf._borrosa(b_, r) * 3.0
                cubre = np.maximum(cubre, np.clip(gorro, 0, 1) * min(1.0, nv * 2)) + self.cresta * F32(0.5 * nv)
            self._cubre = (nv, np.clip(cubre, 0, 1).astype(F32))
        return self._cubre[1]

    def nivel(self):
        """Cuánta nieve hay pintada en el suelo (0…1, en centésimas)."""
        return self._cubre[0] if self._cubre is not None and self.cache is not None else 0.0

    def cubierto(self):
        """(J1) (clave, función que da lo cubierto de nieve de cada punto de la franja de abajo, 0…1) o None si no hay:
        para la luz de los eventos y los rayos sobre ella (cielofisico.LuzDia.luz_punto)."""
        c_ = self._cubre
        if c_ is None or self.cache is None or c_[0] < 0.02:
            return None
        velo, ya = self.velo, self.y0 - int(self.c.y0)

        def mapa():
            a = np.zeros((self.c.H - int(self.c.y0), c_[1].shape[1]), F32)
            a[ya : ya + c_[1].shape[0]] = c_[1] * F32(0.92) * velo
            return a
        return c_[0], mapa

    def _calcular(self, clave, nieve, escarcha, luz_col, luz, h_s, col_s, lado, bajo, x_sol, fuego, gris):
        cubre = self._cubierta(nieve)
        col = np.asarray(luz_col, F32) / max(1e-3, float(max(luz_col))) * 0.7 + 0.3
        # en sombra toma el color del cielo: lavanda en la cresta, más azul y oscura abajo (con el cielo gris, casi
        # blanca); con el Sol alto, hacia el blanco. El tono es a + b · profundidad
        azul, alto = F32(1 - gris), F32(0.75 * ss(8.0, 35.0, h_s))
        a = self.NEUTRO + (self.LAVANDA - self.NEUTRO) * azul
        b = (self.ABAJO - self.LAVANDA) * azul
        a, b = a + (self.BLANCO - a) * alto, b * (1 - alto)
        k = col * F32(1.36 * (0.12 + 0.8 * luz))  # (1,36 = 1,25 / 0,92: el alfa del manto)
        rgb = self.f1[..., None] * (a * k) + self.f2[..., None] * (b * k)
        if bajo > 0.01:  # el Sol bajo: la cresta y lo que lo mira, cálidos; bajo el Sol, más (su resplandor)
            cs = np.asarray(col_s, F32) * F32(bajo)
            m = float(np.sign(lado)) * min(1.0, abs(lado) * 2)
            cara = np.clip(F32(0.6) + F32(0.6 * m) * self.lado, 0.2, 1.4)
            resp = np.exp(-(((self.xs - x_sol) / (0.25 * self.c.Wr)) ** 2)).astype(F32)
            cara *= F32(0.24)
            cara += F32(0.30) * resp[None, :]
            cara *= self.cr15
            rgb += cara[..., None] * cs
        if fuego > 0.05:  # de noche, la hoguera la calienta en un radio
            rgb += self.fuego_c[..., None] * (self.FUEGO * F32(0.3 * fuego))
        rgb += (self.dest * F32(0.3 * (0.3 + 0.7 * luz)))[..., None]  # destellos sueltos (más con luz)
        al = cubre * F32(0.92) * self.velo
        if escarcha > 0.02:  # la escarcha, donde no hay nieve: hielo, frío
            esc = (self.suelo * (F32(0.16) + F32(0.18) * self.manchas) * F32(escarcha) + self.brillos * self.suelo * F32(escarcha * 0.25))
            fria = self.f1[..., None] * (a * k) + self.f2[..., None] * (b * k)
            hielo = fria * F32(0.85 * 0.92) + (self.brillos * F32(0.3 * escarcha))[..., None]
            e = (esc * (1 - cubre)).astype(F32)
            al = np.clip(al + e, 0, 1)
            rgb = (rgb * (cubre * F32(0.92) * self.velo)[..., None] + hielo * e[..., None]) / np.maximum(al, 1e-3)[..., None]
        np.clip(rgb, 0, 1, out=rgb)
        out = np.empty(rgb.shape[:2] + (4,), np.float16)
        out[..., :3] = rgb * al[..., None]
        out[..., 3] = al
        self.cache = (clave, cl.Sprite(0, self.y0, out))


class Niebla:
    """Niebla (visibilidad < 1 km) y calima (< 15 km, o el calor): una capa a 1/6, más densa abajo y en lo lejos, que
    se desliza despacio con el viento. Con la luz de ahora: gris clara de día, del color del cielo al atardecer, casi
    negra de noche (y encendida alrededor de la hoguera)."""
    Q = 6

    def __init__(self, c):
        self.c = c
        q = self.Q
        self.h, self.w = c.H // q + 1, c.W // q + 1
        self.margen = 60
        R = g.Ruido(58)
        yy, xx = np.mgrid[0 : self.h, 0 : self.w + self.margen].astype(F32)
        self.ruido = np.clip(0.6 + 0.6 * R.fbm(xx / 30, yy / 10, 4), 0.2, 1.2).astype(F32)
        y = (np.arange(self.h, dtype=F32) + 0.5) * q
        x = (np.arange(self.w, dtype=F32) + 0.5) * q
        perfil = np.asarray(c.perfil, F32)[np.clip(x.astype(int), 0, c.W - 1)]
        sobre = np.clip(perfil[None, :] - y[:, None], 0, None)  # cuánto por encima de la loma
        self.perfil_alt = np.exp(-sobre / (0.3 * c.Hr))  # más densa junto al horizonte
        self.suelo = (y[:, None] > perfil[None, :]).astype(F32)
        # La altura respecto al prado separa la orilla lejana del campamento.
        loma = np.asarray(c.cupula, F32)[np.clip(x.astype(int), 0, c.W - 1)]
        self.altura = (loma - y[:, None]) / (100 * c.k)
        self.bancos = None
        self.fase, self.ultimo = 0., None
        self.d_fuego = np.hypot(x[None, :] - float(c.fx), (y[:, None] - float(c.fy)) * 1.6) / (260 * c.k)
        self.cache = None

    def sprites(self, t, densa, calima, col, luz, viento_ms, fuego, detalle=False):
        """densa: niebla 0…1; calima 0…1; col: color (del cielo cerca del horizonte); luz 0…1; fuego: 0…1 de noche."""
        if densa < 0.02 and calima < 0.02:
            self.cache = None
            self.ultimo = None
            return []
        if detalle:
            if self.bancos is None:
                yy, xx = np.indices(self.ruido.shape, dtype=F32)
                self.bancos = self.ruido + .69 * g.Ruido(173).fbm(xx / 53, yy / 3.8, 3)
            # Mover el origen de lectura en sentido contrario al viento. Una racha cambia
            # la velocidad sin desplazar de golpe los bancos que ya estaban a la vista.
            dt = 0. if self.ultimo is None else min(3., max(0., t - self.ultimo))
            self.fase = (self.fase - dt * (.21 + .45 * viento_ms)) % self.margen
            self.ultimo = t
            fase = self.fase
        else:
            self.ultimo = None
            fase = (t * (0.4 + abs(viento_ms) * 0.25) * (1 if viento_ms >= 0 else -1)) % self.margen
        if gpu.activa("clima"):
            try:
                self.cache = None
                return [self._pintar_gpu(fase, densa, calima, col, luz, fuego, detalle)]
            except Exception as e:  # noqa: BLE001 (el plan B: numpy)
                gpu.caer("clima", e)
        desliz = int(fase)
        clave = (round(densa, 2), round(calima, 2), tuple(round(float(v), 2) for v in col), round(luz, 2), round(fuego, 1), desliz, detalle)
        if self.cache is None or self.cache[0] != clave:
            if detalle:
                otro = (desliz + self.margen // 2) % self.margen
                peso = 1 - abs(2 * desliz / self.margen - 1)
                r = self.bancos[:, desliz:desliz+self.w] * peso + self.bancos[:, otro:otro+self.w] * (1 - peso)
                al = self._bancos(densa, calima, r)
            else:
                r = self.ruido[:, desliz : desliz + self.w]
                # niebla cerrada: lo tapa casi todo (más junto al horizonte); calima: un velo claro abajo
                al = densa ** 0.8 * (0.62 + 0.3 * self.perfil_alt) * (0.85 + 0.15 * r) * (1 - 0.1 * self.suelo) \
                    + calima * 0.55 * self.perfil_alt ** 1.6
            al = np.clip(al, 0, 0.93)
            c_ = np.asarray(col, F32)
            rgb = np.broadcast_to(c_ * F32(0.6 + 0.5 * luz), al.shape + (3,)).copy()
            if fuego > 0.02:  # de noche, la niebla alrededor de la hoguera se enciende de naranja
                rgb = rgb + (np.exp(-self.d_fuego ** 2) * F32(0.35 * fuego))[..., None] * np.array((1.0, 0.55, 0.25), F32)
            self.cache = (clave, cl.Sprite(0, 0, cl.rgba((rgb * al[..., None]).astype(F32), al.astype(F32)), escala=self.Q))
        return [self.cache[1]]

    def _bancos(self, densa, calima, r):
        z = self.altura
        lejos = .09 + .91 * g.smoothstep(-.85, .58, z)
        banco = np.exp(-((z - .74 - .53 * r) / 1.18)**2)
        agua = densa**.8 * (.32 + .23 * self.perfil_alt + banco * (.09 + .63 * r))
        polvo = calima * self.perfil_alt**1.6 * (.32 + .24 * banco)
        return (agua + polvo) * lejos

    def _pintar_gpu(self, fase, densa, calima, col, luz, fuego, detalle):
        """Lo mismo en la GPU (shaders/niebla.frag), deslizándose continua (SUAVE) en vez de a saltos de 6 px."""
        G = gpu.obtener()
        ruido = G.fija(("niebla_ruido", id(self), detalle), lambda: (self.bancos if detalle else self.ruido).astype(np.float16))
        campo = G.fija(("niebla_campo", id(self)), lambda: np.stack(
            [self.perfil_alt, self.suelo, self.d_fuego, self.altura], -1).astype(np.float16), filtro=gl.NEAREST)
        lz = G.lienzo(("niebla", id(self)), self.w, self.h)
        prog = G.programa("niebla")
        desliz = fase if NIEBLA_SUAVE else float(int(fase))
        base = np.asarray(col, F32) * F32(0.6 + 0.5 * luz)
        clave = (round(densa, 3), round(calima, 3), tuple(round(float(v), 3) for v in base), round(fuego, 2),
                 round(desliz, 2), NIEBLA_SUAVE, detalle)

        def poner(p):
            p.tex("ruido", 0, ruido)
            p.tex("campo", 1, campo)
            p.u("densa", densa)
            p.u("detalle", float(detalle))
            p.u("calima", calima)
            p.u("fuego", fuego)
            p.u("margen", self.margen)
            p.u("suave", 1.0 if NIEBLA_SUAVE else 0.0)
            p.u("desliz", desliz)
            p.u("base", *map(float, base))

        spr = gpu.SpriteGL(0, 0, lz, lz.pintar(prog, poner, clave))
        spr.escala = self.Q
        return spr


NIEBLA_SUAVE = True  # GPU: la niebla se desliza continua (las pruebas contra numpy lo apagan)


class Clima:
    """Lo reúne todo para un cielo. Lo llama Mundo con el tiempo real (tiempo.py) y la luz de ahora."""

    def __init__(self, c, cfg):
        self.c, self.cfg = c, cfg if cfg is not None else {}
        self.lluvia, self.copos, self.rayos = Lluvia(c), Copos(c), Rayos(c)
        self.manto, self.niebla = Manto(c), Niebla(c)
        self.granizo, self.polvo = Granizo(c, self.copos), Polvo(c)  # (L4)
        self.polvo_v, self.t_polvo_v = None, 0.0
        self.temp_media, self.t_temp = getattr(self, "temp_media", None), None  # (L5) °C de estos días: hasta dónde baja la nieve en la montaña
        self.granizado = 0.0  # 0…1: el granizo que hay en el suelo (cuaja en ~2 min y se va en ~20)
        self.acum = 0.0  # cm de nieve en el suelo
        self.t_acum = None
        self.mojado, self.mojado_real = 0.0, 0.0  # el suelo mojado (0…1): se empapa en ~10 min de lluvia y se seca en ~1,5 h
        self.ult_lluvia = None  # cuándo llovió por última vez (de verdad, no de prueba): el arco iris
        self._cargar()
        self.t_guardar = 0.0
        self._guardado = (None, 0.0)  # lo último escrito y cuándo
        self.estado = {}
        self.de_verdad = True  # el tiempo es el real (no una prueba ni el clima manual del menú)

    def _cargar(self):
        try:
            d = json.loads(GUARDADO.read_text())
            self.acum, self.t_acum = float(d.get("nieve_cm", 0.0)), float(d.get("t", 0.0)) or None
            self.mojado = self.mojado_real = float(d.get("mojado", 0.0))
            self.ult_lluvia = float(d["ult_lluvia"]) if d.get("ult_lluvia") else None
            self.temp_media = float(d["temp_media"]) if d.get("temp_media") is not None else None
        except (OSError, ValueError, TypeError):
            pass

    def _guardar(self, t):
        if t - self.t_guardar < 60:
            return
        self.t_guardar = t
        datos = dict(nieve_cm=round(self.acum, 3), ult_lluvia=self.ult_lluvia, mojado=round(self.mojado_real, 3),
                     temp_media=None if self.temp_media is None else round(self.temp_media, 1))
        # (R5) seco y sin nieve no hay nada que apuntar: solo si algo ha cambiado, o cada 10 min (la hora de lo apuntado)
        if datos == self._guardado[0] and t - self._guardado[1] < (60 if self.acum > 0 or self.mojado_real > 0 else 600):
            return
        self._guardado = (datos, t)
        try:
            ESTADO.mkdir(parents=True, exist_ok=True)
            tmp = GUARDADO.with_suffix(".tmp")
            tmp.write_text(json.dumps(dict(datos, t=t)))
            os.replace(tmp, GUARDADO)
        except OSError:
            pass

    def leer(self, tiempo, sol_alt):
        """Del tiempo real a lo que se ve: intensidades 0…1."""
        cfg = self.cfg
        if tiempo is None:
            return dict(lluvia=0.0, nieve=0.0, tormenta=False, niebla=0.0, calima=0.0, escarcha=0.0, viento=0.0, rachas=0.0, granizo=0.0, polvo=0.0)
        temp = float(tiempo.get("temp", 15.0))
        cod = int(tiempo.get("codigo", 0))
        precip = max(float(tiempo.get("lluvia", 0.0)), float(tiempo.get("precipitacion", 0.0)))
        nieve_cm = float(tiempo.get("nieve", 0.0))
        graniza = max(float(tiempo.get("granizo", 0.0)), GRANIZO_COD.get(cod, 0.0))  # (L4)
        nieva = nieve_cm > 0 or cod in NIEVE_COD or (precip > 0.05 and not graniza and temp < float(cfg.get("nieve_bajo", 10)))
        f_prec = float(np.clip(0.15 + precip / 4.0, 0, 1)) if precip > 0.05 else 0.0
        if cod in (51, 53, 55, 56, 57):  # llovizna
            f_prec = max(f_prec, 0.15)
        elif 61 <= cod <= 67 or 80 <= cod <= 82 or cod in TORMENTA:
            f_prec = max(f_prec, 0.4 if cod not in (61, 80) else 0.25)
        f_nieve = max(f_prec, float(np.clip(0.2 + nieve_cm / 1.5, 0, 1)) if nieve_cm > 0 else 0.0) if nieva else 0.0
        visib = float(tiempo.get("visib", 30000.0))
        calor = float(cfg.get("calor", 32))
        niebla = calima = 0.0
        if cfg.get("niebla", True):
            niebla = float(np.clip((1200 - visib) / 1000, 0, 1))
            if cod in NIEBLA_COD:
                niebla = max(niebla, 0.6)
            calima = float(np.clip((15000 - visib) / 14000, 0, 1)) * 0.6
            if temp >= calor and sol_alt > 5:  # el calor: calima cálida junto al horizonte
                calima = max(calima, float(np.clip((temp - calor + 2) / 6, 0, 1)) * 0.5)
        polvo = float(np.clip(tiempo.get("polvo", 0.0), 0, 1))  # (L4; tiempo.con_polvo)
        calima *= 1 - polvo  # (la poca visibilidad es suya)
        if polvo > 0.3 and cod not in NIEBLA_COD:
            niebla = 0.0
        escarcha = 0.0
        if cfg.get("escarcha", True) and temp <= 1.5 and not nieva:  # de noche y por la mañana
            escarcha = float(np.clip((1.5 - temp) / 4, 0.25, 1)) * (1 - ss(3, 14, sol_alt))
        v = float(tiempo.get("viento_kmh", 0.0))
        d = math.radians(float(tiempo.get("viento_dir", 0.0)) + 180)  # hacia dónde
        viento = -v / 3.6 * math.sin(d)  # m/s hacia la derecha (el oeste)
        # La lluvia normal mezcla ambos trazos. Sin código, usar la intensidad calculada.
        suavidad = 1.
        if not graniza:
            if cod in (65, 82) or (not cod and f_prec >= 1.):
                suavidad = 0.
            elif cod in (63, 81) or (not cod and f_prec >= .4):
                suavidad = .6
        return dict(lluvia=0.0 if nieva else f_prec, suavidad_lluvia=suavidad, nieve=f_nieve,
                    tormenta=cod in TORMENTA, niebla=niebla, calima=calima,
                    granizo=graniza, polvo=polvo,
                    escarcha=escarcha, viento=viento, rachas=float(tiempo.get("rachas_kmh", 0.0)), temp=temp,
                    nieve_cm_h=(nieve_cm if nieve_cm > 0 else (precip * 1.0 if nieva else 0.0)), calor=temp >= calor)

    def acumular(self, t, e):
        """La nieve del suelo: crece mientras nieva y se derrite (más deprisa con calor y con sol) cuando para."""
        dt = 0.0 if self.t_acum is None else min(6 * 3600.0, max(0.0, t - self.t_acum))
        self.t_acum = t
        h = dt / 3600
        if e["lluvia"] > 0:  # el suelo se empapa (más deprisa con un chaparrón) y luego se seca
            self.mojado_real = min(1.0, self.mojado_real + dt / 600 * (0.4 + e["lluvia"]))
        elif self.mojado_real > 0:
            self.mojado_real = max(0.0, self.mojado_real - dt / (5400 * (1.6 if e.get("temp", 15) < 8 else 1.0)))
        if self.de_verdad:
            self.mojado = self.mojado_real
        else:  # una prueba o el clima manual: con lluvia, empapado ya (una foto); si no, el suelo de verdad
            self.mojado = 1.0 if e["lluvia"] > 0 else self.mojado_real
        if e["nieve"] > 0:
            self.acum += max(0.3, e.get("nieve_cm_h", 0.0)) * h
        elif self.acum > 0:
            temp = e.get("temp", 5.0)
            self.acum -= (0.05 + 0.25 * max(0.0, temp)) * h if temp > 0 else 0.03 * h
        self.acum = float(np.clip(self.acum, 0, 20))
        if e.get("granizo"):  # (de prueba o a mano, el suelo ya blanco: una foto)
            self.granizado = e["granizo"] if not self.de_verdad else min(e["granizo"], self.granizado + dt / 120)
        elif self.granizado > 0:
            self.granizado = max(0.0, self.granizado - dt / 1200)
        if self.de_verdad:  # la nieve de una prueba o del clima manual no se queda en el suelo de verdad
            self._guardar(t)

    def actualizar(self, t, tiempo, sol_alt, sonido=False, volumen=0.3):
        e = self.leer(tiempo, sol_alt)
        self.estado = e
        de_verdad = not tiempo or tiempo.get("origen") not in ("prueba", "manual")
        # el polvo de verdad llega (o se va) en unos 10 min: el dato cambia de golpe, una vez por hora. A mano o al arrancar, ya
        ant, dt_ = self.polvo_v, t - self.t_polvo_v
        if de_verdad and self.de_verdad and ant is not None and 0 <= dt_ < 120 and (tiempo or {}).get("origen") != "claro":
            e["polvo"] = ant + max(-dt_ / 600, min(dt_ / 600, e["polvo"] - ant))
        self.polvo_v, self.t_polvo_v = e["polvo"], t
        if de_verdad and not self.de_verdad:  # vuelta a lo real: el suelo de verdad (lo guardado, y lo que se derritió)
            self._cargar()
        self.de_verdad = de_verdad
        if e["lluvia"] > 0 and de_verdad:
            if self.ult_lluvia is None or t - self.ult_lluvia > 60:
                self.t_guardar = 0.0  # que quede guardada enseguida
            self.ult_lluvia = t
        self.acumular(t, e)
        self.rayos.actualizar(t, e["tormenta"] and self.cfg.get("rayos", True), sonido and self.cfg.get("trueno", True), volumen,
                              self.mojado)
        return e

    def nieve_monte(self, t, tiempo):
        """(L5) Desde qué altura (m) hay nieve en la montaña, con la temperatura media de estos días (6,5 °C menos por km), o None si
        no la hay. De prueba o a mano, con la de ahora."""
        if tiempo is None or not self.cfg.get("nieve_montaña", True):
            return None
        temp = float(tiempo.get("temp", 15.0))
        if self.de_verdad:
            dt = 0.0 if self.t_temp is None else min(6 * 3600.0, max(0.0, t - self.t_temp))
            self.t_temp = t
            self.temp_media = temp if self.temp_media is None else self.temp_media + (temp - self.temp_media) * (1 - math.exp(-dt / 64800))
            temp = self.temp_media
        desde = round((570 + (temp - 1) * 1000 / 6.5) / 20) * 20
        return float(desde) if desde < 3050 else None

    def suelo(self, luz_col, luz, sol=None, fuego=0.0, gris=0.0):
        """El manto (nieve acumulada, escarcha): encima del paisaje."""
        gr = round(self.granizado * 0.34 / 0.02) * 0.02  # (a pasos: rehacer el manto cuesta)
        return self.manto.sprites(max(float(np.clip(self.acum / 3.0, 0, 1)), gr), self.estado.get("escarcha", 0.0), luz_col, luz,
                                  sol, fuego, gris)

    def delante(self, t, luz, col_horizonte, fuego_noche, partes=("cae", "niebla"), vista=None, detalle=False):
        """Lo que cae (partes «cae»: nieve, lluvia, rayos) y la niebla («niebla»): delante de todo."""
        e = self.estado
        if not e:
            return []
        out = []
        if "cae" in partes:
            out += self.copos.sprites(t, e["nieve"], e["viento"], luz, fuego_noche, vista)
            out += self.lluvia.sprites(t, e["lluvia"], e["viento"], 0.12 + 0.88 * luz, self.mojado, fuego_noche,
                                       self.rayos.destello(t), vista, detalle, suavidad=e.get("suavidad_lluvia", 1.))
            out += self.granizo.sprites(t, e.get("granizo", 0.0), e["viento"], luz, fuego_noche, vista)
            out += self.rayos.sprites(t, self.mojado, luz)
        if "niebla" in partes:
            out += self.niebla.sprites(t, e["niebla"], e["calima"], col_horizonte if not e.get("calor") else (0.95, 0.85, 0.7), luz,
                                       e["viento"], fuego_noche, detalle)
        return out

    def destello(self, t):
        return self.rayos.destello(t)

    def fps(self):
        e = self.estado
        return 15 if e and (e.get("lluvia", 0) > 0.02 or e.get("nieve", 0) > 0.02 or e.get("granizo", 0) > 0.02 or e.get("tormenta")) else 0
