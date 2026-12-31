"""
La flora de la loma por temporada (fase E, paso E11), inspirada en la de Jaén:

- Finales de enero y febrero: los almendros en flor (dos pequeños en la loma; el resto del año, con hoja verde, hoja
  amarilla en otoño y desnudos en invierno).
- Primavera: margaritas, flores amarillas silvestres, amapolas, jaras (blancas con la mancha granate), cantueso
  (lavanda) y la hierba de un verde intenso.
- Verano: hierba seca y dorada, cardos y algo de lavanda; pocas flores.
- Otoño: hierba seca, ocres y alguna flor tardía (lila, como la quitameriendas); la hojarasca ya la pone temporada.py.
- Invierno: casi sin flores y la hierba apagada. Con nieve en el suelo, nada (solo asoman las matas de los fotogramas).

Cada grupo de flores tiene su especie y un umbral propio: con el calendario de su especie (abundancia 0…1 que sube y
baja a lo largo de semanas) los grupos aparecen poco a poco, se abren y, al pasar su época, se marchitan (pardos) y se
van: nada cambia de golpe. Se dibuja una vez al día (cairo, en otro hilo no hace falta: ~0,2 s) y en cada fotograma
solo se tiñe con la luz de la escena (en pasos, con caché).

El color del suelo (albedo de la hierba de luz.frag) también cambia con la época: hierba_del_dia().
"""
import datetime as dt
import math

import numpy as np

import cielo as cl
import estilo
import generate as g
from generate import F32, TAU

# especie: (días del año: empieza, plena, deja de estar plena, acaba; abundancia máxima; peso en el reparto)
CALENDARIO = {
    "margarita": ((51, 79, 135, 161), 0.9, 1.2),
    "amarilla": ((32, 60, 120, 145), 0.8, 1.0),
    "amapola": ((84, 105, 140, 161), 0.85, 1.1),
    "jara": ((91, 110, 151, 171), 0.7, 0.7),
    "lavanda": ((74, 100, 181, 212), 0.7, 0.9),
    "cardo": ((152, 176, 227, 253), 0.6, 0.8),
    "tardia": ((253, 274, 305, 329), 0.55, 0.7),
}
ESPECIES = list(CALENDARIO)
MARCHITA = np.array((0.42, 0.33, 0.22), F32)  # el color de una flor pasada

# la hierba a lo largo del año (día del año, albedo): apagada en invierno, verde intenso en primavera, seca y dorada en
# verano, ocre en otoño (cielofisico.SUELO_E["hierba"] es la de siempre: la de invierno y principios de primavera)
HIERBA = [(0, (0.24, 0.33, 0.13)), (45, (0.25, 0.35, 0.12)), (100, (0.22, 0.40, 0.10)), (140, (0.27, 0.38, 0.11)),
          (175, (0.37, 0.34, 0.14)), (215, (0.42, 0.35, 0.16)), (265, (0.36, 0.32, 0.15)), (305, (0.30, 0.31, 0.14)),
          (340, (0.25, 0.33, 0.13)), (366, (0.24, 0.33, 0.13))]


def hierba_del_dia(doy):
    """El albedo de la hierba ese día del año (interpolado entre las épocas)."""
    ds = [d for d, _ in HIERBA]
    cs = np.array([c_ for _, c_ in HIERBA], F32)
    return tuple(float(np.interp(doy, ds, cs[:, i])) for i in range(3))


def abundancia(especie, doy):
    """0…1: cuánto hay de esa especie ese día (sube y baja a lo largo de semanas)."""
    (a, b, c_, d), maxi, _ = CALENDARIO[especie]
    if doy <= a or doy >= d:
        return 0.0
    if doy < b:
        f = (doy - a) / (b - a)
    elif doy <= c_:
        f = 1.0
    else:
        f = (d - doy) / (d - c_)
    return float(maxi * (f * f * (3 - 2 * f)))


def pasando(especie, doy):
    """True si ya ha pasado lo mejor (las que quedan se marchitan)."""
    return doy > CALENDARIO[especie][0][2]


# almendros: (x en fracción del ancho, profundidad 0 cresta … 1 abajo, alto en px a 1080p)
ALMENDROS = [(0.36, 0.14, 58), (0.705, 0.3, 78)]
FLOR_ALMENDRO = (25, 41, 56, 69)  # días del año: empieza, plena, empieza a caer, acaba


def estado_almendro(doy):
    """(flor 0…1, hoja 0…1, color de la hoja)."""
    a, b, c_, d = FLOR_ALMENDRO
    flor = 0.0 if doy <= a or doy >= d else (min(1.0, (doy - a) / (b - a)) if doy < c_ else (d - doy) / (d - c_))
    hoja = float(np.interp(doy, [0, 60, 90, 290, 320, 335, 366], [0, 0, 1, 1, 0.8, 0, 0]))
    amarillo = float(np.interp(doy, [0, 270, 300, 330, 366], [0, 0, 0.5, 1, 1]))
    col = np.array((0.26, 0.38, 0.14), F32) * (1 - amarillo) + np.array((0.62, 0.5, 0.18), F32) * amarillo
    return flor, hoja, col


class Flora:
    def __init__(self, c, cfg=None):
        self.c, self.cfg = c, cfg or {}
        k, W, H = float(c.k), int(c.W), int(c.H)
        self.k = k
        cup = np.asarray(c.cupula, F32)
        fx = float(c.fx)
        rocas = np.asarray(getattr(c, "rocas", np.zeros((0, 3))), F32).reshape(-1, 3)
        prof_px = g.PROF_SUELO * k
        rng = np.random.default_rng([g.SEMILLA, 601])
        manchas = g.Ruido(91)
        pesos = np.array([CALENDARIO[e][2] for e in ESPECIES], F32)
        self.grupos = []
        n = int(250 * W / (1920 * k))
        intentos = 0
        while len(self.grupos) < n and intentos < n * 6:
            intentos += 1
            x = rng.uniform(0, W)
            prof = rng.random() ** 1.25
            y = float(cup[int(min(max(x, 0), W - 1))]) + prof * prof_px
            if y > H - 3 * k or y < float(cup[int(min(max(x, 0), W - 1))]) + 3 * k:
                continue
            if prof < 0.45 and fx - 190 * k < x < fx + 410 * k:  # el campamento
                continue
            if any(math.hypot(x - xr, (y - yr) * 2.2) < rr + 8 * k for xr, yr, rr in rocas):
                continue
            # la especie, por manchas (cada una en sus rodales, como en el campo)
            v = float(manchas.fbm(np.array([x / (260 * k)]), np.array([prof * 2.5]), 2)[0])
            sesgo = np.roll(pesos, int((v + 0.7) * 9) % len(ESPECIES))
            p_ = pesos * (0.4 + sesgo)
            esp = ESPECIES[int(rng.choice(len(ESPECIES), p=p_ / p_.sum()))]
            esc = (0.06 + 0.94 * min(prof, 1.15)) ** 1.8
            self.grupos.append(dict(x=x, y=y, esc=esc, umbral=float(rng.random()), esp=esp, sem=int(rng.integers(1 << 30))))
        self.grupos.sort(key=lambda d: d["y"])
        self.almendros = []
        for xf, prof, alto in ALMENDROS:
            x = xf * W
            y = float(cup[int(min(max(x, 0), W - 1))]) + prof * prof_px
            self.almendros.append((x, y, alto * k, int(rng.integers(1 << 30))))
        self.dibujo = None  # (clave, x0, y0, rgba premultiplicado float16)
        self.tenido = None  # (clave, Sprite)

    # — dibujo (una vez al día) —
    def _flor(self, ctx, rng, esp, x, yb, tam, s, marchita):
        """Una mata de una especie: tam, el tamaño de una flor a esa distancia; s, lo abierta (0…1)."""
        k = self.k
        n = int(rng.integers(4, 11))
        verde = (0.2, 0.27, 0.11)
        pts = [(x + rng.normal(0, tam * 2.4), yb - rng.uniform(0.7, 2.8) * tam * (1.6 if esp in ("cardo", "lavanda") else 1)) for _ in range(n)]
        ctx.set_source_rgb(*verde)
        ctx.set_line_width(max(0.4 * k, tam * 0.13))
        for px, py in pts:
            if estilo.VIVA:
                # Cada tallo se abre desde el centro de la mata.
                base = .63 * px + .37 * x
                medio = (yb + py) * .5
                ctx.move_to(base, yb)
                ctx.curve_to(base, medio, .55 * base + .45 * px, medio, px, py)
                ctx.stroke()
                for lado in (-1, 1):
                    u = base + .25 * (px - base)
                    v = medio + (.12 + .10 * lado) * (yb - py)
                    ctx.move_to(u, v)
                    ctx.rel_curve_to(.18 * lado * tam, -.55 * tam, .45 * lado * tam, -.65 * tam,
                                     .91 * lado * tam, -.82 * tam)
                    ctx.rel_curve_to(-.2 * lado * tam, .43 * tam, -.48 * lado * tam, .69 * tam,
                                     -.91 * lado * tam, .82 * tam)
                    ctx.fill()
                continue
            ctx.move_to(px + rng.normal(0, tam * 0.3), yb)
            ctx.line_to(px, py)
            ctx.stroke()
        r = tam * (0.35 + 0.65 * s)

        def tono(col):
            col = np.clip(np.asarray(col, F32) * rng.uniform(0.88, 1.06), 0, 1)
            return tuple(col + (MARCHITA - col) * marchita)

        for px, py in pts:
            if esp == "margarita":
                ctx.set_source_rgb(*tono((0.95, 0.94, 0.9)))
                if r >= 2.2 * k:
                    for i in range(8):
                        a = TAU * i / 8
                        ctx.new_sub_path()
                        ctx.arc(px + math.cos(a) * r * 0.42, py + math.sin(a) * r * 0.3, r * 0.22, 0, TAU)
                    ctx.fill()
                    ctx.set_source_rgb(*tono((0.95, 0.75, 0.15)))
                    ctx.arc(px, py, r * 0.2, 0, TAU)
                else:
                    ctx.arc(px, py, max(0.6 * k, r * 0.45), 0, TAU)
                ctx.fill()
            elif esp == "amarilla":
                ctx.set_source_rgb(*tono((0.97, 0.82, 0.2)))
                ctx.arc(px, py, max(0.6 * k, r * 0.36), 0, TAU)
                ctx.fill()
            elif esp == "amapola":
                ctx.set_source_rgb(*tono((0.86, 0.13, 0.08)))
                ctx.save()
                ctx.translate(px, py)
                ctx.scale(1.0, 0.75)
                ctx.arc(0, 0, max(0.7 * k, r * 0.5), 0, TAU)
                ctx.restore()
                ctx.fill()
                if r >= 2.5 * k:
                    ctx.set_source_rgb(*tono((0.12, 0.08, 0.08)))
                    ctx.arc(px, py, r * 0.13, 0, TAU)
                    ctx.fill()
            elif esp == "jara":
                ctx.set_source_rgb(*tono((0.97, 0.96, 0.93)))
                rr = r * 1.25
                if rr >= 2.5 * k:
                    for i in range(5):
                        a = TAU * i / 5 + 0.3
                        ctx.new_sub_path()
                        ctx.arc(px + math.cos(a) * rr * 0.38, py + math.sin(a) * rr * 0.28, rr * 0.3, 0, TAU)
                    ctx.fill()
                    ctx.set_source_rgb(*tono((0.5, 0.08, 0.12)))  # la mancha granate de cada pétalo
                    for i in range(5):
                        a = TAU * i / 5 + 0.3
                        ctx.new_sub_path()
                        ctx.arc(px + math.cos(a) * rr * 0.22, py + math.sin(a) * rr * 0.16, rr * 0.07, 0, TAU)
                    ctx.fill()
                    ctx.set_source_rgb(*tono((0.95, 0.8, 0.2)))
                    ctx.arc(px, py, rr * 0.1, 0, TAU)
                else:
                    ctx.arc(px, py, max(0.7 * k, rr * 0.45), 0, TAU)
                ctx.fill()
            elif esp == "lavanda" and estilo.VIVA:
                ctx.save()
                ctx.translate(px, py)
                ctx.rotate(math.atan2(.55 * (px - x), yb - py))
                ctx.scale(max(.98 * k, r), max(1.15 * k, r))
                for i in range(7):
                    ctx.set_source_rgb(*tono((.46 + .048 * i, .31 + .044 * i, .65 + .042 * i)))
                    ctx.arc((.09 if i % 2 else -.09), -.24 * i, .255 - .016 * i, 0, TAU)
                    ctx.fill()
                ctx.restore()
            elif esp == "lavanda":
                ctx.set_source_rgb(*tono((0.55, 0.38, 0.78)))
                alto = max(1.5 * k, r * 1.6)
                ctx.set_line_width(max(0.7 * k, r * 0.5))
                ctx.move_to(px, py)
                ctx.line_to(px, py - alto)
                ctx.stroke()
                if r >= 2.5 * k:  # las brácteas de arriba (el cantueso)
                    ctx.set_source_rgb(*tono((0.7, 0.5, 0.88)))
                    ctx.arc(px - r * 0.15, py - alto - r * 0.2, r * 0.22, 0, TAU)
                    ctx.arc(px + r * 0.15, py - alto - r * 0.25, r * 0.2, 0, TAU)
                    ctx.fill()
            elif esp == "cardo":
                ctx.set_source_rgb(*tono((0.32, 0.38, 0.22)))  # la cabezuela espinosa
                ctx.arc(px, py + r * 0.15, max(0.6 * k, r * 0.35), 0, TAU)
                ctx.fill()
                ctx.set_source_rgb(*tono((0.66, 0.32, 0.6)))
                ctx.arc(px, py - r * 0.12, max(0.6 * k, r * 0.33), math.pi, TAU)
                ctx.fill()
            else:  # tardía (lila)
                ctx.set_source_rgb(*tono((0.78, 0.6, 0.85)))
                if r >= 2.2 * k:
                    for i in range(6):
                        a = TAU * i / 6
                        ctx.new_sub_path()
                        ctx.arc(px + math.cos(a) * r * 0.3, py - abs(math.sin(a)) * r * 0.35, r * 0.2, 0, TAU)
                    ctx.fill()
                else:
                    ctx.arc(px, py, max(0.6 * k, r * 0.4), 0, TAU)
                    ctx.fill()

    def _almendro(self, ctx, x, yb, alto, sem, doy):
        k = self.k
        rng = np.random.default_rng(sem)
        flor, hoja, col_hoja = estado_almendro(doy)
        puntas = []

        def rama(x0, y0, ang, largo, grosor, n):
            x1, y1 = x0 + math.cos(ang) * largo, y0 + math.sin(ang) * largo
            ctx.set_source_rgb(0.24, 0.18, 0.14)
            ctx.set_line_width(max(0.5 * k, grosor))
            ctx.move_to(x0, y0)
            ctx.curve_to(x0 + math.cos(ang + 0.2) * largo * 0.4, y0 + math.sin(ang + 0.2) * largo * 0.4,
                         x1 - math.cos(ang - 0.2) * largo * 0.3, y1 - math.sin(ang - 0.2) * largo * 0.3, x1, y1)
            ctx.stroke()
            if n == 0:
                puntas.append((x1, y1))
                return
            for _ in range(int(rng.integers(2, 4))):
                rama(x1, y1, ang + rng.normal(0, 0.5), largo * rng.uniform(0.55, 0.75), grosor * 0.62, n - 1)
            puntas.append((x1, y1))

        tronco = alto * 0.32
        ctx.set_source_rgb(0.22, 0.17, 0.13)
        ctx.set_line_width(max(1.0 * k, alto * 0.06))
        ctx.move_to(x, yb)
        ctx.curve_to(x - alto * 0.03, yb - tronco * 0.5, x + alto * 0.04, yb - tronco * 0.7, x, yb - tronco)
        ctx.stroke()
        for a0 in (-2.2, -1.75, -1.25, -0.85):  # la copa ancha y abierta del almendro
            rama(x, yb - tronco, a0 + rng.normal(0, 0.12), alto * 0.32, alto * 0.04, 3)
        for px, py in puntas:
            if hoja > 0.02:
                for _ in range(int((7 if estilo.VIVA else 4) * hoja) + 1):
                    ctx.set_source_rgba(*np.clip(col_hoja * rng.uniform(0.8, 1.15), 0, 1), 0.9)
                    if estilo.VIVA:
                        ctx.save()
                        ctx.translate(px + rng.normal(0, alto * .045), py + rng.normal(0, alto * .035))
                        ctx.rotate(rng.uniform(-1.3, 1.3))
                        ctx.scale(1.8, .87)
                        ctx.arc(0, 0, alto * rng.uniform(.014, .028), 0, TAU)
                        ctx.fill()
                        ctx.restore()
                        continue
                    ctx.arc(px + rng.normal(0, alto * 0.04), py + rng.normal(0, alto * 0.03), alto * rng.uniform(0.012, 0.022), 0, TAU)
                    ctx.fill()
            if flor > 0.02:
                for _ in range(int(7 * flor) + 1):
                    blanco = (0.98, 0.9, 0.93) if rng.random() < 0.6 else (0.97, 0.78, 0.85)
                    ctx.set_source_rgba(*blanco, 0.95)
                    ctx.arc(px + rng.normal(0, alto * 0.05), py + rng.normal(0, alto * 0.035), alto * rng.uniform(0.012, 0.02), 0, TAU)
                    ctx.fill()

    def _dibujar(self, doy):
        import cairo
        c, k = self.c, self.k
        W = int(c.W)
        cup = np.asarray(c.cupula, F32)
        y0 = int(max(0, float(cup.min()) - 90 * k))
        h = int(c.H) - y0
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, h)
        ctx = cairo.Context(surf)
        ctx.translate(0, -y0)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        for x, yb, alto, sem in self.almendros:
            self._almendro(ctx, x, yb, alto, sem, doy)
        for gr in self.grupos:
            ab = abundancia(gr["esp"], doy)
            if gr["umbral"] >= ab:
                continue
            s = float(np.clip((ab - gr["umbral"]) / 0.18, 0, 1))  # lo abierta (las que acaban de salir, en capullo)
            marchita = (1 - s) * 0.8 if pasando(gr["esp"], doy) else 0.0
            rng = np.random.default_rng(gr["sem"])
            tam = max(1.4 * k, 6.2 * k * gr["esc"] ** 0.8)
            self._flor(ctx, rng, gr["esp"], gr["x"], gr["y"], tam, s, marchita)
        surf.flush()
        d = np.ndarray((h, surf.get_stride() // 4, 4), np.uint8, surf.get_data())[:, :W]
        arr = d[..., [2, 1, 0, 3]].astype(F32) / 255  # cairo: BGRA premultiplicado
        filas = np.nonzero(arr[..., 3].max(axis=1) > 0)[0]
        cols = np.nonzero(arr[..., 3].max(axis=0) > 0)[0]
        if len(filas) == 0:
            return None
        arr = arr[filas[0]: filas[-1] + 1, cols[0]: cols[-1] + 1]
        return int(cols[0]), y0 + int(filas[0]), arr.astype(np.float16)

    def sprites(self, ta, luz, nieve_cm=0.0, doy=None):
        """ta: la hora (real o de prueba); luz: la luz de la escena (rgb, c.luz_dia); nieve_cm: la nieve en el suelo."""
        if doy is None:
            doy = dt.date.fromtimestamp(ta).timetuple().tm_yday
        f = 1.0 - float(np.clip((nieve_cm - 0.3) / 1.5, 0, 1))
        if f <= 0.01:
            return []
        tono = np.clip(np.asarray(luz, F32) * F32(1.15) + np.array((0.05, 0.06, 0.1), F32), 0, 1)
        clave = (doy, tuple(int(round(v * 50)) for v in tono))
        if self.tenido is None or self.tenido[0] != clave:  # (otro día u otra luz: en otro hilo, que no pare el dibujo)
            import cielofisico as cf
            lejos = self.tenido is not None and ((doy - self.tenido[0][0]) % 365 > 1 or max(
                abs(a - b) for a, b in zip(clave[1], self.tenido[0][1])) > 3)  # (un salto de hora o de día: ya mismo)
            cf.rehacer_aparte(self, lejos, lambda: self._tenir(clave, doy, tono.astype(np.float16)))
            if self.tenido is None:  # (al arrancar: sale en cuanto esté, sin parar lo demás: c9)
                return []
        return [cl.Sprite(x, y, arr, opacidad=f) for x, y, arr in self.tenido[1]]

    def _tenir(self, clave, doy, tono):
        """La flora de ese día con esa luz: trozos en 8 bits, solo donde hay flores (R4: era una imagen de lado a lado)."""
        if self.dibujo is None or self.dibujo[0] != doy:
            d = self._dibujar(doy)
            self.dibujo = (doy, [] if d is None else [(d[0] + x, d[1] + y, t_) for x, y, t_ in cl.piezas(d[2])])
        self.tenido = (clave, [(x, y, cl.en_8bits(np.concatenate([t_[..., :3] * tono, t_[..., 3:]], -1)))
                               for x, y, t_ in self.dibujo[1]])
