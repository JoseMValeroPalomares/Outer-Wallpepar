"""
Animaciones de temporada (bloque 5b), con su propio planificador: como mucho una cada [eventos] espera_min minutos
(ajustes.toml), nunca a la vez que un evento grande, y solo cuando tiene sentido (los murciélagos de noche, las
cigüeñas de día…). Algunas son a hora fija (las campanadas a las 23:59:48 del 31 de diciembre, los Reyes la tarde del 5
de enero, Papá Noel la noche del 24). Lo que se queda en la escena (el regalo de Papá Noel, el muñeco de nieve, los
regalos de Reyes) se guarda en ~/.local/state/outer-wallpaper/temporada.json.

- Halloween: esqueletos que bailan junto al fuego, murciélagos, un fantasma y la hoguera verde.
- Otoño: un remolino de hojas, cigüeñas que se van y la luna de la cosecha (la llena más cerca del equinoccio, enorme
  y anaranjada al salir: eso lo hace la Luna de mundo.py).
- Navidad: Papá Noel cruza el cielo y deja un regalo que se queda hasta el 6 de enero; las luces parpadean al ritmo de
  una melodía (suena solo con el sonido activado); un muñeco de nieve que se queda hasta el 6.
- Nochevieja: doce destellos desde las 23:59:48 y, a las 00:00, fuegos artificiales que escriben el año nuevo.
- Reyes: tres camellos por la cresta de la loma la tarde del 5; tres regalos junto a los zapatos hasta el 7.
- San Valentín: las luciérnagas dibujan un corazón. Carnaval: confeti y serpentinas desde la hoguera.
- Primavera: mariposas. Verano: farolillos de San Juan que suben, tormenta seca a lo lejos y vencejos.
- Cumpleaños (fechas.toml): una tarta con velas junto al fuego todo el día; al pararte a mirar se apagan de un soplo y
  unos fuegos escriben el nombre.

Probar sin esperar: outer-evento --temporada-evento NOMBRE (sale en ~1 s).
"""

import datetime as dt
import json
import math
import os
import time
from pathlib import Path

import numpy as np

import cielo as cl
import rutas
import generate as g
from generate import F32, TAU, ss

ESTADO = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state")) / "outer-wallpaper"
GUARDADO = ESTADO / "temporada.json"
FORZAR = ESTADO / "forzar_temporada"


def leer_estado():
    try:
        return json.loads(GUARDADO.read_text())
    except (OSError, ValueError):
        return {}


def guardar_estado(d):
    try:
        ESTADO.mkdir(parents=True, exist_ok=True)
        tmp = GUARDADO.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False))
        os.replace(tmp, GUARDADO)
    except OSError:
        pass


def pascua(y):
    """Domingo de Pascua (algoritmo de Meeus/Jones/Butcher)."""
    a, b, c = y % 19, y // 100, y % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g_ = (b - f + 1) // 3
    h = (19 * a + b - d - g_ + 15) % 30
    i, k = c // 4, c % 4
    l_ = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l_) // 451
    mes = (h + l_ - 7 * m + 114) // 31
    dia = (h + l_ - 7 * m + 114) % 31 + 1
    return dt.date(y, mes, dia)


def carnaval(hoy):
    """Del sábado al martes de Carnaval (el martes, 47 días antes de Pascua)."""
    martes = pascua(hoy.year) - dt.timedelta(days=47)
    return martes - dt.timedelta(days=3) <= hoy <= martes


# ─────────────────────────── dibujo ───────────────────────────


def figura(w, h, dibujar):
    """Dibuja con cairo en un lienzo w×h y devuelve el sprite premultiplicado (rgba float)."""
    import cairo
    w, h = max(1, int(math.ceil(w))), max(1, int(math.ceil(h)))
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    ctx = cairo.Context(surf)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    dibujar(ctx)
    surf.flush()
    px = np.ndarray((h, surf.get_stride() // 4, 4), np.uint8, surf.get_data())[:, :w].astype(F32) / 255
    return np.concatenate([px[..., [2, 1, 0]], px[..., 3:4]], -1)


def tono(arr, f):
    """El mismo dibujo con otra luz (f multiplica el color, no la opacidad)."""
    return np.concatenate([arr[..., :3] * F32(f), arr[..., 3:]], -1)


def luz_sumada(arr):
    return np.concatenate([arr[..., :3], np.zeros(arr.shape[:2] + (1,), F32)], -1)


class EventoT(cl.Evento):
    """Base de las animaciones de temporada: luz de la escena (0 noche … 1 día) y la hoguera de noche, de Mundo."""
    nombre = "temporada"
    grande = False
    fps = 15

    def __init__(self, c, rng, t0, mundo=None):
        cl.Evento.__init__(self, c, rng, t0)
        self.mu = mundo
        self.grande = type(self).grande
        self.cache = {}

    def luz(self):
        return self.mu.luz_escena() if self.mu is not None else 0.0

    def fuego(self):
        return (1 - self.mu.fuego_dia()) if self.mu is not None else 1.0

    def nivel(self, t, entra=1.5, sale=2.0):
        e = t - self.t0
        return float(ss(0, entra, e) * (1 - ss(self.dur - sale, self.dur, e)))


# ─────────────────────────── Halloween ───────────────────────────


class Murcielagos(EventoT):
    nombre = "murcielagos"
    fps = 20

    def __init__(self, c, rng, t0, mundo=None):
        super().__init__(c, rng, t0, mundo)
        k = c.k
        self.dur = 26.0
        n = int(rng.integers(6, 11))
        cx = float(c.fx) + 200 * k
        self.bichos = [dict(x0=cx + rng.normal(0, 80) * k, y0=float(c.fy) - rng.uniform(120, 300) * k, vx=rng.uniform(-50, 50) * k,
                            ax=rng.uniform(30, 90) * k, ay=rng.uniform(15, 40) * k, wx=rng.uniform(0.6, 1.4), wy=rng.uniform(1.2, 2.6),
                            fase=rng.uniform(0, TAU), aleteo=rng.uniform(9, 13), tam=rng.uniform(0.8, 1.2)) for _ in range(n)]
        self.frames = []
        for alas in (1.0, 0.2, -0.6):  # arriba, en medio, abajo

            def d(ctx, alas=alas):
                s = 7 * k
                ctx.translate(2 * s, 1.5 * s)
                ctx.set_source_rgba(0.2, 0.18, 0.22, 1)
                for lado in (-1, 1):
                    ctx.move_to(0, 0)
                    ctx.curve_to(lado * 0.8 * s, -alas * 0.9 * s, lado * 1.6 * s, -alas * 1.0 * s, lado * 2.0 * s, -alas * 0.6 * s)
                    for j in range(3):  # el borde festoneado de las alas
                        ctx.curve_to(lado * (1.7 - j * 0.5) * s, -alas * 0.2 * s + 0.4 * s, lado * (1.5 - j * 0.5) * s, -alas * 0.2 * s + 0.3 * s,
                                     lado * (1.4 - j * 0.55) * s, -alas * 0.25 * s + 0.15 * s)
                    ctx.close_path()
                    ctx.fill()
                ctx.arc(0, 0.1 * s, 0.4 * s, 0, TAU)
                ctx.fill()
                for lado in (-1, 1):  # orejas
                    ctx.move_to(lado * 0.15 * s, -0.25 * s)
                    ctx.line_to(lado * 0.32 * s, -0.65 * s)
                    ctx.line_to(lado * 0.4 * s, -0.2 * s)
                    ctx.fill()
            self.frames.append(figura(28 * k, 21 * k, d))

    def sprites(self, t):
        e = t - self.t0
        if not 0 <= e <= self.dur:
            return []
        k = self.c.k
        op = self.nivel(t)
        out = []
        for b in self.bichos:
            x = b["x0"] + b["vx"] * e + b["ax"] * math.sin(b["wx"] * e + b["fase"])
            y = b["y0"] + b["ay"] * math.sin(b["wy"] * e + b["fase"] * 1.7)
            i = int(e * b["aleteo"] + b["fase"] * 3) % 4
            arr = self.frames[(0, 1, 2, 1)[i]]
            cerca = max(0.0, 1 - math.hypot(x - float(self.c.fx), y - float(self.c.fy)) / (320 * k)) * self.fuego()
            clave = ((0, 1, 2, 1)[i], round(cerca, 1))
            if clave not in self.cache:  # cerca de la hoguera, su luz anaranjada por debajo
                self.cache[clave] = np.concatenate([arr[..., :3] * (1 + np.array((1.6, 0.9, 0.3), F32) * F32(cerca)), arr[..., 3:]], -1)
            out.append(cl.Sprite(x - 14 * k, y - 10 * k, self.cache[clave], opacidad=op))
        return out


class Esqueletos(EventoT):
    """Dos esqueletos pequeños que bailan junto a la hoguera (blancos, encendidos por el fuego)."""
    nombre = "esqueletos"
    grande = True
    fps = 12

    def __init__(self, c, rng, t0, mundo=None):
        super().__init__(c, rng, t0, mundo)
        k = c.k
        self.dur = 32.0
        self.pos = [(float(c.fx) - 34 * k, float(c.fy) + 4 * k), (float(c.fx) + 36 * k, float(c.fy) + 2 * k)]
        self.frames = [figura(30 * k, 44 * k, lambda ctx, f=f: self._hueso(ctx, f)) for f in range(4)]

    def _hueso(self, ctx, f):
        k = self.c.k
        s = k
        ctx.translate(15 * s, 4 * s)
        ctx.set_source_rgba(0.92, 0.9, 0.84, 1)
        ctx.set_line_width(1.3 * s)
        brazo = (1, -1, 1, -1)[f] * 0.9
        pierna = (0.35, -0.2, -0.35, 0.2)[f]
        ctx.arc(0, 3 * s, 3.2 * s, 0, TAU)  # el cráneo
        ctx.fill()
        ctx.set_source_rgba(0.05, 0.05, 0.05, 1)
        for ox in (-1.2, 1.2):
            ctx.arc(ox * s, 2.6 * s, 0.8 * s, 0, TAU)
            ctx.fill()
        ctx.set_source_rgba(0.92, 0.9, 0.84, 1)
        ctx.move_to(0, 6 * s)
        ctx.line_to(0, 20 * s)  # columna
        ctx.stroke()
        for j in range(4):  # costillas
            ctx.move_to(-3 * s, (9 + j * 2.2) * s)
            ctx.line_to(3 * s, (9 + j * 2.2) * s)
            ctx.stroke()
        for lado in (-1, 1):
            a = math.pi / 2 + lado * (0.6 + brazo * lado * 0.7)
            ctx.move_to(0, 8 * s)
            codo = (lado * 4 * s, (8 + 4 * math.sin(a)) * s - brazo * lado * 3 * s)
            ctx.line_to(*codo)
            ctx.line_to(codo[0] + lado * 3 * s, codo[1] - 4 * s * (0.5 + 0.5 * brazo * lado))
            ctx.stroke()
            ctx.move_to(0, 20 * s)
            rod = (lado * 3 * s + pierna * lado * 3 * s, 27 * s)
            ctx.line_to(*rod)
            ctx.line_to(rod[0] - pierna * 2 * s, 34 * s)
            ctx.stroke()

    def sprites(self, t):
        e = t - self.t0
        if not 0 <= e <= self.dur:
            return []
        k = self.c.k
        op = self.nivel(t, 3, 3)
        luz = 0.35 + 0.65 * self.fuego()
        out = []
        for j, (x, y) in enumerate(self.pos):
            i = (int(e * 4) + j * 2) % 4
            clave = (i, round(luz, 1))
            if clave not in self.cache:
                self.cache[clave] = tono(self.frames[i], luz)
            salto = abs(math.sin(e * 4 * math.pi / 2 + j)) * 2 * k
            out.append(cl.Sprite(x - 15 * k, y - 38 * k - salto, self.cache[clave], opacidad=op))
        return out


class Fantasma(EventoT):
    nombre = "fantasma"
    fps = 15

    def __init__(self, c, rng, t0, mundo=None):
        super().__init__(c, rng, t0, mundo)
        k = c.k
        self.dur = 30.0
        self.izq = rng.random() < 0.5
        self.y0 = float(c.fy) - rng.uniform(60, 140) * k

        def d(ctx):
            s = k
            ctx.translate(14 * s, 4 * s)
            ctx.move_to(-10 * s, 14 * s)
            ctx.curve_to(-10 * s, -2 * s, 10 * s, -2 * s, 10 * s, 14 * s)
            ctx.line_to(10 * s, 26 * s)
            for i in range(5):  # el bajo ondulado
                ctx.curve_to((10 - i * 4 - 1) * s, 30 * s, (10 - i * 4 - 3) * s, 22 * s, (10 - (i + 1) * 4) * s, 26 * s)
            ctx.close_path()
            import cairo
            pat = cairo.LinearGradient(0, -2 * s, 0, 28 * s)  # (J5) se deshace hacia abajo
            pat.add_color_stop_rgba(0, 0.95, 0.98, 1.0, 0.74)
            pat.add_color_stop_rgba(0.55, 0.84, 0.92, 1.0, 0.55)
            pat.add_color_stop_rgba(1, 0.7, 0.84, 1.0, 0.16)
            ctx.set_source(pat)
            ctx.fill()
            ctx.set_source_rgba(0.05, 0.05, 0.08, 0.9)
            for ox in (-3.5, 3.5):
                ctx.save()
                ctx.translate(ox * s, 9 * s)
                ctx.scale(1, 1.5)
                ctx.arc(0, 0, 1.6 * s, 0, TAU)
                ctx.restore()
                ctx.fill()
        self.arr = figura(28 * k, 36 * k, d)

    def sprites(self, t):
        e = t - self.t0
        if not 0 <= e <= self.dur:
            return []
        c, k = self.c, self.c.k
        x, y = self._xy(e)
        return [cl.Sprite(x, y, self.arr, opacidad=self._op(t))]

    def _xy(self, e):
        f = e / self.dur
        x = self.c.en_x(0.05 + 0.6 * f) if self.izq else self.c.en_x(0.75 - 0.6 * f)
        return x, self.y0 + 12 * self.c.k * math.sin(e * 1.3)

    def _op(self, t):
        return self.nivel(t, 3, 3) * (0.75 + 0.25 * math.sin((t - self.t0) * 2.1))

    def luces(self, t):  # (J5) una luz fría, apenas, en la cresta por la que pasa
        e = t - self.t0
        if not 0 <= e <= self.dur:
            return []
        x = self._xy(e)[0] + 14 * self.c.k
        y = float(self.c.cupula[int(min(max(x, 0), self.c.W - 1))])
        return [("borde", (x, y), (0.55, 0.75, 1.0), 0.12 * self._op(t) * self.fuego())]

    def brillos(self, t):
        e, k = t - self.t0, self.c.k
        if not 0 <= e <= self.dur:
            return []
        x, y = self._xy(e)
        return [(x + 14 * k, y + 14 * k, 30 * k, 0.1 * self._op(t), (0.6, 0.8, 1.0))]


class FuegoVerde(EventoT):
    """La hoguera arde verde un rato (y su luz tiñe el campamento)."""
    nombre = "fuego_verde"
    grande = True
    fps = 12

    def __init__(self, c, rng, t0, mundo=None):
        super().__init__(c, rng, t0, mundo)
        self.dur = 40.0
        fr = np.asarray(c.llamas_extra, F32) / 255
        lum = fr.max(axis=3, keepdims=True)
        # (J5) verde entera, como con sales de cobre (tapa la naranja de debajo): casi blanca por dentro, azulada abajo
        verde = lum * np.array((0.16, 1.0, 0.4), F32) + lum ** 5 * np.array((0.4, 0.0, 0.3), F32)
        self.frames = [cl.rgba(np.clip(v, 0, 1), np.clip(1.5 * l_[..., 0], 0, 0.96)) for v, l_ in zip(verde, lum)]

    def sprites(self, t):
        e = t - self.t0
        if not 0 <= e <= self.dur:
            return []
        i = int((t * 12) % len(self.frames))
        x, y = float(self.c.llamas_xy[0]), float(self.c.llamas_xy[1])
        return [cl.Sprite(x, y, self.frames[i], opacidad=self.nivel(t, 2, 4))]

    VERDE = (0.2, 1.0, 0.42)

    def luces(self, t):  # (J5) la luz de la hoguera, verde (antes, la del cielo: por igual en todo el suelo)
        f = self.nivel(t, 2, 4)
        I = g.Escena.intensidad_fuego((t / g.BUCLE_S) % 1)
        return [("fuego", self.VERDE, 0.55 * f * I)] if f > 0.02 else []

    def brillos(self, t):
        f, k = self.nivel(t, 2, 4) * self.fuego(), self.c.k
        return [(float(self.c.fx), float(self.c.fy) - 24 * k, 58 * k, 0.2 * f, self.VERDE)] if t <= self.fin() else []


# ─────────────────────────── otoño ───────────────────────────


class Remolino(EventoT):
    nombre = "remolino"
    fps = 20

    def __init__(self, c, rng, t0, mundo=None):
        super().__init__(c, rng, t0, mundo)
        k = c.k
        self.dur = 16.0
        self.cx = float(c.fx) + rng.uniform(120, 420) * k
        self.base = float(np.asarray(c.cupula)[int(min(self.cx, c.W - 1))])
        self.hojas = [dict(r=rng.uniform(6, 24) * k, a=rng.uniform(0, TAU), w=rng.uniform(3, 6), sube=rng.uniform(10, 28) * k,
                           t0=rng.uniform(0, 4), col=[(0.62, 0.3, 0.08), (0.7, 0.45, 0.1), (0.5, 0.2, 0.06)][int(rng.integers(3))])
                      for _ in range(36)]
        self.punto = figura(5 * k, 5 * k, lambda ctx: (ctx.set_source_rgba(1, 1, 1, 1), ctx.save(), ctx.translate(2.5 * k, 2.5 * k),
                                                         ctx.scale(1, 0.5), ctx.arc(0, 0, 2.2 * k, 0, TAU), ctx.restore(), ctx.fill()))

    def sprites(self, t):
        e = t - self.t0
        if not 0 <= e <= self.dur:
            return []
        k = self.c.k
        luz = 0.25 + 0.75 * self.luz()
        out = []
        for h in self.hojas:
            ee = e - h["t0"]
            if ee < 0:
                continue
            r = h["r"] * (1 + 0.15 * ee)
            x = self.cx + r * math.cos(h["a"] + h["w"] * ee) + 6 * k * ee
            y = self.base - 4 * k - h["sube"] * ee + 2 * k * math.sin(h["w"] * ee * 2)
            clave = (tuple(h["col"]), round(luz, 1))
            if clave not in self.cache:
                self.cache[clave] = tono(self.punto * np.array(list(h["col"]) + [1.0], F32), luz)
            out.append(cl.Sprite(x, y, self.cache[clave], opacidad=self.nivel(t, 1, 4)))
        return out


class Pajaros(EventoT):
    """Bandada que cruza: cigüeñas (planean despacio, blancas y negras), vencejos (rápidos, negros) o mariposas."""
    nombre = "ciguenas"
    fps = 15
    tipo = "ciguena"

    def __init__(self, c, rng, t0, mundo=None):
        super().__init__(c, rng, t0, mundo)
        k = c.k
        cfg = dict(ciguena=(50.0, (3, 8), 22, 0.18), vencejo=(22.0, (6, 13), 9, 0.55), mariposa=(40.0, (3, 6), 6, 0.04))[self.tipo]
        self.dur, (n0, n1), tam, vel = cfg
        n = int(rng.integers(n0, n1))
        self.izq = rng.random() < 0.5
        if self.tipo == "mariposa":  # alrededor de los árboles de la hamaca
            cx, cy = float(c.fx) + 210 * k, float(c.fy) - 70 * k
            self.bichos = [dict(x=cx + rng.normal(0, 60) * k, y=cy + rng.normal(0, 30) * k, fase=rng.uniform(0, TAU),
                                w=rng.uniform(0.3, 0.7), r=rng.uniform(20, 60) * k,
                                col=[(1.0, 0.9, 0.3), (1.0, 1.0, 0.95), (1.0, 0.6, 0.2)][int(rng.integers(3))]) for _ in range(n)]
        else:
            y = c.en_y(rng.uniform(0.15, 0.45))
            self.bichos = [dict(dx=-i * 34 * k * (1 if self.tipo == "ciguena" else 0.6) + rng.normal(0, 10) * k,
                                dy=abs(i - n / 2) * 10 * k * (1 if self.tipo == "ciguena" else 0) + rng.normal(0, 18 if self.tipo == "vencejo" else 4) * k,
                                fase=rng.uniform(0, TAU), w=rng.uniform(0.8, 1.6)) for i in range(n)]
            self.y = y
        self.vel = 1.3 * c.W / self.dur * (1.0 if self.tipo != "vencejo" else 1.4)  # cruzan durante toda la animación
        self.frames = [figura(tam * 2.4 * k, tam * 1.6 * k, lambda ctx, f=f: self._dibujar(ctx, f, tam * k)) for f in range(3)]

    def _dibujar(self, ctx, f, s):
        ctx.translate(s * 1.2, s * 0.8)
        alas = (0.6, 0.0, -0.4)[f]
        if self.tipo == "ciguena":  # vista desde abajo: una cruz blanca con el borde de atrás de las alas negro
            for lado in (-1, 1):
                ab = 0.62 + alas * 0.25
                ctx.set_source_rgba(0.05, 0.05, 0.05, 1)  # plumas de vuelo, negras (detrás)
                ctx.move_to(-0.28 * s, 0)
                ctx.line_to(-0.3 * s, -lado * ab * s)
                ctx.line_to(0.05 * s, -lado * (ab + 0.05) * s)
                ctx.line_to(0.06 * s, 0)
                ctx.fill()
                ctx.set_source_rgba(0.95, 0.95, 0.93, 1)  # la parte de delante, blanca
                ctx.move_to(-0.1 * s, 0)
                ctx.line_to(-0.08 * s, -lado * ab * 0.9 * s)
                ctx.line_to(0.12 * s, -lado * ab * 0.95 * s)
                ctx.line_to(0.18 * s, 0)
                ctx.fill()
            ctx.set_source_rgba(0.95, 0.95, 0.93, 1)  # cuerpo y cuello estirado
            ctx.save()
            ctx.scale(1, 0.3)
            ctx.arc(0, 0, 0.4 * s, 0, TAU)
            ctx.restore()
            ctx.fill()
            ctx.set_line_width(0.06 * s)
            ctx.move_to(0.35 * s, 0)
            ctx.line_to(0.75 * s, 0)
            ctx.stroke()
            ctx.set_source_rgba(0.85, 0.3, 0.15, 1)  # pico y patas, rojos y finos
            ctx.set_line_width(0.035 * s)
            ctx.move_to(0.75 * s, 0)
            ctx.line_to(1.0 * s, 0.02 * s)
            ctx.move_to(-0.38 * s, 0)
            ctx.line_to(-0.85 * s, 0.03 * s)
            ctx.stroke()
        elif self.tipo == "vencejo":
            ctx.set_source_rgba(0.06, 0.05, 0.06, 1)
            for lado in (-1, 1):  # alas en hoz
                ctx.move_to(0, 0)
                ctx.curve_to(-0.2 * s, -lado * 0.3 * s, -0.5 * s, -lado * (0.6 + alas * 0.2) * s, -0.9 * s, -lado * (0.5 + alas * 0.3) * s)
                ctx.curve_to(-0.4 * s, -lado * 0.3 * s, -0.2 * s, -lado * 0.1 * s, 0, 0)
                ctx.fill()
            ctx.save()
            ctx.scale(1, 0.35)
            ctx.arc(0, 0, 0.3 * s, 0, TAU)
            ctx.restore()
            ctx.fill()
        else:  # mariposa: dos alas que se abren y se cierran (el color, al dibujarla)
            ctx.set_source_rgba(1, 1, 1, 1)
            ab = (1.0, 0.55, 0.15)[f]
            for lado in (-1, 1):
                ctx.save()
                ctx.scale(lado * ab, 1)
                ctx.arc(0.5 * s, -0.25 * s, 0.45 * s, 0, TAU)
                ctx.arc(0.4 * s, 0.35 * s, 0.32 * s, 0, TAU)
                ctx.restore()
                ctx.fill()

    def sprites(self, t):
        e = t - self.t0
        if not 0 <= e <= self.dur:
            return []
        c, k = self.c, self.c.k
        op = self.nivel(t, 2, 3)
        luz = self.luz()
        out = []
        if self.tipo == "mariposa":
            for b in self.bichos:
                x = b["x"] + b["r"] * math.sin(b["w"] * e + b["fase"])
                y = b["y"] + 0.4 * b["r"] * math.sin(b["w"] * 2.3 * e + b["fase"])
                i = (0, 1, 2, 1)[int(e * 10 + b["fase"] * 4) % 4]
                clave = (i, tuple(b["col"]), round(luz, 1))
                if clave not in self.cache:
                    self.cache[clave] = tono(self.frames[i] * np.array(list(b["col"]) + [1.0], F32), 0.3 + 0.7 * luz)
                out.append(cl.Sprite(x, y, self.cache[clave], opacidad=op))
            return out
        recorrido = c.W * 1.3
        x0 = -0.15 * c.W if self.izq else 1.15 * c.W
        dirx = 1 if self.izq else -1
        clave_luz = round(0.25 + 0.75 * luz, 1) if self.tipo == "ciguena" else 1.0
        for b in self.bichos:
            x = x0 + dirx * (min(recorrido, self.vel * e) + b["dx"])
            y = self.y + b["dy"] + (8 * k * math.sin(e * b["w"] + b["fase"]) if self.tipo != "vencejo" else
                                    30 * k * math.sin(e * b["w"] * 2.5 + b["fase"]))
            if self.tipo == "ciguena":
                i = 1 if math.sin(e * 0.5 + b["fase"]) < 0.7 else (0, 1, 2, 1)[int(e * 4) % 4]  # planean; de vez en cuando aletean
            else:
                i = (0, 1, 2, 1)[int(e * 14 + b["fase"] * 3) % 4]
            clave = (i, clave_luz, dirx)
            if clave not in self.cache:
                arr = self.frames[i] if dirx > 0 else self.frames[i][:, ::-1]
                self.cache[clave] = tono(arr, clave_luz) if self.tipo == "ciguena" else arr
            out.append(cl.Sprite(x, y, self.cache[clave], opacidad=op))
        return out


class Vencejos(Pajaros):
    nombre = "vencejos"
    tipo = "vencejo"
    fps = 20


class Mariposas(Pajaros):
    nombre = "mariposas"
    tipo = "mariposa"


# ─────────────────────────── Navidad, Nochevieja y Reyes ───────────────────────────


def _reno(ctx, s, paso):
    """Un reno de perfil mirando a la derecha; paso 0/1: las patas."""
    ctx.set_source_rgba(0.42, 0.28, 0.16, 1)
    ctx.save()
    ctx.scale(1, 0.45)
    ctx.arc(0, 0, 0.55 * s, 0, TAU)
    ctx.restore()
    ctx.fill()
    ctx.set_line_width(0.12 * s)
    ctx.move_to(0.45 * s, -0.1 * s)  # cuello
    ctx.line_to(0.75 * s, -0.5 * s)
    ctx.stroke()
    ctx.arc(0.82 * s, -0.55 * s, 0.14 * s, 0, TAU)  # cabeza
    ctx.fill()
    ctx.set_source_rgba(0.75, 0.62, 0.45, 1)
    ctx.set_line_width(0.05 * s)
    for dx in (-0.05, 0.08):  # astas
        ctx.move_to((0.78 + dx) * s, -0.65 * s)
        ctx.line_to((0.7 + dx) * s, -0.95 * s)
        ctx.move_to((0.72 + dx) * s, -0.82 * s)
        ctx.line_to((0.6 + dx) * s, -0.9 * s)
        ctx.stroke()
    ctx.set_source_rgba(0.42, 0.28, 0.16, 1)
    ctx.set_line_width(0.09 * s)
    a = (0.35, -0.35)[paso]
    for px, sg in ((0.35, 1), (-0.35, -1)):  # patas: estiradas al galope
        ctx.move_to(px * s, 0.15 * s)
        ctx.line_to((px + sg * a * 0.8) * s, 0.55 * s)
        ctx.stroke()


class PapaNoel(EventoT):
    """El trineo con sus renos cruza el cielo con una estela dorada y deja caer un regalo junto a la hoguera."""
    nombre = "papa_noel"
    grande = True
    fps = 20

    def __init__(self, c, rng, t0, mundo=None):
        super().__init__(c, rng, t0, mundo)
        k = c.k
        self.dur = 34.0
        self.y = c.en_y(rng.uniform(0.16, 0.3))
        self.s = 26 * k
        self.frames = [figura(8.2 * self.s, 2.2 * self.s, lambda ctx, p=p: self._dibujar(ctx, p)) for p in (0, 1)]
        self.estela = []
        self.suelta = 0.42  # en qué punto del recorrido cae el regalo (encima de la hoguera)
        self.caida = None
        self.chispa = figura(5 * k, 5 * k, lambda ctx: (ctx.set_source_rgba(1, 0.85, 0.45, 1), ctx.arc(2.5 * k, 2.5 * k, 1.1 * k, 0, TAU), ctx.fill()))
        self.chispa = luz_sumada(self.chispa)

    def _dibujar(self, ctx, paso):
        s = self.s
        ctx.translate(0.9 * s, 1.3 * s)
        ctx.set_source_rgba(0.75, 0.1, 0.1, 1)  # el trineo
        ctx.move_to(-0.6 * s, -0.5 * s)
        ctx.line_to(0.6 * s, -0.3 * s)
        ctx.curve_to(0.7 * s, 0.1 * s, 0.4 * s, 0.25 * s, -0.4 * s, 0.25 * s)
        ctx.curve_to(-0.7 * s, 0.2 * s, -0.75 * s, -0.1 * s, -0.6 * s, -0.5 * s)
        ctx.fill()
        ctx.set_source_rgba(0.85, 0.7, 0.3, 1)  # el patín
        ctx.set_line_width(0.06 * s)
        ctx.move_to(-0.6 * s, 0.4 * s)
        ctx.line_to(0.6 * s, 0.4 * s)
        ctx.curve_to(0.8 * s, 0.4 * s, 0.85 * s, 0.2 * s, 0.7 * s, 0.15 * s)
        ctx.stroke()
        ctx.set_source_rgba(0.55, 0.38, 0.2, 1)  # el saco
        ctx.arc(-0.35 * s, -0.6 * s, 0.32 * s, 0, TAU)
        ctx.fill()
        ctx.set_source_rgba(0.8, 0.12, 0.12, 1)  # Papá Noel
        ctx.arc(0.15 * s, -0.55 * s, 0.25 * s, 0, TAU)
        ctx.fill()
        ctx.set_source_rgba(0.98, 0.95, 0.9, 1)
        ctx.arc(0.3 * s, -0.75 * s, 0.12 * s, 0, TAU)  # barba
        ctx.fill()
        ctx.set_source_rgba(0.8, 0.12, 0.12, 1)
        ctx.move_to(0.18 * s, -0.86 * s)  # gorro
        ctx.line_to(0.42 * s, -0.86 * s)
        ctx.line_to(0.1 * s, -1.15 * s)
        ctx.fill()
        ctx.set_source_rgba(0.85, 0.75, 0.55, 0.9)  # las riendas
        ctx.set_line_width(0.025 * s)
        ctx.move_to(0.4 * s, -0.5 * s)
        ctx.line_to(6.2 * s, -0.45 * s)
        ctx.stroke()
        for i in range(3):
            ctx.save()
            ctx.translate((1.9 + i * 1.6) * s, -0.4 * s)
            _reno(ctx, s * 0.75, (paso + i) % 2)
            ctx.restore()

    def _iluminar(self, arr, dia):
        """(J5) La luz de la escena: de día, como es; de noche, casi una silueta azulada, encendida por el farol del
        trineo (cálido), la estela dorada que deja detrás y la nariz del primer reno."""
        s = self.s
        h, w = arr.shape[:2]
        yy, xx = np.mgrid[0:h, 0:w].astype(F32)

        def foco(fx, fy, r):
            return np.exp(-((xx - fx * s) ** 2 + (yy - fy * s) ** 2) / (2 * (r * s) ** 2))[..., None]
        noche = (0.2 * np.array((0.75, 0.9, 1.35), F32) + foco(1.6, 1.0, 0.85) * F32(0.95) * np.array((1.0, 0.8, 0.5), F32)
                 + foco(0.2, 1.6, 0.6) * F32(0.6) * np.array((1.0, 0.8, 0.4), F32)
                 + foco(6.8, 0.5, 0.45) * F32(0.6) * np.array((1.0, 0.45, 0.3), F32))
        luz = noche + (F32(1.0) - noche) * F32(min(1.0, dia * 1.3))
        return np.concatenate([np.clip(arr[..., :3] * luz, 0, 1), arr[..., 3:]], -1).astype(F32)

    def brillos(self, t):
        e, k = t - self.t0, self.c.k
        if not 0 <= e <= self.dur:
            return []
        x, y = self._x(e)
        n = self.fuego()
        out = [(x + 1.62 * self.s, y - 0.28 * self.s, 24 * k, 0.11 * n, (1.0, 0.8, 0.45)),
               (x + 6.8 * self.s, y - 0.8 * self.s, 13 * k, 0.1 * n, (1.0, 0.3, 0.2))]
        if self.caida is not None and t - self.t0 - self.caida[0] < 6.0:
            u = (t - self.t0 - self.caida[0]) / 6.0
            gx = self.caida[1] + (float(self.c.fx) + 72 * k - self.caida[1]) * u
            out.append((gx, self.caida[2] + (float(self.c.fy) + 10 * k - self.caida[2]) * u ** 1.6, 18 * k, 0.1 * n, (1.0, 0.85, 0.5)))
        return out

    def _x(self, e):
        c = self.c
        f = e / self.dur
        return -0.25 * c.W + 1.5 * c.W * f, self.y + 30 * c.k * math.sin(f * math.pi * 1.2)

    def sprites(self, t):
        e = t - self.t0
        if not 0 <= e <= self.dur + 6:
            return []
        c, k = self.c, self.c.k
        out = []
        if e <= self.dur:
            x, y = self._x(e)
            arr = self.frames[int(e * 6) % 2]
            luz = 0.45 + 0.55 * self.luz()
            clave = (int(e * 6) % 2, round(luz, 1))
            if clave not in self.cache:
                self.cache[clave] = self._iluminar(arr, self.luz())
            out.append(cl.Sprite(x, y - 1.3 * self.s, self.cache[clave]))
            n = self.fuego()
            if n > 0.05:  # el farol del trineo y la nariz del primer reno
                out += cl.limpiar([cl.punto(c, x + 1.62 * self.s, y - 0.28 * self.s, 1.6 * k, 0.9 * n, (1.0, 0.85, 0.55)),
                                   cl.punto(c, x + 6.8 * self.s, y - 0.8 * self.s, 1.3 * k, 0.9 * n, (1.0, 0.25, 0.15))])
            # la estela: chispas que se quedan atrás y se apagan
            self.estela.append((e, x + 0.3 * self.s + self.rng.normal(0, 4) * k, y + 0.3 * self.s + self.rng.normal(0, 4) * k))
            # el regalo: se suelta encima de la hoguera y cae
            if self.caida is None and x > float(c.fx) - 40 * k:
                self.caida = (e, x, y)
        self.estela = [p for p in self.estela if e - p[0] < 3.0]
        for e0, px, py in self.estela:
            vida = 1 - (e - e0) / 3.0
            out.append(cl.Sprite(px - 2.5 * k, py - 2.5 * k + (e - e0) * 6 * k, self.chispa, opacidad=0.9 * vida))
        if self.caida is not None:
            e0, x0, y0 = self.caida
            u = e - e0
            destino = (float(c.fx) + 72 * k, float(c.fy) + 10 * k)
            f = min(1.0, u / 6.0)
            gx = x0 + (destino[0] - x0) * f
            gy = y0 + (destino[1] - y0) * (f ** 1.6)
            if f < 1:
                out.append(cl.Sprite(gx - 2.5 * k, gy - 2.5 * k, self.chispa, opacidad=1.0))
                out += cl.limpiar([cl.punto(c, gx, gy, 6 * k, 0.25, (1.0, 0.85, 0.5))])
            elif self.mu is not None:
                self.mu.eventos_t.dejar("regalo_noel")
        return out


class Melodia(EventoT):
    """Las luces de Navidad parpadean al ritmo de una melodía (suena solo con el sonido activado)."""
    nombre = "melodia"
    fps = 20
    NOTAS = [(0, 0.5), (0, 0.5), (0, 1.0), (0, 0.5), (0, 0.5), (0, 1.0), (0, 0.5), (2, 0.5), (-3, 0.75), (-1, 0.25), (0, 1.5),
             (1, 0.5), (1, 0.5), (1, 0.75), (1, 0.25), (1, 0.5), (0, 0.5), (0, 0.5), (0, 0.25), (0, 0.25), (2, 0.5), (2, 0.5),
             (1, 0.5), (-1, 0.5), (-3, 1.5)]

    def __init__(self, c, rng, t0, mundo=None):
        super().__init__(c, rng, t0, mundo)
        self.dur = 2.0 + sum(d for _, d in self.NOTAS) * 0.42
        self.golpes = []
        tt = 1.0
        for i, (n, d) in enumerate(self.NOTAS):
            self.golpes.append((tt, i % 4))
            tt += d * 0.42
        self.sono = False

    def ritmo(self, t):
        """Opacidad de cada uno de los 4 grupos de luces ahora (o None si no toca)."""
        e = t - self.t0
        if not 0 <= e <= self.dur:
            return None
        if not self.sono:
            self.sono = True
            tocar_melodia(self.NOTAS)
        v = [0.25] * 4
        for t0, grupo in self.golpes:
            if e >= t0:
                v[grupo] = max(v[grupo], 0.25 + 0.75 * math.exp(-(e - t0) / 0.35))
        return v

    def sprites(self, t):
        return []


def tocar_melodia(notas):
    """Campanillas (tonos con armónicos) con la melodía; solo si el sonido del fondo está activado."""
    try:
        import avisos
        cfg = avisos.config().get("contemplacion", {})
        if not cfg.get("sonido", False):
            return
        import wave
        ruta = rutas.SONIDO / "melodia.wav"
        if not ruta.exists():
            sr = 22050
            partes = []
            for n, d in notas:
                f0 = 784.0 * 2 ** (n / 12)
                tt = np.arange(int(sr * d * 0.42)) / sr
                env = np.exp(-tt / 0.25)
                partes.append((np.sin(TAU * f0 * tt) + 0.35 * np.sin(TAU * 2 * f0 * tt) + 0.15 * np.sin(TAU * 3.01 * f0 * tt)) * env)
            s = np.concatenate([np.zeros(sr)] + partes)
            s = s / np.abs(s).max() * 0.6
            ruta.parent.mkdir(parents=True, exist_ok=True)
            with wave.open(str(ruta), "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(sr)
                w.writeframes((s * 32767).astype(np.int16).tobytes())
        import reproducir
        reproducir.sonar(ruta, float(cfg.get("volumen", g.CONTEMPLACION.get("volumen", 0.12))))
    except Exception:
        pass


def dibujar_muñeco(ctx, k, alto):
    s = alto / 40
    ctx.translate(12 * s, 40 * s)
    for r, y in ((8, -8), (6, -21), (4.4, -31)):  # tres bolas
        ctx.set_source_rgba(0.95, 0.96, 1.0, 1)
        ctx.arc(0, y * s, r * s, 0, TAU)
        ctx.fill()
    ctx.set_source_rgba(0.05, 0.05, 0.05, 1)
    ctx.rectangle(-4.5 * s, -36 * s, 9 * s, 1.5 * s)  # sombrero
    ctx.fill()
    ctx.rectangle(-3 * s, -42 * s, 6 * s, 6.5 * s)
    ctx.fill()
    for ox in (-1.5, 1.5):
        ctx.arc(ox * s, -32 * s, 0.6 * s, 0, TAU)
        ctx.fill()
    ctx.set_source_rgba(1.0, 0.5, 0.1, 1)  # nariz
    ctx.move_to(0, -30.8 * s)
    ctx.line_to(4 * s, -30.2 * s)
    ctx.line_to(0, -29.6 * s)
    ctx.fill()
    ctx.set_source_rgba(0.75, 0.08, 0.08, 1)  # bufanda
    ctx.rectangle(-5 * s, -27.5 * s, 10 * s, 2 * s)
    ctx.fill()
    ctx.rectangle(2.5 * s, -27 * s, 2 * s, 6 * s)
    ctx.fill()
    ctx.set_source_rgba(0.3, 0.2, 0.12, 1)  # brazos de palo
    ctx.set_line_width(0.8 * s)
    ctx.move_to(-5.5 * s, -22 * s)
    ctx.line_to(-12 * s, -27 * s)
    ctx.move_to(5.5 * s, -22 * s)
    ctx.line_to(12 * s, -26 * s)
    ctx.stroke()
    ctx.set_source_rgba(0.05, 0.05, 0.05, 1)
    for y in (-23, -19, -15):
        ctx.arc(0, y * s, 0.6 * s, 0, TAU)
        ctx.fill()


class Muñeco(EventoT):
    """El muñeco de nieve aparece en la loma (de abajo arriba, bola a bola) y se queda hasta el 6 de enero."""
    nombre = "muñeco"
    fps = 12

    def __init__(self, c, rng, t0, mundo=None):
        super().__init__(c, rng, t0, mundo)
        self.dur = 14.0

    def sprites(self, t):
        e = t - self.t0
        if not 0 <= e <= self.dur:
            return []
        if self.mu is None:
            return []
        f = min(1.0, e / (self.dur - 2))
        spr = self.mu.eventos_t.muñeco_sprite(f)
        if e >= self.dur - 0.2:
            self.mu.eventos_t.dejar("muñeco")
        return spr


class Campanadas(EventoT):
    """Nochevieja: doce destellos, uno por segundo desde las 23:59:48 (con una campanada si suena el fondo); a las
    00:00, cohetes que escriben el año nuevo y una traca de fuegos."""
    nombre = "campanadas"
    grande = True
    fps = 20

    def __init__(self, c, rng, t0, mundo=None, año=None):
        super().__init__(c, rng, t0, mundo)
        self.dur = 12.0 + 70.0
        self.año = año or (dt.date.today().year + 1)
        self.fuegos = []
        self.lanzados = 0

    def sprites(self, t):
        e = t - self.t0
        if not 0 <= e <= self.dur:
            return []
        import avisos
        c, k = self.c, self.c.k
        out = []
        if e < 12:
            fase = e % 1.0
            f = math.exp(-fase / 0.25)
            xg = c.en_x(0.795)
            yg = float(np.asarray(c.cupula)[int(xg)]) - 160 * k
            out += cl.limpiar([cl.punto(c, xg, yg, 3 * k, f, (1.0, 0.95, 0.8)), cl.punto(c, xg, yg, 40 * k, 0.15 * f, (1.0, 0.9, 0.7))])
            if int(e) >= self.lanzados and fase < 0.1:
                self.lanzados = int(e) + 1
                campanada()
        else:
            u = e - 12
            if not self.fuegos:  # el año nuevo, escrito con chispas, y una traca
                t12 = self.t0 + 12
                self.fuegos.append(avisos.Fuegos(c, self.rng, t12, texto=str(self.año), escala=1.4, cohetes=3))
                for i in range(9):
                    col = [(1.0, 0.85, 0.4), (0.9, 0.3, 0.3), (0.5, 0.8, 1.0), (0.6, 1.0, 0.5), (1.0, 0.5, 0.9)][i % 5]
                    self.fuegos.append(avisos.Fuegos(c, self.rng, t12 + 9 + i * 5.5, color=col, escala=0.8 + 0.4 * self.rng.random(),
                                                     centro=(c.en_x(self.rng.uniform(0.2, 0.8)), c.en_y(self.rng.uniform(0.15, 0.4)))))
            for fz in self.fuegos:
                if fz.t0 <= t <= fz.fin():
                    out += fz.sprites(t)
        return out

    def luces(self, t):
        out = []
        for fz in self.fuegos:
            if fz.t0 <= t <= fz.fin():
                out += fz.luces(t)
        e = t - self.t0
        if 0 <= e < 12:
            c, xg = self.c, self.c.en_x(0.795)
            out.append(("cielo", (1.0, 0.95, 0.85), 0.07 * math.exp(-(e % 1.0) / 0.25), xg,
                        float(np.asarray(c.cupula)[int(xg)]) - 160 * c.k))
        return out

    def brillos(self, t):  # (J2)
        out = sum((fz.brillos(t) for fz in self.fuegos if fz.t0 <= t <= fz.fin()), [])
        e = t - self.t0
        if 0 <= e < 12:
            c, k = self.c, self.c.k
            xg = c.en_x(0.795)
            out.append((xg, float(np.asarray(c.cupula)[int(xg)]) - 160 * k, 80 * k, 0.2 * math.exp(-(e % 1.0) / 0.25),
                        (1.0, 0.92, 0.75)))
        return out


def campanada():
    """Una campanada real (recursos/sonido/campanada_*.ogg, K5; la misma campana las doce), por la mezcla."""
    try:
        import avisos
        cfg = avisos.config().get("contemplacion", {})
        if not cfg.get("sonido", False):
            return
        import ambiente
        m = ambiente.mezcla()
        m.volumen = float(cfg.get("volumen", g.CONTEMPLACION.get("volumen", 0.12)))
        m.soltar("campanada", 0.8, pan=0.0)
    except Exception:
        pass


def _camello(ctx, s, paso, jinete):
    ctx.set_source_rgba(0.08, 0.06, 0.05, 1)
    ctx.save()
    ctx.scale(1, 0.55)
    ctx.arc(0, 0, 0.6 * s, 0, TAU)  # cuerpo
    ctx.restore()
    ctx.fill()
    ctx.arc(-0.1 * s, -0.35 * s, 0.32 * s, math.pi, 0)  # joroba
    ctx.fill()
    ctx.set_line_width(0.14 * s)
    ctx.move_to(0.5 * s, -0.05 * s)  # cuello
    ctx.curve_to(0.8 * s, 0.0, 0.85 * s, -0.5 * s, 0.95 * s, -0.6 * s)
    ctx.stroke()
    ctx.arc(1.02 * s, -0.62 * s, 0.12 * s, 0, TAU)
    ctx.fill()
    ctx.set_line_width(0.09 * s)
    a = (0.12, -0.12)[paso]
    for px, sg in ((0.35, 1), (0.2, -1), (-0.3, 1), (-0.45, -1)):
        ctx.move_to(px * s, 0.2 * s)
        ctx.line_to((px + sg * a) * s, 0.85 * s)
        ctx.stroke()
    if jinete:  # el rey, con su corona
        ctx.arc(-0.1 * s, -0.95 * s, 0.17 * s, 0, TAU)
        ctx.fill()
        ctx.rectangle(-0.25 * s, -0.8 * s, 0.3 * s, 0.35 * s)
        ctx.fill()
        ctx.set_source_rgba(0.95, 0.78, 0.3, 1)
        ctx.move_to(-0.24 * s, -1.08 * s)
        for i, dx in enumerate((-0.18, -0.12, -0.06, 0.0, 0.04)):
            ctx.line_to(dx * s, (-1.25 if i % 2 else -1.1) * s)
        ctx.close_path()
        ctx.fill()


class Camellos(EventoT):
    """Reyes: tres camellos con sus reyes en silueta por la cresta de la loma, al atardecer del 5 de enero."""
    nombre = "camellos"
    grande = True
    fps = 12

    def __init__(self, c, rng, t0, mundo=None):
        super().__init__(c, rng, t0, mundo)
        k = c.k
        self.dur = 70.0
        self.s = 20 * k
        self.frames = [figura(2.4 * self.s, 2.4 * self.s, lambda ctx, p=p: (ctx.translate(0.9 * self.s, 1.4 * self.s), _camello(ctx, self.s, p, True)))
                       for p in (0, 1)]  # (de perfil, mirando a la derecha)
        self.dirx = float(rng.choice([-1, 1]))  # hacia dónde van; el dibujo, en espejo si van a la izquierda (K1.3)
        if self.dirx < 0:
            self.frames = [np.ascontiguousarray(f_[:, ::-1]) for f_ in self.frames]

    def sprites(self, t):
        e = t - self.t0
        if not 0 <= e <= self.dur:
            return []
        c, k = self.c, self.c.k
        perfil = np.asarray(c.cupula)
        op = self.nivel(t, 4, 6)
        out = []
        ancla = 0.9 * self.s if self.dirx > 0 else 2.4 * self.s - 0.9 * self.s  # (el mismo punto del camello, en espejo)
        x0 = c.en_x(0.05) if self.dirx > 0 else c.en_x(0.95)
        for i in range(3):  # el primero, delante
            x = x0 + self.dirx * (e * 0.011 * c.Wr - i * 56 * k)
            if not 0 <= x < c.W:
                continue
            y = float(perfil[int(x)]) - 1.4 * self.s - 1.0 * self.s + abs(math.sin(e * 2.2 + i)) * 1.5 * k
            out.append(cl.Sprite(x - ancla, y, self.frames[(int(e * 2.2) + i) % 2], opacidad=op))
        if e > self.dur - 3 and self.mu is not None:
            self.mu.eventos_t.dejar("regalos_reyes")
        return out


# ─────────────────────────── San Valentín, Carnaval ───────────────────────────


class Corazon(EventoT):
    """Las luciérnagas se juntan en un corazón sobre la hamaca, laten un momento y se dispersan."""
    nombre = "corazon"
    fps = 20

    def __init__(self, c, rng, t0, mundo=None):
        super().__init__(c, rng, t0, mundo)
        k = c.k
        self.dur = 24.0
        n = 42
        cx, cy = float(c.fx) + 218 * k, float(c.fy) - 120 * k
        self.puntos = []
        for i in range(n):
            a = TAU * i / n
            hx = 16 * math.sin(a) ** 3
            hy = -(13 * math.cos(a) - 5 * math.cos(2 * a) - 2 * math.cos(3 * a) - math.cos(4 * a))
            self.puntos.append(((cx + rng.normal(0, 140) * k, cy + rng.normal(0, 60) * k), (cx + hx * 2.6 * k, cy + hy * 2.6 * k), rng.uniform(0, TAU)))

    def sprites(self, t):
        e = t - self.t0
        if not 0 <= e <= self.dur:
            return []
        c, k = self.c, self.c.k
        junta = ss(2, 9, e) * (1 - ss(16, 22, e))
        late = 1 + 0.25 * max(0.0, math.sin(e * 6)) * ss(9, 10, e) * (1 - ss(15, 16, e))
        out = []
        for (x0, y0), (x1, y1), f in self.puntos:
            x = x0 + (x1 - x0) * junta + 6 * k * math.sin(e * 1.3 + f) * (1 - junta)
            y = y0 + (y1 - y0) * junta + 6 * k * math.cos(e * 1.1 + f) * (1 - junta)
            b = (0.5 + 0.5 * math.sin(e * 3 + f)) * (1 - junta) + junta * late * 0.9
            out += cl.limpiar([cl.punto(c, x, y, 1.2 * k, b * self.nivel(t, 2, 3), (1.0, 0.55, 0.6) if junta > 0.5 else (0.75, 1.0, 0.45))])
        return out


class Confeti(EventoT):
    """Carnaval: confeti y serpentinas de colores que salen de la hoguera y caen dando vueltas."""
    nombre = "confeti"
    fps = 20

    def __init__(self, c, rng, t0, mundo=None):
        super().__init__(c, rng, t0, mundo)
        k = c.k
        self.dur = 18.0
        self.p = [dict(vx=rng.normal(0, 60) * k, vy=-rng.uniform(140, 260) * k, t0=rng.uniform(0, 1.2), w=rng.uniform(4, 9), fase=rng.uniform(0, TAU),
                       col=[(1.0, 0.3, 0.35), (1.0, 0.85, 0.2), (0.3, 0.8, 1.0), (0.5, 1.0, 0.4), (0.95, 0.45, 1.0)][int(rng.integers(5))])
                  for _ in range(110)]
        self.pieza = figura(7 * k, 5 * k, lambda ctx: (ctx.set_source_rgba(1, 1, 1, 1), ctx.rectangle(0.5 * k, 1.2 * k, 5.5 * k, 2.6 * k), ctx.fill()))

    def sprites(self, t):
        e = t - self.t0
        if not 0 <= e <= self.dur:
            return []
        c, k = self.c, self.c.k
        luz = 0.4 + 0.6 * max(self.luz(), 0.6 * self.fuego())
        out = []
        for p in self.p:
            u = e - p["t0"]
            if u < 0:
                continue
            caida = min(u, 1.4)
            x = float(c.fx) + p["vx"] * u + 10 * k * math.sin(p["w"] * u + p["fase"])
            y = float(c.fy) - 30 * k + p["vy"] * caida + 0.5 * 220 * k * caida ** 2 + max(0.0, u - 1.4) * 28 * k
            if y > float(c.fy) + 30 * k:
                continue
            gira = abs(math.cos(p["w"] * u * 1.7 + p["fase"]))
            clave = (tuple(p["col"]), round(gira, 1), round(luz, 1))
            if clave not in self.cache:
                arr = self.pieza.copy()
                arr[..., :3] *= np.array(p["col"], F32) * F32(luz)
                arr *= F32(0.3 + 0.7 * gira)
                self.cache[clave] = arr
            out.append(cl.Sprite(x, y, self.cache[clave], opacidad=self.nivel(t, 0.3, 3)))
        return out


# ─────────────────────────── verano ───────────────────────────


class FarolillosSanJuan(EventoT):
    """Farolillos de papel que se sueltan desde el campamento y suben despacio con el viento, encendidos."""
    nombre = "farolillos_san_juan"
    grande = True
    fps = 12

    def __init__(self, c, rng, t0, mundo=None):
        super().__init__(c, rng, t0, mundo)
        k = c.k
        self.dur = 75.0
        self.f = [dict(t0=rng.uniform(0, 30), x=float(c.fx) + rng.uniform(-40, 260) * k, v=rng.uniform(9, 15) * k,
                       deriva=rng.uniform(2, 6) * k, fase=rng.uniform(0, TAU)) for _ in range(int(rng.integers(9, 15)))]

        def d(ctx):
            ctx.set_source_rgba(1.0, 0.7, 0.35, 1)
            ctx.move_to(1.5 * k, 0)
            ctx.line_to(6.5 * k, 0)
            ctx.line_to(7.5 * k, 9 * k)
            ctx.line_to(0.5 * k, 9 * k)
            ctx.close_path()
            ctx.fill()
        self.arr = luz_sumada(figura(8 * k, 10 * k, d))
        self.sitios = []

    def sprites(self, t):
        e = t - self.t0
        if not 0 <= e <= self.dur:
            return []
        c, k = self.c, self.c.k
        out, self.sitios = [], []
        for f in self.f:
            u = e - f["t0"]
            if u < 0:
                continue
            x = f["x"] + f["deriva"] * u + 4 * k * math.sin(u * 0.4 + f["fase"])
            y = float(c.fy) - 20 * k - f["v"] * u
            lejos = max(0.25, 1 - u / 70)  # se alejan: más pequeños y tenues
            parpadeo = 0.85 + 0.15 * math.sin(u * 5 + f["fase"])
            op = lejos * parpadeo * self.nivel(t, 1, 8)
            out.append(cl.Sprite(x, y, self.arr, escala=1 if lejos > 0.6 else 0.6, opacidad=op))
            out += cl.limpiar([cl.punto(c, x + 4 * k, y + 6 * k, 9 * k * lejos, 0.1 * op, (1.0, 0.65, 0.3))])
            self.sitios.append((x + 4 * k, y + 6 * k, 26 * k * lejos, 0.075 * op, (1.0, 0.62, 0.3)))
        return out

    def brillos(self, t):  # (J2) los de ahora mismo (los acaba de colocar sprites)
        return self.sitios if 0 <= t - self.t0 <= self.dur else []


class TormentaSeca(EventoT):
    """Tormenta de verano a lo lejos: relámpagos tras las lomas, que encienden el horizonte, sin lluvia."""
    nombre = "tormenta_seca"
    fps = 15

    def __init__(self, c, rng, t0, mundo=None):
        super().__init__(c, rng, t0, mundo)
        self.dur = 50.0
        self.x = c.en_x(rng.uniform(0.2, 0.85))
        self.rayos = sorted(rng.uniform(2, self.dur - 3, int(rng.integers(6, 10))))
        q = 8
        h, w = c.H // q + 1, c.W // q + 1
        y = (np.arange(h, dtype=F32) + 0.5) * q
        x = (np.arange(w, dtype=F32) + 0.5) * q
        perfil = float(np.median(c.perfil))
        brillo = np.exp(-np.clip(perfil - y, 0, None)[:, None] / (0.12 * c.Hr)) * np.exp(-((x[None, :] - self.x) / (0.18 * c.Wr)) ** 2)
        v = cl.visible_en(c, *np.ix_(np.clip(y.astype(int), 0, c.H - 1), np.clip(x.astype(int), 0, c.W - 1)))
        rgb = (brillo * v)[..., None] * np.array((0.85, 0.8, 1.0), F32)
        self.arr = cl.rgba(rgb.astype(F32), np.zeros(rgb.shape[:2], F32))

    def destello(self, t):
        e = t - self.t0
        return float(sum(math.exp(-((e - r) / 0.08) ** 2) + 0.6 * math.exp(-((e - r - 0.22) / 0.06) ** 2) for r in self.rayos))

    def luces(self, t):  # (J5: desde su sitio, tras las lomas: enciende también las nubes bajas de ese lado)
        f = min(1.0, self.destello(t)) if 0 <= t - self.t0 <= self.dur else 0.0
        return [("cielo", (0.8, 0.8, 1.0), 0.08 * f, self.x, float(self.c.perfil[int(self.x)]) - 50 * self.c.k)] if f > 0.02 else []

    def sprites(self, t):
        f = min(1.0, self.destello(t))
        return [cl.Sprite(0, 0, self.arr, escala=8, opacidad=0.5 * f)] if f > 0.02 else []


# ─────────────────────────── cumpleaños ───────────────────────────


def dibujar_tarta(ctx, k):
    s = k
    ctx.translate(10 * s, 16 * s)
    ctx.set_source_rgba(0.95, 0.88, 0.8, 1)
    ctx.rectangle(-8 * s, -6 * s, 16 * s, 6 * s)
    ctx.fill()
    ctx.set_source_rgba(0.85, 0.35, 0.45, 1)
    ctx.rectangle(-8 * s, -6.5 * s, 16 * s, 1.8 * s)
    ctx.fill()
    ctx.set_source_rgba(0.6, 0.6, 0.62, 1)  # el plato
    ctx.rectangle(-10 * s, -0.2 * s, 20 * s, 1.2 * s)
    ctx.fill()
    for dx in (-5, -1.5, 2, 5.5):  # velas
        ctx.set_source_rgba(0.9, 0.9, 1.0, 1)
        ctx.rectangle((dx - 0.5) * s, -10 * s, 1 * s, 4 * s)
        ctx.fill()


class VelasSopladas(EventoT):
    """Al pararte a mirar el día de un cumpleaños: las velas se apagan de un soplo (un hilo de humo) y unos fuegos
    escriben el nombre."""
    nombre = "velas"
    grande = True
    fps = 20

    def __init__(self, c, rng, t0, mundo=None, nombre_=None):
        super().__init__(c, rng, t0, mundo)
        self.dur = 26.0
        self.quien = nombre_ or "¡Feliz cumpleaños!"
        self.fuegos = None

    def sprites(self, t):
        e = t - self.t0
        if not 0 <= e <= self.dur:
            return []
        import avisos
        c, k = self.c, self.c.k
        out = []
        if self.mu is not None and e > 1.0:
            self.mu.eventos_t.velas_apagadas = self.mu.eventos_t.hoy
        if 1.0 < e < 5.0:  # el humo de las velas
            x0, y0 = self.mu.eventos_t.tarta_xy if self.mu is not None else (float(c.fx) - 60 * k, float(c.fy))
            for i in range(4):
                u = e - 1.0
                out += cl.limpiar([cl.punto(c, x0 + (i - 1.5) * 3.5 * k + 2 * k * math.sin(u * 3 + i), y0 - 12 * k - u * 9 * k, 1.6 * k,
                                            0.25 * (1 - u / 4), (0.7, 0.7, 0.72))])
        if e > 3.0:
            if self.fuegos is None:
                self.fuegos = avisos.Fuegos(c, self.rng, self.t0 + 3.0, texto=self.quien, escala=1.1)
            if self.fuegos.t0 <= t <= self.fuegos.fin():
                out += self.fuegos.sprites(t)
        return out

    def luces(self, t):
        return self.fuegos.luces(t) if self.fuegos is not None and self.fuegos.t0 <= t <= self.fuegos.fin() else []

    def brillos(self, t):
        return self.fuegos.brillos(t) if self.fuegos is not None and self.fuegos.t0 <= t <= self.fuegos.fin() else []


CLASES = {cl_.nombre: cl_ for cl_ in (Murcielagos, Esqueletos, Fantasma, FuegoVerde, Remolino, Pajaros, Vencejos, Mariposas,
                                       PapaNoel, Melodia, Muñeco, Campanadas, Camellos, Corazon, Confeti, FarolillosSanJuan,
                                       TormentaSeca, VelasSopladas)}
import dias  # noqa: E402
import dias_eventos  # noqa: E402  (aquí: usa lo de este módulo)
CLASES.update(dias_eventos.CLASES)  # (fase G) el momento de cada día señalado
# qué puede salir en cada temporada (y cuándo: «noche» con el Sol por debajo de −4°, «dia» por encima de 0°)
POR_TEMPORADA = {
    "halloween": [("murcielagos", "noche"), ("esqueletos", "noche"), ("fantasma", "noche"), ("fuego_verde", "noche")],
    "otoño": [("remolino", "dia"), ("ciguenas", "dia")],
    "navidad": [("melodia", "noche"), ("papa_noel", "noche"), ("muñeco", None)],
    "primavera": [("mariposas", "dia")],
    "verano": [("vencejos", "dia"), ("tormenta_seca", "noche")],
    "san_juan": [("farolillos_san_juan", "noche")],
    "san_valentin": [("corazon", "noche")],
    "carnaval": [("confeti", None)],
}


class EventosTemporada:
    """El planificador de las animaciones de temporada y lo que se queda en la escena."""

    def __init__(self, c, mundo, dec):
        self.c, self.mu, self.dec = c, mundo, dec
        self.rng = np.random.default_rng()
        self.eventos = []
        self.estado = leer_estado()
        self.de_verdad = None  # lo apuntado de verdad, mientras el cielo está en otra fecha (ver simular)
        self.ultimo = float(self.estado.get("ultimo", 0.0))
        self.hoy = None  # el día que se está pintando
        self.velas_apagadas = None  # el día en que se soplaron (al año siguiente, u otro cumpleaños, se encienden)
        k = c.k
        self.tarta_xy = (float(c.fx) - 62 * k, float(c.fy) + 14 * k)
        self.cache = {}

    def cfg(self):
        import temporada
        return temporada.config().get("eventos", {})

    def guardar(self):
        if self.de_verdad is None:
            guardar_estado(self.estado)

    def simular(self, si):
        """(K4) Con otra hora u otra fecha puesta (menú: Escena), lo que pasa se apunta aparte y sin guardar: ver
        Nochevieja en junio no gasta las campanadas de verdad."""
        if si and self.de_verdad is None:
            self.de_verdad, self.estado = self.estado, {}
        elif not si and self.de_verdad is not None:
            self.estado, self.de_verdad = self.de_verdad, None

    def dejar(self, que):
        """Algo que se queda en la escena (se guarda con la fecha: se quita solo cuando pasa su temporada)."""
        año = self.año_temporada(getattr(self, "hoy", None))  # (con otra fecha puesta, la suya)
        if self.estado.get(que) != año:
            self.estado[que] = año
            self.guardar()

    def año_temporada(self, hoy=None):
        hoy = hoy or dt.date.today()
        return hoy.year if hoy.month >= 6 else hoy.year - 1  # la Navidad 2026-27 es la «2026»

    def queda(self, que, hoy):
        """¿Sigue en la escena? El regalo y el muñeco hasta el 6 de enero; los regalos de Reyes, del 6 al 7."""
        if self.estado.get(que) != self.año_temporada(hoy):
            return False
        if que in ("regalo_noel", "muñeco"):
            return hoy.month == 12 or (hoy.month == 1 and hoy.day <= 6)
        if que == "regalos_reyes":
            return hoy.month == 1 and hoy.day <= 7
        return False

    def muñeco_sprite(self, f=1.0):
        c, k = self.c, self.c.k
        x = c.en_x(0.69)
        y = float(np.asarray(c.cupula)[int(x)]) + 3 * k
        luz = round(0.3 + 0.6 * (self.mu.luz_escena() if self.mu else 0), 1)
        clave = ("muñeco", luz)
        if clave not in self.cache:
            self.cache[clave] = tono(figura(24 * k, 42 * k, lambda ctx: dibujar_muñeco(ctx, k, 40 * k)), luz)
        arr = self.cache[clave]
        h = arr.shape[0]
        corte = int(h * (1 - f))  # aparece de abajo arriba
        if corte >= h:
            return []
        return [cl.Sprite(x - 12 * k, y - h + corte, arr[corte:])]

    def _cosas(self, hoy, luz, cerca):
        """Lo que se queda: el regalo de Papá Noel, el muñeco, los regalos de Reyes, la tarta del cumpleaños."""
        c, k = self.c, self.c.k
        out = []

        def regalo(x, y, col, w=8, h=7):
            def d(ctx):
                ctx.set_source_rgba(*col, 1)
                ctx.rectangle(0, 2 * k, w * k, h * k)
                ctx.fill()
                ctx.set_source_rgba(0.95, 0.85, 0.35, 1)
                ctx.rectangle(w * k / 2 - 0.7 * k, 2 * k, 1.4 * k, h * k)
                ctx.fill()
                ctx.rectangle(0, 2 * k + h * k * 0.4, w * k, 1.2 * k)
                ctx.fill()
                ctx.arc(w * k / 2 - 1.5 * k, 1.5 * k, 1.3 * k, 0, TAU)
                ctx.arc(w * k / 2 + 1.5 * k, 1.5 * k, 1.3 * k, 0, TAU)
                ctx.fill()
            clave = ("regalo", col, w, h, round(cerca, 1))
            if clave not in self.cache:
                self.cache[clave] = tono(figura(w * k + 1, h * k + 3 * k, d), cerca)
            return cl.Sprite(x, y - h * k - 3 * k, self.cache[clave])

        if self.queda("regalo_noel", hoy):
            out.append(regalo(float(c.fx) + 68 * k, float(c.fy) + 12 * k, (0.75, 0.1, 0.12), 10, 8))
        if self.queda("muñeco", hoy):
            out += self.muñeco_sprite(1.0)
        if self.queda("regalos_reyes", hoy):
            for i, col in enumerate(((0.2, 0.3, 0.75), (0.75, 0.55, 0.1), (0.5, 0.15, 0.5))):
                out.append(regalo(float(c.fx) - 40 * k + i * 9 * k, float(c.fy) + 26 * k, col, 7, 6))
        import cielo as cl_
        self.hoy = hoy
        hoy_s = hoy.strftime("%m-%d")
        cumple = [f for f in cl_.fechas_anuales() if f["tipo"] == "cumpleaños" and f["dia"] == hoy_s]
        if cumple:  # la tarta, todo el día; las velas encendidas hasta que se apagan al contemplar
            x, y = self.tarta_xy
            clave = ("tarta", round(cerca, 1))
            if clave not in self.cache:
                self.cache[clave] = tono(figura(20 * k, 18 * k, lambda ctx: dibujar_tarta(ctx, k)), cerca)
            out.append(cl.Sprite(x - 10 * k, y - 16 * k, self.cache[clave]))
            if not (self.velas_apagadas == hoy or self.estado.get("velas") == hoy.isoformat()):
                t = time.time()
                for i, dx in enumerate((-5, -1.5, 2, 5.5)):
                    b = 0.8 + 0.2 * math.sin(t * 11 + i * 1.7)
                    out += cl.limpiar([cl.punto(c, x + dx * k, y - 11.5 * k, 1.0 * k, b, (1.0, 0.8, 0.4)),
                                       cl.punto(c, x + dx * k, y - 11.5 * k, 5 * k, 0.1 * b, (1.0, 0.7, 0.3))])
        return out, cumple

    def momento_del_dia(self, cuales, hoy, sol_alt, hay_grande):
        """(fase G) El momento de un día señalado que aún no ha pasado hoy y que ahora se vería: (día, evento) o None."""
        for dia in sorted(set(cuales) & dias.DIAS.keys()):
            n = dias.momento_de(dia, hoy)
            if n is None or self.estado.get("dia_" + dia) == hoy.isoformat():
                continue
            if dias.DIAS[dia].luz == "noche" and sol_alt > -4 or CLASES[n].grande and hay_grande:
                continue
            if cl.con_este_tiempo(n, self.mu.tiempo_eventos()) > 0.3:  # (si no, espera a que abra)
                return dia, n
        return None

    def actualizar(self, ta, t, cuales, sol_alt, hay_grande, nivel):
        """Una vez por fotograma: decide si empieza alguna y devuelve sus sprites (y lo que se queda)."""
        self.simular(abs(ta - t) > 60)
        hoy = self.hoy = dt.date.fromtimestamp(ta)
        cuales = set(cuales)
        if hoy.month == 2 and hoy.day == 14:
            cuales.add("san_valentin")
        if carnaval(hoy):
            cuales.add("carnaval")
        self.eventos = [e for e in self.eventos if t <= e.fin() + 6]
        cfg = self.cfg()
        luz, cerca = self.mu.luz_escena(), 0.2 + 0.75 * (1 - self.mu.fuego_dia())
        cosas, cumple = self._cosas(hoy, luz, cerca)
        # a la fuerza (outer-evento --temporada-evento)
        for n in (cl.tomar_orden(FORZAR) or "").split():
            if n in CLASES and any(type(e) is CLASES[n] and t <= e.fin() for e in self.eventos):
                print(f"{time.strftime('%H:%M:%S')} temporada: {n} ya está en marcha", flush=True)
                continue  # (otra pulsación no pone otro encima)
            self.empezar(n, t, hoy, cumple)
        corriendo = any(t <= e.fin() for e in self.eventos)
        local = dt.datetime.fromtimestamp(ta)
        # las campanadas no esperan a nada: a su hora, aunque haya otra cosa en marcha
        if cfg.get("activos", True) and hoy.month == 12 and hoy.day == 31 and "nochevieja" in cuales \
                and local.time() >= dt.time(23, 59, 48) and self.estado.get("campanadas") != hoy.year:
            self.estado["campanadas"] = hoy.year
            self.guardar()
            self.empezar("campanadas", t - (local - local.replace(hour=23, minute=59, second=48)).total_seconds(), hoy, cumple)
            corriendo = True
        if cfg.get("activos", True) and not corriendo:
            # a hora fija
            if "reyes" in cuales and hoy.day == 5 and 18 <= local.hour < 23 and sol_alt < 0 and self.estado.get("camellos") != hoy.year \
                    and not hay_grande:
                self.estado["camellos"] = hoy.year
                self.guardar()
                self.empezar("camellos", t, hoy, cumple)
            elif "navidad" in cuales and hoy.month == 12 and hoy.day == 24 and local.hour >= 21 and \
                    self.estado.get("noche_buena") != hoy.year and not hay_grande:
                self.estado["noche_buena"] = hoy.year
                self.guardar()
                self.empezar("papa_noel", t, hoy, cumple)
            elif cumple and nivel >= 0.6 and self.estado.get("velas") != hoy.isoformat() and not hay_grande:
                self.estado["velas"] = hoy.isoformat()
                self.guardar()
                self.empezar("velas", t, hoy, cumple)
            elif nivel >= 0.6 and (toca := self.momento_del_dia(cuales, hoy, sol_alt, hay_grande)):
                self.estado["dia_" + toca[0]] = hoy.isoformat()
                self.guardar()
                self.empezar(toca[1], t, hoy, cumple)
            elif t - self.ultimo > float(cfg.get("espera_min", 25)) * 60:
                # al azar: como mucho una cada espera_min, con una probabilidad que da una cada ~cada_min de media
                cada = max(5.0, float(cfg.get("cada_min", 45))) * 60
                if self.rng.random() < 1 - math.exp(-1.0 / cada * min(1.0, max(0.0, t - getattr(self, "t_ant", t)))):
                    posibles = []
                    for temp in cuales:
                        for nombre, cuando in POR_TEMPORADA.get(temp, []):
                            if cuando == "noche" and sol_alt > -4 or cuando == "dia" and sol_alt < 0:
                                continue
                            if CLASES[nombre].grande and hay_grande:
                                continue
                            pega = cl.con_este_tiempo(nombre, self.mu.tiempo_eventos())  # (J4)
                            if pega <= 0 or self.rng.random() > pega:
                                continue
                            if nombre == "muñeco" and self.queda("muñeco", hoy):
                                continue
                            posibles.append(nombre)
                    if posibles:
                        self.empezar(str(self.rng.choice(posibles)), t, hoy, cumple)
        self.t_ant = t
        out = list(cosas)
        for e in self.eventos:
            out += e.sprites(t)
        return out

    def empezar(self, nombre, t, hoy=None, cumple=()):
        if nombre == "luna_cosecha":  # la Luna de verdad, grande y anaranjada al salir (10 min)
            self.mu.luna.cosecha_forzada = (self.mu.t_astro if hasattr(self.mu, "t_astro") else time.time()) + 600
            return None
        if nombre not in CLASES:
            return None
        cls = CLASES[nombre]
        if nombre == "velas":
            ev = VelasSopladas(self.c, self.rng, t, self.mu, cumple[0]["nombre"] if cumple else None)
        elif nombre == "campanadas":
            ev = Campanadas(self.c, self.rng, t, self.mu, (hoy or dt.date.today()).year + 1)
        else:
            ev = cls(self.c, self.rng, t, self.mu)
        self.eventos.append(ev)
        self.ultimo = t
        self.estado["ultimo"] = t
        self.guardar()
        print(f"{time.strftime('%H:%M:%S')} temporada: {nombre}", flush=True)
        return ev

    def ritmo(self, t):
        for e in self.eventos:
            if isinstance(e, Melodia):
                r = e.ritmo(t)
                if r is not None:
                    return r
        return None

    def luces(self, t):
        out = []
        for e in self.eventos:
            if e.t0 <= t <= e.fin() + 6:
                out += e.luces(t)
        return [l_ for l_ in out if not (l_[0] == "fuego" and l_[2] == 0.0)]

    def brillos(self, t):
        fijos = list(self.dec.dias.brillos()) if getattr(self.dec, "dias", None) is not None else []  # (fase G: la noria, la vela…)
        return sum((e.brillos(t) for e in self.eventos if e.t0 <= t <= e.fin()), fijos)

    def hay_grande(self, t):
        return any(e.grande and e.t0 <= t <= e.fin() for e in self.eventos)

    def fps(self, t):
        dd = getattr(self.dec, "dias", None)
        return max([e.fps for e in self.eventos if e.t0 <= t <= e.fin() + 6] + [dd.fps(dd.cuales) if dd is not None else 0])

    def tormenta(self, t):
        return max([e.destello(t) for e in self.eventos if isinstance(e, TormentaSeca)] or [0.0])
