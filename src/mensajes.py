"""K6.2: dos de los tres mensajes que sustituyen a la espiral (el tercero, la frase grabada en la roca, va en los
fotogramas: generate.Grabado, y la capa enciende sus surcos: cielo.Cielo.grabado_luz).

- Constelacion: «Párate a mirar» escrito por las estrellas. Tras un buen rato contemplando (estrellas_tras_min, en
  [contemplacion] de ajustes.toml o en CONTEMPLACION), estrellas tenues se encienden una a una donde estaba la espiral y forman las letras (mayúsculas
  de palotes, como una constelación nueva), unidas por líneas finísimas. Se deshace (las estrellas se apagan en desorden)
  al volver a usar el ordenador.
- Escritura: «Todavía estás a tiempo» escrito por las luciérnagas. De noche, junto a la hoguera, como mucho una vez por
  contemplación y no siempre (luciernagas_prob, igual): se juntan, escriben la frase unos segundos y se
  dispersan.

Los textos, en MENSAJES (generate.py) o en la sección [mensajes] de ajustes.toml.
"""
import math

import cairo
import numpy as np

import filtros
import generate as g
from generate import F32, TAU, smoothstep, ss
from cielo import Sprite, rgba

# ─────────────────────────── las letras de la constelación ───────────────────────────
# Mayúsculas de palotes (de 0 a 1 de alto, y hacia abajo; el ancho, el primer número): cada trazo, una lista de
# vértices; cada vértice, una estrella. Las curvas, con pocos vértices (una constelación no tiene curvas).
LETRAS = {
    "A": (0.70, [[(0, 1), (0.35, 0), (0.7, 1)], [(0.15, 0.6), (0.55, 0.6)]]),
    "B": (0.60, [[(0, 1), (0, 0), (0.45, 0.05), (0.52, 0.25), (0.4, 0.46), (0, 0.48)], [(0.4, 0.46), (0.6, 0.7), (0.45, 0.95), (0, 1)]]),
    "C": (0.60, [[(0.6, 0.12), (0.3, 0), (0.05, 0.25), (0.05, 0.75), (0.3, 1), (0.6, 0.88)]]),
    "D": (0.65, [[(0, 0), (0, 1), (0.4, 0.95), (0.63, 0.5), (0.4, 0.05), (0, 0)]]),
    "E": (0.55, [[(0.55, 0), (0, 0), (0, 1), (0.55, 1)], [(0, 0.5), (0.42, 0.5)]]),
    "F": (0.50, [[(0.5, 0), (0, 0), (0, 1)], [(0, 0.5), (0.4, 0.5)]]),
    "G": (0.65, [[(0.6, 0.12), (0.3, 0), (0.05, 0.25), (0.05, 0.75), (0.3, 1), (0.63, 0.85), (0.63, 0.55), (0.38, 0.55)]]),
    "H": (0.60, [[(0, 0), (0, 1)], [(0.6, 0), (0.6, 1)], [(0, 0.5), (0.6, 0.5)]]),
    "I": (0.10, [[(0.05, 0), (0.05, 1)]]),
    "J": (0.45, [[(0.45, 0), (0.45, 0.8), (0.25, 1), (0, 0.85)]]),
    "K": (0.55, [[(0, 0), (0, 1)], [(0.55, 0), (0, 0.58)], [(0.18, 0.45), (0.55, 1)]]),
    "L": (0.50, [[(0, 0), (0, 1), (0.5, 1)]]),
    "M": (0.80, [[(0, 1), (0, 0), (0.4, 0.6), (0.8, 0), (0.8, 1)]]),
    "N": (0.62, [[(0, 1), (0, 0), (0.62, 1), (0.62, 0)]]),
    "O": (0.70, [[(0.35, 0), (0.06, 0.2), (0, 0.6), (0.2, 0.97), (0.5, 0.97), (0.7, 0.6), (0.64, 0.2), (0.35, 0)]]),
    "P": (0.55, [[(0, 1), (0, 0), (0.42, 0.04), (0.55, 0.25), (0.42, 0.46), (0, 0.5)]]),
    "Q": (0.75, [[(0.35, 0), (0.06, 0.2), (0, 0.6), (0.2, 0.97), (0.5, 0.97), (0.7, 0.6), (0.64, 0.2), (0.35, 0)],
                 [(0.45, 0.75), (0.75, 1.05)]]),
    "R": (0.58, [[(0, 1), (0, 0), (0.42, 0.04), (0.55, 0.25), (0.42, 0.46), (0, 0.5)], [(0.22, 0.5), (0.58, 1)]]),
    "S": (0.55, [[(0.55, 0.1), (0.28, 0), (0.03, 0.15), (0.08, 0.4), (0.48, 0.58), (0.55, 0.82), (0.3, 1), (0, 0.9)]]),
    "T": (0.60, [[(0, 0), (0.6, 0)], [(0.3, 0), (0.3, 1)]]),
    "U": (0.60, [[(0, 0), (0, 0.75), (0.2, 1), (0.42, 1), (0.6, 0.75), (0.6, 0)]]),
    "V": (0.65, [[(0, 0), (0.32, 1), (0.65, 0)]]),
    "W": (0.90, [[(0, 0), (0.22, 1), (0.45, 0.35), (0.68, 1), (0.9, 0)]]),
    "X": (0.60, [[(0, 0), (0.6, 1)], [(0.6, 0), (0, 1)]]),
    "Y": (0.60, [[(0, 0), (0.3, 0.5), (0.6, 0)], [(0.3, 0.5), (0.3, 1)]]),
    "Z": (0.60, [[(0, 0), (0.6, 0), (0, 1), (0.6, 1)]]),
    ".": (0.10, [[(0.05, 1)]]),
    ",": (0.12, [[(0.08, 0.92), (0.02, 1.1)]]),
    "!": (0.10, [[(0.05, 0), (0.05, 0.68)], [(0.05, 1)]]),
    "¡": (0.10, [[(0.05, 0)], [(0.05, 0.32), (0.05, 1)]]),
    "?": (0.50, [[(0.02, 0.15), (0.25, 0), (0.48, 0.15), (0.45, 0.38), (0.25, 0.52), (0.25, 0.7)], [(0.25, 1)]]),
    "¿": (0.50, [[(0.25, 0)], [(0.25, 0.3), (0.25, 0.48), (0.05, 0.62), (0.02, 0.85), (0.25, 1), (0.48, 0.85)]]),
}
ACENTOS = {"Á": "A", "É": "E", "Í": "I", "Ó": "O", "Ú": "U", "Ü": "U", "Ñ": "N"}
HUECO = 0.45  # el ancho de un espacio
ENTRE = 0.25  # entre letra y letra


def trazos(texto):
    """El texto (en mayúsculas de palotes) → lista de trazos [(x, y)…], en altos de letra, en el orden en que se lee."""
    out, x = [], 0.0
    for ch in texto.upper():
        if ch == " ":
            x += HUECO
            continue
        base = ACENTOS.get(ch, ch)
        if base not in LETRAS:  # (lo que no sabe escribir, lo salta)
            continue
        w, tr = LETRAS[base]
        out += [[(x + px, py) for px, py in t] for t in tr]
        c = x + w / 2
        if ch in "ÁÉÍÓÚ":
            out.append([(c - 0.06, -0.12), (c + 0.12, -0.3)])
        elif ch == "Ñ":
            out.append([(c - 0.3, -0.16), (c - 0.12, -0.26), (c + 0.08, -0.16), (c + 0.28, -0.26)])
        elif ch == "Ü":
            out += [[(c - 0.15, -0.18)], [(c + 0.15, -0.18)]]
        x += w + ENTRE
    return out, x - ENTRE


def ajuste(clave):
    """Un ajuste de la contemplación: el de [contemplacion] de ajustes.toml o, si no está, el de CONTEMPLACION."""
    try:
        import avisos
        return float(avisos.config().get("contemplacion", {}).get(clave, g.CONTEMPLACION[clave]))
    except (ValueError, TypeError):
        return float(g.CONTEMPLACION[clave])


def escala_en(c, x, y):
    """px de la escena por px de pantalla del monitor que ve (x, y): en la panorámica física, el externo amplía (lo
    escrito, con los píxeles de su monitor, para que se lea, como la espiral de antes); si no, 1."""
    import json
    from pathlib import Path
    npz = c.__dict__.get("_npz")
    try:
        d = json.loads((Path(npz).parent / "disposicion.json").read_text()) if npz else {}
    except (OSError, ValueError):
        return 1.0
    for rx, ry, z, w, h in d.get("rect", {}).values():
        if rx <= x < rx + w * z and ry <= y < ry + h * z:
            return float(z)
    return 1.0


class Constelacion:
    """«Párate a mirar» en las estrellas (ver el principio). sprite(t, nivel, desde, noche): desde = s contemplando (None
    si no); nivel, lo despierta que está (al dejar de contemplar baja en unos segundos: entonces se deshace)."""

    CENTRO = (0.80, 0.47)  # (fracción del encuadre de antes) más o menos donde estaba la espiral (generate.ESPIRAL_CENTRO)
    ALTO = 40  # px a 1080p, el alto de las letras
    CADA = 0.7  # s entre estrella y estrella
    ENCENDER = 1.6  # s que tarda cada una en encenderse
    LINEA = 2.5  # s que tarda una línea en dibujarse, cuando sus dos estrellas ya brillan

    def __init__(self, c, texto):
        self.c = c
        rng = np.random.default_rng([g.SEMILLA, 622])
        tr, ancho = trazos(texto)
        cx, cy = self.CENTRO or g.ESPIRAL_CENTRO
        cx, cy = c.en_x(cx), c.en_y(cy)
        self.k = k = c.k * escala_en(c, cx, cy)
        A = self.ALTO * k
        giro = math.radians(-4.0)  # algo torcida, y la línea de base con una curva suave: una constelación, no un rótulo
        estrellas, idx, segs = [], {}, []
        for t_ in tr:
            ids = []
            for px, py in t_:
                clave = (round(px, 3), round(py, 3))
                if clave not in idx:
                    u, v = (px - ancho / 2) * A, (py - 0.5) * A
                    v += 0.06 * A * math.cos(TAU * px / ancho * 0.9)
                    u, v = u + rng.normal(0, 0.035 * A), v + rng.normal(0, 0.035 * A)
                    x = cx + u * math.cos(giro) - v * math.sin(giro)
                    y = cy + u * math.sin(giro) + v * math.cos(giro)
                    idx[clave] = len(estrellas)
                    estrellas.append((x, y))
                ids.append(idx[clave])
            segs += [(a, b) for a, b in zip(ids, ids[1:]) if a != b]
        self.xy = np.array(estrellas, F32)
        n = len(estrellas)
        self.brillo = np.clip(rng.lognormal(-0.25, 0.35, n), 0.35, 1.4).astype(F32)  # unas más brillantes que otras
        self.color = np.array([(0.86, 0.9, 1.0), (1.0, 0.95, 0.86), (0.92, 0.95, 1.0)], F32)[rng.integers(0, 3, n)]
        self.apagar = rng.uniform(0, 1, n).astype(F32)  # el orden (al azar) en que se apagan al deshacerse
        self.segs = segs
        m = int(A * 0.6) + 6
        self.x0, self.y0 = int(self.xy[:, 0].min()) - m, int(self.xy[:, 1].min()) - m
        self.w = int(self.xy[:, 0].max()) + m - self.x0
        self.h = int(self.xy[:, 1].max()) + m - self.y0
        self._lineas()
        self._cache = (None, None)

    def _lineas(self):
        """Cada píxel de las líneas: de qué segmento es y cuánto lo cubre (para encenderlas por separado sin rehacerlas)."""
        k = self.k
        self.seg_id = np.full((self.h, self.w), -1, np.int32)
        self.seg_cob = np.zeros((self.h, self.w), F32)
        r_hueco = 2.2 * k  # las líneas no tocan las estrellas (como en las cartas del cielo)
        for i, (a, b) in enumerate(self.segs):
            (xa, ya), (xb, yb) = self.xy[a] - (self.x0, self.y0), self.xy[b] - (self.x0, self.y0)
            L = math.hypot(xb - xa, yb - ya)
            if L < 2 * r_hueco + 1:
                continue
            ux, uy = (xb - xa) / L, (yb - ya) / L
            surf = cairo.ImageSurface(cairo.FORMAT_A8, self.w, self.h)
            ctx = cairo.Context(surf)
            ctx.set_line_width(0.55 * k)
            ctx.move_to(xa + ux * r_hueco, ya + uy * r_hueco)
            ctx.line_to(xb - ux * r_hueco, yb - uy * r_hueco)
            ctx.stroke()
            surf.flush()
            cob = np.ndarray((self.h, surf.get_stride()), np.uint8, surf.get_data())[:, : self.w].astype(F32) / 255
            sel = cob > self.seg_cob
            self.seg_id[sel], self.seg_cob[sel] = i, cob[sel]

    def estado(self, desde):
        """(encendido de cada estrella 0–1, de cada línea 0–1) a los `desde` s de contemplar."""
        T0 = ajuste("estrellas_tras_min") * 60
        n = len(self.xy)
        t_i = T0 + np.arange(n, dtype=F32) * self.CADA
        e = np.clip((desde - t_i) / self.ENCENDER, 0, 1) if desde is not None else np.zeros(n, F32)
        e = e * e * (3 - 2 * e)
        a, b = np.array([s[0] for s in self.segs], int), np.array([s[1] for s in self.segs], int)
        t_l = np.maximum(t_i[a], t_i[b]) + self.ENCENDER if len(self.segs) else np.zeros(0, F32)
        l_ = np.clip((desde - t_l) / self.LINEA, 0, 1) if desde is not None else np.zeros(len(self.segs), F32)
        return e.astype(F32), l_.astype(F32)

    def sprite(self, nivel, desde, noche=1.0):
        self.animando = False  # (la capa sube los fps mientras se encienden o se deshacen)
        if noche < 0.02:
            self._ultimo = None
            return None
        if desde is not None:
            e, l_ = self.estado(desde)
            self._ultimo = (e, l_)
        else:  # dejó de contemplar: lo que había, deshaciéndose (cada estrella se apaga a su tiempo)
            if getattr(self, "_ultimo", None) is None:
                return None
            e, l_ = self._ultimo
            queda = np.clip((nivel - self.apagar * 0.75) / 0.25, 0, 1)
            e, l_ = e * queda, l_ * ss(0.6, 1.0, nivel)
            if nivel <= 0.001:
                self._ultimo = None
        if e.max() < 0.003:
            return None
        self.animando = bool(desde is None or ((e > 0) & (e < 1)).any() or ((l_ > 0) & (l_ < 1)).any())
        clave = (np.round(e * 24).astype(np.int8).tobytes(), np.round(l_ * 24).astype(np.int8).tobytes(), round(noche, 1))
        if self._cache[0] == clave:
            return self._cache[1]
        k = self.k
        capa = np.zeros((self.h, self.w, 3), F32)
        for i in np.nonzero(e > 0.003)[0]:  # las estrellas: un punto y un halo diminuto
            x, y = self.xy[i] - (self.x0, self.y0)
            b = float(e[i] * self.brillo[i])
            g.gauss(capa, x, y, 0.6 * k, 0.65 * b, self.color[i], corte=3)
            g.gauss(capa, x, y, 1.8 * k, 0.045 * b, self.color[i])
        if len(self.segs) and l_.max() > 0.003:  # las líneas, finísimas (como las de las constelaciones de siempre)
            a_l = np.where(self.seg_id >= 0, l_[np.maximum(self.seg_id, 0)], 0) * self.seg_cob
            capa += (a_l * g.CONTRASTE["constelaciones"] * 1.7)[..., None] * np.asarray(g.TINTA_CONSTELACIONES, F32)
        capa *= F32(noche)
        spr = Sprite(self.x0, self.y0, rgba(capa, np.zeros(capa.shape[:2], F32)))
        self._cache = (clave, spr)
        return spr


# ─────────────────────────── las luciérnagas que escriben ───────────────────────────


class Escritura:
    """«Todavía estás a tiempo» escrito por las luciérnagas junto a la hoguera (ver el principio). sprite(t, desde,
    sesion, noche): sesion = cuándo empezó esta contemplación (cada una decide si pasa y cuándo)."""

    FUENTE = "Noto Serif Light Italic"
    TAM = 25  # px a 1080p
    SEPARACION = 2.6  # px a 1080p entre luciérnaga y luciérnaga en las letras
    JUNTARSE, QUIETAS, DISPERSARSE = 7.0, 8.0, 8.0  # s
    DESPUES = (90, 540)  # s de contemplación entre los que puede pasar (si pasa)

    def __init__(self, c, texto):
        self.c, k = c, c.k
        # dónde: encima de la hoguera, algo hacia la hamaca
        self.cx, self.cy = c.fx + 5 * k, c.fy - 135 * k
        self.objetivos = self._puntos(texto)
        n = len(self.objetivos)
        rng = np.random.default_rng([g.SEMILLA, 623])
        # de dónde salen: de la hierba y los arbustos del campamento, alrededor (como las de siempre)
        ang = rng.uniform(0, TAU, n)
        rad = rng.uniform(120, 330, n) * k
        self.origen = np.stack([self.cx + np.cos(ang) * rad * 1.3, self.cy + 60 * k + np.abs(np.sin(ang)) * rad * 0.45], -1).astype(F32)
        self.retraso = rng.uniform(0, 2.2, n).astype(F32)  # no llegan todas a la vez
        self.curva = rng.normal(0, 45, (n, 2)).astype(F32) * k  # cada una, su camino (curvo)
        self.fase = rng.uniform(0, TAU, (n, 3)).astype(F32)
        self.freq = rng.uniform(0.6, 1.4, (n, 2)).astype(F32)
        self.huida = np.stack([rng.normal(0, 1, n), -np.abs(rng.normal(0.6, 0.6, n))], -1).astype(F32) * 70 * k
        self.brillo = rng.uniform(0.75, 1.0, n).astype(F32)
        self.sesion = None  # (inicio de la contemplación, cuándo pasa (s) o None)
        self.prueba = None  # s dentro de la escritura, para verla sin esperar (pruebas/foto.py --luciernagas)
        pad = 120 * k
        todos = np.concatenate([self.objetivos, self.origen])
        self.x0, self.y0 = int(todos[:, 0].min() - pad), int(todos[:, 1].min() - pad)
        self.w, self.h = int(todos[:, 0].max() + pad) - self.x0, int(todos[:, 1].max() + pad) - self.y0

    def _puntos(self, texto):
        """Los sitios de las luciérnagas en las letras: el texto pintado y muestreado a SEPARACION px (sobre el trazo)."""
        import gi
        gi.require_version("Pango", "1.0")
        gi.require_version("PangoCairo", "1.0")
        from gi.repository import Pango, PangoCairo
        k = self.c.k
        surf = cairo.ImageSurface(cairo.FORMAT_A8, 8, 8)
        lay = PangoCairo.create_layout(cairo.Context(surf))
        lay.set_font_description(Pango.FontDescription.from_string(f"{self.FUENTE} {self.TAM * k:.1f}px"))
        lay.set_text(texto, -1)
        _, log = lay.get_pixel_extents()
        w, h = log.width + 8, log.height + 8
        surf = cairo.ImageSurface(cairo.FORMAT_A8, w, h)
        ctx = cairo.Context(surf)
        ctx.move_to(4, 4)
        lay = PangoCairo.create_layout(ctx)
        lay.set_font_description(Pango.FontDescription.from_string(f"{self.FUENTE} {self.TAM * k:.1f}px"))
        lay.set_text(texto, -1)
        PangoCairo.show_layout(ctx, lay)
        surf.flush()
        m = np.ndarray((h, surf.get_stride()), np.uint8, surf.get_data())[:, :w].astype(F32) / 255
        # muestreo con separación mínima (de arriba abajo y de izquierda a derecha, por celdas)
        s = self.SEPARACION * k
        ys, xs = np.nonzero(m > 0.45)
        rng = np.random.default_rng([g.SEMILLA, 624])
        orden = rng.permutation(len(xs))
        celda = {}
        pts = []
        for i in orden:
            x, y = float(xs[i]) + 0.5, float(ys[i]) + 0.5
            cx_, cy_ = int(x // s), int(y // s)
            if any(math.hypot(x - px, y - py) < s for dx in (-1, 0, 1) for dy in (-1, 0, 1)
                   for px, py in celda.get((cx_ + dx, cy_ + dy), ())):
                continue
            celda.setdefault((cx_, cy_), []).append((x, y))
            pts.append((x, y))
        p = np.array(pts, F32)
        p[:, 0] += self.cx - w / 2
        p[:, 1] += self.cy - h / 2
        return p

    def momento(self, inicio):
        """¿Pasa en esta contemplación y cuándo? (lo decide una vez por contemplación, con su propia semilla)."""
        if self.sesion is None or self.sesion[0] != inicio:
            rng = np.random.default_rng([g.SEMILLA, 625, int(inicio)])
            pasa = rng.random() < ajuste("luciernagas_prob")
            self.sesion = (inicio, float(rng.uniform(*self.DESPUES)) if pasa else None, None)
        return self.sesion[1]

    def duracion(self):
        return self.JUNTARSE + self.QUIETAS + self.DISPERSARSE + 2.5

    def en_curso(self, t, desde, inicio, noche):
        """s dentro de la escritura (o None). Solo de noche: si cuando toca no es de noche, esa vez no pasa."""
        if self.prueba is not None:
            return self.prueba
        if desde is None or inicio is None:
            return None
        cuando = self.momento(inicio)
        if cuando is None:
            return None
        e = desde - cuando
        if not 0 <= e < self.duracion():
            return None
        if self.sesion[2] is None:  # (al empezar, se mira si es de noche; si no, esta vez no pasa)
            self.sesion = (*self.sesion[:2], noche > 0.85)
        return e if self.sesion[2] else None

    def posiciones(self, t, e):
        """(xy de cada luciérnaga, brillo de cada una) a los e s de la escritura."""
        J, Q, D = self.JUNTARSE, self.QUIETAS, self.DISPERSARSE
        n = len(self.objetivos)
        # ida: de su sitio a su letra, por un camino curvo, cada una con su retraso
        u = np.clip((e - self.retraso) / (J - 2.2), 0, 1)
        u = u * u * (3 - 2 * u)
        curva = np.sin(np.pi * u)[:, None] * self.curva
        p = self.origen + (self.objetivos - self.origen) * u[:, None] + curva
        # en la letra: casi quietas (un temblor de nada); al volar, su vaivén de siempre
        amp = (1 - u) * 6 * self.c.k + 0.35 * self.c.k
        p = p + amp[:, None] * np.sin(TAU * self.freq * t + self.fase[:, :2])
        # vuelta: se dispersan (cada una por su lado, hacia arriba y afuera)
        d = np.clip((e - J - Q - self.retraso * 0.5) / D, 0, 1)
        p = p + self.huida * (d * d)[:, None] + self.curva * 0.6 * np.sin(np.pi * d)[:, None]
        # brillo: parpadean al volar; en las letras, encendidas (para que se lea), con un pulso suave
        parpadeo = smoothstep(0.35, 0.85, 0.5 + 0.5 * np.sin(TAU * 0.4 * self.freq[:, 0] * t + self.fase[:, 2]))
        quieta = u * (1 - smoothstep(0.0, 0.35, d))
        b = self.brillo * (quieta * (0.85 + 0.15 * np.sin(TAU * 0.3 * t + self.fase[:, 2])) + (1 - quieta) * parpadeo)
        b = b * ss(0.0, 1.2, e) * (1 - ss(J + Q + D - 1.0, J + Q + D + 2.5, e))
        return p, b.astype(F32)

    def sprite(self, t, desde, inicio, noche):
        e = self.en_curso(t, desde, inicio, noche)
        self.animando = e is not None
        if e is None:
            return None
        p, b = self.posiciones(t, e)
        q = 2  # a media resolución el halo; la luz de cada una, a la entera
        x, y = p[:, 0] - self.x0, p[:, 1] - self.y0
        ok = (x >= 0) & (x < self.w - 1) & (y >= 0) & (y < self.h - 1) & (b > 0.01)
        x, y, b = x[ok], y[ok], b[ok]
        if not len(x):
            return None
        # (R5) solo lo que ocupan ahora, con el margen del desenfoque (4 sigmas) y en múltiplos de q (la rejilla del halo)
        m = int(4 * 2.6 * self.c.k) + 4 * q
        xa, ya = max(0, int(x.min()) - m) // q * q, max(0, int(y.min()) - m) // q * q
        w, h = min(self.w, int(x.max()) + m + 2) - xa, min(self.h, int(y.max()) + m + 2) - ya
        x, y = x - xa, y - ya
        capa = np.zeros((h, w), F32)
        ix, iy = x.astype(int), y.astype(int)
        fx, fy = x - ix, y - iy
        for dx, dy, w_ in ((0, 0, (1 - fx) * (1 - fy)), (1, 0, fx * (1 - fy)), (0, 1, (1 - fx) * fy), (1, 1, fx * fy)):
            np.add.at(capa, (iy + dy, ix + dx), b * w_)
        nucleo = filtros.gaussian_filter(capa, 0.6 * self.c.k)
        halo = filtros.gaussian_filter(capa[::q, ::q] * q * q, 2.6 * self.c.k / q)
        halo = np.repeat(np.repeat(halo, q, 0), q, 1)[:h, :w]
        L = (nucleo * 2.2 + halo * 0.25)[..., None] * np.asarray(g.LUCIERNAGA, F32) * F32(noche)
        return Sprite(self.x0 + xa, self.y0 + ya, rgba(np.minimum(L, 1.5).astype(F32), np.zeros(L.shape[:2], F32)))
