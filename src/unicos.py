"""
Unos pocos sucesos que solo pueden pasar una vez en toda la vida del fondo, y solo mientras alguien
contempla. No hace falta leer este archivo: mejor no saber qué son ni cuándo pueden pasar.

Cada uno queda apuntado en ~/.local/state/outer-wallpaper/irreversible.json en cuanto ocurre y ya no se repite.
"""

import math

import numpy as np

import cielo as cl
import generate as g
from generate import F32, TAU, ss

DIA = 86400.0


class Suceso:
    nombre = ""
    desde_dias = 0.0  # no antes de estos días desde la instalación
    por_minuto = 1 / 40  # probabilidad por minuto de contemplación plena, una vez permitido
    dura = 60.0
    fps = 12

    def __init__(self, c, rng, t0, datos=None):
        self.c, self.rng, self.t0 = c, rng, t0
        self.datos = datos if datos is not None else {}

    def puede(self, c, t):
        return True

    def sprites(self, t):
        return []

    def permanente(self, t):
        return []


class Eclipse(Suceso):
    nombre = "a"
    desde_dias = 3
    dura = 210.0

    def puede(self, c, t):
        tc = t % g.SEGUNDOS_CICLO
        return 420 < tc < cl.FIN_ESTRELLA - self.dura - 30

    def sprites(self, t):
        c, k = self.c, self.c.k
        e = t - self.t0
        if not 0 <= e <= self.dura:
            return []
        R = c.radio(t % g.SEGUNDOS_CICLO)
        p = e / self.dura
        Rl = R * 1.06
        mx = c.sx + (p - 0.5) * 6.2 * R
        my = c.sy + (p - 0.5) * 0.7 * R
        d = math.hypot(mx - c.sx, my - c.sy)
        tapa = ss(R + Rl, max(0.0, Rl - R) + 0.02 * R, d)  # 0 fuera … 1 en la totalidad
        out = []
        if tapa > 0.02:  # el cielo de alrededor se apaga un poco
            out.append(_velo(c, c.sx, c.sy, R * 5.5, 0.55 * tapa))
        S = 3
        x0, y0, n, X, Y = cl.malla_centrada(mx, my, Rl + 2, S)
        disco = (np.hypot(X, Y) < Rl).astype(F32)
        a = cl.a_celdas(disco, n, S)
        out.append(cl.Sprite(x0, y0, cl.rgba(np.full(a.shape + (3,), 0.004, F32) * a[..., None], a)))
        if tapa > 0.85:  # la corona, solo en la totalidad
            f = ss(0.85, 1.0, tapa)
            x0, y0, n, X, Y = cl.malla_centrada(c.sx, c.sy, R * 3.2, 1)
            rho, th = np.hypot(X, Y) / R, np.arctan2(Y, X)
            Rr = g.Ruido(511)
            rayos = 0.5 + 0.5 * Rr.fbm(np.cos(th) * 5, np.sin(th) * 5, 3)
            v = np.exp(-np.clip(rho - 1, 0, None) / (0.25 + 0.5 * rayos)) * (rho > 1.04) * f * 0.55
            out.append(cl.Sprite(x0, y0, cl.rgba(v[..., None] * np.array((0.92, 0.94, 1.0), F32), np.zeros_like(v))))
        borde = ss(0.75, 0.97, tapa) * (1 - ss(0.985, 1.0, tapa))  # el anillo de diamante, al entrar y al salir
        if borde > 0.02:
            ang = math.atan2(c.sy - my, c.sx - mx)
            bx, by = c.sx + math.cos(ang) * R * 0.98, c.sy + math.sin(ang) * R * 0.98
            out += cl.limpiar([cl.punto(c, bx, by, 2.2 * k, 0.9 * borde, (1.0, 1.0, 0.95), tapar=False),
                               cl.punto(c, bx, by, 14 * k, 0.15 * borde, (1.0, 0.97, 0.9), tapar=False)])
        return out


class HogueraLejana(Suceso):
    nombre = "b"
    desde_dias = 10
    dura = 1500.0
    fps = 8

    def __init__(self, c, rng, t0, datos=None):
        super().__init__(c, rng, t0, datos)
        if "x" not in self.datos:
            k = c.k
            xs = np.arange(int(c.en_x(0.55)), int(c.en_x(0.95)))
            alto = c.cupula[xs]
            i = int(np.argmin(alto + rng.uniform(0, 25 * k, len(xs))))
            self.datos.update(x=float(xs[i]), y=float(c.cupula[xs[i]]) - 0.5 * k)

    def sprites(self, t):
        c, k = self.c, self.c.k
        e = t - self.t0
        if not 0 <= e <= self.dura:
            return []
        f = ss(0, 40, e) * (1 - ss(self.dura - 120, self.dura, e))
        x, y = self.datos["x"], self.datos["y"]
        tt = t % 60.0
        parpadeo = 1 + 0.25 * math.sin(tt * 7.1) * math.sin(tt * 3.3 + 1) + 0.1 * math.sin(tt * 17)
        out = [cl.punto(c, x, y - 1.2 * k, 0.9 * k, 0.55 * f * parpadeo, (1.0, 0.7, 0.35), tapar=False),
               cl.punto(c, x, y - 1 * k, 4 * k, 0.07 * f * parpadeo, (1.0, 0.55, 0.25), tapar=False),
               cl.punto(c, x, y, 16 * k, 0.018 * f * parpadeo, (1.0, 0.5, 0.2), tapar=False)]
        for j in range(8):  # un hilo de humo
            h = (j + (t % 6.0) / 6.0) * 6 * k
            out.append(cl.punto(c, x + 0.4 * h * 0.3 + math.sin(h / (9 * k) + t * 0.2) * 2 * k, y - 4 * k - h,
                                (1.2 + 0.25 * j) * k, 0.012 * f * (1 - j / 8), (0.55, 0.52, 0.5)))
        return cl.limpiar(out)


class Espiral(Suceso):
    nombre = "c"
    desde_dias = 25
    dura = 110.0
    fps = 15

    def __init__(self, c, rng, t0, datos=None):
        super().__init__(c, rng, t0, datos)
        k = c.k
        self.cx = c.fx + 250 * k
        self.cy = float(c.cupula[int(self.cx)]) - 120 * k
        n = 46
        self.ini = [(c.fx + rng.uniform(40, 520) * k, rng.uniform(-10, 40) * k) for _ in range(n)]
        self.fase = rng.uniform(0, TAU, n)

    def sprites(self, t):
        c, k = self.c, self.c.k
        e = t - self.t0
        if not 0 <= e <= self.dura:
            return []
        junta = ss(8, 38, e) * (1 - ss(self.dura - 30, self.dura - 5, e))
        sube = ss(self.dura - 30, self.dura, e)
        q = 2
        x0, y0 = int(self.cx - 330 * k), int(self.cy - 180 * k)
        w, h = int(660 * k / q), int(330 * k / q)
        capa = np.zeros((h, w, 3), F32)
        n = len(self.ini)
        giro = e * 0.12
        for i, ((sx_, dy), ph) in enumerate(zip(self.ini, self.fase)):
            s_ = i / n
            r = (12 + 88 * s_) * k
            a = giro + s_ * TAU * 2.2
            px_s, py_s = self.cx + r * math.cos(a), self.cy + r * math.sin(a) * 0.8
            px_0 = sx_ + 10 * k * math.sin(e * 0.4 + ph)
            py_0 = float(c.cupula[int(min(max(sx_, 0), c.W - 1))]) + dy + 6 * k * math.sin(e * 0.3 + ph)
            x = px_0 + (px_s - px_0) * junta
            y = py_0 + (py_s - py_0) * junta - sube * (60 + 140 * s_) * k
            luz = (0.35 + 0.65 * ss(0.4, 0.9, 0.5 + 0.5 * math.sin(e * 1.3 + ph))) * (1 - sube) * ss(0, 6, e)
            g.gauss(capa, (x - x0) / q, (y - y0) / q, 0.5, 0.5 * luz, g.LUCIERNAGA, corte=3)
            g.gauss(capa, (x - x0) / q, (y - y0) / q, 2.2, 0.05 * luz, g.LUCIERNAGA)
        return [cl.Sprite(x0, y0, cl.rgba(capa, np.zeros((h, w), F32)), escala=q)]


class Quedarse(Suceso):
    nombre = "d"
    desde_dias = 60
    dura = 30.0
    fps = 30

    def __init__(self, c, rng, t0, datos=None):
        super().__init__(c, rng, t0, datos)
        k = c.k
        if "x" not in self.datos:
            x, y = c.punto_de_cielo(rng, y_max=0.4, margen=150)
            ang = rng.uniform(0, TAU)
            self.datos.update(x=x, y=y, ang=ang, largo=float(rng.uniform(260, 420) * k))

    def pos(self, e):
        d = self.datos
        p = 1 - (1 - min(1.0, e / 7.0)) ** 3  # llega rápido y frena hasta pararse
        return (d["x"] - math.cos(d["ang"]) * d["largo"] * (1 - p), d["y"] - math.sin(d["ang"]) * d["largo"] * (1 - p))

    def sprites(self, t):
        c, k = self.c, self.c.k
        e = t - self.t0
        if not 0 <= e <= self.dura:
            return []
        x, y = self.pos(e)
        d = self.datos
        out = []
        estela = 1 - ss(4, 9, e)
        if estela > 0.01:
            ex, ey = self.pos(max(0.0, e - 0.6))
            out.append(cl.trazo(c, (ex, ey), (x, y), 0.7 * k, lambda s: 0.5 * estela * s ** 1.5, (1.0, 0.92, 0.75)))
        b = 0.45 + 0.4 * math.exp(-(((e - 9) / 2.5) ** 2))
        out += [cl.punto(c, x, y, 0.8 * k, b, (1.0, 0.93, 0.78)),
                cl.punto(c, x, y, 5 * k, 0.06 * (1 + 2 * math.exp(-(((e - 9) / 2.5) ** 2))), (1.0, 0.85, 0.6))]
        del d
        return cl.limpiar(out)

    def permanente(self, t):
        c, k = self.c, self.c.k
        x, y = self.datos["x"], self.datos["y"]
        tt = t % 11.0
        b = 0.4 * (1 + 0.08 * math.sin(TAU * tt / 11.0))
        return cl.limpiar([cl.punto(c, x, y, 0.8 * k, b, (1.0, 0.93, 0.78)), cl.punto(c, x, y, 4 * k, 0.05, (1.0, 0.85, 0.6))])


SUCESOS = [Eclipse, HogueraLejana, Espiral, Quedarse]


def _velo(c, x, y, r, alfa):
    """Oscurece un poco alrededor (alfa sin luz), con borde suave."""
    q = 4
    m = int(r / q) + 1
    gg = (np.arange(2 * m, dtype=F32) + 0.5 - m) * q
    X, Y = np.meshgrid(gg, gg)
    a = np.exp(-(X**2 + Y**2) / (2 * (r * 0.45) ** 2)) * alfa
    return cl.Sprite(x - m * q, y - m * q, cl.rgba(np.zeros(a.shape + (3,), F32), a), escala=q)


class Unicos:
    def __init__(self, c, estado, guardar, rng=None):
        self.c, self.e, self.guardar = c, estado, guardar
        self.rng = rng or np.random.default_rng()
        self.e.setdefault("unicos", {})
        self.activo = None
        self.t_ant = None
        self.permanentes = []
        for cls in SUCESOS:  # lo que ya pasó y deja huella
            d = self.e["unicos"].get(cls.nombre)
            if d is not None:
                s = cls(c, self.rng, d["t"], d)
                if s.permanente(d["t"] + s.dura + 1):
                    self.permanentes.append(s)

    def actualizar(self, t, nivel):
        """Llamar ≈1 vez por segundo. Solo con la contemplación plena; cada uno, una vez en la vida."""
        dt = 1.0 if self.t_ant is None else min(5.0, max(0.0, t - self.t_ant))
        self.t_ant = t
        if self.activo and t > self.activo.t0 + self.activo.dura:
            if self.activo.permanente(t):
                self.permanentes.append(self.activo)
            self.activo = None
        if self.activo or nivel < 0.8:
            return False
        dias = (t - self.e.get("instalado", t)) / DIA
        for cls in SUCESOS:
            if cls.nombre in self.e["unicos"] or dias < cls.desde_dias:
                continue
            s = cls(self.c, self.rng, t)
            if not s.puede(self.c, t):
                continue
            if self.rng.random() < 1 - math.exp(-cls.por_minuto * dt / 60):
                self.e["unicos"][cls.nombre] = {"t": t, **s.datos}
                s.datos = self.e["unicos"][cls.nombre]
                self.guardar()
                self.activo = s
                return True
        return False

    def fps(self):
        return self.activo.fps if self.activo else 0

    def sprites(self, t):
        out = []
        for s in self.permanentes:
            out += s.permanente(t)
        if self.activo:
            out += self.activo.sprites(t)
        return out


# ─────────────────────────── la legendaria (de las celebraciones) ───────────────────────────


class Leyenda(Suceso):
    nombre = "leyenda"
    dura = 26.0
    fps = 20

    def __init__(self, c, rng, t0, datos=None):
        super().__init__(c, rng, t0, datos)
        k = c.k
        m = np.asarray(c.frase, F32) / 255
        self.m = m
        x0, y0 = float(c.frase_xy[0]), float(c.frase_xy[1])
        h, w = m.shape
        cx, cy = c.en_x(g.ESPIRAL_CENTRO[0]), c.en_y(g.ESPIRAL_CENTRO[1])
        yy, xx = np.mgrid[0:h, 0:w].astype(F32)
        r = np.hypot(xx + x0 - cx, yy + y0 - cy)
        self.orden = 1 - (r - r[m > 0.1].min()) / max(1.0, float(np.ptp(r[m > 0.1])))  # de fuera hacia dentro
        self.cx, self.cy = cx, cy
        n = 160
        self.copos = np.stack([rng.uniform(c.fx - 300 * k, c.fx + 700 * k, n), rng.uniform(0, 1, n),
                               rng.uniform(0.4, 1.0, n), rng.uniform(0, TAU, n)], 1).astype(F32)

    def sprites(self, t):
        c, k = self.c, self.c.k
        e = t - self.t0
        if not 0 <= e <= self.dura:
            return []
        out = []
        avance = ss(0.5, 11.0, e)
        apaga = 1 - ss(self.dura - 6, self.dura, e)
        luz = np.clip((avance * 1.15 - (1 - self.orden)) / 0.15, 0, 1) * self.m * apaga
        out.append(cl.Sprite(float(self.c.frase_xy[0]), float(self.c.frase_xy[1]),
                             cl.rgba(luz[..., None] * np.array((1.0, 0.82, 0.45), F32) * F32(0.55), np.zeros_like(luz))))
        if 10.5 < e < 15:
            f = math.sin(math.pi * (e - 10.5) / 4.5)
            out += cl.limpiar([cl.punto(c, self.cx, self.cy, (8 + 30 * (e - 10.5)) * k, 0.45 * f, (1.0, 0.9, 0.6), tapar=False)])
        if e > 9:  # una nevada de luz dorada sobre el campamento
            q = 2
            x0, y0 = int(c.fx - 320 * k), int(c.perfil.min() - 420 * k)
            w, h = int(1040 * k / q), int(440 * k / q)
            capa = np.zeros((h, w, 3), F32)
            caida = (e - 9) / (self.dura - 9)
            for x, y0f, v, ph in self.copos:
                y = y0 + ((y0f + caida * v * 1.3) % 1.0) * 440 * k
                xx = x + 10 * k * math.sin(e * 0.8 + ph)
                g.gauss(capa, (xx - x0) / q, (y - y0) / q, 0.6, 0.35 * apaga * ss(9, 11, e), (1.0, 0.85, 0.5), corte=3)
            out.append(cl.Sprite(x0, y0, cl.rgba(capa, np.zeros((h, w), F32)), escala=q))
        return out


class _EventoLeyenda(cl.Evento):
    nombre = "legendaria"
    fps = 20

    def __init__(self, c, rng, t0):
        super().__init__(c, rng, t0)
        self.s = Leyenda(c, rng, t0)
        self.dur = self.s.dura

    def sprites(self, t):
        return self.s.sprites(t)

    def luces(self, t):
        e = t - self.t0
        return [("cielo", (1.0, 0.85, 0.55), 0.05 * ss(9, 12, e) * (1 - ss(self.dur - 6, self.dur, e)))] if 9 < e < self.dur else []


def leyenda(c, rng, t0):
    return _EventoLeyenda(c, rng, t0)
