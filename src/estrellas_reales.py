"""K6.3b: las estrellas de verdad, en su sitio vistas desde Jaén (el catálogo de Yale: recursos/estrellas/bsc5.npz),
con su brillo y su color, girando con el cielo. Sustituyen a las inventadas de los fotogramas (generate.py:
ESTRELLAS_REALES; con unos fotogramas de antes, que traen las suyas, no se pintan: cielo.npz «estrellas_reales»).

- Las débiles, en una imagen del cielo entero que se rehace cada CADA_S s (en ese rato el cielo gira menos de un
  píxel). Las brillantes (BRILLANTES), cada una suelta: se deslizan suaves y titilan, más cuanto más cerca del
  horizonte (y allí, más rojizas y apagadas: más aire delante).
- Cuántas se ven: la magnitud límite según el Sol (en el crepúsculo salen primero las más brillantes), la Luna (llena
  y alta apaga las débiles) y el cielo del sitio (`[cielo] magnitud_limite` de ajustes.toml; por defecto
  MAG_LIMITE).
- Van justo encima del velo del cielo, como los planetas, y debajo de las nubes; lo que tapa el cielo (la loma, los
  árboles, la montaña) las tapa (c.visible).
"""
import math
import time

import numpy as np

import generate as g
import gpu
import hilos
from cielo import Sprite, rgba, tramar
from cielofisico import gmst_grados
from escena import ALT_TECHO, a_pantalla, proyeccion
from generate import F32, TAU, smoothstep, ss
import rutas

CATALOGO = rutas.RECURSOS / "estrellas/bsc5.npz"
MAG_LIMITE = 8.0  # la más débil que se ve en una noche oscura sin luna, con el relleno (licencia artística: en la
# ciudad se verían hasta la ~4,5; `[cielo] magnitud_limite` la baja)
CADA_S = 10.0  # s entre una imagen de las débiles y la siguiente
BRILLANTES = 90  # cuántas van sueltas (las más brillantes que se vean): se deslizan y titilan
GAMMA = 0.45  # el brillo se comprime (una pantalla no da el contraste del cielo): b = B0 · 10^(−0,4 · GAMMA · m)
B0 = 1.0
PICOS = 1.0  # las más brillantes que esta magnitud, con picos de difracción finísimos (como las de antes)
# relleno: por debajo de lo que trae el catálogo (6,5), estrellas tenues al azar pero fijas en el cielo (giran con él),
# como las que no se distinguen una a una en una noche oscura; se apagan antes que las del catálogo con la Luna o el
# crepúsculo (tienen su magnitud)
RELLENO = 15000
RELLENO_MAG = (6.3, 8.0)

# color según B−V (de azuladas a anaranjadas), algo apagado: a simple vista casi todas parecen blancas
_BV = np.array([-0.3, 0.0, 0.3, 0.6, 1.0, 1.5, 2.0], F32)
_RGB = np.array([(0.70, 0.80, 1.00), (0.85, 0.90, 1.00), (0.97, 0.97, 1.00), (1.00, 0.95, 0.85), (1.00, 0.85, 0.68),
                 (1.00, 0.72, 0.50), (1.00, 0.60, 0.40)], F32)

_cat = None


class SpriteE(Sprite):
    """Un sprite que recuerda su centro."""
    __slots__ = ("cx", "cy")


def catalogo():
    global _cat
    if _cat is None:
        with np.load(CATALOGO) as d:
            _cat = {k: d[k] for k in d.files}
    return _cat


def color_bv(bv):
    return np.stack([np.interp(bv, _BV, _RGB[:, i]) for i in range(3)], -1).astype(F32)


def precesion(ra, dec, años):
    """J2000 → la fecha (aproximación de primer orden: m = 46,1″/año, n = 20,04″/año), en grados."""
    a, d = np.radians(ra), np.radians(dec)
    m, n = 46.1 / 3600 * años, 20.04 / 3600 * años
    return ra + m + n * np.sin(a) * np.tan(np.clip(d, -1.55, 1.55)), dec + n * np.cos(a)


def altaz(ra, dec, lat, lon, t):
    """(altura, acimut) en grados de lo que está en (ra, dec) (grados) a la hora t, desde (lat, lon)."""
    lst = math.radians((gmst_grados(t) + lon) % 360)
    h = lst - np.radians(ra)
    d, la = np.radians(dec), math.radians(lat)
    sa = np.sin(la) * np.sin(d) + math.cos(la) * np.cos(d) * np.cos(h)
    alt = np.arcsin(np.clip(sa, -1, 1))
    az = np.arctan2(-np.cos(d) * np.sin(h), np.sin(d) * math.cos(la) - np.cos(d) * np.sin(la) * np.cos(h))
    return np.degrees(alt), np.degrees(az) % 360


def a_pantalla(c, alt, az):
    """escena.a_pantalla para arrays: (x, y) de cada dirección."""
    az0, gx, gy, techo = proyeccion(c)
    x = (np.asarray(az) - az0) / gx
    h = np.asarray(c.perfil, F32)[np.clip(x.astype(int), 0, c.W - 1)]
    if gy:  # (lo que quede por encima, fuera de la pantalla: aquí no se pega al techo como un punto suelto)
        y = h - alt / gy
    else:
        y = h - alt / ALT_TECHO * (h - techo)
    return x, y


def masa_de_aire(alt):
    a = np.maximum(alt, -0.5)
    return 1 / (np.sin(np.radians(a)) + 0.50572 * (a + 6.07995) ** -1.6364)  # (Kasten y Young)


def magnitud_limite(sol_alt, luna, base):
    """La más débil que se ve: con el Sol (en el crepúsculo, primero las más brillantes) y la Luna."""
    s = np.interp(sol_alt, [-18, -15, -12, -9, -6, -4, -2, 0], [8.0, 7.0, 5.5, 3.8, 1.8, 0.5, -1.5, -3])
    lim = min(base, float(s))
    if luna:
        lim -= 3.2 * float(luna.get("fase", 0.0)) ** 1.5 * ss(-2, 25, float(luna.get("alt", -90)))  # (llena y alta: hasta la ~4,8)
    return lim


class Salpicado:
    """Muchos puntos con reparto bilineal y desenfocados, lo mismo que generate.salpicar y ndimage.gaussian_filter (con su
    reflejo en los bordes), pero sin la imagen entera: cada punto suma solo su cuadradito ya desenfocado, y se puede
    pedir por franjas (b7)."""

    def __init__(self, x, y, val, sigma, H, W):
        r = int(4.0 * sigma + 0.5)  # (el corte de ndimage)
        K = np.exp(-0.5 / sigma**2 * np.arange(-r, r + 1, dtype=np.float64) ** 2)
        K /= K.sum()
        orden = np.argsort(y, kind="stable")  # (por filas: cada franja, un tramo)
        x, y, self.val, self.W = x[orden], y[orden], np.asarray(val)[orden], W

        def eje(p, n):  # (sitio de cada celda, su peso) en un eje; lo que cae fuera no cuenta, como en salpicar
            p = p - 0.5
            p0 = np.floor(p).astype(np.int64)
            f = p - p0
            w = np.zeros((len(p), 2 * r + 2))
            w[:, :-1] += ((1 - f) * ((p0 >= 0) & (p0 < n)))[:, None] * K
            w[:, 1:] += (f * ((p0 + 1 >= 0) & (p0 + 1 < n)))[:, None] * K
            i = p0[:, None] + np.arange(-r, r + 2)
            i = np.where(i < 0, -1 - i, i)
            return np.clip(np.where(i >= n, 2 * n - 1 - i, i), 0, n - 1), w
        self.ix, self.wx = eje(x, W)
        self.iy, self.wy = eje(y, H)
        self.y, self.r = np.floor(y - 0.5), r

    def sumar(self, capa, a, b):
        """Suma a capa (b − a, W, 3) las filas a…b."""
        i, j = np.searchsorted(self.y, [a - self.r - 2, b + self.r + 1])
        if i >= j:
            return
        iy = self.iy[i:j]
        wy = np.where((iy >= a) & (iy < b), self.wy[i:j], 0.0)
        donde = ((np.clip(iy, a, b - 1) - a)[:, :, None] * self.W + self.ix[i:j][:, None, :]).ravel()
        peso = wy[:, :, None] * self.wx[i:j][:, None, :]
        n = (b - a) * self.W
        for canal in range(3):
            v = (peso * self.val[i:j, canal][:, None, None]).ravel()
            capa[..., canal] += np.bincount(donde, v, n).reshape(b - a, self.W).astype(F32)


class EstrellasReales:
    def __init__(self, c, lugar, cfg=None):
        self.c, self.k = c, c.k
        self.lat, self.lon = float(lugar["lat"]), float(lugar["lon"])
        self.cfg = cfg or {}
        cat = catalogo()
        años = (time.time() - 946728000) / (365.25 * 86400)  # (desde J2000; basta con la de arrancar)
        ra = cat["ra"] + cat["pmra"].astype(np.float64) / 3600 * años / np.cos(np.radians(np.clip(cat["dec"], -89, 89)))
        dec = cat["dec"] + cat["pmdec"].astype(np.float64) / 3600 * años
        self.ra, self.dec = precesion(ra, dec, años)
        self.mag = cat["vmag"].astype(F32)
        self.col = color_bv(cat["bv"])
        rng = np.random.default_rng([g.SEMILLA, 630])
        n_r = RELLENO  # (por toda la esfera, igual de repartidas; más débiles cuantas más: N(<m) crece ×3 por magnitud)
        u = rng.uniform(0, 1, n_r)
        m_r = RELLENO_MAG[0] + np.log(1 + u * (3 ** (RELLENO_MAG[1] - RELLENO_MAG[0]) - 1)) / np.log(3)
        self.ra = np.concatenate([self.ra, rng.uniform(0, 360, n_r)])
        self.dec = np.concatenate([self.dec, np.degrees(np.arcsin(rng.uniform(-1, 1, n_r)))])
        self.mag = np.concatenate([self.mag, m_r.astype(F32)])
        self.col = np.concatenate([self.col, color_bv(rng.normal(0.6, 0.45, n_r).astype(F32))])
        import constelaciones_reales as cr
        pares, faltan = cr.segmentos(cat["bayer"])  # (K6.3c) las líneas de las constelaciones (índices del catálogo)
        if faltan:
            print(f"constelaciones: no están en el catálogo {faltan}", flush=True)
        self.seg = np.array(pares, int).reshape(-1, 2)
        ra_, de_ = np.radians(self.ra[self.seg]), np.radians(self.dec[self.seg])
        cs = np.sin(de_[:, 0]) * np.sin(de_[:, 1]) + np.cos(de_[:, 0]) * np.cos(de_[:, 1]) * np.cos(ra_[:, 0] - ra_[:, 1])
        self.seg_grados = np.degrees(np.arccos(np.clip(cs, -1, 1))).astype(F32)  # lo que mide cada línea en el cielo
        import cielo_profundo as cp  # (K6.3d) el cielo profundo: manchas y estrellitas de los cúmulos, a la fecha
        (pr, pd, self.pf_peso, self.pf_col), (er_, ed_, self.pc_b, self.pc_col) = cp.muestras()
        self.pf_ra, self.pf_dec = precesion(pr, pd, años)
        self.pc_ra, self.pc_dec = precesion(er_, ed_, años)
        n = len(self.mag)
        self.fase = rng.uniform(0, TAU, (n, 2)).astype(F32)
        self.freq = rng.uniform(0.35, 1.6, (n, 2)).astype(F32)
        self.halo = rng.uniform(1.6, 5.5, n).astype(F32)
        self.ang_picos = float(rng.uniform(0.15, 0.35))
        self.vis = getattr(c, "visible", None)  # (float16, sin copiar)
        self._campo = (None, None)  # (t de la imagen, sprite)
        self._aparte = hilos.Aparte("estrellas reales")  # (la imagen de las débiles se pinta en otro hilo)
        self._sueltas = {}  # índice → (clave, sprite)

    def base(self):
        try:
            return float(self.cfg.get("magnitud_limite", MAG_LIMITE))
        except (TypeError, ValueError):
            return MAG_LIMITE

    def _posiciones(self, t, sel=None, ra=None, dec=None):
        if ra is None:
            ra, dec = (self.ra, self.dec) if sel is None else (self.ra[sel], self.dec[sel])
        alt, az = altaz(ra, dec, self.lat, self.lon, t)
        x, y = a_pantalla(self.c, alt, az)
        return alt, az, x, y

    def _brillo(self, mag, alt, lim):
        """(brillo, color multiplicador) de cada una: su magnitud, la que deja ver el cielo y el aire que atraviesa."""
        X = masa_de_aire(alt)
        m = mag + 0.25 * (X - 1)  # extinción
        b = B0 * 10 ** (-0.4 * GAMMA * m) * np.clip((lim - m) / 0.8 + 0.5, 0, 1) * smoothstep(-0.3, 1.5, alt)
        roj = np.stack([np.ones_like(X), 1 - 0.035 * (X - 1), 1 - 0.08 * (X - 1)], -1)
        return b.astype(F32), np.clip(roj, 0.35, 1).astype(F32)

    def sprites(self, t, sol_alt, luna, tr=None):
        """La imagen de las débiles y las brillantes sueltas. t: la hora del cielo; tr: el reloj real (el titileo)."""
        tr = time.time() if tr is None else tr
        lim = magnitud_limite(sol_alt, luna, self.base())
        self.lim_ahora = lim  # (K6.4: el agujero negro pinta, curvadas, las que tiene detrás)
        if lim < -1.6:  # de día no se ve ninguna
            self._campo, self._sueltas = (None, None), {}
            return []
        out = []
        self._poner_campo(self._aparte.tomar())
        campo_t, spr = self._campo
        if isinstance(spr, gpu.SpriteGL):
            spr.lienzo.t_uso = time.monotonic()  # (que nadie lo dé por olvidado)
            if spr.lienzo.libres and not spr.lienzo.fresco():
                spr.lienzo.vaciar()  # (la imagen de antes, que GTK ya soltó)
            if spr.lienzo.rehacer:  # (la laguna llegó tarde para copiarla: la misma imagen, otra vez)
                spr.lienzo.rehacer = False
                self._aparte.pedir(lambda t_=campo_t, l_=self._campo_lim, e_=self._excluir_usado: (t_, l_, e_, *self._pintar_campo(t_, l_, e_, luna)))
        ex, ex_usado = getattr(self, "excluir", None), getattr(self, "_excluir_usado", None)
        ex_cambia = (ex is None) != (ex_usado is None) or (ex is not None and max(abs(a - b) for a, b in zip(ex, ex_usado)) > 2)
        if campo_t is None or abs(t - campo_t) >= CADA_S or abs(self._campo_lim - lim) > 0.08 or ex_cambia:
            self._aparte.pedir(lambda: (t, lim, ex, *self._pintar_campo(t, lim, ex, luna)))  # (mientras, la de antes)
            self._poner_campo(self._aparte.tomar())
            spr = self._campo[1]
        if spr is not None:
            out.append(spr)
        out += self._brillantes(t, tr, lim)
        return out

    def _poner_campo(self, r):
        """Pone de una vez la imagen nueva y lo que va con ella: cuáles van sueltas y las líneas de las constelaciones."""
        if r is None:
            return
        t, self._campo_lim, self._excluir_usado, spr, self.sueltas_ahora, lineas = r[0]
        self._campo = (t, self._a_la_grafica(spr))
        self.campo_t = t
        if lineas is not None:
            self.c.constelaciones = lineas

    def _a_la_grafica(self, spr):
        """La imagen de las débiles, en una textura nuestra: en la RAM no queda nada (eran 28 MB, y otros 28 en la copia de GTK)."""
        if spr is None or not gpu.activa("via"):
            return spr
        try:
            h, w = spr.arr.shape[:2]
            lz = gpu.obtener().lienzo(("estrellas", id(self)), w, h)
            tex = lz.subir(spr.arr)
            return spr if tex is None else gpu.SpriteGL(0, 0, lz, tex)
        except Exception as e:  # noqa: BLE001 (como siempre, por GTK)
            gpu.caer("via", e)
            return spr

    def _elegir(self, t, lim, ex=None):
        """Las que se ven ahora (sobre el horizonte y más brillantes que el límite) y, de ellas, las sueltas."""
        alt, az, x, y = self._posiciones(t)
        c = self.c
        ok = (alt > -0.5) & (self.mag < lim + 0.4) & (x >= -4) & (x < c.W + 4) & (y >= -4) & (y < c.H + 4)
        if ex is not None:  # (K6.4) las de detrás del agujero negro: las pinta él, curvadas
            ok &= np.hypot(x - ex[0], y - ex[1]) >= ex[2]
        idx = np.nonzero(ok)[0]
        sueltas = idx[np.argsort(self.mag[idx])][:BRILLANTES]
        return idx, set(sueltas.tolist()), alt, x, y

    def _pintar_campo(self, t, lim, ex=None, luna=None):
        """(el sprite con las débiles, las que van sueltas, las líneas de las constelaciones en pantalla). Va en otro hilo:
        no toca nada de lo que se está viendo. La imagen se hace por franjas y sale ya en 8 bits."""
        c, k = self.c, self.k
        idx, sueltas, alt, x, y = self._elegir(t, lim, ex)
        resto = idx[~np.isin(idx, np.fromiter(sueltas, int, len(sueltas)))]
        if not len(resto):
            return None, sueltas, None
        b, roj = self._brillo(self.mag[resto], alt[resto], lim)
        W, y1 = c.W, int(min(c.H, np.max(np.asarray(c.perfil, F32)) + 6))  # (hasta el horizonte más bajo: debajo no hay cielo)
        px, py, val = [x[resto]], [y[resto]], [self.col[resto] * roj * b[:, None]]
        f_p = ss(4.8, 7.0, lim) * float(self.cfg.get("cielo_profundo", 1.0))  # (se apaga antes que las estrellas)
        manchas = None
        if f_p > 0.01:  # las estrellitas de los cúmulos, con las demás
            a2, _, x2, y2 = self._posiciones(t, None, self.pc_ra, self.pc_dec)
            ok = (a2 > 0) & (x2 >= 0) & (x2 < W) & (y2 >= 0) & (y2 < y1)
            if ok.any():
                e = (self.pc_b * f_p * smoothstep(3, 20, a2))[ok]
                px, py, val = px + [x2[ok]], py + [y2[ok]], val + [self.pc_col[ok] * e[:, None]]
            manchas = self._profundo(t, y1, f_p)
        px, py, val = np.concatenate(px), np.concatenate(py), np.concatenate(val)
        if luna and luna["alt"] > 0:
            lx, ly = a_pantalla(c, luna["alt"], luna["az"])
            d = np.hypot(px-lx, py-ly)
            val *= (1 - 0.98 * luna["fase"]**0.7 * smoothstep(185*k, 22*k, d))[:, None]
        estrellas = Salpicado(px, py, val * 4.5, 0.7 * k, y1, W)
        f_l = ss(2.5, 5.0, lim)  # las líneas, en noches oscuras (en el crepúsculo o con la Luna llena, se apagan)
        L, lineas = self._lineas(alt, x, y, y1)
        col_l = g.con_lum(g.TINTA_CONSTELACIONES, g.CONTRASTE["constelaciones"]) * F32(f_l)

        def franja(a, b_):
            out = np.zeros((b_ - a, W, 4), F32)
            capa = out[..., :3]
            estrellas.sumar(capa, a, b_)
            if manchas is not None:
                manchas.sumar(capa, a, b_)
            if f_l > 0.01 and lineas is not None:
                yl, xl = np.nonzero(lineas[a:b_])
                capa[yl, xl] += (lineas[a:b_][yl, xl].astype(F32) / 255)[:, None] * col_l
            if self.vis is not None:
                capa *= np.asarray(self.vis[a:b_], F32).reshape(b_ - a, W, -1)[..., :1]
            return out
        return SpriteE(0, 0, tramar(y1, W, franja, np.empty((y1, W, 4), np.uint8))), sueltas, L

    def _profundo(self, t, y1, fuerza):
        """Las manchas del cielo profundo (K6.3d): sus puntos salpicados y suavizados, con el pico de cada una a su
        brillo (el peso, por 2π·(σ en px)²: lo que mide un grado aquí), más apagadas cerca del horizonte."""
        c, k = self.c, self.k
        a, _, x, y = self._posiciones(t, None, self.pf_ra, self.pf_dec)
        ok = (a > 0) & (x >= 0) & (x < c.W) & (y >= 0) & (y < y1)
        if not ok.any():
            return None
        az0, gx, gy, techo = proyeccion(c)
        px_grado = 1 / gx  # (en horizontal; de cerca del horizonte a media altura, casi igual en vertical)
        w = self.pf_peso[ok] * F32(TAU * px_grado ** 2) * smoothstep(4, 25, a[ok]).astype(F32)
        return Salpicado(x[ok], y[ok], self.pf_col[ok] * w[:, None] * F32(fuerza), 1.2 * k, y1, c.W)

    def _lineas(self, alt, x, y, y1):
        """(las líneas de las constelaciones que se ven, su máscara en 8 bits —con un hueco junto a cada estrella, como en las
        cartas—). Las primeras acaban en c.constelaciones (avisos.Constelaciones las enciende una a una)."""
        import cairo
        c, k = self.c, self.k
        a, b = self.seg[:, 0], self.seg[:, 1]
        ok = (alt[a] > -1) & (alt[b] > -1)
        ok &= ((x[a] > -50) & (x[a] < c.W + 50)) | ((x[b] > -50) & (x[b] < c.W + 50))
        ok &= np.abs(x[a] - x[b]) < c.W * 0.5  # (una que cruza el borde por detrás, no)
        # cerca del cénit, la proyección de la escena (el acimut, lineal en x) estira lo de arriba a lo ancho: las que
        # salgan más del doble de largas de lo que miden, fuera (una figura deforme no se reconoce)
        az0, gx, gy, techo = proyeccion(c)
        px_grado = max(1 / gx, (float(np.mean(c.perfil)) - techo) / ALT_TECHO if not gy else 1 / gy)
        ok &= np.hypot(x[a] - x[b], y[a] - y[b]) < 2.0 * self.seg_grados * px_grado + 6 * k
        if not ok.any():
            return np.zeros((0, 4), F32), None
        L = np.stack([x[a][ok], y[a][ok], x[b][ok], y[b][ok]], -1).astype(F32)
        surf = cairo.ImageSurface(cairo.FORMAT_A8, c.W, y1)
        ctx = cairo.Context(surf)
        ctx.set_line_width(0.85 * k)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        hueco = 6 * k
        for ax, ay, bx, by in L:
            d = math.hypot(bx - ax, by - ay)
            if d < 2 * hueco + 2:
                continue
            ux, uy = (bx - ax) / d, (by - ay) / d
            ctx.move_to(ax + ux * hueco, ay + uy * hueco)
            ctx.line_to(bx - ux * hueco, by - uy * hueco)
        ctx.stroke()
        surf.flush()
        return L, np.ndarray((y1, surf.get_stride()), np.uint8, surf.get_data())[:, : c.W]

    def _brillantes(self, t, tr, lim):
        if not hasattr(self, "sueltas_ahora"):
            return []
        sel = np.array(sorted(self.sueltas_ahora), int)
        if not len(sel):
            return []
        c, k = self.c, self.k
        alt, _, x, y = self._posiciones(t, sel)
        b, roj = self._brillo(self.mag[sel], alt, lim)
        # titileo: más junto al horizonte (la turbulencia del aire), casi nada en lo alto
        amp = (0.07 + 0.33 * (1 - smoothstep(8, 40, alt))).astype(F32)
        ruido = (0.6 * np.sin(TAU * self.freq[sel, 0] * tr + self.fase[sel, 0])
                 + 0.4 * np.sin(TAU * self.freq[sel, 1] * 2.3 * tr + self.fase[sel, 1]))
        late = np.clip((1 + amp * ruido) / (1 + amp), 0, 1).tolist()
        out, vivas = [], {}
        for j, i in enumerate(sel):
            if b[j] < 0.004:
                continue
            borrosa = 1 + 1.4 * (1 - ss(2, 25, float(alt[j])))
            bm = float(b[j]) * (1 + float(amp[j]))  # (el array, a su brillo más alto; el titileo, con la opacidad)
            clave = (round(bm, 2), round(borrosa, 1), int(x[j] // 6), int(y[j] // 6))
            ant = self._sueltas.get(i)
            if ant is None or ant[0] != clave:
                ant = (clave, self._sprite_estrella(i, bm, roj[j], borrosa, x[j], y[j]))
            vivas[i] = ant
            spr = ant[1]
            if spr is None:
                continue
            spr.x, spr.y = float(x[j]) - spr.cx, float(y[j]) - spr.cy
            spr.opacidad = late[j]
            out.append(spr)
        self._sueltas = vivas
        return out

    def _sprite_estrella(self, i, b, roj, borrosa, x, y):
        """Una estrella brillante en su sprite (centrada): núcleo, halo y, las más brillantes, picos."""
        c, k = self.c, self.k
        col = self.col[i] * roj
        sig = (0.48 + 0.22 * math.log2(b / 0.07 + 1)) * k * borrosa
        hs = float(self.halo[i]) * k * (0.6 + b) * borrosa if b > 0.1 else 0.0
        picos = self.mag[i] < PICOS
        R = int(math.ceil(max(sig * 3.2, hs * 3, (b * 13 * k * 4.5) if picos else 0))) + 2
        arr = np.zeros((2 * R + 1, 2 * R + 1, 3), F32)
        g.estrella(arr, R + 0.5, R + 0.5, b, col, sig, hs, (0.045 * b) if hs else 0.0)
        if picos:
            rng = np.random.default_rng([g.SEMILLA, 631, int(i)])
            largos = [b * rng.uniform(4, 13) * k for _ in range(4)]
            g.picos(arr, R + 0.5, R + 0.5, largos, 0.09 * b, col, self.ang_picos + rng.normal(0, 0.05), 0.45 * k)
        if self.vis is not None:  # lo que tapa el cielo, la tapa (donde está ahora; se rehace al moverse 6 px)
            x0, y0 = int(round(x)) - R, int(round(y)) - R
            m = np.zeros((2 * R + 1, 2 * R + 1), F32)
            ys, xs = slice(max(0, y0), min(c.H, y0 + 2 * R + 1)), slice(max(0, x0), min(c.W, x0 + 2 * R + 1))
            if ys.start < ys.stop and xs.start < xs.stop:
                m[ys.start - y0 : ys.stop - y0, xs.start - x0 : xs.stop - x0] = self.vis[ys, xs]
            if m.max() < 0.02:
                return None
            arr *= m[..., None]
        spr = SpriteE(0, 0, rgba(arr, np.zeros(arr.shape[:2], F32)))
        spr.cx = spr.cy = R + 0.5
        return spr
