"""
Lo de todo el día de los días señalados (fase G; qué días son: dias.py; el momento de cada uno: dias_eventos.py). Cada
cosa se dibuja una vez (cairo) y en cada fotograma solo cambia su luz, en pasos: de día, la del cielo; de noche, la de la
hoguera cerca de ella y casi silueta lejos. Al acabar el día se suelta todo (soltar).

- Pi: el anillo de la hoguera medido con tiza, una marca en cada radián.       - Darwin: cuatro pinzones en la valla.
- La Tierra: un arbolito recién plantado.        - El Libro: un libro abierto y una rosa a la luz del fuego.
- Andalucía: banderines verdes y blancos.        - San Lucas: farolillos de feria y una noria lejos, al pie de la montaña.
- Acción de Gracias: una mesita con su calabaza y su vela.        - Año Nuevo Chino: farolillos rojos en los árboles.
- San Antón: otras lumbres en las laderas (la hoguera alta la pone mundo.decoracion, como en San Juan).
"""
import math

import numpy as np

import cielo as cl
import generate as g
from generate import F32, TAU

FUEGO = np.array((1.0, 0.74, 0.46), F32)  # el color de lo que alumbra la hoguera (o una vela)


def montaña(c):
    """La cumbre de la montaña y su base: (x, y de la cumbre, y de la base, alto). Vale en un monitor y en la panorámica."""
    m = c.__dict__.get("_montaña")
    if m is None:
        perfil = np.asarray(c.perfil, F32)
        x0 = int(c.W * 0.5)
        linea = np.array([float(np.argmax(cl.visible_en(c, slice(None), x, "visible_fondo") < 0.5)) for x in range(x0, c.W)], F32)  # lo primero que tapa el cielo
        i = int(np.argmin(linea))
        x, y = x0 + i, float(linea[i])
        base = float(perfil[x])
        if base - y < 60 * c.k:  # (unos fotogramas sin montaña: donde estaría)
            x, base = int(c.en_x(0.85)), float(perfil[int(c.en_x(0.85))])
            y = base - 220 * c.k
        m = c.__dict__["_montaña"] = (float(x), y, base, base - y)
    return m


def sitio_mesa(c):
    return float(c.fx) + 152 * c.k, float(c.fy) + 46 * c.k


def sitio_libro(c):
    return float(c.fx) + 74 * c.k, float(c.fy) + 52 * c.k


class Deco:
    def __init__(self, tp):
        """tp: temporada.Temporada (sus árboles, su guirnalda y cómo se mueve lo que cuelga)."""
        self.tp, self.c, self.k = tp, tp.c, tp.k
        self.cache = {}
        self.focos = []  # lo que brilla ahora (para el bloom): lo rehace sprites
        self.cuales = set()
        valla = np.asarray(getattr(tp.c, "valla", np.zeros((0, 4))), F32).reshape(-1, 4)
        self.valla = valla[np.argsort(valla[:, 0])] if len(valla) else valla

    def fps(self, cuales):
        return 6 if cuales & {"san_lucas", "san_anton"} else 3 if cuales & {"darwin", "accion_gracias"} else 0

    def soltar(self, cuales):
        for k_ in [k_ for k_ in self.cache if k_[0] not in cuales]:
            del self.cache[k_]

    def _pieza(self, dia, nombre, dibujar, caja, luz=(1.0, 1.0, 1.0)):
        """Un dibujo fijo con la luz (r, g, b) de ahora."""
        from temporada_eventos import figura
        x0, y0, w, h = (int(math.floor(v)) for v in caja)
        base = (dia, nombre)
        if base not in self.cache:
            self.cache[base] = figura(w, h, lambda ctx: (ctx.translate(-x0, -y0), dibujar(ctx)))
        luz = tuple(round(float(v) * 20) / 20 for v in luz)
        clave = (dia, nombre, "luz")
        if self.cache.get(clave, (None,))[0] != luz:
            arr = self.cache[base]
            self.cache[clave] = (luz, np.concatenate([np.clip(arr[..., :3] * np.array(luz, F32), 0, 1), arr[..., 3:]], -1))
        return cl.Sprite(x0, y0, self.cache[clave][1])

    def sprites(self, t, cuales, luz, fuego, enc):
        """luz: 0…1 (de día); fuego: 0…1 (cuánto alumbra la hoguera); enc: 0…1 la guirnalda encendida."""
        self.focos, self.cuales = [], set(cuales)
        out = []
        if not cuales:
            return out
        cerca = tuple(0.16 + 0.8 * luz + 0.72 * fuego * FUEGO)
        lejos = (0.14 + 0.72 * luz,) * 3
        for nombre, f in (("pi", self._pi), ("darwin", self._darwin), ("tierra", self._tierra), ("libro", self._libro),
                          ("andalucia", self._andalucia), ("san_lucas", self._san_lucas), ("accion_gracias", self._gracias),
                          ("año_chino", self._chino), ("san_anton", self._san_anton)):
            if nombre in cuales:
                out += cl.limpiar(f(t, luz, fuego, enc, cerca, lejos))
        return out

    def brillos(self):
        return self.focos

    # — Pi —
    def _pi(self, t, luz, fuego, enc, cerca, lejos):
        k = self.k
        cx, cy, rx, ry = self.tp.fx, self.tp.fy + 1.5 * k, 37 * k, 11.5 * k

        def en(a, f=1.0):
            return cx + rx * f * math.cos(a), cy - ry * f * math.sin(a)

        def d(ctx):
            ctx.set_source_rgba(0.93, 0.92, 0.86, 0.55)
            ctx.set_line_width(0.8 * k)
            seguido = False
            for i in range(181):  # el anillo, con tiza (sin pasar por delante de las llamas)
                a = TAU * i / 180
                x, y = en(a)
                if y < cy and abs(x - cx) < 19 * k:
                    seguido = False
                    continue
                (ctx.line_to if seguido else ctx.move_to)(x, y)
                seguido = True
            ctx.stroke()
            for n in range(7):  # 0, 1, 2… 6 radianes
                ctx.set_source_rgba(*((1.0, 0.8, 0.35) if n == 0 else (0.97, 0.96, 0.9)), 0.95)
                ctx.set_line_width((1.9 if n == 0 else 1.4) * k)
                ctx.move_to(*en(n, 0.9))
                ctx.line_to(*en(n, 1.16))
                ctx.stroke()
            ctx.set_source_rgba(1.0, 0.8, 0.35, 0.95)  # y π, donde cae media vuelta
            x, y = en(math.pi, 1.16)
            s = 3.6 * k
            x, y = x + 0.5 * s, y + 3.6 * s  # (debajo de su marca: al lado está el tambor)
            ctx.set_line_width(1.1 * k)
            ctx.move_to(x - 1.1 * s, y - 0.75 * s)
            ctx.curve_to(x - 0.8 * s, y - 1.15 * s, x - 0.4 * s, y - 1.0 * s, x + 1.2 * s, y - 1.05 * s)
            ctx.stroke()
            for dx in (-0.4, 0.5):
                ctx.move_to(x + dx * s, y - 1.0 * s)
                ctx.line_to(x + (dx - 0.1) * s, y + 0.7 * s)
                ctx.stroke()
        return [self._pieza("pi", "anillo", d, (cx - rx - 22 * k, cy - ry - 6 * k, 2 * rx + 34 * k, 2 * ry + 18 * k), cerca)]

    # — Darwin —
    # (color del cuerpo, del pecho, del pico; largo y grueso del pico: semillas duras, insectos, cactus, hojas)
    PINZONES = [((0.10, 0.09, 0.09), (0.16, 0.14, 0.13), (0.62, 0.55, 0.45), 0.42, 0.46),
                ((0.40, 0.40, 0.20), (0.78, 0.74, 0.46), (0.30, 0.26, 0.22), 0.46, 0.13),
                ((0.16, 0.13, 0.12), (0.26, 0.21, 0.18), (0.75, 0.60, 0.35), 0.72, 0.22),
                ((0.38, 0.30, 0.22), (0.70, 0.60, 0.46), (0.80, 0.58, 0.36), 0.34, 0.30)]

    def _darwin(self, t, luz, fuego, enc, cerca, lejos):
        k = self.k
        if len(self.valla) < 6:
            return []
        s, out = 7.2 * k, []
        for i, (cuerpo, pecho, pico, largo, grueso) in enumerate(self.PINZONES):
            _, _, tx, ty = (float(v) for v in self.valla[1 + i])
            x, y = tx + (0.0, 13.0, -2.0, 1.0)[i] * k, ty + (0.5, 2.2, 0.5, 0.5)[i] * k
            ciclo = 7.0 + 2.3 * i  # cada uno mira a un lado u otro y, de vez en cuando, da un saltito
            n = int(t / ciclo)
            lado = 1 if (n * 7 + i * 3) % 5 < 3 else -1
            e = t - n * ciclo
            salto = 2.2 * k * math.sin(math.pi * e / 0.35) if e < 0.35 and luz > 0.1 else 0.0

            def d(ctx, cuerpo=cuerpo, pecho=pecho, pico=pico, largo=largo, grueso=grueso, lado=lado):
                ctx.translate(1.6 * s, 1.75 * s)
                ctx.scale(lado, 1)
                ctx.set_source_rgba(*cuerpo, 1)
                ctx.move_to(-0.45 * s, -0.5 * s)  # la cola
                ctx.line_to(-1.25 * s, 0.02 * s)
                ctx.line_to(-1.08 * s, 0.2 * s)
                ctx.line_to(-0.2 * s, -0.15 * s)
                ctx.fill()
                ctx.save()  # el cuerpo, echado hacia delante
                ctx.translate(0, -0.48 * s)
                ctx.rotate(-0.45)
                ctx.scale(1, 0.68)
                ctx.arc(0, 0, 0.62 * s, 0, TAU)
                ctx.restore()
                ctx.fill()
                ctx.set_source_rgba(*pecho, 1)
                ctx.save()
                ctx.translate(0.2 * s, -0.4 * s)
                ctx.rotate(-0.75)
                ctx.scale(1, 0.6)
                ctx.arc(0, 0, 0.42 * s, 0, TAU)
                ctx.restore()
                ctx.fill()
                ctx.set_source_rgba(*pico, 1)  # el pico, cada uno el suyo
                ctx.move_to(0.62 * s, (-1.06 - grueso / 2) * s)
                ctx.curve_to((0.66 + 0.6 * largo) * s, (-1.06 - grueso * 0.45) * s, (0.72 + largo) * s, -1.06 * s, (0.74 + largo) * s, -0.98 * s)
                ctx.line_to(0.62 * s, (-1.06 + grueso / 2) * s)
                ctx.fill()
                ctx.set_source_rgba(*cuerpo, 1)
                ctx.arc(0.43 * s, -1.05 * s, 0.37 * s, 0, TAU)  # la cabeza
                ctx.fill()
                ctx.set_source_rgba(*(0.6 * np.array(cuerpo)), 1)  # el ala
                ctx.move_to(0.25 * s, -0.72 * s)
                ctx.curve_to(-0.2 * s, -0.85 * s, -0.6 * s, -0.4 * s, -0.75 * s, -0.12 * s)
                ctx.curve_to(-0.3 * s, -0.12 * s, 0.15 * s, -0.3 * s, 0.25 * s, -0.72 * s)
                ctx.fill()
                ctx.set_source_rgba(0.85, 0.83, 0.76, 0.7)
                ctx.arc(0.54 * s, -1.12 * s, 0.055 * s, 0, TAU)
                ctx.fill()
                ctx.set_source_rgba(0.12, 0.1, 0.09, 1)
                ctx.set_line_width(0.09 * s)
                for dx in (-0.05, 0.16):
                    ctx.move_to(dx * s, -0.12 * s)
                    ctx.line_to((dx + 0.05) * s, 0.14 * s)
                    ctx.stroke()
            f = 0.2 + 0.85 * luz + 0.25 * enc * (1 - luz)  # (de noche, la guirnalda de la valla)
            spr = self._pieza("darwin", f"pinzon{i}{lado:+d}", d, (0, 0, 3.2 * s, 2.1 * s), (f, f * 0.97, f * 0.92))
            out.append(cl.Sprite(x - 1.6 * s, y - 1.85 * s - salto, spr.arr))
        return out

    # — la Tierra —
    def _tierra(self, t, luz, fuego, enc, cerca, lejos):
        k = self.k
        x = float(self.valla[2][0]) + 26 * k if len(self.valla) > 3 else self.tp.fx + 560 * k
        y = float(np.asarray(self.c.cupula)[int(min(x, self.c.W - 1))]) + 13 * k

        def d(ctx):
            ctx.set_source_rgba(0.24, 0.15, 0.09, 1)  # la tierra removida, con su alcorque
            ctx.save()
            ctx.translate(x, y)
            ctx.scale(1, 0.3)
            ctx.arc(0, 0, 11 * k, 0, TAU)
            ctx.restore()
            ctx.fill()
            ctx.set_source_rgba(0.14, 0.085, 0.05, 1)
            ctx.save()
            ctx.translate(x, y - 0.4 * k)
            ctx.scale(1, 0.28)
            ctx.arc(0, 0, 7 * k, 0, TAU)
            ctx.restore()
            ctx.fill()
            ctx.set_source_rgba(0.62, 0.47, 0.3, 1)  # la estaca
            ctx.rectangle(x + 3.4 * k, y - 25 * k, 1.5 * k, 25 * k)
            ctx.fill()
            ctx.set_source_rgba(0.36, 0.24, 0.15, 1)  # el tronquito y tres ramas
            ctx.set_line_width(1.5 * k)
            ctx.move_to(x, y)
            ctx.curve_to(x - 1 * k, y - 10 * k, x + 1 * k, y - 18 * k, x, y - 30 * k)
            ctx.stroke()
            ctx.set_line_width(0.8 * k)
            puntas = [(-6, -27, -16), (6.5, -30, -19), (-4.5, -35, -24), (4, -37, -26), (0, -41, -30)]
            for px, py, ry in puntas:
                ctx.move_to(x, y + ry * k)
                ctx.line_to(x + px * k, y + py * k)
                ctx.stroke()
            ctx.set_source_rgba(0.82, 0.72, 0.5, 1)  # la cuerda que lo ata
            ctx.set_line_width(0.9 * k)
            ctx.move_to(x - 1 * k, y - 18 * k)
            ctx.line_to(x + 4.6 * k, y - 19 * k)
            ctx.stroke()
            rng = np.random.default_rng([g.SEMILLA, 611])
            for px, py, _ in puntas:
                for _ in range(8):  # hojas nuevas
                    ctx.save()
                    ctx.translate(x + (px + rng.normal(0, 2.1)) * k, y + (py + rng.normal(0, 2.0)) * k)
                    ctx.rotate(rng.uniform(0, TAU))
                    ctx.scale(1, 0.5)
                    ctx.arc(0, 0, rng.uniform(1.3, 1.9) * k, 0, TAU)
                    ctx.restore()
                    v = rng.uniform(0.8, 1.15)
                    ctx.set_source_rgba(0.36 * v, 0.66 * v, 0.2 * v, 1)
                    ctx.fill()
            rx, ry = x - 23 * k, y + 2 * k  # la regadera
            ctx.set_source_rgba(0.42, 0.55, 0.62, 1)
            ctx.rectangle(rx - 4 * k, ry - 7 * k, 8 * k, 7 * k)
            ctx.fill()
            ctx.set_line_width(1.3 * k)
            ctx.move_to(rx + 4 * k, ry - 2 * k)
            ctx.line_to(rx + 9.5 * k, ry - 8 * k)
            ctx.stroke()
            ctx.arc(rx - 4 * k, ry - 4.5 * k, 2.8 * k, 0.5 * math.pi, 1.5 * math.pi)
            ctx.stroke()
        f = 0.2 + 0.8 * luz + 0.2 * enc * (1 - luz)
        return [self._pieza("tierra", "arbolito", d, (x - 34 * k, y - 46 * k, 48 * k, 52 * k), (f, f, f * 0.95))]

    # — el Libro —
    def _libro(self, t, luz, fuego, enc, cerca, lejos):
        k = self.k
        x, y = sitio_libro(self.c)

        def d(ctx):
            s = 12 * k
            ctx.save()  # la sombra en la hierba
            ctx.translate(x + 6 * k, y + 3.2 * k)
            ctx.scale(1, 0.16)
            ctx.arc(0, 0, 23 * k, 0, TAU)
            ctx.restore()
            ctx.set_source_rgba(0, 0, 0, 0.28)
            ctx.fill()
            ctx.set_source_rgba(0.34, 0.09, 0.08, 1)  # las tapas
            ctx.move_to(x, y + 0.3 * s)
            ctx.line_to(x - 1.2 * s, y + 0.12 * s)
            ctx.line_to(x - 1.0 * s, y - 0.48 * s)
            ctx.line_to(x, y - 0.34 * s)
            ctx.line_to(x + 1.0 * s, y - 0.48 * s)
            ctx.line_to(x + 1.2 * s, y + 0.12 * s)
            ctx.close_path()
            ctx.fill()
            for lado in (-1, 1):  # las hojas, abombadas hacia el lomo
                ctx.set_source_rgba(*((0.93, 0.89, 0.78) if lado < 0 else (0.86, 0.81, 0.69)), 1)
                ctx.move_to(x, y + 0.2 * s)
                ctx.curve_to(x + lado * 0.3 * s, y - 0.08 * s, x + lado * 0.8 * s, y - 0.02 * s, x + lado * 1.1 * s, y + 0.06 * s)
                ctx.line_to(x + lado * 0.92 * s, y - 0.52 * s)
                ctx.curve_to(x + lado * 0.7 * s, y - 0.6 * s, x + lado * 0.28 * s, y - 0.66 * s, x, y - 0.42 * s)
                ctx.close_path()
                ctx.fill()
                ctx.set_source_rgba(0.35, 0.3, 0.26, 0.75)  # los renglones
                ctx.set_line_width(0.5 * k)
                for j in range(5):
                    v = j / 5
                    ctx.move_to(x + lado * (0.14 + 0.02 * j) * s, y + (-0.42 + 0.42 * v) * s)
                    ctx.line_to(x + lado * (0.76 + 0.17 * v) * s, y + (-0.49 + 0.45 * v) * s)
                    ctx.stroke()
            ctx.set_source_rgba(0.5, 0.38, 0.26, 1)
            ctx.set_line_width(0.6 * k)
            ctx.move_to(x, y - 0.4 * s)
            ctx.line_to(x, y + 0.22 * s)
            ctx.stroke()
            rx, ry = x + 19 * k, y + 1.5 * k  # la rosa, tumbada al lado
            ctx.set_source_rgba(0.16, 0.42, 0.15, 1)
            ctx.set_line_width(1.1 * k)
            ctx.move_to(rx, ry)
            ctx.curve_to(rx + 6 * k, ry + 2.5 * k, rx + 12 * k, ry + 2 * k, rx + 18 * k, ry + 4.5 * k)
            ctx.stroke()
            for dx, dy, a in ((8, 0.2, -0.6), (12, 4.6, 0.7)):
                ctx.save()
                ctx.translate(rx + dx * k, ry + dy * k)
                ctx.rotate(a)
                ctx.scale(1, 0.45)
                ctx.arc(0, 0, 2.5 * k, 0, TAU)
                ctx.restore()
                ctx.fill()
            for dx, dy, r, col in ((0, 0, 4.2, (0.62, 0.04, 0.08)), (-1.1, -0.9, 2.9, (0.82, 0.08, 0.12)), (0.5, 0.3, 2.0, (0.55, 0.02, 0.06)),
                                   (-0.6, -0.5, 1.1, (0.92, 0.2, 0.22))):
                ctx.set_source_rgba(*col, 1)
                ctx.arc(rx + dx * k, ry + dy * k, r * k, 0, TAU)
                ctx.fill()
        return [self._pieza("libro", "libro", d, (x - 19 * k, y - 11 * k, 60 * k, 20 * k),
                            tuple(np.array(cerca, F32) * F32(1 - 0.35 * fuego)))]  # (a 90 px del fuego llega menos)

    # — Andalucía —
    def _andalucia(self, t, luz, fuego, enc, cerca, lejos):
        k = self.k
        if len(self.valla) < 3:
            return []
        clave = ("andalucia", "teselas", round(0.2 + 0.8 * luz + 0.28 * enc * (1 - luz), 1))
        if clave not in self.cache:
            for k_ in [k_ for k_ in self.cache if k_[:2] == clave[:2]]:
                del self.cache[k_]
            from temporada import _teselas
            from temporada_eventos import figura
            p = self.valla[:, 2:]
            x0, y0 = int(p[:, 0].min() - 8 * k), int(p[:, 1].min() - 6 * k)
            w, h = int(min(self.c.W, p[:, 0].max() + 8 * k)) - x0, int(min(self.c.H, p[:, 1].max() + 26 * k)) - y0

            def d(ctx):
                ctx.translate(-x0, -y0)
                n = 0
                for (xa, ya), (xb, yb) in zip(p[:-1], p[1:]):
                    m = max(3, int((xb - xa) / (8.2 * k)))

                    def en(f):
                        return xa + (xb - xa) * f, ya + 1.5 * k + (yb - ya) * f + 4.5 * k * math.sin(math.pi * f)
                    ctx.set_source_rgba(0.85, 0.85, 0.8, 0.9)
                    ctx.set_line_width(0.6 * k)
                    ctx.move_to(*en(0))
                    for i in range(1, m + 1):
                        ctx.line_to(*en(i / m))
                    ctx.stroke()
                    for i in range(m):
                        x1, y1 = en((i + 0.08) / m)
                        x2, y2 = en((i + 0.92) / m)
                        ctx.set_source_rgba(*((0.02, 0.48, 0.24) if n % 2 == 0 else (0.96, 0.97, 0.95)), 1)
                        ctx.move_to(x1, y1)
                        ctx.line_to(x2, y2)
                        ctx.line_to((x1 + x2) / 2 + (n % 3 - 1) * 0.7 * k, (y1 + y2) / 2 + 9 * k)
                        ctx.close_path()
                        ctx.fill()
                        n += 1
            arr = figura(w, h, d)
            arr[..., :3] *= F32(clave[2])
            self.cache[clave] = [cl.Sprite(x0 + px, y0 + py, a) for px, py, a in _teselas(arr, 128, 64)]
        return list(self.cache[clave])

    # — San Lucas —
    COLORES_FERIA = [(0.92, 0.16, 0.14), (1.0, 0.78, 0.12), (0.12, 0.62, 0.3), (0.16, 0.42, 0.88), (0.97, 0.95, 0.9), (0.95, 0.42, 0.62)]

    def _farolillos(self, dia, sitios, dibujar, luz_col, arboles, cuerpo, enc):
        """Farolillos colgados: los dibujos (con la luz `cuerpo`) y, encendidos, su luz aparte (se suma, con `enc`). Lo que
        cuelga de un árbol se mueve con él. sitios: [(x, y, color)]."""
        from temporada_eventos import figura, luz_sumada
        k, tp = self.k, self.tp
        cuerpo = round(cuerpo * 10) / 10
        clave = (dia, "farolillos")
        if self.cache.get(clave, (None,))[0] != cuerpo:
            xs, ys = [s_[0] for s_ in sitios], [s_[1] for s_ in sitios]
            x0, y0 = int(min(xs) - 24 * k), int(min(ys) - 24 * k)
            w, h = int(min(self.c.W, max(xs) + 24 * k)) - x0, int(max(ys) + 34 * k) - y0
            arr = figura(w, h, lambda ctx: [(ctx.save(), ctx.translate(x - x0, y - y0), dibujar(ctx, col), ctx.restore()) for x, y, col in sitios])
            arr[..., :3] *= F32(cuerpo)
            partes = [tp._por_arbol(arr.astype(np.float16), x0, y0, arboles)]
            if (dia, "luz") not in self.cache:
                capa = np.zeros((h, w, 3), F32)
                for x, y, col in sitios:
                    col_ = np.clip(np.array(luz_col or col, F32), 0.05, 1)
                    g.gauss(capa, x - x0, y - y0 + 8 * k, 3.0 * k, 0.6, col_, corte=3)
                    g.gauss(capa, x - x0, y - y0 + 8 * k, 8.5 * k, 0.16, col_, corte=3)
                capa = luz_sumada(np.concatenate([np.clip(capa, 0, 1), np.zeros((h, w, 1), F32)], -1)).astype(np.float16)
                self.cache[(dia, "luz")] = [(x0 + a, y0 + b, arr_, n) for a, b, arr_, n in tp._por_arbol(capa, x0, y0, arboles)]
            self.cache[clave] = (cuerpo, [(x0 + a, y0 + b, arr_, n) for a, b, arr_, n in partes[0]])
        out = [tp.con_arbol(cl.Sprite(x, y, a), n) for x, y, a, n in self.cache[clave][1]]
        if enc > 0.02:
            out += [tp.con_arbol(cl.Sprite(x, y, a, opacidad=min(1.0, enc)), n) for x, y, a, n in self.cache[(dia, "luz")]]
        return out

    def _san_lucas(self, t, luz, fuego, enc, cerca, lejos):
        k, tp = self.k, self.tp

        def farolillo(ctx, col):  # de papel plegado: redondo, con sus pliegues y sus aros
            r = 5.2 * k
            ctx.set_source_rgba(0.1, 0.1, 0.1, 0.9)
            ctx.set_line_width(0.6 * k)
            ctx.move_to(0, 0)
            ctx.line_to(0, 3 * k)
            ctx.stroke()
            ctx.translate(0, 3 * k + r * 0.9)
            ctx.save()
            ctx.scale(1, 0.9)
            ctx.arc(0, 0, r, 0, TAU)
            ctx.restore()
            ctx.set_source_rgba(*col, 1)
            ctx.fill()
            ctx.set_source_rgba(*(0.62 * np.array(col)), 0.9)
            ctx.set_line_width(0.5 * k)
            for j in (-2, -1, 0, 1, 2):
                y = j * r * 0.32
                a = r * math.sqrt(max(0.0, 1 - (j * 0.355) ** 2))
                ctx.move_to(-a, y)
                ctx.curve_to(-a * 0.5, y + 0.9 * k, a * 0.5, y + 0.9 * k, a, y)
                ctx.stroke()
            ctx.set_source_rgba(0.85, 0.7, 0.35, 1)
            for y in (-r * 0.9, r * 0.9):
                ctx.rectangle(-1.7 * k, y - 0.6 * k, 3.4 * k, 1.2 * k)
                ctx.fill()
        sitios = self.cache.get(("san_lucas", "sitios"))
        if sitios is None:
            xb = tp.t2[0]
            sitios = []
            for i, (x, y, _, _) in enumerate(tp.bombillas):
                if i % (3 if x < xb + 120 * k else 5) == 1 and x < self.c.W - 10 * k:
                    sitios.append((x, y, self.COLORES_FERIA[len(sitios) % len(self.COLORES_FERIA)]))
            self.cache[("san_lucas", "sitios")] = sitios
        on = max(enc, float(np.clip((0.35 - luz) / 0.3, 0, 1)))  # (la feria no se apaga a medianoche)
        return self._noria(t, luz, on) + self._farolillos("san_lucas", sitios, farolillo, None, (0, 1), 0.22 + 0.75 * luz + 0.2 * on * (1 - luz), on)

    def _noria(self, t, luz, on):
        """Una noria al pie de la montaña, en la otra orilla: da una vuelta cada 48 s (sus luces se repiten cada octavo de
        vuelta: 30 dibujos)."""
        from temporada_eventos import figura, luz_sumada
        k = self.k
        px, _, _, alto = montaña(self.c)
        x = px - 0.13 * alto
        R = 0.105 * alto
        suelo = float(np.asarray(self.c.perfil)[int(x)])
        cy = suelo - 1.16 * R
        N = 30
        i = int(t / 6.0 * N) % N
        m = 1.45 * R
        clave = ("san_lucas", "noria", i, round(luz, 1))
        if clave not in self.cache:
            for k_ in [k_ for k_ in self.cache if k_[:2] == clave[:2] and k_[3] != clave[3]]:
                del self.cache[k_]
            giro = TAU / 8 * i / N
            luz_aire = 0.25 + 0.6 * luz

            def d(ctx):
                ctx.translate(m, m)
                ctx.set_source_rgba(0.5 * luz_aire, 0.55 * luz_aire, 0.66 * luz_aire, 0.95)  # (lejos: del color del aire)
                ctx.set_line_width(1.1 * k)
                for lado in (-1, 1):
                    ctx.move_to(0, 0)
                    ctx.line_to(lado * 0.5 * R, 1.16 * R)
                    ctx.stroke()
                ctx.set_line_width(0.7 * k)
                ctx.arc(0, 0, R, 0, TAU)
                ctx.stroke()
                for j in range(8):
                    a = giro + j * TAU / 8
                    ctx.move_to(0, 0)
                    ctx.line_to(R * math.cos(a), R * math.sin(a))
                    ctx.stroke()
                for j in range(8):  # las cestas, siempre derechas
                    a = giro + j * TAU / 8
                    gx, gy = R * math.cos(a), R * math.sin(a)
                    ctx.set_source_rgba(*(np.array(((0.85, 0.2, 0.2), (0.9, 0.75, 0.25))[j % 2]) * luz_aire), 1)
                    ctx.rectangle(gx - 1.5 * k, gy, 3 * k, 2.8 * k)
                    ctx.fill()
            arr = figura(2 * m, 2 * m, d)
            h, w = arr.shape[:2]
            capa = np.zeros((h, w, 3), F32)
            for j in range(16):
                a = giro + j * TAU / 16
                col = ((1.0, 0.85, 0.5), (1.0, 0.35, 0.4))[j % 2]
                g.gauss(capa, m + R * math.cos(a), m + R * math.sin(a), 0.85 * k, 0.95, col, corte=3)
                if j % 2 == 0:
                    for f in (0.35, 0.68):
                        g.gauss(capa, m + f * R * math.cos(a), m + f * R * math.sin(a), 0.7 * k, 0.6, (0.55, 0.8, 1.0), corte=3)
            g.gauss(capa, m, m, 1.3 * k, 1.0, (1.0, 0.95, 0.8), corte=3)
            for dx in np.linspace(-1.35, 1.35, 12):  # las casetas, una hilera de luces en el suelo
                g.gauss(capa, m + dx * R, m + 1.12 * R, 0.8 * k, 0.75, ((1.0, 0.8, 0.45), (0.5, 1.0, 0.6), (1.0, 0.45, 0.4))[int(dx * 10) % 3], corte=3)
            x0, y0 = int(x - m), int(cy - m)
            vis = self._delante_de(x0, y0, w, h)
            self.cache[clave] = (x0, y0, arr * vis[..., None], luz_sumada(np.concatenate([np.clip(capa, 0, 1), np.zeros((h, w, 1), F32)], -1)) * vis[..., None])
        x0, y0, arr, capa = self.cache[clave]
        out = [cl.Sprite(x0, y0, arr)]
        if on > 0.02:
            out.append(cl.Sprite(x0, y0, capa, opacidad=on))
            self.focos.append((x, cy, 1.5 * R, 0.10 * on, (1.0, 0.72, 0.45)))
        return out

    def _delante_de(self, x0, y0, w, h):
        """1 donde se ve lo lejano (encima de la línea del suelo de cerca y sin árboles delante), 0 donde lo tapan."""
        cup = np.asarray(self.c.cupula, F32)
        xs = np.clip(np.arange(w) + x0, 0, self.c.W - 1)
        ys = np.arange(h, dtype=F32)[:, None] + y0
        return np.clip(cup[xs][None, :] - ys, 0, 1).astype(F32)

    # — Acción de Gracias —
    def _gracias(self, t, luz, fuego, enc, cerca, lejos):
        k = self.k
        x, y = sitio_mesa(self.c)

        def d(ctx):
            ctx.set_source_rgba(0.33, 0.21, 0.12, 1)  # las patas
            ctx.set_line_width(1.8 * k)
            for dx, dy in ((-12, 0), (12, 0), (-9.5, -3), (9.5, -3)):
                ctx.move_to(x + dx * 0.95 * k, y - 15 * k)
                ctx.line_to(x + dx * k, y + dy * k)
                ctx.stroke()
            ctx.set_source_rgba(0.48, 0.32, 0.19, 1)  # el tablero
            ctx.move_to(x - 15 * k, y - 14 * k)
            ctx.line_to(x - 12.5 * k, y - 18.5 * k)
            ctx.line_to(x + 12.5 * k, y - 18.5 * k)
            ctx.line_to(x + 15 * k, y - 14 * k)
            ctx.close_path()
            ctx.fill()
            ctx.set_source_rgba(0.36, 0.23, 0.13, 1)
            ctx.rectangle(x - 15 * k, y - 14 * k, 30 * k, 1.8 * k)
            ctx.fill()
            cx, cy, r = x - 5 * k, y - 20.5 * k, 5.6 * k  # la calabaza, entera
            for j, v in ((-1, 0.85), (1, 0.85), (-0.5, 0.95), (0.5, 0.95), (0, 1.05)):
                ctx.save()
                ctx.translate(cx + j * r * 0.62, cy)
                ctx.scale(0.5, 0.74)
                ctx.arc(0, 0, r, 0, TAU)
                ctx.restore()
                ctx.set_source_rgba(0.85 * v, 0.42 * v, 0.08 * v, 1)
                ctx.fill()
            ctx.set_source_rgba(0.3, 0.34, 0.14, 1)
            ctx.set_line_width(1.4 * k)
            ctx.move_to(cx, cy - 0.7 * r)
            ctx.curve_to(cx, cy - 1.1 * r, cx + 0.2 * r, cy - 1.2 * r, cx + 0.45 * r, cy - 1.25 * r)
            ctx.stroke()
            ctx.set_source_rgba(0.93, 0.9, 0.8, 1)  # la vela y su platillo
            ctx.rectangle(x + 5.6 * k, y - 25 * k, 2.8 * k, 8.2 * k)
            ctx.fill()
            ctx.set_source_rgba(0.7, 0.6, 0.35, 1)
            ctx.rectangle(x + 3.6 * k, y - 17.4 * k, 6.8 * k, 1.2 * k)
            ctx.fill()
        luz_ = tuple(0.2 + 0.75 * luz + 0.36 * (1 - luz) * FUEGO)
        out = [self._pieza("accion_gracias", "mesa", d, (x - 17 * k, y - 32 * k, 34 * k, 34 * k), luz_)]
        b = 0.86 + 0.14 * math.sin(int(t * 3) * 2.4)  # la llama, con su temblor
        vx, vy = x + 7 * k, y - 27 * k
        n = 0.35 + 0.65 * (1 - luz)
        out += [cl.punto(self.c, vx, vy, 1.15 * k, b, (1.0, 0.86, 0.5), tapar=False),
                cl.punto(self.c, vx, vy, 11 * k, round(0.13 * b * n, 3), (1.0, 0.68, 0.32), tapar=False)]
        self.focos.append((vx, vy, 16 * k, 0.06 * b * n, (1.0, 0.7, 0.35)))
        return out

    # — Año Nuevo Chino —
    def _chino(self, t, luz, fuego, enc, cerca, lejos):
        k, tp = self.k, self.tp
        sitios = self.cache.get(("año_chino", "sitios"))
        if sitios is None:  # de las ramas de verdad de los dos árboles de la hamaca, separados entre sí
            rng = np.random.default_rng([g.SEMILLA, 612])
            sitios = []
            for x, b, h in (tp.t1, tp.t2):
                x0, x1, y0, y1 = int(max(0, x - 0.45 * h)), int(x + 0.5 * h), int(b - 0.95 * h), int(b - 0.48 * h)
                ys, xs = np.nonzero(cl.visible_en(self.c, slice(y0, y1), slice(x0, x1)) < 0.4)
                mios = 0
                for i in rng.permutation(len(xs)):
                    p = (float(x0 + xs[i]), float(y0 + ys[i]))
                    if mios < 5 and all(math.hypot(p[0] - q[0], (p[1] - q[1]) * 0.8) > 27 * k for q in sitios):
                        sitios.append((*p, (0.86, 0.07, 0.06)))
                        mios += 1
            self.cache[("año_chino", "sitios")] = sitios
        if not sitios:
            return []

        def farol(ctx, col):
            ctx.set_source_rgba(0.1, 0.08, 0.08, 0.9)
            ctx.set_line_width(0.6 * k)
            ctx.move_to(0, 0)
            ctx.line_to(0, 3.5 * k)
            ctx.stroke()
            ctx.translate(0, 9 * k)
            for f, v in ((1.0, 0.78), (0.66, 0.95), (0.28, 1.15)):  # los gajos
                ctx.save()
                ctx.scale(6.4 * f, 4.9)
                ctx.arc(0, 0, k, 0, TAU)
                ctx.restore()
                ctx.set_source_rgba(min(1.0, col[0] * v), col[1] * v, col[2] * v, 1)
                ctx.fill()
            ctx.set_source_rgba(0.95, 0.74, 0.25, 1)
            for y in (-4.9, 4.9):
                ctx.rectangle(-2.4 * k, (y - 0.7) * k, 4.8 * k, 1.4 * k)
                ctx.fill()
            ctx.set_line_width(0.6 * k)  # el fleco
            for dx in (-1.0, 0.0, 1.0):
                ctx.move_to(dx * k, 5.6 * k)
                ctx.line_to(dx * 1.3 * k, 10.5 * k)
                ctx.stroke()
        on = float(np.clip((0.35 - luz) / 0.3, 0, 1))
        return self._farolillos("año_chino", sitios, farol, (1.0, 0.26, 0.12), (0, 1), 0.3 + 0.7 * luz + 0.35 * on, on)

    # — San Antón —
    # dónde, desde la cumbre de la montaña, en altos de la montaña (a los lados y hacia arriba desde la base), y tamaño
    LUMBRES = [(-1.02, 0.015, 1.0), (-0.73, 0.17, 0.8), (-0.3, 0.035, 0.95), (0.11, 0.2, 0.75), (0.4, 0.03, 0.9), (0.8, 0.13, 0.75), (1.1, 0.02, 0.85)]

    def _san_anton(self, t, luz, fuego, enc, cerca, lejos):
        k, c = self.k, self.c
        px, _, base, alto = montaña(c)
        noche = float(np.clip((0.45 - luz) / 0.35, 0, 1))
        if noche < 0.03:
            return []
        out = []
        for i, (dx, dy, s) in enumerate(self.LUMBRES):
            x = px + dx * alto
            if not 6 * k < x < c.W - 6 * k:
                continue
            y = float(np.asarray(c.perfil)[int(x)]) - dy * alto
            if y > float(np.asarray(c.cupula)[int(x)]) - 2 * k:
                y = float(np.asarray(c.cupula)[int(x)]) - 2 * k
            orilla = getattr(c, "orilla_laguna", None)
            if orilla is not None and y > orilla - 7 * k:  # (L3) ninguna en el agua: a la orilla de enfrente
                y = orilla - 7 * k if orilla < float(np.asarray(c.cupula)[int(x)]) else y
            n = int(t * 6) * 0.9 + i * 2.1  # cada una con su temblor
            b = noche * (0.82 + 0.13 * math.sin(n) + 0.05 * math.sin(2.7 * n))
            alto_llama = round(2.4 * s + 0.5 * math.sin(1.7 * n), 1) * k
            out += [cl.punto(c, x, y, 1.5 * s * k, round(b, 2), (1.0, 0.72, 0.32), tapar=False),
                    cl.punto(c, x, y - alto_llama, 0.95 * s * k, round(0.7 * b, 2), (1.0, 0.5, 0.16), tapar=False),
                    cl.punto(c, x, y - k, 7.5 * s * k, round(0.17 * b, 2), (1.0, 0.45, 0.15), tapar=False)]
            self.focos.append((x, y - 2 * k, 15 * s * k, 0.05 * b, (1.0, 0.5, 0.2)))
        return out
