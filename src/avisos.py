"""
Avisos de Panel Maestro (exámenes, entregas, cumpleaños…) y celebraciones al completar tareas.

Todo son eventos del cielo vivo (cielo.Evento): sprites premultiplicados cuya luz se suma a la escena.
Configuración en ajustes.toml (tipos, animaciones, catálogo de celebraciones, textos) y fechas.toml.
"""

import datetime as dt
import math
import tomllib
from pathlib import Path

import cairo
import numpy as np

import cielo as cl
import generate as g
import registro
from generate import F32, TAU, ss

AQUI = Path(__file__).resolve().parent
import rutas  # noqa: E402
VERDE = (0.45, 1.0, 0.55)
ORO = (1.0, 0.85, 0.5)


_CFG = [None, {}]
_AJ = [None, {}, None]  # mtime de ajustes.json, sus valores, la mezcla en caché


def _mezclar(base, encima):
    out = dict(base)
    for k, v in encima.items():
        out[k] = _mezclar(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def ajustes_ruta():
    import os
    return Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local" / "state")) / "outer-wallpaper" / "ajustes.json"


_MIRADO = [0.0]  # cuándo se miraron por última vez las fechas de los archivos (como mucho, dos veces por segundo)


def config():
    """ajustes.toml con los interruptores del menú (ajustes.json del estado) por encima. Se llama muchas veces por
    fotograma: los archivos se miran como mucho cada medio segundo."""
    import time
    ahora = time.monotonic()
    if _AJ[2] is not None and ahora - _MIRADO[0] < 0.5:
        return _AJ[2][1]
    _MIRADO[0] = ahora
    base = _config_toml()
    r = ajustes_ruta()
    try:
        m = r.stat().st_mtime
    except OSError:
        m = None
    if m != _AJ[0] or _AJ[2] is None or _AJ[2][0] is not base:
        _AJ[0] = m
        try:
            import json
            _AJ[1] = json.loads(r.read_text()) if m else {}
        except (OSError, ValueError):
            _AJ[1] = {}
        mezcla = _mezclar(base, _AJ[1])
        for sec in ("mundo", "tiempo", "contemplacion", "nubes"):  # siempre el mismo diccionario por sección (la capa
            mezcla.setdefault(sec, {})                                # los cambia en vivo: refrescar_config)
        _AJ[2] = (base, mezcla)
    return _AJ[2][1]


def _config_toml():
    """ajustes.toml, releído solo cuando cambia (si tiene un error, se queda la última versión buena)."""
    ruta = rutas.AJUSTES
    try:
        m = ruta.stat().st_mtime
        if m != _CFG[0]:
            _CFG[0] = m
            with open(ruta, "rb") as f:
                _CFG[1] = tomllib.load(f)
    except (OSError, tomllib.TOMLDecodeError) as e:
        if getattr(config, "_ultimo_error", None) != str(e):  # que se vea también en el registro de la capa (una vez)
            config._ultimo_error = str(e)
            print(f"ajustes.toml no se puede leer ({e}); sigo con {'la última versión buena' if _CFG[1] else 'los valores por defecto'}",
                  flush=True)
        try:
            import panel
            panel.log(f"ajustes.toml: {e}")
        except ImportError:
            pass
    return _CFG[1]


def cuando(dias):
    return "hoy" if dias <= 0 else "mañana" if dias == 1 else f"en {dias} días"


# ─────────────────────────── texto y formas ───────────────────────────


def mascara_texto(texto, px, max_ancho=None, fuente=None):
    """Texto → cobertura (0–1). Si no cabe, reduce la letra y, si aun así no cabe, lo abrevia con «…»."""
    fuente = fuente or config().get("general", {}).get("fuente", "Noto Serif Display Medium Italic")
    for _ in range(8):
        s0 = cairo.ImageSurface(cairo.FORMAT_A8, 4, 4)
        lay = g.PangoCairo.create_layout(cairo.Context(s0))
        lay.set_font_description(g.Pango.FontDescription.from_string(f"{fuente} {px:.1f}px"))
        lay.set_text(texto, -1)
        _, log = lay.get_pixel_extents()
        if max_ancho and log.width > max_ancho:
            if px > 18:
                px = max(18, px * max_ancho / log.width * 0.98)
            else:
                texto = texto[: max(3, int(len(texto) * max_ancho / log.width) - 2)].rstrip(" ·,") + "…"
            continue
        break
    w, h = log.width + 12, log.height + 12
    surf = cairo.ImageSurface(cairo.FORMAT_A8, w, h)
    ctx = cairo.Context(surf)
    ctx.move_to(6 - log.x, 6 - log.y)
    lay2 = g.PangoCairo.create_layout(ctx)
    lay2.set_font_description(lay.get_font_description())
    lay2.set_text(texto, -1)
    g.PangoCairo.show_layout(ctx, lay2)
    surf.flush()
    return np.ndarray((h, surf.get_stride()), np.uint8, surf.get_data())[:, :w].astype(F32) / 255


def mascara_tic(tam):
    w, h = int(tam * 1.25), int(tam)
    surf = cairo.ImageSurface(cairo.FORMAT_A8, w, h)
    ctx = cairo.Context(surf)
    ctx.set_line_width(tam * 0.13)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.move_to(0.12 * w, 0.55 * h)
    ctx.line_to(0.4 * w, 0.86 * h)
    ctx.line_to(0.9 * w, 0.12 * h)
    ctx.stroke()
    surf.flush()
    return np.ndarray((h, surf.get_stride()), np.uint8, surf.get_data())[:, :w].astype(F32) / 255


def puntos_tic(n, cx, cy, tam):
    """n puntos repartidos por el trazo de un tic."""
    w, h = tam * 1.25, tam
    a, b, c = (cx - w / 2 + 0.12 * w, cy - h / 2 + 0.55 * h), (cx - w / 2 + 0.4 * w, cy - h / 2 + 0.86 * h), \
        (cx - w / 2 + 0.9 * w, cy - h / 2 + 0.12 * h)
    l1, l2 = math.dist(a, b), math.dist(b, c)
    out = []
    for i in range(n):
        s = i / max(1, n - 1) * (l1 + l2)
        if s <= l1:
            f = s / l1
            out.append((a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f))
        else:
            f = (s - l1) / l2
            out.append((b[0] + (c[0] - b[0]) * f, b[1] + (c[1] - b[1]) * f))
    return out


def chispas(xs, ys, brillos, cols, q=2, nitidas=True):
    """Chispas como sprites: una capa nítida del tamaño justo que ocupan y un halo a 1/q de resolución (barato)."""
    ok = brillos > 0.002
    if not ok.any():
        return []
    xs, ys, b, cols = xs[ok], ys[ok], brillos[ok], cols[ok]
    m = 3
    x0, y0 = int(xs.min()) - m, int(ys.min()) - m
    w, h = int(xs.max()) - x0 + m + 1, int(ys.max()) - y0 + m + 1
    if w > 4000 or h > 3000:
        return []
    out = []
    val = cols * b[:, None]
    if nitidas:
        capa = np.zeros((h, w, 3), F32)
        g.salpicar(capa, xs - x0 + 0.5, ys - y0 + 0.5, val * F32(0.9))
        out.append(cl.Sprite(x0, y0, cl.rgba(capa, np.zeros((h, w), F32))))
    hq, wq = h // q + 3, w // q + 3
    halo = np.zeros((hq, wq, 3), F32)
    g.salpicar(halo, (xs - x0 + 0.5) / q + 1, (ys - y0 + 0.5) / q + 1, val * F32(2.2 / (q * q) if nitidas else 3.1 / (q * q)))
    halo = (halo + np.roll(halo, 1, 0) + np.roll(halo, -1, 0) + np.roll(halo, 1, 1) + np.roll(halo, -1, 1)) / 5
    out.append(cl.Sprite(x0 - q, y0 - q, cl.rgba(halo, np.zeros((hq, wq), F32)), escala=q))
    return out


# ─────────────────────────── fuegos artificiales ───────────────────────────


class Fuegos(cl.Evento):
    """Un cohete que despega desde el campamento y estalla: sus chispas forman un texto o un tic, que se queda un
    momento y se deshace en chispas que caen."""
    nombre = "fuegos"
    fps = 20

    def __init__(self, c, rng, t0, texto=None, tic=False, color=ORO, escala=1.0, cohetes=0, sin_cohete=False,
                 centro=None, discreto=False):
        super().__init__(c, rng, t0)
        k = c.k
        self.color = np.asarray(color, F32)
        self.escala, self.sin_cohete = escala, sin_cohete
        if tic:
            m = mascara_tic(110 * k * escala)
        elif texto and not discreto:
            m = mascara_texto(texto, 40 * k * escala, max_ancho=0.62 * c.Wr)
        else:
            m = None  # discreto: un estallido sin forma
        self.m = m
        self.tiene_texto = m is not None and not tic
        mh, mw = m.shape if m is not None else (int(160 * k), int(160 * k))
        if centro is None:
            centro = (c.en_x(rng.uniform(0.3, 0.55)), c.en_y(rng.uniform(0.2, 0.3)))
        cx = min(max(centro[0], mw / 2 + 40 * k), c.W - mw / 2 - 40 * k)
        cy = min(max(centro[1], mh / 2 + 70 * k), c.en_y(0.6))
        self.centro = (cx, cy)
        ox = c.fx + rng.uniform(-60, 160) * k
        self.origen = (ox, float(c.cupula[int(min(max(ox, 0), c.W - 1))]) + 4 * k)
        if m is not None:
            n = int(min(1400, max(300, m.sum() * 0.45)))
            idx = rng.choice(m.size, n, p=(m / m.sum()).ravel())
            ty, tx = np.divmod(idx, mw)
            self.tx = cx - mw / 2 + tx + rng.random(n)
            self.ty = cy - mh / 2 + ty + rng.random(n)
        else:
            n = 260
            a, r = rng.uniform(0, TAU, n), np.sqrt(rng.random(n)) * 75 * k * escala
            self.tx, self.ty = cx + r * np.cos(a), cy + r * np.sin(a)
        self.vx, self.vy = rng.normal(0, 1, n).astype(F32), rng.normal(0, 1, n).astype(F32)
        self.tw = rng.uniform(0, TAU, n).astype(F32)
        self.tinte = np.clip(self.color * rng.uniform(0.8, 1.15, (n, 1)), 0, 1.2).astype(F32)
        self.S = 0.0 if sin_cohete else 2.0
        self.J, self.Q, self.D = 1.4, 3.0 + 0.8 * escala, 2.6
        self.dur = self.S + self.J + self.Q + self.D + 0.3
        self.peonias = [Peonia(c, rng, t0 + self.S + rng.uniform(0.2, 3.5), color=rng.choice([0, 1, 2]))
                        for _ in range(cohetes)]
        if m is not None:  # el texto nítido: se calcula una vez y solo cambia su opacidad
            self.texto_spr = cl.rgba(m[..., None] * self.color * F32(0.42), np.zeros(m.shape, F32))
            self.texto_xy = (cx - mw / 2, cy - mh / 2)

    def pos_cohete(self, p):
        (ox, oy), (cx, cy) = self.origen, self.centro
        q = 1 - (1 - p) ** 2
        return ox + (cx - ox) * q + 12 * self.c.k * math.sin(p * 5), oy + (cy - oy) * q

    def sprites(self, t):
        c, k = self.c, self.c.k
        e = t - self.t0
        if not 0 <= e <= self.dur:
            return []
        out = []
        for p_ in self.peonias:
            out += p_.sprites(t)
        if e < self.S:  # sube dejando estela
            p = e / self.S
            for j in range(12):
                pj = max(0.0, p - j * 0.018)
                x, y = self.pos_cohete(pj)
                out.append(cl.punto(c, x + self.rng.normal(0, 0.6) * k * j * 0.2, y, (0.7 + 0.1 * j) * k,
                                    (0.9 if j == 0 else 0.25 * (1 - j / 12)), ORO if j else (1, 1, 0.9)))
            return cl.limpiar(out)
        q = e - self.S
        cx, cy = self.centro
        if q < 0.7:  # el estallido
            f = math.exp(-q / 0.15)
            out += cl.limpiar([cl.punto(c, cx, cy, (8 + 30 * q) * k * self.escala, 0.6 * f, (1, 1, 0.95), tapar=False),
                               cl.punto(c, cx, cy, 90 * k * self.escala, 0.08 * f, tuple(self.color), tapar=False)])
        p = min(1.0, q / self.J)
        ease = 1 - (1 - p) ** 3
        curva = math.sin(math.pi * p) * (1 - p)
        xs = cx + (self.tx - cx) * ease + self.vx * 45 * k * self.escala * curva
        ys = cy + (self.ty - cy) * ease + self.vy * 45 * k * self.escala * curva
        d = max(0.0, q - self.J - self.Q)  # se deshace: caen y se apagan
        xs = xs + self.vx * 9 * k * d
        ys = ys + 26 * k * d * d + self.vy * 5 * k * d
        apaga = 1 - ss(0.0, self.D, d)
        brillo = 0.5 * (0.65 + 0.35 * np.sin(self.tw + q * 9)) * apaga * ss(0, 0.25, q)
        out += chispas(xs, ys, brillo.astype(F32), self.tinte)
        if self.m is not None:  # el texto, nítido, mientras está formado: así se lee bien
            env = ss(self.J * 0.6, self.J + 0.5, q) * (1 - ss(self.J + self.Q, self.J + self.Q + 1.0, q))
            if env > 0.01:
                out.append(cl.Sprite(*self.texto_xy, self.texto_spr, opacidad=env))
        return out

    def luces(self, t):
        q = t - self.t0 - self.S
        if q < 0:
            return []
        i = 0.16 * math.exp(-q / 0.5) * self.escala + 0.015 * (1 - ss(self.J + self.Q, self.J + self.Q + 1, q))
        out = [("cielo", tuple(self.color), i, *self.centro)] if i > 0.004 else []  # (J1: con su altura)
        for p_ in self.peonias:
            out += p_.luces(t)
        return out

    def brillos(self, t):  # (J2) la cabeza del cohete, el estallido y, mientras está formado, lo escrito
        k, e = self.c.k, t - self.t0
        out = sum((p_.brillos(t) for p_ in self.peonias), [])
        if 0 <= e < self.S:
            out.append((*self.pos_cohete(e / self.S), 24 * k, 0.1, ORO))
        q = e - self.S
        if 0 <= q <= self.dur - self.S:
            cx, cy = self.centro
            color = tuple(float(v) for v in self.color)
            out.append((cx, cy, 130 * k * self.escala ** 0.5, 0.26 * math.exp(-q / 0.22), color))
            env = ss(self.J * 0.4, self.J + 0.4, q) * (1 - ss(self.J + self.Q, self.J + self.Q + 1.2, q))
            if env > 0.01 and self.m is not None:  # repartido a lo ancho de lo escrito
                mh, mw = self.m.shape
                n = max(1, int(round(mw / (1.6 * mh))))
                out += [(cx - mw / 2 + mw * (i + 0.5) / n, cy, 0.62 * mh, 0.045 * env, color) for i in range(n)]
        return out


class Peonia(cl.Evento):
    """Un estallido redondo de chispas que caen (adorno de la versión especial)."""
    nombre = "peonia"
    fps = 20
    PALETA = [(1.0, 0.45, 0.35), (0.5, 0.8, 1.0), (1.0, 0.85, 0.4)]

    def __init__(self, c, rng, t0, color=0):
        super().__init__(c, rng, t0)
        k = c.k
        self.cx, self.cy = c.en_x(rng.uniform(0.15, 0.7)), c.en_y(rng.uniform(0.12, 0.35))
        n = 140
        a = rng.uniform(0, TAU, n)
        v = rng.uniform(0.6, 1.0, n) * 70 * k
        self.vx, self.vy = (np.cos(a) * v).astype(F32), (np.sin(a) * v).astype(F32)
        self.col = np.tile(np.asarray(self.PALETA[color], F32), (n, 1))
        self.dur = 3.2

    def sprites(self, t):
        e = t - self.t0
        if not 0 <= e <= self.dur:
            return []
        k = self.c.k
        f = 1 - math.exp(-e / 0.5)
        xs = (self.cx + self.vx * f * 1.6).astype(F32)
        ys = (self.cy + self.vy * f * 1.6 + 22 * k * e * e).astype(F32)
        return chispas(xs, ys, np.full(len(xs), 0.85 * (1 - ss(1.0, self.dur, e)), F32), self.col, nitidas=False)

    def luces(self, t):
        """(J1) El estallido: un destello breve de su color (y las nubes de alrededor, encendidas)."""
        e = t - self.t0
        i = 0.07 * math.exp(-max(0.0, e) / 0.4) if 0 <= e <= self.dur else 0.0
        return [("cielo", tuple(float(v) for v in self.col[0]), i, self.cx, self.cy)] if i > 0.004 else []

    def brillos(self, t):
        e = t - self.t0
        if not 0 <= e <= self.dur:
            return []
        k = self.c.k
        return [(self.cx, self.cy + 22 * k * e * e, (55 + 45 * min(1.0, e)) * k, 0.2 * math.exp(-e / 0.45),
                 tuple(float(v) for v in self.col[0]))]


# ─────────────────────────── dirigible con pancarta ───────────────────────────


class Dirigible(cl.Evento):
    """Un dirigible hecho a mano (globo remendado, barquilla con ventanas cálidas, hélice y farol) que cruza despacio
    arrastrando una pancarta con el texto."""
    nombre = "dirigible"
    fps = 12

    def __init__(self, c, rng, t0, texto=None, escala=1.0, discreto=False, guirnalda=False):
        super().__init__(c, rng, t0)
        k = c.k
        self.e_ = escala
        self.L = 120 * k * escala
        self.guirnalda = guirnalda
        m = mascara_texto(texto, 22 * k * escala, max_ancho=0.45 * c.Wr) if texto and not discreto else None
        self.tiene_texto = m is not None
        mh, mw = m.shape if m is not None else (int(26 * k), int(140 * k))
        self.bw, self.bh = mw + int(24 * k), mh + int(12 * k)
        tela = np.zeros((self.bh, self.bw, 4), F32)
        sombra = np.linspace(1.0, 0.75, self.bh, dtype=F32)[:, None]
        tela[..., 0], tela[..., 1], tela[..., 2], tela[..., 3] = 0.34 * sombra, 0.29 * sombra, 0.22 * sombra, 1.0
        tela[:2], tela[-2:] = (0.2, 0.15, 0.1, 1.0), (0.2, 0.15, 0.1, 1.0)
        if m is not None:
            y0_, x0_ = (self.bh - mh) // 2, (self.bw - mw) // 2
            tinta = np.array((0.06, 0.035, 0.03), F32)
            z = tela[y0_ : y0_ + mh, x0_ : x0_ + mw, :3]
            z[:] = z * (1 - m[..., None]) + tinta * m[..., None]
        self.tela = tela
        self.der = rng.random() < 0.5
        self.y = c.en_y(rng.uniform(0.16, 0.3))
        self.recorrido = c.W + self.L + self.bw + 260 * k
        self.dur = rng.uniform(42, 56)
        self.hueco = 40 * k * escala
        self._casco = self._farol = None

    def sprites(self, t):
        c, k = self.c, self.c.k
        e = t - self.t0
        if not 0 <= e <= self.dur:
            return []
        avance = self.recorrido * e / self.dur
        L, bw, bh = self.L, self.bw, self.bh
        sgn = 1 if self.der else -1
        x = (-L / 2 - 30 * k + avance) if self.der else (c.W + L / 2 + 30 * k - avance)
        y = self.y + 4 * k * math.sin(e * 0.7)
        # pancarta ondeando, detrás del dirigible
        amp = 4 * k * self.e_
        cols = np.arange(bw, dtype=F32)
        dist = (bw - cols) if self.der else cols  # 0 junto a las cuerdas
        dyf = amp * (dist / bw) * np.sin(TAU * (dist / (60 * k)) - e * 3.0)
        i0 = np.floor(dyf).astype(int)
        f = (dyf - i0).astype(F32)[None, :, None]  # desplazamiento con decimales: bordes suaves, sin escalones
        alto = bh + 2 * int(amp) + 3
        banda = np.zeros((alto, bw, 4), F32)
        filas = np.arange(bh)[:, None] + int(amp) + 1 + i0[None, :]
        cc = cols.astype(int)[None, :]
        banda[filas, cc] += self.tela * (1 - f)
        banda[filas + 1, cc] += self.tela * f
        bx = x - sgn * (L / 2 + self.hueco) - (bw if self.der else 0)
        by = y - bh / 2 - amp - 1
        out = [cl.Sprite(bx, by, banda)]
        if self._casco is None:  # el casco no cambia: se dibuja una vez (la capa reutiliza su textura)
            self._casco = self.dibujar_casco()
            f0 = cl.punto(c, 100.0, 100.0, 6 * k, 0.12, (1.0, 0.75, 0.45), tapar=False)
            self._farol = (f0.arr, f0.x - 100.0, f0.y - 100.0)
        nave, ox, oy = self._casco
        out.append(cl.Sprite(x - ox, y - oy, nave))
        arr, dx, dy = self._farol
        out.append(cl.Sprite(x + sgn * L * 0.17 + dx, y + L * 0.3 + dy, arr))  # el resplandor del farol
        return out

    def dibujar_casco(self):
        """Cuerdas, casco, barquilla, hélice (girando tan rápido que se ve como un disco) y farol. → (rgba, ox, oy)"""
        k, L, bh = self.c.k, self.L, self.bh
        S = 2
        mw_, mh_ = int(L + self.hueco + 40 * k), int(L * 0.75)
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, mw_ * S, mh_ * S)
        ctx = cairo.Context(surf)
        ctx.scale(S, S)
        ox = mw_ - L / 2 - 20 * k if self.der else L / 2 + 20 * k  # el centro del casco dentro del recuadro
        oy = mh_ * 0.42
        ctx.translate(ox, oy)
        if not self.der:
            ctx.scale(-1, 1)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.set_source_rgba(0.12, 0.1, 0.09, 1)
        ctx.set_line_width(0.8 * k)
        for dyc in (-bh / 2 + 2, bh / 2 - 2):  # cuerdas a la pancarta
            ctx.move_to(-L * 0.46, 2 * k)
            ctx.line_to(-L / 2 - self.hueco, dyc)
            ctx.stroke()
        pat = cairo.LinearGradient(0, -L * 0.2, 0, L * 0.2)  # casco: oscuro, con la panza iluminada por el farol
        pat.add_color_stop_rgba(0, 0.07, 0.065, 0.065, 1)
        pat.add_color_stop_rgba(1, 0.2, 0.14, 0.1, 1)
        ctx.set_source(pat)
        ctx.save()
        ctx.scale(L / 2, L * 0.2)
        ctx.arc(0, 0, 1, 0, TAU)
        ctx.restore()
        ctx.fill()
        ctx.set_source_rgba(0.16, 0.13, 0.11, 1)  # costuras de los gajos
        ctx.set_line_width(0.6 * k)
        for f in (-0.55, -0.2, 0.15, 0.5):
            ctx.move_to(f * L / 2, -L * 0.2 * math.sqrt(max(0, 1 - f * f)))
            ctx.line_to(f * L / 2, L * 0.2 * math.sqrt(max(0, 1 - f * f)))
            ctx.stroke()
        ctx.set_source_rgba(0.08, 0.07, 0.07, 1)  # timones
        for s_ in (-1, 1):
            ctx.move_to(-L * 0.38, 0)
            ctx.line_to(-L * 0.56, s_ * L * 0.2)
            ctx.line_to(-L * 0.47, 0)
            ctx.close_path()
            ctx.fill()
        ctx.set_source_rgba(0.1, 0.08, 0.07, 1)  # barquilla
        ctx.rectangle(-L * 0.14, L * 0.21, L * 0.3, L * 0.075)
        ctx.fill()
        ctx.set_line_width(0.5 * k)
        for xr in (-0.1, 0.1):
            ctx.move_to(xr * L, L * 0.19)
            ctx.line_to(xr * L, L * 0.21)
            ctx.stroke()
        ctx.set_source_rgba(1.0, 0.72, 0.38, 1)  # ventanas
        for i in range(3):
            ctx.rectangle(-L * 0.1 + i * L * 0.075, L * 0.226, L * 0.04, L * 0.03)
            ctx.fill()
        ctx.set_source_rgba(1.0, 0.85, 0.55, 1)  # farol
        ctx.arc(L * 0.17, L * 0.3, 1.4 * k * self.e_, 0, TAU)
        ctx.fill()
        ctx.set_source_rgba(0.6, 0.6, 0.62, 0.35)  # hélice, girando: un disco borroso
        ctx.save()
        ctx.translate(-L * 0.17, L * 0.245)
        ctx.scale(0.35, 1)
        ctx.arc(0, 0, L * 0.045 + 0.6 * k, 0, TAU)
        ctx.restore()
        ctx.fill()
        if self.guirnalda:  # la versión del mismo día: una guirnalda de luces
            for i in range(9):
                f = -0.8 + i * 0.2
                ctx.set_source_rgba(*((1.0, 0.5, 0.4) if i % 3 == 0 else (1.0, 0.9, 0.5) if i % 3 == 1 else (0.5, 0.8, 1.0)), 1)
                ctx.arc(f * L / 2, L * 0.2 * math.sqrt(max(0, 1 - f * f)) * 0.75, 1.1 * k, 0, TAU)
                ctx.fill()
        surf.flush()
        a_ = np.ndarray((mh_ * S, mw_ * S, 4), np.uint8, surf.get_data()).astype(F32) / 255
        a_ = a_.reshape(mh_, S, mw_, S, 4).mean(axis=(1, 3))
        nave = np.concatenate([a_[..., [2, 1, 0]], a_[..., 3:4]], -1)
        return nave, ox, oy


# ─────────────────────────── cumpleaños ───────────────────────────


class FugazNombre(cl.Evento):
    """Unos días antes de un cumpleaños: una estrella fugaz que deja escrito el nombre."""
    nombre = "fugaz_nombre"
    fps = 30

    def __init__(self, c, rng, t0, texto, discreto=False):
        super().__init__(c, rng, t0)
        k = c.k
        self.m = None if discreto else mascara_texto(texto, 54 * k, max_ancho=0.5 * c.Wr)
        self.tiene_texto = self.m is not None
        mh, mw = self.m.shape if self.m is not None else (int(40 * k), int(260 * k))
        self.x0 = c.en_x(rng.uniform(0.18, 0.72)) - mw / 2
        self.y0 = c.en_y(rng.uniform(0.12, 0.3))
        self.mw, self.mh = mw, mh
        self.vuelo = 2.6
        self.dur = self.vuelo + 6.0

    def sprites(self, t):
        c, k = self.c, self.c.k
        e = t - self.t0
        if not 0 <= e <= self.dur:
            return []
        p = min(1.0, e / self.vuelo)
        hx = self.x0 - 40 * k + (self.mw + 80 * k) * p
        hy = self.y0 + self.mh * 0.55 + 8 * k * math.sin(p * 3)
        out = []
        if e < self.vuelo + 0.4:
            b = 0.85 * (1 - ss(self.vuelo, self.vuelo + 0.4, e))
            out += cl.limpiar([cl.punto(c, hx, hy, 1.2 * k, b, (1, 0.97, 0.9)), cl.punto(c, hx, hy, 6 * k, 0.12 * b, ORO),
                               cl.trazo(c, (hx - 70 * k, hy), (hx, hy), 0.9 * k, lambda s: 0.4 * b * s**2, (1, 0.9, 0.7))])
        if self.m is not None:
            visto = np.clip((hx - self.x0 - np.arange(self.mw)) / (30 * k), 0, 1)[None, :]  # se escribe tras la cabeza
            apaga = 1 - ss(self.vuelo + 3.0, self.dur, e)
            luz = self.m * visto * F32(0.5 * apaga)
            capa = luz[..., None] * np.array((1.0, 0.9, 0.72), F32)
            capa += np.roll(capa, 1, 0) * 0.3 + np.roll(capa, -1, 1) * 0.3  # un poco de resplandor
            out.append(cl.Sprite(self.x0, self.y0, cl.rgba(capa, np.zeros(luz.shape, F32))))
        return out


class Farolillos:
    """El día de un cumpleaños: farolillos de papel encendidos junto a la hoguera, colgados de una cuerda."""

    COLORES = [(1.0, 0.45, 0.3), (1.0, 0.75, 0.35), (0.95, 0.4, 0.55), (1.0, 0.6, 0.25), (0.9, 0.85, 0.45)]

    def __init__(self, c):
        self.c = c
        k = c.k
        ax, ay = float(c.arbol_hamaca[0]), float(c.arbol_hamaca[1])
        self.a = (ax - 2 * k, ay - 64 * k)  # en el árbol de la hamaca
        px = c.fx + 62 * k
        self.poste = (px, float(c.cupula[int(px)]) + 14 * k)
        self.b = (px, self.poste[1] - 40 * k)  # en un palo junto al fuego
        self.n = 5

    def cuerda(self, s):
        (ax, ay), (bx, by) = self.a, self.b
        return ax + (bx - ax) * s, ay + (by - ay) * s + 22 * self.c.k * 4 * s * (1 - s)

    def sprites(self, t):
        clave = int(t * 6)
        if getattr(self, "_cache", (None,))[0] != clave:
            self._cache = (clave, self._sprites(t))
        return self._cache[1]

    S = 2  # se dibuja al doble y se reduce

    def _lienzo(self, x0, y0, w, h, pintar):
        """pintar(ctx) en un recuadro de la escena → Sprite."""
        S = self.S
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w * S, h * S)
        ctx = cairo.Context(surf)
        ctx.scale(S, S)
        ctx.translate(-x0, -y0)
        pintar(ctx)
        surf.flush()
        a = np.ndarray((h * S, w * S, 4), np.uint8, surf.get_data()).astype(F32) / 255
        a = a.reshape(h, S, w, S, 4).mean(axis=(1, 3))
        return cl.Sprite(x0, y0, np.concatenate([a[..., [2, 1, 0]], a[..., 3:4]], -1))

    def _cuerda_y_palo(self):
        k = self.c.k
        xs = [self.a[0], self.b[0], self.poste[0]]
        ys = [self.a[1], self.b[1], self.poste[1]]
        x0, y0 = int(min(xs) - 12 * k), int(min(ys) - 10 * k)

        def pintar(ctx):
            ctx.set_source_rgba(*(float(v) for v in self.c.telescopio_color), 1)
            ctx.set_line_width(0.7 * k)
            for i in range(31):
                (ctx.move_to if i == 0 else ctx.line_to)(*self.cuerda(i / 30))
            ctx.stroke()
            ctx.set_line_width(1.6 * k)  # el palo
            ctx.move_to(*self.poste)
            ctx.line_to(*self.b)
            ctx.stroke()
            for i in range(self.n):  # los hilos de los que cuelgan
                x, y = self._sitio(i)
                ctx.move_to(x, y - 6 * k)
                ctx.line_to(x, y - 4.5 * k)
                ctx.stroke()
        return self._lienzo(x0, y0, int(max(xs) - x0 + 12 * k), int(max(ys) - y0 + 14 * k), pintar)

    def _sitio(self, i):
        x, y = self.cuerda((i + 0.7) / (self.n + 0.4))
        return x, y + 6 * self.c.k

    def _farolillo(self, i, fl):
        k = self.c.k
        x, y = self._sitio(i)
        col = self.COLORES[i % len(self.COLORES)]

        def pintar(ctx):
            pat = cairo.RadialGradient(x, y, 0, x, y, 5 * k)
            pat.add_color_stop_rgba(0, min(1, col[0] * 1.0 * fl), min(1, col[1] * 0.95 * fl), min(1, col[2] * 0.8 * fl), 1)
            pat.add_color_stop_rgba(1, col[0] * 0.45 * fl, col[1] * 0.35 * fl, col[2] * 0.3 * fl, 1)
            ctx.set_source(pat)
            ctx.save()
            ctx.translate(x, y)
            ctx.scale(4.2 * k, 5.2 * k)
            ctx.arc(0, 0, 1, 0, TAU)
            ctx.restore()
            ctx.fill()
            ctx.set_source_rgba(col[0] * 0.3, col[1] * 0.2, col[2] * 0.2, 1)
            ctx.rectangle(x - 2 * k, y - 5.6 * k, 4 * k, 1 * k)
            ctx.rectangle(x - 2 * k, y + 4.8 * k, 4 * k, 1 * k)
            ctx.fill()
        x0, y0 = int(x - 5 * k) - 1, int(y - 6.5 * k) - 1
        return self._lienzo(x0, y0, int(10 * k) + 4, int(13 * k) + 4, pintar)

    def _sprites(self, t):
        """(R5) La cuerda y el palo, una vez; cada farolillo, por pasos de su llama que no se notan (1/128): están puestos todo
        el día y solo cambia su luz."""
        c, k = self.c, self.c.k
        mem = self.__dict__.setdefault("_dibujos", {})
        if "cuerda" not in mem:
            mem["cuerda"] = self._cuerda_y_palo()
        out, halos = [mem["cuerda"]], []
        for i in range(self.n):
            p = round(128 * (0.85 + 0.15 * math.sin(t * (3.1 + i) + i * 1.7) * math.sin(t * 1.3 + i)))
            if (i, p) not in mem:
                fl = p / 128
                x, y = self._sitio(i)
                col = self.COLORES[i % len(self.COLORES)]
                yg = float(c.cupula[int(x)]) + 10 * k  # su luz, en el suelo
                mem[i, p] = (self._farolillo(i, fl), cl.limpiar([cl.punto(c, x, y, 9 * k, 0.07 * fl, col, tapar=False),
                                                                 cl.punto(c, x, yg, 22 * k, 0.035 * fl, col, tapar=False)]))
            out.append(mem[i, p][0])
            halos += mem[i, p][1]
        return out + halos


class FarolillosEvento(cl.Evento):
    """Para las pruebas: los farolillos unos segundos."""
    nombre = "farolillos"
    fps = 8

    def __init__(self, c, rng, t0, dur=12.0):
        super().__init__(c, rng, t0)
        self.f = Farolillos(c)
        self.dur = dur

    def sprites(self, t):
        return self.f.sprites(t) if 0 <= t - self.t0 <= self.dur else []


# ─────────────────────────── celebraciones ───────────────────────────


class TicLuciernagas(cl.Evento):
    nombre = "tic_luciernagas"
    fps = 15

    def __init__(self, c, rng, t0):
        super().__init__(c, rng, t0)
        k = c.k
        cx = c.fx + rng.uniform(220, 420) * k
        cy = float(c.cupula[int(cx)]) - rng.uniform(120, 170) * k
        self.obj = puntos_tic(40, cx, cy, 95 * k)
        self.ini = [(c.fx + rng.uniform(40, 560) * k, rng.uniform(-10, 40) * k) for _ in self.obj]
        self.fase = rng.uniform(0, TAU, len(self.obj))
        self.cx, self.cy = cx, cy
        self.dur = 15.0

    def sprites(self, t):
        c, k = self.c, self.c.k
        e = t - self.t0
        if not 0 <= e <= self.dur:
            return []
        junta = ss(0.5, 4.5, e) * (1 - ss(10, 14, e))
        q = 2
        x0, y0 = int(self.cx - 330 * k), int(self.cy - 140 * k)
        w, h = int(660 * k / q), int(330 * k / q)
        capa = np.zeros((h, w, 3), F32)
        for (tx, ty), (sx_, dy), ph in zip(self.obj, self.ini, self.fase):
            x0_ = sx_ + 8 * k * math.sin(e * 0.5 + ph)
            y0_ = float(c.cupula[int(min(max(sx_, 0), c.W - 1))]) + dy
            x = x0_ + (tx + 2 * k * math.sin(e * 2 + ph) - x0_) * junta
            y = y0_ + (ty + 2 * k * math.cos(e * 1.7 + ph) - y0_) * junta - ss(10, 15, e) * 50 * k
            luz = (0.45 + 0.55 * junta) * (1 - ss(13, 15, e)) * ss(0, 1, e)
            g.gauss(capa, (x - x0) / q, (y - y0) / q, 0.55, 0.55 * luz, g.LUCIERNAGA, corte=3)
            g.gauss(capa, (x - x0) / q, (y - y0) / q, 2.4, 0.06 * luz, g.LUCIERNAGA)
        return [cl.Sprite(x0, y0, cl.rgba(capa, np.zeros((h, w), F32)), escala=q)]


class Rafaga(cl.Evento):
    nombre = "rafaga"
    fps = 30

    def __init__(self, c, rng, t0):
        super().__init__(c, rng, t0)
        ang = rng.uniform(0, TAU)
        self.fugaces = []
        for i in range(int(rng.integers(7, 11))):
            f = cl.Fugaz(c, rng, t0 + i * rng.uniform(0.15, 0.45), angulo=ang + rng.normal(0, 0.2), lenta=rng.random() < 0.3,
                         brillo=rng.uniform(0.35, 0.8))
            f.color = (0.7, 1.0, 0.75) if rng.random() < 0.6 else (0.9, 0.95, 1.0)
            self.fugaces.append(f)
        self.dur = max(f.t0 + f.dur for f in self.fugaces) - t0

    def sprites(self, t):
        return sum((f.sprites(t) for f in self.fugaces if f.t0 <= t <= f.fin()), [])

    def brillos(self, t):
        return sum((cl.brillo_fugaz(f, t) for f in self.fugaces), [])


class Constelaciones(cl.Evento):
    """Las constelaciones se encienden una a una; desde la última estrella se dibuja un tic."""
    nombre = "constelaciones"
    fps = 15

    def __init__(self, c, rng, t0):
        super().__init__(c, rng, t0)
        self.lineas = [tuple(map(float, l_)) for l_ in np.asarray(c.constelaciones).reshape(-1, 4)]
        self._hechas = {}  # línea → su sprite (con sus dos estrellas) a fuerza 1: al encenderse y apagarse, la opacidad (d9)
        self.paso = 0.4
        self.t_tic = len(self.lineas) * self.paso + 0.4
        x, y = (self.lineas[-1][2], self.lineas[-1][3]) if self.lineas else (c.en_x(0.4), c.en_y(0.3))
        k = c.k
        self.tic = [(x, y), (x + 28 * k, y + 30 * k), (x + 82 * k, y - 46 * k)]
        self.tic = [(p[0] - 28 * k, p[1] - 30 * k) for p in self.tic]  # que el tic acabe en la última estrella
        self.dur = self.t_tic + 6.0

    def sprites(self, t):
        c, k = self.c, self.c.k
        e = t - self.t0
        if not 0 <= e <= self.dur:
            return []
        apaga = 1 - ss(self.dur - 2.0, self.dur, e)
        out = []
        for i, (ax, ay, bx, by) in enumerate(self.lineas):
            f = ss(i * self.paso, i * self.paso + 0.5, e) * apaga
            if f > 0.01:
                if i not in self._hechas:
                    self._hechas[i] = cl.sumar([cl.trazo(c, (ax, ay), (bx, by), 1.0 * k, lambda s: 0.22 + 0 * s, (0.7, 0.85, 1.0)),
                                                cl.punto(c, ax, ay, 2.5 * k, 0.2, (0.8, 0.9, 1.0)),
                                                cl.punto(c, bx, by, 2.5 * k, 0.2, (0.8, 0.9, 1.0))])
                h = self._hechas[i]
                if h is not None:
                    out.append(cl.Sprite(h.x, h.y, h.arr, opacidad=f))
        q = e - self.t_tic
        if q > 0:
            a, b, d = self.tic
            p1, p2 = min(1.0, q / 0.35), min(1.0, max(0.0, (q - 0.35) / 0.55))
            out.append(cl.trazo(c, a, (a[0] + (b[0] - a[0]) * p1, a[1] + (b[1] - a[1]) * p1), 1.6 * k,
                                lambda s: 0.5 * apaga + 0 * s, VERDE))
            if p2 > 0:
                out.append(cl.trazo(c, b, (b[0] + (d[0] - b[0]) * p2, b[1] + (d[1] - b[1]) * p2), 1.6 * k,
                                    lambda s: 0.5 * apaga + 0 * s, VERDE))
        return cl.limpiar(out)


class Pirueta(cl.Nave):
    """La nave pequeña cruza haciendo un rizo y deja una estela verde."""
    nombre = "pirueta"

    def __init__(self, c, rng, t0):
        super().__init__(c, rng, t0, modo="cruza")
        k = c.k
        self.dur = 26.0
        y = c.en_y(rng.uniform(0.18, 0.32))
        self.A, self.B = (-60 * k, y), (c.W + 60 * k, y - rng.uniform(0, 60) * k)
        self.color_estela = (0.45, 1.0, 0.55)
        self.r_rizo = 70 * k

    def espejo_en(self, rumbo):
        return False  # (cruza siempre hacia la derecha; en el rizo da la vuelta entera: sin cambiar de lado)

    def pose(self, e):
        p = e / self.dur
        x = self.A[0] + (self.B[0] - self.A[0]) * p
        y = self.A[1] + (self.B[1] - self.A[1]) * p
        rumbo = math.atan2(self.B[1] - self.A[1], self.B[0] - self.A[0])
        r0, r1 = 0.42, 0.58  # el rizo, en medio
        if r0 < p < r1:
            q = (p - r0) / (r1 - r0)
            a = TAU * q
            x += self.r_rizo * math.sin(a) - (self.B[0] - self.A[0]) * (p - r0) * 0.9
            y += -self.r_rizo * (1 - math.cos(a))
            rumbo -= a
        return x, y, rumbo, 0.85, 1.0, 1.0


class Brindis(cl.Evento):
    """Quien está en la hamaca levanta el brazo, como brindando."""
    nombre = "brindis"
    fps = 12

    def __init__(self, c, rng, t0):
        super().__init__(c, rng, t0)
        self.dur = 9.0
        c.brindis = (t0, self.dur)


class AuroraVerde(cl.Aurora):
    """Un destello de aurora verde que recorre el horizonte de un lado a otro."""
    nombre = "aurora_verde"

    def __init__(self, c, rng, t0):
        super().__init__(c, rng, t0)
        self.dur = 26.0
        self.izq = rng.random() < 0.5

    def nivel(self, e):
        return ss(0, 3, e) * (1 - ss(self.dur - 5, self.dur, e))

    def sprites(self, t):
        e = t - self.t0
        if not 0 <= e <= self.dur:
            return []
        p = e / self.dur
        centro = (0.05 + 0.9 * p) if self.izq else (0.95 - 0.9 * p)
        self.x0, self.x1 = centro - 0.2, centro + 0.2
        spr = super().sprites(t)
        for s in spr:  # solo verde y algo más intenso
            s.arr = s.arr * np.array((0.6, 1.5, 0.9, 1.0), F32)
        return spr

    def luces(self, t):
        f = self.nivel(t - self.t0)
        return [("cielo", (0.3, 1.0, 0.5), 0.05 * f)] if f > 0.01 else []


class Avivar(cl.Evento):
    """Después de celebrar, la hoguera crece y chisporrotea más durante unos minutos y vuelve a su estado del ciclo."""
    nombre = "avivar"
    fps = 12

    def __init__(self, c, rng, t0, minutos=None):
        super().__init__(c, rng, t0)
        self.dur = 60 * (minutos if minutos is not None else config().get("celebraciones", {}).get("avivar_min", 3))
        fr = np.asarray(c.llamas_extra, F32) / 255
        self.frames = [cl.rgba(f, np.zeros(f.shape[:2], F32)) for f in fr]

    def fuerza(self, t):
        e = t - self.t0
        return ss(0, 3, e) * (1 - ss(self.dur * 0.35, self.dur, e))

    def sprites(self, t):
        c = self.c
        f = self.fuerza(t)
        if f <= 0.01:
            return []
        i = int((t * 12) % len(self.frames))
        x, y = float(c.llamas_xy[0]), float(c.llamas_xy[1])
        vida = g.vida_fuego(int((t % g.SEGUNDOS_CICLO) // cl.PASO_S))
        out = [cl.Sprite(x, y, self.frames[i], opacidad=min(1.0, 0.55 * f * (0.5 + 0.5 * vida)))]
        ch = c.chispas_extra(t, 1.0)
        ch.opacidad = min(1.0, f)
        return out + [ch]

    def luces(self, t):
        f = self.fuerza(t)
        I = g.Escena.intensidad_fuego((t / g.BUCLE_S) % 1)
        return [("fuego", None, 0.25 * f * I)] if f > 0.01 else []


CELEBRACIONES = {
    "tic_fuegos": lambda c, r, t0: Fuegos(c, r, t0, tic=True, color=VERDE),
    "tic_luciernagas": TicLuciernagas,
    "rafaga": Rafaga,
    "constelaciones": Constelaciones,
    "pirueta": Pirueta,
    "brindis": Brindis,
    "aurora_verde": AuroraVerde,
    "cohete_tic": lambda c, r, t0: Fuegos(c, r, t0, tic=True, color=(0.6, 1.0, 0.5), escala=2.3, cohetes=3),
}


def celebraciones_que_no(tiempo, sol_alt):
    """(J4) Las celebraciones que ahora no se verían: las del cielo, tapado o de día; las luciérnagas, lloviendo o de
    día. (Las demás salen siempre: celebran algo.)"""
    out = set()
    if sol_alt > -6 or cl.con_este_tiempo("constelacion", tiempo) < 0.3:
        out |= {"constelaciones", "rafaga", "aurora_verde"}
    if sol_alt > -4 or cl.con_este_tiempo("corazon", tiempo) <= 0:
        out.add("tic_luciernagas")
    return out


def elegir_celebracion(rng, anterior=None, importante=False, cuantas=1, evitar=()):
    """Una celebración al azar según su rareza, nunca la misma dos veces seguidas (ni las de evitar)."""
    cfg = config().get("celebraciones", {})
    rarezas = dict(cfg.get("rarezas", {"comun": 0.62, "poco_comun": 0.25, "rara": 0.12, "legendaria": 0.01}))
    if importante:
        rarezas["rara"] = rarezas.get("rara", 0) * cfg.get("importantes_rara", 2.5)
    if cuantas > 1:  # varias juntas: algo más grande
        rarezas["comun"] = rarezas.get("comun", 0) * 0.5
    cat = {n: d for n, d in cfg.get("catalogo", {}).items() if d.get("activa", True) and n != anterior and n not in evitar}
    pesos = {n: rarezas.get(d.get("rareza", "comun"), 0) * d.get("peso", 1.0) /
             max(1, sum(1 for e in cat.values() if e.get("rareza") == d.get("rareza"))) for n, d in cat.items()}
    total = sum(pesos.values())
    if total <= 0:
        return "tic_fuegos"
    r = rng.random() * total
    for n, p in pesos.items():
        r -= p
        if r <= 0:
            return n
    return n


def crear_celebracion(c, rng, t0, nombre, texto=None, discreto=False):
    """Los eventos de una celebración (y su texto opcional). La legendaria vive en unicos.py."""
    if nombre == "legendaria":
        import unicos
        evs = [unicos.leyenda(c, rng, t0)]
    else:
        evs = [CELEBRACIONES[nombre](c, rng, t0)]
    if texto and not discreto:
        evs.append(Fuegos(c, rng, t0 + 1.5, texto=texto, color=(0.75, 1.0, 0.8), escala=0.75, sin_cohete=True,
                          centro=(c.en_x(rng.uniform(0.3, 0.5)), c.en_y(0.14))))
    return evs


# ─────────────────────────── el gestor: qué sale y cuándo ───────────────────────────

PRIORIDAD = ["examen", "entrega", "proyecto", "evento", "tarea", "cumpleaños"]


def texto_aviso(a):
    d = a["dias"]
    cuando_ = cuando(d)
    if d == 0 and a.get("hora"):
        cuando_ = f"hoy, {a['hora']}"
    return f"{a['titulo']} · {cuando_}"


def receta_aviso(a, animacion, discreto):
    """Una función (cielo, rng, t0) → eventos, para crear el mismo aviso en cada cielo."""
    hoy_ = a["dias"] == 0
    texto = None if discreto else texto_aviso(a)
    if animacion == "fuegos":
        return lambda c, r, t0: [Fuegos(c, r, t0, texto=texto, escala=1.35 if hoy_ else 1.0, cohetes=3 if hoy_ else 0,
                                        discreto=discreto)]
    if animacion == "dirigible":
        return lambda c, r, t0: [Dirigible(c, r, t0, texto=texto, escala=1.3 if hoy_ else 1.0, guirnalda=hoy_,
                                           discreto=discreto)]
    if animacion == "fugaz_nombre":
        return lambda c, r, t0: [FugazNombre(c, r, t0, a["titulo"], discreto=discreto)]
    return None


class Gestor:
    """Decide qué aviso o celebración sale y cuándo (sin GTK: cielo_vivo lo llama y se puede probar solo).

    Avisos: como mucho uno cada max_cada_min; el mismo, cada cada_horas (el mismo día, la mitad); las obligaciones
    solo mientras usas el equipo (nivel de contemplación ≈ 0), las fechas positivas también al contemplar.
    Celebraciones: cada tarea una sola vez en la vida (aunque la desmarques y la vuelvas a marcar), las seguidas
    juntas en una mayor, nunca la misma celebración dos veces seguidas."""

    def __init__(self, ruta_estado, rng=None):
        self.ruta = Path(ruta_estado)
        self.rng = rng or np.random.default_rng()
        try:
            import json
            d = json.loads(self.ruta.read_text())
        except (OSError, ValueError):
            d = {}
        self.ultimo_id = d.get("ultimo_id")
        self.celebrados = list(d.get("celebrados", []))
        self.ultimo_aviso = d.get("ultimo_aviso", 0.0)
        self.mostrados = d.get("mostrados", {})
        self.ultima_cel = d.get("ultima_celebracion")
        self.notas_vistas = set(d["notas_vistas"]) if "notas_vistas" in d else None
        self.notas, self.enlaces, self.dias, self.notas_nuevas, self.version_datos = None, [], None, [], 0
        self.pend = []
        self.t_sin = -1e9  # cuándo se miró por última vez sin ningún aviso que dar
        self._guardado = None  # lo último escrito en el estado
        self.registro = (None, None)  # (fecha, ¿escrito?) de la última lectura; None: no se sabe
        self.registro_sabido = (None, None)  # la última que se supo: una lectura fallida en medio no se come la celebración
        self.cola = []  # tareas hechas esperando su celebración: (t detectada, dict)
        self.t_arranque = None

    def guardar(self):
        import json
        self.celebrados = self.celebrados[-3000:]
        hace_mucho = __import__("time").time() - 30 * 86400
        self.mostrados = {k: v for k, v in self.mostrados.items() if v > hace_mucho}
        datos = dict(ultimo_id=self.ultimo_id, celebrados=self.celebrados, ultimo_aviso=self.ultimo_aviso,
                     mostrados=self.mostrados, ultima_celebracion=self.ultima_cel,
                     **({"notas_vistas": sorted(self.notas_vistas)} if self.notas_vistas is not None else {}))
        texto = json.dumps(datos)
        if texto == self._guardado and self.ruta.exists():  # (se llama en cada lectura del panel: casi nunca cambia nada)
            return
        try:
            tmp = self.ruta.with_suffix(".tmp")
            tmp.write_text(texto)
            tmp.replace(self.ruta)
            self._guardado = texto
        except OSError:
            pass

    # — lectura (en un hilo aparte: solo E/S, no toca el estado) —
    @staticmethod
    def leer(desde_id, hoy=None):
        import panel
        tipos = config().get("tipos", {})
        pend = panel.pendientes(tipos, hoy=hoy)
        hoy = hoy or dt.date.today()
        reg = panel.registro_escrito(hoy) if registro_activo() else None
        extra = dict(notas=panel.notas() if config().get("conocimiento", {}).get("activa", True) else None,
                     dias=panel.dias_repaso() if config().get("racha", {}).get("activa", True) else None)
        if desde_id is None:
            return pend, [], panel.ultimo_id(), (hoy, reg), extra
        maximo = panel.ultimo_id()
        if maximo is not None and maximo < desde_id:  # el panel se restauró de una copia: empezar desde ahí
            desde_id = maximo
        comp, ultimo = panel.completadas(desde_id)
        return pend, comp, ultimo, (hoy, reg), extra

    # — aplicar lo leído (hilo principal) —
    def leido(self, t, pend, comp, ultimo, registro=(None, None), extra=None):
        self.pend, self.t_sin = pend, -1e9
        extra = extra or {}
        self.notas_nuevas = []
        if extra.get("notas") is not None:
            self.notas, self.enlaces = extra["notas"]
            ids = [n["id"] for n in self.notas]
            if self.notas_vistas is None:  # la primera vez, todas se encienden sin destello
                self.notas_vistas = set(ids)
            else:
                self.notas_nuevas = [i for i in ids if i not in self.notas_vistas]
                self.notas_vistas |= set(ids)
            self.version_datos += 1
        if extra.get("dias") is not None and extra["dias"] != self.dias:
            self.dias = extra["dias"]
            self.version_datos += 1
        self.registro = registro
        if registro[1] is not None:
            self.registro_sabido = registro
        nuevas = []
        if ultimo is not None:
            if self.ultimo_id is None:  # la primera vez: nada de celebrar lo de antes
                comp = []
            self.ultimo_id = ultimo
        for c_ in comp:
            if c_["item_id"] in self.celebrados:
                continue  # desmarcada y vuelta a marcar: ya se celebró
            self.celebrados.append(c_["item_id"])
            if c_.get("at") and t - c_["at"] > 600:
                continue  # hecha hace rato (el fondo no estaba en marcha): no se celebra tarde
            self.cola.append((t, c_))
            nuevas.append(c_)
        self.guardar()
        return nuevas

    def cumple_hoy(self, t):
        """Los cumpleaños de hoy (se mira una vez cada 10 s, no en cada fotograma)."""
        import cielo
        if getattr(self, "_cumple", (None,))[0] != (int(t // 10), cielo.FECHA_FORZADA):
            self._cumple = ((int(t // 10), cielo.FECHA_FORZADA),
                            [f["nombre"] for f in cielo.fechas_anuales() if f["tipo"] == "cumpleaños" and cielo.toca_hoy(f["dia"], t)])
        return self._cumple[1]

    def candidatos(self, t, nivel):
        import cielo
        tipos = config().get("tipos", {})
        out = list(self.pend)
        cfg_c = tipos.get("cumpleaños", {})
        hoy_ = dt.date.fromtimestamp(t)
        if cielo.FECHA_FORZADA:
            mm, dd = map(int, cielo.FECHA_FORZADA.split("-"))
            hoy_ = hoy_.replace(month=mm, day=dd)
        for f in cielo.fechas_anuales():
            if f["tipo"] != "cumpleaños":
                continue
            mm, dd = map(int, f["dia"].split("-"))
            dia = cielo.proxima_fecha(mm, dd, hoy_)  # el 29-02, bien llevado en cualquier año
            dias = (dia - hoy_).days
            if 1 <= dias <= cfg_c.get("antelacion_dias", 5):
                out.append(dict(clave=f"cu{f['nombre']}{dia.year}", tipo="cumpleaños", titulo=f["nombre"], dias=dias,
                                fecha=dia, hora=None))
        validos = []
        for a in out:
            cfg = tipos.get(a["tipo"], {})
            anim = cfg.get("antes", "fugaz_nombre") if a["tipo"] == "cumpleaños" else cfg.get("animacion", "")
            if not anim:
                continue
            if cfg.get("obligacion", True) and nivel > 0.05:
                continue  # las obligaciones, solo mientras usas el equipo
            cada = cfg.get("cada_horas", 4) * 3600 * (0.5 if a["dias"] == 0 else 1.0)
            if t - self.mostrados.get(a["clave"], 0) < cada:
                continue
            validos.append((a["dias"], PRIORIDAD.index(a["tipo"]) if a["tipo"] in PRIORIDAD else 9, a, anim))
        validos.sort(key=lambda v: v[:2])
        return validos

    def recordar_registro(self, t, discreto):
        """Con el reloj local de verdad. Tras una pausa solo se muestra un aviso y el siguiente espera una hora."""
        ahora = dt.datetime.fromtimestamp(t)
        fin = ahora + dt.timedelta(seconds=registro.DURACION)
        if ahora.hour < 19 or fin.date() != ahora.date():
            return None
        fecha, escrito = self.registro
        if fecha != ahora.date() or escrito is not False or not registro_activo():
            return None
        if 0 <= t - self.mostrados.get("registro", 0) < 3600:  # (si el reloj va hacia atrás, el del futuro no cuenta)
            return None
        self.mostrados["registro"] = t
        self.guardar()
        return "diario" if discreto else str(self.rng.choice(registro.OPCIONES))

    def aviso(self, t, nivel, discreto, ocupado=False):
        """El aviso que toca ahora (una receta) o None."""
        if self.t_arranque is None:
            self.t_arranque = t
        gen = config().get("general", {})
        if not gen.get("avisos", True):  # interruptor del menú: sin avisos de Panel Maestro
            return None
        if ocupado or t - self.t_arranque < 90 or t - self.ultimo_aviso < gen.get("max_cada_min", 20) * 60:
            return None
        if 0 <= t - self.t_sin < 5:  # (R5: hace nada no había ninguno y no ha llegado una lectura nueva)
            return None
        cands = self.candidatos(t, nivel)
        if not cands:
            self.t_sin = t
            return None
        _, _, a, anim = cands[0]
        rec = receta_aviso(a, anim, discreto)
        if rec is None:
            return None
        self.ultimo_aviso = t
        self.mostrados[a["clave"]] = t
        self.guardar()
        return rec, texto_aviso(a) if not discreto else f"({a['tipo']}, discreto)"

    def celebracion(self, t, discreto, ocupado=False):
        """La celebración que toca ahora (receta, descripción) o None. Junta las hechas seguidas."""
        if not self.cola:
            return None
        cfg = config().get("celebraciones", {})
        if not cfg.get("activa", True):  # interruptor del menú: sin celebraciones (se apuntan igual: no salen luego)
            self.cola = []
            return None
        primera, ultima = self.cola[0][0], self.cola[-1][0]
        if t - ultima > 900:  # no se pudo ver (pantalla completa, batería…): no se celebra tan tarde
            self.cola = []
            return None
        if t - ultima < cfg.get("agrupar_s", 8) and t - primera < 40:
            return None  # quizá venga otra: se juntan
        if ocupado and t - primera < 120:
            return None
        hechas = [c_ for _, c_ in self.cola][:20]
        self.cola = []
        n = len(hechas)
        importante = any(c_.get("tipo") in ("entrega", "examen") for c_ in hechas)
        nombre = elegir_celebracion(self.rng, self.ultima_cel, importante, n, getattr(self, "evitar", ()))
        self.ultima_cel = nombre
        self.guardar()
        texto = None
        if not discreto:
            if n > 1:
                texto = cfg.get("texto_varias", "¡{n} de golpe!").format(n=n)
            elif self.rng.random() < cfg.get("con_texto", 0.6):
                c_ = hechas[0]
                if c_.get("tipo") == "entrega" and c_.get("asignatura") and cfg.get("textos_entrega"):
                    texto = str(self.rng.choice(cfg["textos_entrega"])).format(asignatura=c_["asignatura"])
                elif cfg.get("textos"):
                    texto = str(self.rng.choice(cfg["textos"]))
        minutos = cfg.get("avivar_min", 3) * min(2.0, 1 + 0.25 * (n - 1))
        extra_rafaga = n >= 3 and nombre != "rafaga"

        def receta(c, r, t0):
            evs = crear_celebracion(c, r, t0, nombre, texto=texto, discreto=discreto)
            if extra_rafaga:
                evs.append(Rafaga(c, r, t0 + 2.0))
            evs.append(Avivar(c, r, t0 + 3.0, minutos=minutos))
            return evs
        desc = f"{nombre}{' (importante)' if importante else ''}, {n} tarea{'s' if n > 1 else ''}"
        return receta, desc


def receta_forzada(orden, discreto):
    """outer-evento --aviso / --celebrar: para ver uno en el fondo real sin esperar. → (receta, descripción)"""
    if "aviso" in orden:
        tipo, titulo, dias = orden["aviso"]
        dias = int(dias)
        a = dict(tipo=tipo, titulo=titulo, dias=dias, hora=None)
        anim = {"examen": "fuegos", "entrega": "dirigible", "cumpleaños": "fugaz_nombre"}.get(tipo, "fuegos")
        if tipo == "cumpleaños" and dias == 0:
            return (lambda c, r, t0: [FarolillosEvento(c, r, t0, dur=60)]), "farolillos (1 min)"
        return receta_aviso(a, anim, discreto), texto_aviso(a)
    nombre = orden.get("celebrar") or "rafaga"
    if nombre not in CELEBRACIONES:
        return None
    texto = None if discreto else "¡Hecho!"
    return (lambda c, r, t0: crear_celebracion(c, r, t0, nombre, texto=texto, discreto=discreto)
            + [Avivar(c, r, t0 + 3.0, minutos=1)]), f"{nombre} (forzada)"


def registro_activo():
    # Conserva el interruptor de las antiguas nubes, también en ajustes.json.
    return config().get("nubes", {}).get("activa", True)


def receta_celebracion_pequena(gestor):
    """Al completar el registro: una celebración común, sin texto, sin hoguera avivada larga."""
    cfg = config().get("celebraciones", {})
    comunes = [n for n, d in cfg.get("catalogo", {}).items() if d.get("rareza") == "comun" and d.get("activa", True)
               and n in CELEBRACIONES and n != gestor.ultima_cel and n not in getattr(gestor, "evitar", ())] or ["tic_fuegos"]
    nombre = str(gestor.rng.choice(comunes))
    gestor.ultima_cel = nombre
    return (lambda c, r, t0: [CELEBRACIONES[nombre](c, r, t0), Avivar(c, r, t0 + 3.0, minutos=1.5)]), f"{nombre} (registro escrito)"
