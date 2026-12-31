"""
El momento de cada día señalado (fase G; los días: dias.py): pasa una vez, al pararse a mirar ese día (lo lanza
temporada_eventos.EventosTemporada). Como los demás eventos (fase J): su luz en la escena (luces), lo que deslumbra
(brillos), más tenue junto al horizonte lo que está lejos y con el tiempo que le pega (cielo.con_este_tiempo).

- Pi: unos fuegos escriben 3,14159265 cifra a cifra y las chispas se cierran en un círculo.
- Yuri: su cápsula cruza de oeste a este y las chispas de su estela escriben «¡Poyéjali!».
- La Luna: un módulo pequeño baja hasta la Luna de verdad (o hacia donde saldrá); queda un destello en la Tranquilidad.
- Darwin: el árbol de la vida se dibuja con luces desde la loma y se deshace en pájaros.
- El Libro: las páginas se sueltan y se van volando.        - La Tierra: sale, pequeña y azul, tras la montaña y se pone.
- Andalucía: fuegos verdes y blancos.        - San Lucas: fuegos de feria sobre las colinas, la última noche.
- Acción de Gracias: una hilera de velas flotantes sube desde la mesa.        - Año Nuevo Chino: un dragón de chispas.
- El punto azul pálido: la Tierra de un píxel en un rayo de luz.

Probar sin esperar: outer-evento --temporada-evento NOMBRE. (Este módulo lo importa temporada_eventos al acabar el suyo.)
"""
import math

import numpy as np

import cielo as cl
import dias_deco
import escena
import generate as g
import hilos
from generate import F32, TAU
from temporada_eventos import EventoT, figura, luz_sumada, tono


def ss(a, b, x):
    """generate.ss, también con arrays."""
    return g.smoothstep(a, b, x) if isinstance(x, np.ndarray) else g.ss(a, b, x)


def _chispas(xs, ys, b, cols, **kw):
    import avisos
    b = np.asarray(b, F32)
    return avisos.chispas(np.asarray(xs, F32), np.asarray(ys, F32), b, np.broadcast_to(np.asarray(cols, F32), (len(b), 3)), **kw)


def _detras(c, xs, ys):
    """0…1 por punto: cuánto se ve de algo que está en el cielo (detrás del suelo, los árboles y la montaña)."""
    xi, yi = np.asarray(xs).astype(int), np.asarray(ys).astype(int)
    ok = (xi >= 0) & (xi < c.W) & (yi >= 0) & (yi < c.H)
    v = np.asarray(c.visible[np.clip(yi, 0, c.H - 1), np.clip(xi, 0, c.W - 1)], F32)
    return np.where(ok, v[..., 0] if v.ndim == 2 else v, 0.0).astype(F32)


def _puntos_de(m, n, rng):
    """n puntos al azar de una máscara (x, y desde su centro)."""
    h, w = m.shape
    ty, tx = np.divmod(rng.choice(m.size, n, p=(m / m.sum()).ravel()), w)
    return (tx + rng.random(n) - w / 2).astype(F32), (ty + rng.random(n) - h / 2).astype(F32)


# ─────────────────────────── Pi ───────────────────────────


class Pi(EventoT):
    nombre = "pi"
    grande = True
    fps = 20
    CIFRAS = "3,14159265"
    CADA = 0.95  # s entre una cifra y la siguiente
    ORO, AZUL = (1.0, 0.82, 0.42), (0.62, 0.84, 1.0)

    def __init__(self, c, rng, t0, mundo=None):
        super().__init__(c, rng, t0, mundo)
        import avisos
        k = c.k
        ms = [avisos.mascara_texto(d, 58 * k) for d in self.CIFRAS]
        anchos = [m.shape[1] - 12 + 7 * k for m in ms]
        self.cx, self.cy = escena.a_la_vista(c, c.en_x(0.40), sum(anchos) / 2 + 10 * k), c.en_y(0.27)
        x = self.cx - sum(anchos) / 2
        # la línea de base común: la coma, abajo (las máscaras van recortadas a lo que se ve de cada una)
        alto = max(m.shape[0] for m in ms)
        self.sitios, tx, ty, tn, col, ori = [], [], [], [], [], []
        self.letras = []
        for i, (m, a) in enumerate(zip(ms, anchos)):
            mx, my = x + a / 2, self.cy + alto / 2 - m.shape[0] / 2 + (6 * k if self.CIFRAS[i] == "," else 0)
            n = 34 if self.CIFRAS[i] == "," else 125
            px, py = _puntos_de(m, n, rng)
            tx.append(mx + px)
            ty.append(my + py)
            tn.append(np.full(n, 0.8 + i * self.CADA + 0.9, F32))
            ori.append(np.tile([mx, my], (n, 1)))
            color = np.array(self.ORO if i < 2 else self.AZUL, F32)
            col.append(np.clip(color * rng.uniform(0.85, 1.12, (n, 1)), 0, 1.2))
            self.letras.append((mx - m.shape[1] / 2, my - m.shape[0] / 2, cl.rgba(m[..., None] * color * F32(0.42), np.zeros(m.shape, F32)), 0.8 + i * self.CADA + 0.9))
            self.sitios.append((float(mx), float(my), 0.8 + i * self.CADA, tuple(float(v) for v in color)))
            x += a
        self.tx, self.ty, self.tn = (np.concatenate(v).astype(F32) for v in (tx, ty, tn))
        self.col, self.ori = np.concatenate(col).astype(F32), np.concatenate(ori).astype(F32)
        n = self.n = len(self.tx)
        self.vx, self.vy, self.tw = rng.normal(0, 1, n).astype(F32), rng.normal(0, 1, n).astype(F32), rng.uniform(0, TAU, n).astype(F32)
        self.ang = (TAU * (np.argsort(np.argsort(self.tx + 0.01 * self.ty)) + 0.5) / n).astype(F32)  # (en orden: la línea se enrolla)
        self.R = 104 * k
        self.ox = float(c.fx) + 40 * k
        self.oy = float(c.cupula[int(self.ox)])
        self.cierra = self.sitios[-1][2] + 0.9 + 3.4  # cuándo empieza a cerrarse
        self.cae = self.cierra + 2.6 + 4.6
        self.dur = self.cae + 2.8

    def sprites(self, t):
        e = t - self.t0
        if not 0 <= e <= self.dur:
            return []
        c, k = self.c, self.c.k
        out = []
        for mx, my, ts, col in self.sitios:  # los cohetes, uno por cifra
            p = (e - ts) / 0.9
            if 0 <= p < 1:
                for j in range(7):
                    q = max(0.0, p - 0.03 * j)
                    q = 1 - (1 - q) ** 2
                    out.append(cl.punto(c, self.ox + (mx - self.ox) * q, self.oy + (my - self.oy) * q, (0.8 + 0.12 * j) * k,
                                        0.85 if j == 0 else 0.22 * (1 - j / 7), (1.0, 0.9, 0.7)))
            elif 1 <= p < 1.7:
                out.append(cl.punto(c, mx, my, 12 * k, 0.5 * math.exp(-(p - 1) / 0.2), (1, 1, 0.95), tapar=False))
        u = e - self.tn
        ease = 1 - (1 - np.clip(u / 1.0, 0, 1)) ** 3
        curva = np.sin(math.pi * np.clip(u / 1.0, 0, 1)) * (1 - np.clip(u, 0, 1))
        xs = self.ori[:, 0] + (self.tx - self.ori[:, 0]) * ease + self.vx * 22 * k * curva
        ys = self.ori[:, 1] + (self.ty - self.ori[:, 1]) * ease + self.vy * 22 * k * curva
        f = float(ss(0, 2.6, e - self.cierra))
        if f > 0:  # se enrolla en un círculo, que gira despacio
            a = self.ang + 0.16 * (e - self.cierra) - math.pi / 2
            r = self.R * (1 + 0.012 * self.vx)
            xs = xs + (self.cx + r * np.cos(a) - xs) * f
            ys = ys + (self.cy + r * np.sin(a) - ys) * f
        d = max(0.0, e - self.cae)
        xs, ys = xs + self.vx * 10 * k * d, ys + 24 * k * d * d + self.vy * 5 * k * d
        b = 0.55 * (0.68 + 0.32 * np.sin(self.tw + e * 8)) * ss(0, 0.2, u) * float(1 - ss(0, 2.7, d))
        out += _chispas(xs, ys, b.astype(F32), self.col + (np.array(self.ORO, F32) - self.col) * F32(f))
        for x, y, spr, tl in self.letras:
            op = float(ss(0.6, 1.3, e - tl) * (1 - ss(0, 0.7, e - self.cierra)))
            if op > 0.01:
                out.append(cl.Sprite(x, y, spr, opacidad=op))
        return cl.limpiar(out)

    def luces(self, t):
        e = t - self.t0
        out = [("cielo", col, 0.075 * math.exp(-(e - ts - 0.9) / 0.4), mx, my) for mx, my, ts, col in self.sitios if 0 <= e - ts - 0.9 < 2]
        circulo = float(ss(0.5, 2.6, e - self.cierra) * (1 - ss(0, 2, e - self.cae)))
        return out + ([("cielo", self.ORO, 0.03 * circulo, self.cx, self.cy)] if circulo > 0.1 else [])

    def brillos(self, t):
        e, k = t - self.t0, self.c.k
        out = [(mx, my, 60 * k, 0.2 * math.exp(-(e - ts - 0.9) / 0.25), col) for mx, my, ts, col in self.sitios if 0 <= e - ts - 0.9 < 1.5]
        circulo = float(ss(1.2, 2.8, e - self.cierra) * (1 - ss(0, 1.6, e - self.cae)))
        if circulo > 0.02:
            out += [(self.cx + self.R * math.cos(a), self.cy + self.R * math.sin(a), 24 * k, 0.04 * circulo, self.ORO) for a in np.linspace(0, TAU, 13)[:-1]]
        return out


# ─────────────────────────── la noche de Yuri ───────────────────────────


class Capsula(EventoT):
    nombre = "capsula"
    grande = True
    fps = 20

    def __init__(self, c, rng, t0, mundo=None):
        super().__init__(c, rng, t0, mundo)
        k = c.k
        self.dur = 46.0
        self.r = 15 * k
        self.y0 = c.en_y(0.36)
        self.estela = []
        self.letrero = None

        def d(ctx):
            import cairo
            r = self.r
            ctx.translate(2.2 * r, 2.2 * r)
            ctx.set_source_rgba(0.55, 0.58, 0.62, 1)  # el módulo de detrás (a la derecha: vuela hacia el este)
            ctx.move_to(0.6 * r, -0.72 * r)
            ctx.line_to(1.55 * r, -0.5 * r)
            ctx.line_to(2.0 * r, -0.22 * r)
            ctx.line_to(2.0 * r, 0.22 * r)
            ctx.line_to(1.55 * r, 0.5 * r)
            ctx.line_to(0.6 * r, 0.72 * r)
            ctx.fill()
            ctx.set_source_rgba(0.32, 0.34, 0.38, 1)
            ctx.rectangle(0.95 * r, -0.66 * r, 0.16 * r, 1.32 * r)
            ctx.fill()
            for lado in (-1, 1):  # las antenas
                ctx.set_source_rgba(0.75, 0.77, 0.8, 1)
                ctx.set_line_width(0.07 * r)
                ctx.move_to(1.3 * r, lado * 0.55 * r)
                ctx.line_to(2.3 * r, lado * 1.35 * r)
                ctx.stroke()
            p = cairo.RadialGradient(-0.35 * r, -0.4 * r, 0.1 * r, 0, 0, 1.05 * r)  # la esfera
            p.add_color_stop_rgba(0, 0.98, 0.97, 0.93, 1)
            p.add_color_stop_rgba(0.45, 0.7, 0.69, 0.68, 1)
            p.add_color_stop_rgba(1, 0.2, 0.21, 0.26, 1)
            ctx.arc(0, 0, r, 0, TAU)
            ctx.set_source(p)
            ctx.fill()
            ctx.set_source_rgba(0.28, 0.28, 0.32, 0.9)  # las juntas
            ctx.set_line_width(0.06 * r)
            for s in (0.35, 0.8):
                ctx.save()
                ctx.scale(s, 1)
                ctx.arc(0, 0, 0.97 * r, -math.pi / 2, math.pi / 2)
                ctx.restore()
                ctx.stroke()
            ctx.set_source_rgba(0.25, 0.22, 0.2, 1)  # la ventanilla, encendida
            ctx.arc(-0.38 * r, -0.05 * r, 0.33 * r, 0, TAU)
            ctx.fill()
            ctx.set_source_rgba(1.0, 0.82, 0.48, 1)
            ctx.arc(-0.38 * r, -0.05 * r, 0.24 * r, 0, TAU)
            ctx.fill()
            ctx.set_source_rgba(0.75, 0.12, 0.1, 1)  # y cuatro letras rojas, que a este tamaño son una franja
            ctx.rectangle(-0.3 * r, -0.62 * r, 0.6 * r, 0.12 * r)
            ctx.fill()
        self.arr = figura(4.7 * self.r, 4.4 * self.r, d)

    def _xy(self, e):
        f = e / self.dur
        c = self.c
        return c.W * (1.06 - 1.14 * f), self.y0 - 0.17 * c.Hr * math.sin(math.pi * f)

    def sprites(self, t):
        e = t - self.t0
        if not 0 <= e <= self.dur:
            return []
        c, k = self.c, self.c.k
        out = []
        x, y = self._xy(e)
        while self.estela and e - self.estela[0][0] > 5.5:
            self.estela.pop(0)
        if not self.estela or e - self.estela[-1][0] >= 0.045:
            self.estela.append((e, x + 2.0 * self.r, y, *self.rng.normal(0, 1, 2)))
        if len(self.estela) > 2:
            v = np.array(self.estela, F32)
            edad = e - v[:, 0]
            b = 1.15 * np.clip(1 - edad / 5.5, 0, 1) ** 1.6
            xs, ys = v[:, 1] + v[:, 3] * 1.6 * k * edad, v[:, 2] + v[:, 4] * 1.5 * k * edad + 0.8 * k * edad ** 2
            frio = np.clip(edad / 4, 0, 1)[:, None]
            out += _chispas(xs, ys, (b * _detras(c, xs, ys)).astype(F32), np.array((1.0, 0.86, 0.6), F32) * (1 - frio) + np.array((1.0, 0.4, 0.2), F32) * frio)
        luz = round(max(0.62, self.luz()), 1)
        if luz not in self.cache:
            self.cache[luz] = tono(self.arr, luz)
        out.append(cl.Sprite(x - 2.2 * self.r, y - 2.2 * self.r, self.cache[luz]))
        out += cl.limpiar([cl.punto(c, x + 2.1 * self.r, y, 2.2 * k, 0.8, (1.0, 0.85, 0.6), tapar=False)])
        if self.letrero is None and e > 0.48 * self.dur:  # «¡Vamos!»
            import avisos
            self.letrero = avisos.Fuegos(c, self.rng, t, texto="¡Poyéjali!", color=(1.0, 0.62, 0.36), escala=1.35, sin_cohete=True,
                                         centro=(x + 190 * k, y + 6 * k))
        if self.letrero is not None:
            out += self.letrero.sprites(t)
        return out

    def luces(self, t):
        return self.letrero.luces(t) if self.letrero is not None else []

    def brillos(self, t):
        e, k = t - self.t0, self.c.k
        if not 0 <= e <= self.dur:
            return []
        x, y = self._xy(e)
        return [(x + 2.1 * self.r, y, 20 * k, 0.16, (1.0, 0.75, 0.45))] + (self.letrero.brillos(t) if self.letrero is not None else [])


# ─────────────────────────── la llegada a la Luna ───────────────────────────


class Alunizaje(EventoT):
    nombre = "alunizaje"
    grande = True
    fps = 20
    BAJA = 24.0
    MAR = (0.46, -0.14)  # el Mar de la Tranquilidad en el disco (de su radio; el norte, arriba)

    def __init__(self, c, rng, t0, mundo=None):
        super().__init__(c, rng, t0, mundo)
        k = c.k
        self.dur = self.BAJA + 20.0
        self.luna = self._donde(t0)
        self.s = 19 * k
        self.luz_mar = None
        dx = -1 if self.luna[0] > c.W * 0.5 else 1  # viene del lado con más cielo
        self.desde = (self.luna[0] + dx * 0.36 * c.Wr, max(c.en_y(0.05), min(self.luna[1] - 0.2 * c.Hr, c.en_y(0.35))))

        def d(ctx):
            s = self.s
            ctx.translate(1.5 * s, 1.35 * s)
            ctx.set_source_rgba(0.78, 0.62, 0.28, 1)  # abajo, dorado
            ctx.move_to(-0.72 * s, 0.0)
            ctx.line_to(0.72 * s, 0.0)
            ctx.line_to(0.8 * s, 0.2 * s)
            ctx.line_to(0.66 * s, 0.46 * s)
            ctx.line_to(-0.66 * s, 0.46 * s)
            ctx.line_to(-0.8 * s, 0.2 * s)
            ctx.fill()
            ctx.set_source_rgba(0.72, 0.6, 0.36, 1)
            ctx.set_line_width(0.08 * s)
            for lado in (-1, 1):  # las patas, con sus platos
                ctx.move_to(lado * 0.6 * s, 0.1 * s)
                ctx.line_to(lado * 1.2 * s, 0.95 * s)
                ctx.move_to(lado * 0.5 * s, 0.44 * s)
                ctx.line_to(lado * 1.12 * s, 0.82 * s)
                ctx.move_to(lado * 1.0 * s, 0.97 * s)
                ctx.line_to(lado * 1.38 * s, 0.97 * s)
                ctx.stroke()
            ctx.set_source_rgba(0.35, 0.36, 0.4, 1)  # la tobera
            ctx.move_to(-0.14 * s, 0.46 * s)
            ctx.line_to(0.14 * s, 0.46 * s)
            ctx.line_to(0.26 * s, 0.72 * s)
            ctx.line_to(-0.26 * s, 0.72 * s)
            ctx.fill()
            ctx.set_source_rgba(0.8, 0.81, 0.84, 1)  # la cabina
            ctx.move_to(-0.5 * s, 0.0)
            ctx.line_to(-0.62 * s, -0.4 * s)
            ctx.line_to(-0.35 * s, -0.82 * s)
            ctx.line_to(0.35 * s, -0.82 * s)
            ctx.line_to(0.62 * s, -0.4 * s)
            ctx.line_to(0.5 * s, 0.0)
            ctx.fill()
            ctx.set_source_rgba(0.45, 0.47, 0.52, 1)
            ctx.rectangle(0.1 * s, -0.8 * s, 0.28 * s, 0.8 * s)
            ctx.fill()
            ctx.set_source_rgba(1.0, 0.84, 0.5, 1)  # las dos ventanillas
            for lado in (-1, 1):
                ctx.move_to(lado * 0.1 * s, -0.5 * s)
                ctx.line_to(lado * 0.38 * s, -0.55 * s)
                ctx.line_to(lado * 0.2 * s, -0.28 * s)
                ctx.fill()
            ctx.set_source_rgba(0.75, 0.76, 0.8, 1)
            ctx.move_to(0.3 * s, -0.8 * s)
            ctx.line_to(0.42 * s, -1.2 * s)
            ctx.stroke()
        self.arr = figura(3.0 * self.s, 2.5 * self.s, d)

    def _donde(self, t):
        """(x, y, radio) de la Luna si está en el cielo que se ve; si no, donde saldrá (en la línea del horizonte, radio 0)."""
        c, mu = self.c, self.mu
        x, y, R = c.en_x(0.3), None, 0.0
        if mu is not None and getattr(mu, "astro", None) is not None:
            import mundo
            ta = getattr(mu, "t_astro", None) or t
            for i in range(0, 25 * 4):  # cada cuarto de hora, hasta que esté fuera
                l_ = mu.astro.luna(ta + 900 * i)
                if l_ is None:
                    break
                if l_["alt"] > (2.0 if i == 0 else 0.0):
                    import cielofisico as cf
                    px, py = mundo.a_pantalla(c, l_["alt"] + (cf.ALT_PUESTA if i == 0 else 0), l_["az"])
                    if i == 0 and 0 < px < c.W and py > 0:
                        R = mu.cfg.get("radio_luna", 12.0) * c.k
                        return float(px), float(py) + R, R
                    if i > 0:
                        x = float(px)
                        break
        x = min(max(x, 0.06 * c.W), 0.94 * c.W)
        return x, float(c.perfil[int(x)]) - 2 * c.k, 0.0

    def _xy(self, e):
        p = min(1.0, e / self.BAJA)
        q = 1 - (1 - p) ** 1.9  # frena al llegar
        lx, ly, R = self.luna
        mx, my = lx + self.MAR[0] * R, ly + self.MAR[1] * R
        x = self.desde[0] + (mx - self.desde[0]) * q
        y = self.desde[1] + (my - self.desde[1]) * q - 0.05 * self.c.Hr * math.sin(math.pi * q)
        return x, y, max(0.1, (1 - q) ** 0.75)  # se aleja: cada vez más pequeño

    def sprites(self, t):
        e = t - self.t0
        if not 0 <= e <= self.dur:
            return []
        c, k = self.c, self.c.k
        x, y, s = self._xy(e)
        out = []
        if e < self.BAJA:
            op = float(ss(0, 2.0, e))
            luz = 0.75
            if s > 0.22:
                n = round(s * 24) / 24
                if n not in self.cache:
                    from PIL import Image
                    a = tono(self.arr, luz)
                    w, h = max(3, round(a.shape[1] * n)), max(3, round(a.shape[0] * n))
                    self.cache[n] = np.stack([np.asarray(Image.fromarray(a[..., i]).resize((w, h), Image.BOX if n < 0.6 else Image.BILINEAR)) for i in range(4)], -1)
                a = self.cache[n]
                out.append(cl.Sprite(x - a.shape[1] / 2, y - a.shape[0] * 0.54, a, opacidad=op))
            else:
                out.append(cl.punto(c, x, y, 1.0 * k, 0.9, (1.0, 0.92, 0.75), tapar=False))
            empuje = 0.75 + 0.25 * math.sin(e * 23) * math.sin(e * 9.1)
            for j in range(4):
                out.append(cl.punto(c, x, y + (0.85 + 0.28 * j) * self.s * s, (2.0 - 0.25 * j) * k * max(0.35, s), 0.65 * empuje * op * (1 - j / 5),
                                    (0.75, 0.86, 1.0) if j == 0 else (1.0, 0.78, 0.5), tapar=False))
        else:  # ha llegado: un destello y una lucecita que se queda un rato
            u = e - self.BAJA
            f = math.exp(-u / 0.5)
            queda = (0.55 + 0.35 * math.sin(u * 2.2)) * float(1 - ss(self.dur - self.BAJA - 4, self.dur - self.BAJA, u))
            if self.luz_mar is None:  # ámbar y opaca: sobre la Luna llena, una luz sumada no se vería
                n = int(5 * k) | 1
                d2 = (np.arange(n, dtype=F32) - n // 2) ** 2
                a = np.exp(-(d2[:, None] + d2[None, :]) / (2 * (0.8 * k) ** 2))[..., None]
                self.luz_mar = (n, np.concatenate([a * np.array((1.0, 0.55, 0.12), F32), a], -1).astype(F32))
            n, a = self.luz_mar
            out += [cl.Sprite(round(x - n / 2), round(y - n / 2), a, opacidad=max(f, queda)),
                    cl.punto(c, x, y, 5 * k, 0.6 * f + 0.1 * queda, (1.0, 0.92, 0.75), tapar=False)]
            if u < 3:
                for a in range(4):  # cuatro rayos, un instante
                    L = 26 * k * f
                    if L > 2 * k:
                        out.append(cl.trazo(c, (x, y), (x + L * math.cos(a * TAU / 4 + 0.4), y + L * math.sin(a * TAU / 4 + 0.4)), 0.7 * k,
                                            lambda q: 0.5 * (1 - q) ** 2, (1.0, 0.95, 0.85)))
        return cl.limpiar(out)

    def luces(self, t):
        u = t - self.t0 - self.BAJA
        x, y, _ = self._xy(self.BAJA)
        return [("cielo", (1.0, 0.95, 0.85), 0.05 * math.exp(-u / 0.5), x, y)] if 0 <= u < 2.5 else []

    def brillos(self, t):
        e, k = t - self.t0, self.c.k
        if not 0 <= e <= self.dur:
            return []
        x, y, s = self._xy(e)
        if e < self.BAJA:
            return [(x, y + self.s * s, (8 + 18 * s) * k, 0.1 * float(ss(0, 2, e)), (1.0, 0.85, 0.65))]
        return [(x, y, 40 * k, 0.26 * math.exp(-(e - self.BAJA) / 0.5), (1.0, 0.94, 0.8))]


# ─────────────────────────── Darwin ───────────────────────────


class ArbolVida(EventoT):
    nombre = "arbol_vida"
    grande = True
    fps = 20
    CRECE, QUIETO = 13.0, 7.0

    def __init__(self, c, rng, t0, mundo=None):
        super().__init__(c, rng, t0, mundo)
        k = c.k
        self.x0 = escena.a_la_vista(c, c.en_x(0.50), 250 * k)
        self.y0 = float(c.cupula[int(self.x0)]) - 1 * k
        ramas = []  # (x, y inicial; control; final; cuándo nace y cuánto tarda; nivel)
        puntas = []

        def rama(x, y, a, largo, nivel, nace):
            x1, y1 = x + largo * math.cos(a), y - largo * math.sin(a)
            g_ = rng.normal(0, 0.16) * largo
            ramas.append((x, y, (x + x1) / 2 + g_ * math.sin(a), (y + y1) / 2 + g_ * math.cos(a), x1, y1, nace, 0.5 + 0.02 * largo / k, nivel))
            fin = nace + 0.5 + 0.02 * largo / k
            if nivel >= 7 or (nivel >= 3 and rng.random() < 0.09):  # (un linaje que se acaba antes)
                if y1 < self.y0 - 60 * k:
                    puntas.append((x1, y1, fin))
                return
            abre = rng.uniform(0.3, 0.52)
            for lado in (-1, 1):
                rama(x1, y1, min(max(a + lado * abre + 0.08 * (math.pi / 2 - a), 0.12), math.pi - 0.12), largo * rng.uniform(0.68, 0.86), nivel + 1, fin * 0.92)
        rama(self.x0, self.y0, math.pi / 2, 118 * k, 0, 0.0)
        total = max(r[6] + r[7] for r in ramas)
        xs, ys, tn, ps, cols = [], [], [], [], []
        for x, y, mx, my, x1, y1, nace, tarda, nivel in ramas:
            n = max(4, int(math.hypot(x1 - x, y1 - y) / (1.5 * k)))
            s = (np.arange(n) + 0.5) / n
            xs.append((1 - s) ** 2 * x + 2 * s * (1 - s) * mx + s ** 2 * x1)
            ys.append((1 - s) ** 2 * y + 2 * s * (1 - s) * my + s ** 2 * y1)
            tn.append((nace + s * tarda) / total * self.CRECE)
            ps.append(np.full(n, (1.0, 0.9, 0.78, 0.68, 0.6, 0.53, 0.47, 0.42)[nivel]))
            f = nivel / 7
            cols.append(np.tile(np.array((1.0, 0.72, 0.34)) * (1 - f) + np.array((0.5, 1.0, 0.62)) * f, (n, 1)))
        self.xs, self.ys, self.tn, self.ps = (np.concatenate(v).astype(F32) for v in (xs, ys, tn, ps))
        self.cols = np.concatenate(cols).astype(F32)
        self.tw = rng.uniform(0, TAU, len(self.xs)).astype(F32)
        self.vis = _detras(c, self.xs, self.ys)
        self.puntas = [(x, y, n / total * self.CRECE) for x, y, n in puntas]
        elegidas = rng.permutation(len(self.puntas))[:46]
        self.pajaros = [dict(x=self.puntas[i][0], y=self.puntas[i][1], sale=self.CRECE + self.QUIETO + rng.uniform(0, 4.0), vx=rng.uniform(34, 60) * k,
                             vy=rng.uniform(16, 34) * k, onda=rng.uniform(5, 11) * k, fase=rng.uniform(0, TAU), aleteo=rng.uniform(7, 10)) for i in elegidas]
        self.dur = self.CRECE + self.QUIETO + 17.0
        self.frames = []
        for al in (0.9, 0.35, -0.25, 0.35):

            def d(ctx, al=al):
                s = 5.4 * k
                ctx.translate(1.5 * s, 1.2 * s)
                ctx.set_source_rgba(1, 1, 1, 1)
                for lado in (-1, 1):
                    ctx.move_to(0, 0.1 * s)
                    ctx.curve_to(lado * 0.4 * s, -al * 0.85 * s, lado * 0.9 * s, -al * 0.9 * s, lado * 1.35 * s, -al * 0.45 * s)
                    ctx.curve_to(lado * 0.9 * s, -al * 0.55 * s, lado * 0.45 * s, -al * 0.3 * s, 0, 0.32 * s)
                    ctx.fill()
                ctx.save()
                ctx.scale(0.9, 0.32)
                ctx.arc(0, 0.6 * s, 0.42 * s, 0, TAU)
                ctx.restore()
                ctx.fill()
            self.frames.append(luz_sumada(figura(16.5 * k, 13 * k, d)))

    def sprites(self, t):
        e = t - self.t0
        if not 0 <= e <= self.dur:
            return []
        c, k = self.c, self.c.k
        out = []
        u = e - self.tn
        d = max(0.0, e - self.CRECE - self.QUIETO - 1.0)  # se deshace de las puntas al tronco
        va = 1 - ss(0, 2.2, d - 4.0 * (1 - self.tn / self.CRECE))
        savia = 0.75 + 0.25 * np.sin(1.6 * e - 0.9 * self.tn + 0.3 * np.sin(self.tw))  # la luz sube por las ramas
        b = self.ps * ss(0, 0.5, u) * (1 + 1.3 * np.exp(-np.clip(u, 0, None) / 0.35)) * savia * va * self.vis * 0.95
        if float(np.max(b)) > 0.004:
            out += _chispas(self.xs, self.ys, b.astype(F32), self.cols)
        for x, y, n in self.puntas:  # una hoja de luz en cada punta
            f = float(ss(0, 0.8, e - n)) * float(1 - ss(0, 1.5, d))
            if f > 0.02:
                out.append(cl.punto(c, x, y, 1.5 * k, round(0.5 * f, 2), (0.75, 1.0, 0.7)))
        op_fin = float(1 - ss(self.dur - 5, self.dur, e))
        for p in self.pajaros:
            v = e - p["sale"]
            if v < 0:
                continue
            arranca = v * float(ss(0, 2, v))
            x = p["x"] + p["vx"] * arranca
            y = p["y"] - p["vy"] * arranca + p["onda"] * math.sin(0.9 * v + p["fase"])
            lejos = max(0.45, 1 - 0.035 * v)
            frio = round(min(1.0, v / 6), 1)
            i = int(v * p["aleteo"] + p["fase"]) % 4
            if (i, frio) not in self.cache:
                self.cache[(i, frio)] = self.frames[i] * np.array([*(np.array((0.8, 1.0, 0.65)) * (1 - frio) + np.array((0.75, 0.85, 1.0)) * frio), 1], F32)
            out.append(cl.Sprite(x - 8 * k, y - 6.5 * k, self.cache[(i, frio)], opacidad=float(ss(0, 0.7, v)) * op_fin * 0.9 * lejos))
        return cl.limpiar(out)

    def _entero(self, t):
        e = t - self.t0
        return float(ss(0, self.CRECE, e) * (1 - ss(0, 5, e - self.CRECE - self.QUIETO - 1)))

    def luces(self, t):
        f = self._entero(t)
        if f < 0.03:
            return []
        return [("cielo", (0.8, 1.0, 0.65), 0.045 * f, self.x0, self.y0 - 200 * self.c.k), ("borde", (self.x0, self.y0), (0.9, 1.0, 0.6), 0.3 * f)]

    def brillos(self, t):
        f, k = self._entero(t), self.c.k
        return [(self.x0 + dx * k, self.y0 - dy * k, s * k, a * f, col) for dx, dy, s, a, col in (
            (0, 60, 40, 0.08, (1.0, 0.75, 0.4)), (0, 230, 110, 0.06, (0.7, 1.0, 0.65)), (-120, 270, 80, 0.04, (0.6, 1.0, 0.7)),
            (120, 270, 80, 0.04, (0.6, 1.0, 0.7)))] if f > 0.03 else []


# ─────────────────────────── el Libro ───────────────────────────


class Paginas(EventoT):
    nombre = "paginas"
    grande = True
    fps = 20

    def __init__(self, c, rng, t0, mundo=None):
        super().__init__(c, rng, t0, mundo)
        k = c.k
        self.dur = 34.0
        self.x0, self.y0 = dias_deco.sitio_libro(c)
        self.y0 -= 6 * k
        n = 30
        # un mismo camino (sube en espiral sobre el fuego y se va hacia la derecha), cada página con su sitio en la bandada
        self.p = [dict(sale=0.6 + 0.42 * i + rng.uniform(0, 0.25), dx=rng.normal(0, 34) * k, dy=rng.normal(0, 22) * k, fase=rng.uniform(0, TAU),
                       aleteo=rng.uniform(2.2, 3.4), tam=rng.uniform(0.85, 1.15)) for i in range(n)]
        self.frames = []
        N = 8
        for i in range(N):  # una hoja que aletea: las dos mitades, como alas
            a = 0.75 * math.sin(TAU * i / N)

            def d(ctx, a=a):
                s = 7.5 * k
                ctx.translate(1.3 * s, 1.15 * s)
                for lado in (-1, 1):
                    px, py = lado * s * math.cos(a), -s * math.sin(a) * 0.9
                    v = 0.8 + 0.2 * lado * math.copysign(1, a)
                    ctx.set_source_rgba(0.97 * v, 0.93 * v, 0.82 * v, 1)
                    ctx.move_to(0, -0.26 * s)
                    ctx.curve_to(px * 0.4, py * 0.7 - 0.4 * s, px * 0.8, py - 0.3 * s, px, py - 0.22 * s)
                    ctx.line_to(px + 0.1 * s, py + 0.34 * s)
                    ctx.curve_to(px * 0.8 + 0.1 * s, py + 0.26 * s, px * 0.4 + 0.1 * s, py * 0.7 + 0.16 * s, 0.1 * s, 0.32 * s)
                    ctx.fill()
                    ctx.set_source_rgba(0.35, 0.3, 0.28, 0.55)
                    ctx.set_line_width(0.45 * k)
                    for j in range(3):
                        q = -0.12 + 0.16 * j
                        ctx.move_to(0.18 * px + 0.04 * s, 0.22 * py + (q + 0.02) * s)
                        ctx.line_to(0.85 * px + 0.06 * s, 0.9 * py + q * s)
                        ctx.stroke()
            self.frames.append(figura(2.8 * 7.5 * k, 2.4 * 7.5 * k, d))

    def _camino(self, u):
        """Dónde va la bandada a los u segundos de salir."""
        c, k = self.c, self.c.k
        sube = float(ss(0, 7, u))
        x = self.x0 + 46 * k * math.sin(0.95 * u) * (1 - float(ss(4, 9, u))) * float(ss(0, 1.5, u)) + 62 * k * max(0.0, u - 4.5) * float(ss(4.5, 9, u))
        y = self.y0 - 0.30 * c.Hr * sube - 11 * k * max(0.0, u - 6) + 16 * k * math.sin(0.7 * u)
        return x, y

    def sprites(self, t):
        e = t - self.t0
        if not 0 <= e <= self.dur:
            return []
        c, k = self.c, self.c.k
        luz, fuego = self.luz(), self.fuego()
        fin = float(1 - ss(self.dur - 5, self.dur, e))
        out = []
        for p in self.p:
            u = e - p["sale"]
            if u < 0:
                continue
            x, y = self._camino(u)
            abre = float(ss(0.5, 7, u))
            x, y = x + p["dx"] * abre + 5 * k * math.sin(1.3 * u + p["fase"]), y + p["dy"] * abre + 6 * k * math.sin(1.9 * u + p["fase"])
            cerca = math.exp(-((x - float(c.fx)) ** 2 + (y - float(c.fy)) ** 2) / (2 * (190 * k) ** 2)) * fuego
            i = int(u * p["aleteo"] * 4 + p["fase"]) % len(self.frames)
            clave = (i, round(cerca, 1), round(luz, 1))
            if clave not in self.cache:
                tinte = 0.36 + 0.64 * clave[2] + 0.62 * clave[1] * dias_deco.FUEGO
                a = self.frames[i]
                self.cache[clave] = np.concatenate([np.clip(a[..., :3] * tinte.astype(F32), 0, 1), a[..., 3:]], -1)
            op = float(ss(0, 0.5, u)) * fin
            a = self.cache[clave]
            out.append(cl.Sprite(x - a.shape[1] / 2, y - a.shape[0] / 2, a, opacidad=op))
        return out

    def brillos(self, t):
        e, k = t - self.t0, self.c.k
        f = float(ss(0, 1, e) * (1 - ss(12, 16, e))) * self.fuego()  # el libro, encendido mientras salen
        return [(self.x0, self.y0, 34 * k, 0.12 * f, (1.0, 0.85, 0.55))] if f > 0.02 else []

    def luces(self, t):
        e = t - self.t0
        f = float(ss(0, 1, e) * (1 - ss(12, 16, e))) * self.fuego()
        return [("borde", (self.x0, self.y0), (1.0, 0.85, 0.55), 0.25 * f)] if f > 0.02 else []


# ─────────────────────────── la Tierra ───────────────────────────


class Tierra(EventoT):
    nombre = "tierra"
    grande = True
    fps = 12
    # los continentes, a grandes rasgos: (longitud, latitud, medio ancho, medio alto, giro) en grados
    CONTINENTES = [(18, 8, 17, 20, 0), (24, -16, 12, 18, 0), (2, 18, 17, 13, 0), (15, 50, 20, 9, 15), (-4, 40, 5, 4, 0), (60, 55, 40, 15, 0), (100, 48, 40, 18, 0),
                   (78, 20, 9, 13, 0), (105, 25, 18, 14, 0), (46, 24, 11, 10, 0), (134, -25, 18, 11, 0), (-100, 48, 28, 16, 0), (-110, 62, 32, 8, 0),
                   (-92, 32, 15, 10, 0), (-100, 20, 6, 8, 35), (-60, -8, 17, 14, 0), (-66, -32, 8, 18, 0), (-42, 73, 14, 9, 0)]

    def __init__(self, c, rng, t0, mundo=None):
        super().__init__(c, rng, t0, mundo)
        self.dur = 84.0
        self.R = 19 * c.k
        self.px, self.py, self.base, self.alto = dias_deco.montaña(c)
        S = 3
        n = self.n = int(2 * self.R * 1.3) + 2
        yy, xx = (np.mgrid[0 : n * S, 0 : n * S].astype(F32) + 0.5) / S - n / 2
        self.S, self.X, self.Y = S, xx / self.R, yy / self.R
        self.ruido = g.Ruido(612)
        self.aparte = hilos.Aparte("la Tierra")  # (R5: cada dibujo, en otro hilo; mientras, el de hace medio segundo)
        self.aparte.pedir(lambda: (0, self._disco(0.0)))

    def _disco(self, e):
        X, Y = self.X, self.Y
        rho = np.hypot(X, Y)
        z = np.sqrt(np.clip(1 - rho ** 2, 0, 1))
        inc = math.radians(-14)  # algo inclinada
        x, y = X * math.cos(inc) - Y * math.sin(inc), X * math.sin(inc) + Y * math.cos(inc)
        lon, lat = np.arctan2(x, z + 1e-6) + math.radians(-35 + 1.5 * e), np.arcsin(np.clip(-y, -1, 1))
        arruga = 0.22 * self.ruido.fbm(lon * 5 + 9, lat * 5 + 4, 4)
        tierra = np.zeros_like(X)
        for lo, la, a, b, giro in self.CONTINENTES:
            dlon = (lon - math.radians(lo) + math.pi) % TAU - math.pi
            u, v = np.degrees(dlon) * np.cos(lat), np.degrees(lat) - la
            cg, sg = math.cos(math.radians(giro)), math.sin(math.radians(giro))
            u, v = u * cg + v * sg, -u * sg + v * cg
            tierra = np.maximum(tierra, g.smoothstep(1.12, 0.9, np.sqrt((u / a) ** 2 + (v / b) ** 2) + 2.2 * arruga * 0.5))
        seco = np.exp(-((np.degrees(np.abs(lat)) - 23) / 9) ** 2)[..., None]
        verde = np.array((0.16, 0.40, 0.14), F32) * (1 - seco) + np.array((0.66, 0.52, 0.28), F32) * seco
        rgb = np.array((0.03, 0.16, 0.46), F32) * (1 - tierra[..., None]) + verde * tierra[..., None]
        hielo = g.smoothstep(1.16, 1.28, np.abs(lat) + 0.2 * arruga)
        nubes = g.smoothstep(0.08, 0.5, self.ruido.fbm(lon * 2.4 + 0.012 * e, lat * 5.5, 4) + 0.1)
        blanco = np.clip(np.maximum(hielo, 0.85 * nubes), 0, 1)[..., None]
        rgb = rgb * (1 - blanco) + np.array((0.93, 0.95, 0.98), F32) * blanco
        luz = np.clip(-0.55 * X - 0.42 * Y + 0.72 * z, 0, 1)  # la luz del Sol, desde arriba a la izquierda
        rgb = rgb * (0.06 + 1.15 * luz)[..., None]
        rgb += np.array((0.35, 0.6, 1.0), F32) * ((1 - z) ** 2.2 * (0.12 + luz) * 0.75 * (rho < 1))[..., None]  # el aire, en el borde
        borde = np.clip((1 - rho) * self.R + 0.5, 0, 1)
        halo = np.exp(-np.clip(rho - 1, 0, None) / 0.07) * (1 - borde) * np.clip(-0.6 * X - 0.45 * Y + 0.45, 0, 1)
        out = np.concatenate([np.clip(rgb, 0, 1) * borde[..., None] + np.array((0.3, 0.55, 1.0), F32) * (0.55 * halo)[..., None], borde[..., None]], -1)
        S, n = self.S, self.n
        return out.reshape(n, S, n, S, 4).mean((1, 3)).astype(F32)

    def _xy(self, e):
        f = e / self.dur
        return self.px + (-0.62 + 1.12 * f) * self.alto, self.py + 0.66 * self.alto - 1.12 * self.alto * math.sin(math.pi * (0.06 + 0.88 * f))

    def sprites(self, t):
        e = t - self.t0
        if not 0 <= e <= self.dur:
            return []
        i = int(e * 2)  # gira despacio: un dibujo cada medio segundo
        for vez in range(2):  # (dos: en las pruebas, sin hilos, lo pedido está hecho ya)
            hecho = self.aparte.tomar()
            if hecho is not None:
                self.cache["i"], self.cache["arr"] = hecho[0]
            if vez == 0 and self.cache.get("i") != i:
                self.aparte.pedir(lambda i=i: (i, self._disco(i / 2)))
        if self.cache.get("arr") is None:
            return []
        i = self.cache["i"]
        c, n = self.c, self.n
        x, y = self._xy(e)
        x0, y0 = int(x - n / 2), int(y - n / 2)
        ya, yb, xa, xb = max(y0, 0), min(y0 + n, c.H), max(x0, 0), min(x0 + n, c.W)
        if ya >= yb or xa >= xb:
            return []
        clave = (i, x0, y0)
        if self.cache.get("tapada", (None,))[0] != clave:  # detrás de la montaña y de los árboles
            vis = np.zeros((n, n), F32)
            v = np.asarray(c.visible[ya:yb, xa:xb], F32)
            vis[ya - y0 : yb - y0, xa - x0 : xb - x0] = v[..., 0] if v.ndim == 3 else v
            self.cache["tapada"] = (clave, self.cache["arr"] * vis[..., None], float(vis.mean()))
        _, arr, self.asoma = self.cache["tapada"]
        return [cl.Sprite(x0, y0, arr)] if self.asoma > 0.002 else []

    def brillos(self, t):
        e, a = t - self.t0, getattr(self, "asoma", 0.0)
        if not 0 <= e <= self.dur or a < 0.15:
            return []
        x, y = self._xy(e)
        return [(x, y, 2.1 * self.R, 0.09 * a, (0.45, 0.65, 1.0))]

    def luces(self, t):
        e, a = t - self.t0, getattr(self, "asoma", 0.0)
        return [("cielo", (0.5, 0.68, 1.0), 0.035 * a, *self._xy(e))] if 0 <= e <= self.dur and a > 0.05 else []


# ─────────────────────────── fuegos: Andalucía y San Lucas ───────────────────────────


class Estallido(EventoT):
    """Una bomba que sube y estalla en (x, y): una peonía redonda de su color (o un sauce, que cae despacio)."""
    nombre = "estallido"
    fps = 20

    def __init__(self, c, rng, t0, x, y, desde, col, tam=1.0, sauce=False, sube=1.5, lejos=False):
        super().__init__(c, rng, t0)
        k = c.k
        self.x, self.y, self.desde, self.col, self.tam, self.sauce, self.sube, self.lejos = x, y, desde, tuple(col), tam, sauce, sube, lejos
        n = int((190 if not lejos else 90) * min(1.5, tam + 0.2))
        a, z = rng.uniform(0, TAU, n), rng.uniform(-1, 1, n)  # una esfera, vista de lado
        r = np.sqrt(1 - z ** 2) * rng.uniform(0.9, 1.04, n)
        R = 92 * k * tam
        self.vx, self.vy = (np.cos(a) * r * R).astype(F32), (np.sin(a) * r * R).astype(F32)
        self.cols = np.clip(np.asarray(col, F32) * rng.uniform(0.85, 1.12, (n, 1)), 0, 1.1).astype(F32)
        self.tw = rng.uniform(0, TAU, n).astype(F32)
        self.vida = 4.6 if sauce else 3.1
        self.dur = sube + self.vida

    def sprites(self, t):
        e = t - self.t0
        if not 0 <= e <= self.dur:
            return []
        c, k = self.c, self.c.k
        q = e - self.sube
        if q < 0:
            p = 1 - (1 - e / self.sube) ** 2
            out = []
            for j in range(6):
                pj = max(0.0, p - 0.025 * j)
                out.append(cl.punto(c, self.desde[0] + (self.x - self.desde[0]) * pj, self.desde[1] + (self.y - self.desde[1]) * pj,
                                    (0.75 if self.lejos else 0.9) * k, 0.6 if j == 0 else 0.2 * (1 - j / 6), (1.0, 0.85, 0.55)))
            return cl.limpiar(out)
        f = 1 - math.exp(-q / 0.42)
        g_ = (30 if self.sauce else 17) * k * min(1.0, self.tam + 0.2) * q * q
        xs, ys = self.x + self.vx * f, self.y + self.vy * f + g_
        centellea = 1 - 0.55 * float(ss(0.8, 1.6, q)) * (0.5 + 0.5 * np.sin(self.tw + 19 * q))
        b = 0.85 * centellea * float(1 - ss(0.35 * self.vida, self.vida, q))
        if self.lejos:  # (lo que cae al otro lado de la loma no se ve)
            b = b * (ys < np.asarray(c.cupula, F32)[np.clip(xs, 0, c.W - 1).astype(int)])
        out = _chispas(xs, ys, b.astype(F32), self.cols)
        for dq, bj in ((0.09, 0.4), (0.2, 0.2)) if self.sauce else ((0.07, 0.35),):  # la cola de cada chispa
            fj = 1 - math.exp(-max(0.0, q - dq) / 0.42)
            out += _chispas(self.x + self.vx * fj, self.y + self.vy * fj + (30 if self.sauce else 17) * k * min(1.0, self.tam + 0.2) * max(0.0, q - dq) ** 2,
                            (bj * b).astype(F32), self.cols)
        if q < 0.6:
            out += cl.limpiar([cl.punto(c, self.x, self.y, (7 + 26 * q) * k * self.tam, 0.6 * math.exp(-q / 0.13), (1, 1, 0.95), tapar=False)])
        return out

    def luces(self, t):
        q = t - self.t0 - self.sube
        i = (0.11 if not self.lejos else 0.035) * self.tam * math.exp(-q / 0.45) if 0 <= q < 3 else 0.0
        return [("cielo", self.col, i, self.x, self.y)] if i > 0.004 else []

    def brillos(self, t):
        q, k = t - self.t0 - self.sube, self.c.k
        if not 0 <= q < 2.2:
            return []
        return [(self.x, self.y + 14 * k * q * q, (70 + 60 * min(1.0, q)) * k * self.tam, 0.24 * math.exp(-q / 0.45), self.col)]


class Castillo(EventoT):
    """Un castillo de fuegos: una lista de estallidos (la prepara cada uno en _preparar)."""
    nombre = "castillo"
    grande = True
    fps = 20

    def __init__(self, c, rng, t0, mundo=None):
        super().__init__(c, rng, t0, mundo)
        self.bombas = self._preparar(c, rng, t0)
        self.dur = max(b.fin() for b in self.bombas) - t0 + 0.2

    def _vivas(self, t):
        return [b for b in self.bombas if b.t0 <= t <= b.fin()]

    def sprites(self, t):
        return sum((b.sprites(t) for b in self._vivas(t)), [])

    def luces(self, t):
        return sum((b.luces(t) for b in self._vivas(t)), [])

    def brillos(self, t):
        return sum((b.brillos(t) for b in self._vivas(t)), [])


class FuegosAndalucia(Castillo):
    nombre = "fuegos_andalucia"
    VERDE, BLANCO = (0.12, 1.0, 0.4), (0.96, 1.0, 0.95)

    def _preparar(self, c, rng, t0):
        k = c.k

        def bomba(t, fx, fy, col, tam, **kw):
            x = escena.a_la_vista(c, c.en_x(fx), 105 * k * tam)
            ox = float(c.fx) + (fx - 0.2) * 0.35 * c.Wr
            return Estallido(c, rng, t0 + t, x, c.en_y(fy), (ox, float(c.cupula[int(ox)])), col, tam, **kw)
        out = [bomba(i * 1.9 + rng.uniform(0, 0.4), (0.3, 0.52, 0.2, 0.62, 0.4, 0.5, 0.26, 0.57)[i], rng.uniform(0.16, 0.36), (self.VERDE, self.BLANCO)[i % 2],
                     rng.uniform(0.75, 1.1), sauce=i in (3, 6)) for i in range(8)]
        for ronda in range(2):  # el final: la bandera, verde, blanca y verde, a la vez
            for fx, col in ((0.24, self.VERDE), (0.42, self.BLANCO), (0.60, self.VERDE)):
                out.append(bomba(17.5 + 2.6 * ronda, fx, 0.24 + 0.05 * ronda, col, 1.2 + 0.2 * ronda, sauce=ronda == 1))
        return out


class FuegosFeria(Castillo):
    """Los fuegos de la última noche de San Lucas, a lo lejos: pequeños, sobre la noria y las colinas."""
    nombre = "fuegos_feria"
    COLORES = [(1.0, 0.35, 0.3), (1.0, 0.82, 0.4), (0.4, 0.8, 1.0), (0.55, 1.0, 0.5), (1.0, 0.5, 0.85), (0.95, 0.95, 1.0)]

    def _preparar(self, c, rng, t0):
        px, py, base, alto = dias_deco.montaña(c)
        ox = px - 0.13 * alto
        suelo = float(c.perfil[int(ox)])
        out, t = [], 0.0
        for i in range(26):
            final = i >= 16
            x = ox + rng.uniform(-0.62, 0.62) * alto
            y = suelo - rng.uniform(0.5, 1.05) * alto
            out.append(Estallido(c, rng, t0 + t, x, y, (ox + rng.uniform(-0.1, 0.1) * alto, suelo), self.COLORES[int(rng.integers(6))],
                                 rng.uniform(0.3, 0.5) * alto / (224 * c.k), sauce=i % 5 == 4 or i == 25, sube=1.1, lejos=True))
            t += rng.uniform(0.25, 0.6) if final else rng.uniform(1.1, 2.0)
        return out


# ─────────────────────────── Acción de Gracias ───────────────────────────


class VelasFlotantes(EventoT):
    nombre = "velas_flotantes"
    grande = True
    fps = 15

    def __init__(self, c, rng, t0, mundo=None):
        super().__init__(c, rng, t0, mundo)
        k = c.k
        self.dur = 66.0
        mx, my = dias_deco.sitio_mesa(c)
        self.x0, self.y0 = mx + 7 * k, my - 26 * k
        self.v = [dict(sale=1.0 + 1.5 * i, fase=rng.uniform(0, TAU), dx=rng.normal(0, 3) * k) for i in range(17)]
        self.arr = figura(5 * k, 11 * k, lambda ctx: (ctx.set_source_rgba(0.96, 0.91, 0.78, 1), ctx.rectangle(1.1 * k, 3 * k, 2.8 * k, 7.6 * k), ctx.fill(),
                                                     ctx.set_source_rgba(0.8, 0.72, 0.58, 1), ctx.rectangle(3.1 * k, 3 * k, 0.8 * k, 7.6 * k), ctx.fill(),
                                                     ctx.set_source_rgba(0.2, 0.15, 0.1, 1), ctx.rectangle(2.2 * k, 1.8 * k, 0.6 * k, 1.4 * k), ctx.fill()))
        alfa = np.linspace(1.0, 0.35, self.arr.shape[0], dtype=F32)[:, None]  # la llama la alumbra desde arriba
        self.arr[..., :3] *= alfa[..., None]
        self.sitios = []

    def sprites(self, t):
        e = t - self.t0
        if not 0 <= e <= self.dur:
            return []
        c, k = self.c, self.c.k
        out, self.sitios = [], []
        fin = self.nivel(t, 0.5, 9)
        for v in self.v:
            u = e - v["sale"]
            if u < 0:
                continue
            # en hilera: todas por el mismo camino, una onda que se abre mientras suben
            sube = 8.5 * k * u + 0.06 * k * u * u
            x = self.x0 + v["dx"] + (6 + 0.9 * u) * k * math.sin(0.23 * u) + 2.6 * k * max(0.0, u - 5)
            y = self.y0 - sube + 1.6 * k * math.sin(1.1 * u + v["fase"])
            f = fin * float(ss(0, 1.2, u)) * max(0.35, 1 - u / 85)
            llama = 0.88 + 0.12 * math.sin(int(u * 8) * 1.9 + v["fase"])
            out.append(cl.Sprite(x - 2.5 * k, y - 2 * k, self.arr, opacidad=f))
            out += cl.limpiar([cl.punto(c, x, y - 1.6 * k, 1.1 * k, llama * f, (1.0, 0.86, 0.5), tapar=False),
                               cl.punto(c, x, y - 1.6 * k, 7.5 * k, 0.14 * llama * f, (1.0, 0.68, 0.32), tapar=False)])
            self.sitios.append((x, y - 1.6 * k, 22 * k, 0.06 * llama * f, (1.0, 0.7, 0.36)))
        return out

    def brillos(self, t):
        return self.sitios if 0 <= t - self.t0 <= self.dur else []

    def luces(self, t):  # las que aún están cerca alumbran el suelo
        e = t - self.t0
        f = self.nivel(t, 2, 9) * math.exp(-max(0.0, e - 26) / 14) if 0 <= e <= self.dur else 0.0
        return [("borde", (self.x0, float(self.c.cupula[int(self.x0)])), (1.0, 0.72, 0.4), 0.22 * f)] if f > 0.03 else []


# ─────────────────────────── Año Nuevo Chino ───────────────────────────


class Dragon(EventoT):
    nombre = "dragon"
    grande = True
    fps = 20

    def __init__(self, c, rng, t0, mundo=None):
        super().__init__(c, rng, t0, mundo)
        k = c.k
        self.L = 620 * k  # el largo del cuerpo
        self.vel = 78 * k
        self.recorrido = c.W + self.L + 260 * k
        self.dur = float(min(60.0, self.recorrido / self.vel))
        self.vel = self.recorrido / self.dur
        n = 2100
        self.s = np.sort(rng.random(n) ** 0.9).astype(F32)  # dónde va cada chispa, de la cabeza (0) a la cola (1)
        self.lado = np.clip(rng.normal(0, 0.5, n), -1, 1).astype(F32)
        canto = rng.random(n) < 0.42  # casi la mitad, en el lomo y la panza: dibujan el cuerpo
        self.lado[canto] = (np.where(rng.random(n) < 0.5, 1.0, -1.0) * rng.uniform(0.93, 1.0, n))[canto]
        self.tw = rng.uniform(0, TAU, n).astype(F32)
        rojo, oro = np.array((1.0, 0.2, 0.1), F32), np.array((1.0, 0.8, 0.3), F32)
        escama = (0.5 + 0.5 * np.sin(self.s * 120))[:, None]  # las escamas, en bandas; el lomo y la panza, dorados
        dorado = np.clip(0.25 * escama + 0.85 * ss(0.45, 0.95, np.abs(self.lado))[:, None], 0, 1)
        self.cols = (rojo * (1 - dorado) + oro * dorado).astype(F32)
        self.cresta = np.linspace(0.05, 0.93, 46).astype(F32)
        # las patas: [(dónde sale, puntos (atrás, abajo), en k)]: muslo, garra
        self.patas = []
        for s0, fase in ((0.17, 0.0), (0.21, 1.6), (0.55, 0.8), (0.6, 2.4)):
            q = np.linspace(0, 1, 26)
            muslo = np.stack([-16 * q, 13 + 17 * q], 1)
            garras = [np.stack([-16 + gx * q[:9] / q[8], 30 + gy * q[:9] / q[8]], 1) for gx, gy in ((12, 5), (9, 10), (2, 11))]
            self.patas.append((s0, fase, np.concatenate([muslo] + garras).astype(F32)))
        # la cabeza, mirando a la derecha: se dibuja y se llena de chispas
        S = self.S = 46 * k

        def d(ctx):
            ctx.translate(1.15 * S, 1.2 * S)
            ctx.set_source_rgba(1, 1, 1, 1)
            ctx.set_line_width(0.07 * S)
            ctx.move_to(-0.5 * S, -0.3 * S)  # la frente, la ceja, el hocico largo y la nariz
            ctx.curve_to(-0.35 * S, -0.5 * S, -0.1 * S, -0.56 * S, 0.1 * S, -0.46 * S)
            ctx.curve_to(0.2 * S, -0.4 * S, 0.24 * S, -0.3 * S, 0.36 * S, -0.28 * S)
            ctx.curve_to(0.55 * S, -0.26 * S, 0.66 * S, -0.28 * S, 0.74 * S, -0.4 * S)
            ctx.curve_to(0.9 * S, -0.44 * S, 0.98 * S, -0.26 * S, 0.9 * S, -0.12 * S)
            ctx.curve_to(0.7 * S, -0.06 * S, 0.4 * S, -0.08 * S, 0.1 * S, 0.02 * S)
            ctx.stroke()
            ctx.move_to(0.1 * S, 0.02 * S)  # la boca abierta y la mandíbula
            ctx.curve_to(0.3 * S, 0.14 * S, 0.52 * S, 0.2 * S, 0.74 * S, 0.12 * S)
            ctx.curve_to(0.66 * S, 0.32 * S, 0.3 * S, 0.36 * S, 0.0, 0.26 * S)
            ctx.curve_to(-0.2 * S, 0.2 * S, -0.32 * S, 0.16 * S, -0.42 * S, 0.22 * S)
            ctx.stroke()
            ctx.set_line_width(0.06 * S)
            for puntos in (((-0.2, -0.5), (-0.35, -0.8), (-0.7, -0.86), (-1.0, -1.02)), ((-0.62, -0.86), (-0.72, -0.98), (-0.74, -1.06), (-0.72, -1.14))):
                ctx.move_to(puntos[0][0] * S, puntos[0][1] * S)  # los cuernos, hacia atrás, con su punta
                ctx.curve_to(*[v * S for p_ in puntos[1:] for v in p_])
                ctx.stroke()
            ctx.set_line_width(0.045 * S)
            for i in range(9):  # la melena, al viento sobre el cuello
                y0 = -0.36 + 0.07 * i
                L = 0.75 + 0.28 * math.sin(2.1 * i)
                ctx.move_to(-0.42 * S, y0 * S)
                ctx.curve_to((-0.42 - 0.35 * L) * S, (y0 - 0.22) * S, (-0.42 - 0.6 * L) * S, (y0 + 0.12) * S, (-0.42 - L) * S, (y0 - 0.06 + 0.03 * i) * S)
                ctx.stroke()
            for i in range(4):  # la barba
                ctx.move_to((0.02 + 0.13 * i) * S, 0.3 * S)
                ctx.curve_to((0.0 + 0.12 * i) * S, 0.4 * S, (-0.12 + 0.1 * i) * S, 0.46 * S, (-0.16 + 0.1 * i) * S, (0.62 - 0.05 * i) * S)
                ctx.stroke()
            for dx in (0.3, 0.46, 0.62, 0.76):  # los dientes
                ctx.move_to(dx * S, -0.05 * S)
                ctx.line_to((dx + 0.03) * S, 0.05 * S)
                ctx.stroke()
        m = figura(2.15 * S, 1.95 * S, d)[..., 3]
        ty, tx = np.divmod(rng.choice(m.size, 1100, p=(m / m.sum()).ravel()), m.shape[1])
        self.hx, self.hy = (tx - 1.15 * S + rng.random(1100)).astype(F32), (ty - 1.2 * S + rng.random(1100)).astype(F32)
        self.hcol = np.where(((self.hx < -0.44 * S) & (self.hy > -0.62 * S))[:, None], rojo * F32(0.7) + oro * F32(0.3), oro).astype(F32)
        self.htw = rng.uniform(0, TAU, 1100).astype(F32)
        self.caen = []
        self.yc = c.en_y(0.30)

    def _eje(self, dist, e):
        """El camino del dragón: (x, y) de los puntos a `dist` detrás de la cabeza."""
        c, k = self.c, self.c.k
        x = -130 * k + self.vel * e - dist
        y = self.yc + 62 * k * np.sin(x / (118 * k)) + 30 * k * np.sin(x / (301 * k) + 1.0) + 7 * k * np.sin(x / (47 * k) + 2.2 * e)
        return x, y

    def sprites(self, t):
        e = t - self.t0
        if not 0 <= e <= self.dur:
            return []
        c, k = self.c, self.c.k
        s = self.s
        x, y = self._eje(s * self.L, e)
        x2, y2 = self._eje(s * self.L + 2 * k, e)
        tx, ty = x - x2, y - y2
        n = np.hypot(tx, ty) + 1e-6
        grueso = 17 * k * (0.9 + 0.35 * ss(0, 0.12, s)) * (1 - s) ** 0.55
        xs, ys = x - ty / n * self.lado * grueso, y + tx / n * self.lado * grueso
        onda = 0.62 + 0.38 * np.sin(26 * s - 5 * e)  # una luz que le recorre el cuerpo
        b = 0.95 * onda * (0.7 + 0.3 * np.sin(self.tw + 9 * e))
        # la cresta del lomo
        cx, cy = self._eje(self.cresta * self.L, e)
        cg = 17 * k * (1 - self.cresta) ** 0.55 * 1.2 + 3 * k
        cr = [(cx, cy - cg - j * 1.7 * k, (0.75 - 0.18 * j) * np.ones(len(cx), F32)) for j in range(3)]
        patas = []
        for s0, fase, q in self.patas:  # nadan en el aire
            ox, oy = self._eje(np.array([s0 * self.L], F32), e)
            a = 0.45 * math.sin(2.4 * e + fase)
            patas.append((float(ox[0]) + (q[:, 0] * math.cos(a) + q[:, 1] * math.sin(a)) * k, float(oy[0]) + (-q[:, 0] * math.sin(a) + q[:, 1] * math.cos(a)) * k,
                          np.full(len(q), 0.75, F32)))
        cr += patas
        # la cabeza, girada como va el camino
        hx0, hy0 = self._eje(np.array([0.0], F32), e)
        hx1, hy1 = self._eje(np.array([30 * k], F32), e)
        a = float(np.arctan2(hy0 - hy1, hx0 - hx1)[0]) * 0.7
        ca, sa = math.cos(a), math.sin(a)
        px, py = float(hx0[0]) + 0.35 * self.S, float(hy0[0])
        X = px + self.hx * ca - self.hy * sa
        Y = py + self.hx * sa + self.hy * ca
        hb = 0.85 * (0.75 + 0.25 * np.sin(self.htw + 8 * e))
        # los bigotes
        u = np.linspace(0, 1, 26).astype(F32)
        bx, by = [], []
        for fase in (0.0, 1.3):
            wx, wy = (0.75 - 0.95 * u) * self.S, (-0.15 + 0.55 * u + 0.16 * np.sin(5 * u - 4 * e + fase) + (0.12 if fase else 0)) * self.S
            bx.append(px + wx * ca - wy * sa)
            by.append(py + wx * sa + wy * ca)
        if int(e * 20) % 2 == 0:  # las chispas que suelta
            for i in self.rng.integers(0, len(s), 5):
                self.caen.append((e, float(xs[i]), float(ys[i]), float(self.rng.normal(0, 7)) * k))
        self.caen = [q for q in self.caen if e - q[0] < 2.2]
        v = np.array(self.caen, F32).reshape(-1, 4)
        ed = e - v[:, 0]
        oro = np.array((1.0, 0.78, 0.34), F32)
        XS = np.concatenate([xs, *[q[0] for q in cr], X, *bx, v[:, 1] + v[:, 3] * ed])
        YS = np.concatenate([ys, *[q[1] for q in cr], Y, *by, v[:, 2] + 13 * k * ed * ed])
        B = np.concatenate([b, *[q[2] for q in cr], hb, *[0.6 * (1 - 0.6 * u)] * 2, 0.5 * (1 - ed / 2.2)])
        C = np.concatenate([self.cols, *[np.tile(np.array((1.0, 0.55, 0.16), F32), (len(q[0]), 1)) for q in cr], self.hcol, np.tile(oro, (52, 1)), np.tile(oro, (len(v), 1))])
        dentro = (XS > -20) & (XS < c.W + 20)
        B = (B * dentro * self.nivel(t, 0.5, 0.5)).astype(F32)
        XS = np.clip(XS, -20, c.W + 20)
        self.cab = (px, py, a)
        out = _chispas(XS, YS, B, C)
        ojo = (px + 0.06 * self.S * ca + 0.3 * self.S * sa, py + 0.06 * self.S * sa - 0.3 * self.S * ca)
        per = self._perla(e)
        return out + cl.limpiar([cl.punto(c, *ojo, 1.7 * k, 1.0, (1.0, 1.0, 0.85), tapar=False), cl.punto(c, *per, 4.2 * k, 0.9, (1.0, 0.93, 0.8), tapar=False),
                                 cl.punto(c, *per, 14 * k, 0.16, (1.0, 0.75, 0.45), tapar=False)])

    def _perla(self, e):
        """La perla que persigue, siempre un poco por delante."""
        x, y = self._eje(np.array([-105 * self.c.k], F32), e)
        return float(x[0]), float(y[0]) + 9 * self.c.k * math.sin(1.7 * e)

    def luces(self, t):
        e = t - self.t0
        if not 0 <= e <= self.dur:
            return []
        x, y = self._eje(np.array([0.2 * self.L], F32), e)
        x = float(x[0])
        f = float(ss(-200, 100, x / self.c.k) * (1 - ss(self.c.W, self.c.W + 260 * self.c.k, x)))
        return [("cielo", (1.0, 0.42, 0.2), 0.075 * f, min(max(x, 0.0), self.c.W - 1.0), float(y[0]))] if f > 0.05 else []

    def brillos(self, t):
        e, k = t - self.t0, self.c.k
        if not 0 <= e <= self.dur:
            return []
        x, y = self._eje(np.linspace(0.03, 0.8, 7).astype(F32) * self.L, e)
        out = [(float(a), float(b), 46 * k, 0.085, (1.0, 0.4, 0.18)) for a, b in zip(x, y)]
        return [q for q in out + [(*self._perla(e), 26 * k, 0.14, (1.0, 0.85, 0.6))] if -60 * k < q[0] < self.c.W + 60 * k]


# ─────────────────────────── un punto azul pálido ───────────────────────────


class PuntoAzul(EventoT):
    """Unas bandas de luz tenues y, en una de ellas, la Tierra: un píxel."""
    nombre = "punto_azul"
    fps = 8

    def __init__(self, c, rng, t0, mundo=None):
        super().__init__(c, rng, t0, mundo)
        k = c.k
        self.dur = 75.0
        self.x, self.y = escena.a_la_vista(c, c.en_x(0.56), 40 * k), c.en_y(0.33)
        q = self.q = 6
        h, w = -(-c.H // q), -(-c.W // q)
        yy, xx = (np.mgrid[0:h, 0:w].astype(F32) + 0.5) * q
        a = math.radians(74)
        d = ((xx - self.x) * math.sin(a) - (yy - self.y) * math.cos(a)) / k  # la distancia al eje del rayo
        largo = ((xx - self.x) * math.cos(a) + (yy - self.y) * math.sin(a)) / k
        rgb = np.zeros((h, w, 3), F32)
        for centro, ancho, fuerza, col in ((4, 30, 1.0, (0.80, 0.62, 0.42)), (-118, 22, 0.5, (0.52, 0.62, 0.44)), (112, 26, 0.6, (0.62, 0.46, 0.52)), (205, 18, 0.3, (0.45, 0.5, 0.65))):
            rgb += (np.exp(-np.abs((d - centro) / ancho) ** 2.6) * fuerza)[..., None] * np.array(col, F32)
        rgb *= np.exp(-(largo / 620) ** 2)[..., None]
        ruido = g.Ruido(613).fbm(xx / (9 * k), yy / (9 * k), 2)[..., None]  # el grano de aquella foto
        vis = np.asarray(c.visible[np.clip(yy[:, 0].astype(int), 0, c.H - 1)][:, np.clip(xx[0].astype(int), 0, c.W - 1)], F32)
        vis = vis[..., 0] if vis.ndim == 3 else vis
        self.rayos = cl.rgba((np.clip(rgb * (1 + 0.16 * ruido), 0, 1) * vis[..., None]).astype(F32), np.zeros((h, w), F32))
        n = max(1, int(round(k)))
        self.pixel = np.tile(np.array((0.72, 0.86, 1.0, 1.0), F32), (n, n, 1))

    def sprites(self, t):
        e = t - self.t0
        if not 0 <= e <= self.dur:
            return []
        f = self.nivel(t, 9, 12)
        punto = float(ss(10, 16, e) * (1 - ss(self.dur - 8, self.dur - 2, e)))
        out = [cl.Sprite(0, 0, self.rayos, escala=self.q, opacidad=0.15 * f)]
        x, y = round(self.x + 3 * self.c.k * e / self.dur), round(self.y)  # (en píxeles enteros: un píxel de verdad)
        if punto > 0.01:
            out.append(cl.Sprite(x, y, self.pixel, opacidad=punto))
            out += cl.limpiar([cl.punto(self.c, x + 0.5, y + 0.5, 2.0 * self.c.k, round(0.17 * punto, 2), (0.5, 0.72, 1.0), tapar=False)])
        return out


CLASES = {cls.nombre: cls for cls in (Pi, Capsula, Alunizaje, ArbolVida, Paginas, Tierra, FuegosAndalucia, FuegosFeria, VelasFlotantes, Dragon, PuntoAzul)}
