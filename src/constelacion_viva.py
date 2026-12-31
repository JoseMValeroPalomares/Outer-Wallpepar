"""K6.5: constelaciones que se dibujan solas, como al pararse a mirar el cielo volviendo a casa (al estilo de las apps
de astronomía). Todo en la capa en vivo; con las estrellas reales (estrellas_reales.py): con unos fotogramas de antes,
que traen las inventadas, no.

- Cuándo: cada cierto rato ([constelaciones] cada_min; contemplando, contemplando_min), solo con el cielo oscuro (el Sol
  por debajo de sol_max y la Luna sin apagar las estrellas que la forman) y donde no hay nubes reales delante.
- Cuáles: las que de verdad se ven ahora desde Jaén: sobre el horizonte, en la pantalla, sin la loma, los árboles o la
  montaña delante y sin deformar por la proyección (cerca del cénit). Mejor las más reconocibles y las altas; de vez en
  cuando, un asterismo (el Carro, el Triángulo de verano…). Nunca la misma dos veces seguidas ni una de hace poco
  (reciente_min; constelaciones.json del estado).
- Cómo (Dibujo): sus estrellas se encienden una a una, las líneas se trazan de estrella en estrella, se queda unos
  segundos con su nombre (y los de sus estrellas principales, más tenues) y se desvanece; quedan las líneas tenues de
  siempre (K6.3c). Va con los eventos del cielo: debajo de las nubes (la tapan como a las estrellas) y lo que tapa el
  cielo, la tapa.
- Coherencia: nunca con otro evento grande del cielo (es «grande»: tampoco empieza otro mientras se dibuja) ni con
  «Párate a mirar» en las estrellas (K6.2, que tiene prioridad en la contemplación).

Datos (sin red): las figuras son las de K6.3c (constelaciones_reales.py, propias, por la designación de Bayer del
catálogo de Yale) con la Osa Mayor entera; los asterismos y los nombres en español (de las constelaciones y los
nombres tradicionales de las estrellas), escritos aquí (recursos/estrellas/LEEME.md).
"""
import json
import math
import time

import cairo
import numpy as np

import constelaciones_reales as cr
import generate as g
from cielo import Evento, Sprite, rgba
from generate import F32, ss

# ─────────────────────────── datos ───────────────────────────

# lo que se dibuja: las figuras tenues de siempre y, la Osa Mayor, entera (las tenues solo tienen el Carro)
FIGURAS = dict(cr.FIGURAS)
FIGURAS["Osa Mayor"] = cr.FIGURAS["Osa Mayor"] + [
    ["Alp UMa", "Omi UMa", "Ups UMa", "Bet UMa"],  # la cabeza
    ["Ups UMa", "The UMa", "Iot UMa"], ["The UMa", "Kap UMa"],  # la pata de delante
    ["Gam UMa", "Chi UMa", "Psi UMa", "Mu UMa"], ["Psi UMa", "Lam UMa"], ["Chi UMa", "Nu UMa", "Xi UMa"],  # las de atrás
]
ASTERISMOS = {
    "El Carro": cr.FIGURAS["Osa Mayor"],
    "Triángulo de verano": [["Alp Lyr", "Alp Cyg", "Alp Aql", "Alp Lyr"]],
    "Hexágono de invierno": [["Alp CMa", "Bet Ori", "Alp Tau", "Alp Aur", "Bet Gem", "Alp CMi", "Alp CMa"]],
    "Triángulo de invierno": [["Alp Ori", "Alp CMa", "Alp CMi", "Alp Ori"]],
    "Cuadrado de Pegaso": [["Alp Peg", "Bet Peg", "Alp And", "Gam Peg", "Alp Peg"]],
}
# lo reconocible que es cada una (las que no están: 1): pesa al elegir
FAMA = {"Orión": 3.0, "Osa Mayor": 3.0, "Casiopea": 3.0, "Escorpio": 3.0, "Cisne": 2.5, "Leo": 2.5, "Tauro": 2.2,
        "Géminis": 2.2, "Sagitario": 2.2, "Lira": 2.0, "Águila": 2.0, "Pegaso": 2.0, "Can Mayor": 2.0, "Boyero": 1.6,
        "Perseo": 1.6, "Auriga": 1.6, "Andrómeda": 1.5, "Osa Menor": 1.6, "Corona Boreal": 1.5, "Hércules": 1.3,
        "Cefeo": 1.2, "Delfín": 1.2, "El Carro": 2.4, "Triángulo de verano": 2.0, "Hexágono de invierno": 2.0,
        "Triángulo de invierno": 1.6, "Cuadrado de Pegaso": 1.6}
ASTERISMO_PESO = 0.45  # los asterismos, «de vez en cuando»: su peso, por esto
# los nombres tradicionales (en su forma española cuando la hay) de las estrellas principales de las figuras
NOMBRES_ESTRELLAS = {
    "Alp Ori": "Betelgeuse", "Bet Ori": "Rigel", "Gam Ori": "Bellatrix", "Kap Ori": "Saiph", "Zet Ori": "Alnitak",
    "Eps Ori": "Alnilam", "Del Ori": "Mintaka", "Alp CMa": "Sirio", "Bet CMa": "Mirzam", "Eps CMa": "Adhara",
    "Del CMa": "Wezen", "Alp CMi": "Proción", "Alp Gem": "Cástor", "Bet Gem": "Pólux", "Gam Gem": "Alhena",
    "Alp Aur": "Capella", "Bet Aur": "Menkalinan", "Alp Tau": "Aldebarán", "Bet Tau": "Elnath", "Alp Lyr": "Vega",
    "Alp Cyg": "Deneb", "Gam Cyg": "Sadr", "Bet1 Cyg": "Albireo", "Alp Aql": "Altair", "Alp Boo": "Arturo",
    "Alp Sco": "Antares", "Lam Sco": "Shaula", "Alp Leo": "Régulo", "Bet Leo": "Denébola", "Gam1 Leo": "Algieba",
    "Alp Vir": "Espiga", "Alp UMa": "Dubhe", "Bet UMa": "Merak", "Eta UMa": "Alkaid", "Zet UMa": "Mizar",
    "Eps UMa": "Alioth", "Alp UMi": "Polaris", "Bet UMi": "Kochab", "Alp Per": "Mirfak", "Bet Per": "Algol",
    "Alp And": "Alpheratz", "Bet And": "Mirach", "Gam1 And": "Almach", "Alp Peg": "Markab", "Bet Peg": "Scheat",
    "Eps Peg": "Enif", "Alp Cas": "Schedar", "Bet Cas": "Caph", "Alp Cep": "Alderamin", "Alp Oph": "Rasalhague",
    "Alp CrB": "Alphecca", "Alp Ari": "Hamal", "Gam Dra": "Eltanin", "Alp Lep": "Arneb", "Sig Sgr": "Nunki",
    "Eps Sgr": "Kaus Australis", "Alp2 Lib": "Zubenelgenubi", "Bet Lib": "Zubeneschamali", "Gam Crv": "Gienah",
}
NOMBRES_MAG = 2.7  # solo las más brillantes que esta llevan su nombre
NOMBRES_MAX = 4  # y como mucho tantas por figura

AJUSTES = dict(  # [constelaciones] de ajustes.toml o el menú (ajustes.json) por encima
    activa=True,  # que se dibujen solas
    nombres=True,  # el nombre de la constelación
    nombres_estrellas=True,  # los de sus estrellas principales, más tenues
    cada_min=(3.0, 6.0),  # cada cuánto, al azar entre estos minutos
    contemplando_min=(1.5, 3.0),  # al contemplar, más a menudo
    reciente_min=45.0,  # una que haya salido hace menos de esto, no (si queda otra)
    sol_max=-12.0,  # el Sol, por debajo de esto (°)
    magnitud=3.6,  # la Luna, el crepúsculo o la ciudad no dejan ver las de esta magnitud: no (la figura no se vería)
    nubes_max=0.35,  # lo que pueden tapar las nubes reales, de media, por sus estrellas y líneas
)
ALT_MIN = 5.0  # (°) cada estrella de la figura, al menos así de alta (con menos, se la come la calima)
ALT_MEDIA = 11.0  # y la figura, de media
MARGEN = 24  # px (a 1080p) a los bordes de la pantalla
EN_MONITOR = 0.8  # parte de la figura (estrellas y medio de cada línea) que cae en algún monitor, como poco

# el dibujo
CADA = 0.42  # s entre estrella y estrella al encenderse
ENCENDER = 1.3  # s que tarda cada una
PASO_LINEA = 0.55  # s entre línea y línea
LINEA = 0.95  # s que tarda cada línea en trazarse
MANTENER = 9.0  # s con la figura completa y su nombre
APAGAR = 4.5  # s del fundido
COLOR_LINEA = (0.62, 0.76, 1.0)
LUZ_LINEA = 0.30  # (las tenues de siempre: CONTRASTE["constelaciones"], ~0,045)
COLOR_NOMBRE = (0.74, 0.84, 1.0)
LUZ_NOMBRE = 0.62
LUZ_NOMBRE_ESTRELLA = 0.36
FUENTE = "Noto Sans Light"
TAM_NOMBRE, TAM_ESTRELLA = 15.0, 10.5  # px a 1080p


def ajuste(clave):
    try:
        import avisos
        v = avisos.config().get("constelaciones", {}).get(clave, AJUSTES[clave])
    except Exception:  # noqa: BLE001 (sin configuración legible, lo de aquí)
        return AJUSTES[clave]
    if isinstance(AJUSTES[clave], tuple):
        try:
            a, b = (float(x) for x in v)
            return (min(a, b), max(a, b))
        except (TypeError, ValueError):
            return AJUSTES[clave]
    if isinstance(AJUSTES[clave], bool):
        return bool(v)
    try:
        return float(v)
    except (TypeError, ValueError):
        return AJUSTES[clave]


class Figura:
    """Una constelación o un asterismo: sus estrellas (índices del catálogo, en el orden en que se encienden) y sus
    líneas (pares de posiciones en esa lista, en el orden en que se trazan: cadena a cadena)."""

    def __init__(self, nombre, cadenas, indice, asterismo=False):
        self.nombre, self.asterismo = nombre, asterismo
        self.estrellas, self.segs, self.faltan = [], [], []
        pos = {}
        for cad in cadenas:
            ids = []
            for b in cad:
                if b not in indice:
                    self.faltan.append(b)
                    ids.append(None)
                    continue
                if b not in pos:
                    pos[b] = len(self.estrellas)
                    self.estrellas.append(indice[b])
                ids.append(pos[b])
            self.segs += [(a, b) for a, b in zip(ids, ids[1:]) if a is not None and b is not None and a != b]
        self.bayer = {v: k for k, v in pos.items()}  # posición → designación
        self.fama = FAMA.get(nombre, 1.0) * (ASTERISMO_PESO if asterismo else 1.0)


def figuras(bayer):
    """Todas las figuras con el catálogo (bayer: el array de designaciones)."""
    indice = {}
    for i, b in enumerate(bayer):
        if b and b not in indice:
            indice[b] = i
    out = {n: Figura(n, cad, indice) for n, cad in FIGURAS.items()}
    out.update({n: Figura(n, cad, indice, True) for n, cad in ASTERISMOS.items()})
    return {n: f for n, f in out.items() if len(f.estrellas) >= 2 and f.segs}


class Cielo:
    """Dónde está cada figura ahora y si se ve (con el objeto de las estrellas reales: sus posiciones a la fecha)."""

    def __init__(self, c, er_obj):
        import estrellas_reales as er
        self.c, self.er, self.k = c, er_obj, c.k
        self.fig = figuras(er.catalogo()["bayer"])
        self._grados = {}

    def grados(self, f):
        """Lo que mide en el cielo cada línea (°)."""
        if f.nombre not in self._grados:
            import celeste
            ix = np.array(f.estrellas)
            a, b = np.array([s[0] for s in f.segs]), np.array([s[1] for s in f.segs])
            ra, de = self.er.ra[ix], self.er.dec[ix]
            self._grados[f.nombre] = np.asarray(celeste.separacion(ra[a], de[a], ra[b], de[b]), F32)
        return self._grados[f.nombre]

    def posiciones(self, f, t):
        """(x, y, altura) de sus estrellas a la hora del cielo t."""
        import estrellas_reales as er
        ix = np.array(f.estrellas)
        alt, az = er.altaz(self.er.ra[ix], self.er.dec[ix], self.er.lat, self.er.lon, t)
        x, y = er.a_pantalla(self.c, alt, az)
        return np.asarray(x, F32), np.asarray(y, F32), np.asarray(alt, F32)

    def se_ve(self, f, t):
        """None si no se ve; si se ve, (x, y, altura media). Sobre el horizonte, en la pantalla, sin nada delante que
        tape el cielo y sin deformar."""
        from escena import ALT_TECHO, en_monitor, proyeccion
        c, k = self.c, self.k
        x, y, alt = self.posiciones(f, t)
        if alt.min() < ALT_MIN or alt.mean() < ALT_MEDIA:
            return None
        m = MARGEN * k
        if x.min() < m or x.max() > c.W - m or y.min() < m or y.max() > c.H - m:
            return None
        if np.ptp(x) > c.W * 0.6:  # (por detrás: la que cruza de un borde al otro)
            return None
        xi, yi = np.clip(x.astype(int), 0, c.W - 1), np.clip(y.astype(int), 0, c.H - 1)
        if (np.asarray(c.visible[yi, xi], F32) < 0.6).any():
            return None
        az0, gx, gy, techo = proyeccion(c)  # (como las tenues: la que sale el doble de larga de lo que mide, no)
        px_grado = max(1 / gx, (float(np.mean(c.perfil)) - techo) / ALT_TECHO if not gy else 1 / gy)
        a, b = np.array([s[0] for s in f.segs]), np.array([s[1] for s in f.segs])
        # en la panorámica, que se vea en los monitores (2026-12-14: Tauro se dibujaba encima del portátil, donde no hay pantalla)
        if en_monitor(c, np.concatenate([x, (x[a] + x[b]) / 2]), np.concatenate([y, (y[a] + y[b]) / 2])).mean() < EN_MONITOR:
            return None
        largo = np.hypot(x[a] - x[b], y[a] - y[b])
        if (largo > 2.0 * self.grados(f) * px_grado + 6 * k).any():
            return None
        return x, y, float(alt.mean())

    def nubes(self, x, y, f):
        """Lo que tapan las nubes reales, de media, por sus estrellas y el medio de sus líneas (0 … 1)."""
        tapa = getattr(self.c, "nubes_tapa", None)
        if tapa is None:
            return 0.0
        a, b = np.array([s[0] for s in f.segs]), np.array([s[1] for s in f.segs])
        px = np.concatenate([x, (x[a] + x[b]) / 2])
        py = np.concatenate([y, (y[a] + y[b]) / 2])
        try:
            return float(np.mean(tapa(px, py)))
        except Exception:  # noqa: BLE001 (las nubes, nunca tumban esto)
            return 0.0

    def visibles(self, t, nubes=False):
        """[(nombre, altura media, tapado por nubes)] de las que se ven ahora (las constelaciones y los asterismos), de
        la más alta a la más baja."""
        out = []
        for f in self.fig.values():
            v = self.se_ve(f, t)
            if v is None:
                continue
            out.append((f.nombre, v[2], self.nubes(v[0], v[1], f) if nubes else 0.0))
        return sorted(out, key=lambda r: -r[1])


# ─────────────────────────── el dibujo ───────────────────────────


def mascara_texto(texto, tam):
    """El texto en una máscara (A8 → float), con su caja."""
    import gi
    gi.require_version("Pango", "1.0")
    gi.require_version("PangoCairo", "1.0")
    from gi.repository import Pango, PangoCairo
    fd = Pango.FontDescription.from_string(f"{FUENTE} {tam:.1f}px")
    surf = cairo.ImageSurface(cairo.FORMAT_A8, 8, 8)
    lay = PangoCairo.create_layout(cairo.Context(surf))
    lay.set_font_description(fd)
    lay.set_text(texto, -1)
    _, log = lay.get_pixel_extents()
    w, h = log.width + 4, log.height + 4
    surf = cairo.ImageSurface(cairo.FORMAT_A8, w, h)
    ctx = cairo.Context(surf)
    ctx.move_to(2, 2)
    lay = PangoCairo.create_layout(ctx)
    lay.set_font_description(fd)
    lay.set_text(texto, -1)
    PangoCairo.show_layout(ctx, lay)
    surf.flush()
    return np.ndarray((h, surf.get_stride()), np.uint8, surf.get_data())[:, :w].astype(F32) / 255


class Dibujo(Evento):
    """Una figura que se dibuja (ver el principio). Sus estrellas, en el orden de sus cadenas; las líneas, igual."""
    nombre = "constelacion"
    fps = 20

    def __init__(self, c, rng, t0, figura=None):
        super().__init__(c, rng, t0)
        self.nocturno = 1.0  # de día no sale sola; lanzada a mano, la capa lo pone a 0 (se ve)
        self.ok = False
        cv = getattr(c, "constelaciones_vivas", None)
        if cv is None or cv.cielo is None:
            self.dur = 0.0
            return
        self.cv, self.cielo_ = cv, cv.cielo
        t_c = getattr(c, "t_cielo", t0)
        if figura is None:  # (sin elegir: una de las que se ven, como si saliera sola, aunque haya nubes)
            figura = cv.elegir(t_c, rng, nubes=False)
        f = self.cielo_.fig.get(figura) if figura else None
        if f is None:
            self.dur = 0.0
            return
        self.f, self.ok = f, True
        self.n, self.m = len(f.estrellas), len(f.segs)
        self.t_lineas = self.n * CADA + 0.5
        orden = {}
        for j, (a, b) in enumerate(f.segs):  # cada línea, cuando su primera estrella ya brilla (cadena a cadena)
            orden[j] = self.t_lineas + j * PASO_LINEA
        self.t_seg = np.array([orden[j] for j in range(self.m)], F32)
        self.t_nombre = float(self.t_seg[-1]) + LINEA + 0.2 if self.m else self.t_lineas
        self.t_apagar = self.t_nombre + MANTENER
        self.dur = self.t_apagar + APAGAR
        er_ = self.cielo_.er
        ix = np.array(f.estrellas)
        self.mag = er_.mag[ix]
        self.col = np.clip(er_.col[ix] * 0.55 + np.array(COLOR_LINEA, F32) * 0.45, 0, 1).astype(F32)
        x, y, _ = self.cielo_.posiciones(f, t_c)
        self.forma = (x.copy(), y.copy())  # la figura en la pantalla al empezar (en medio minuto, el cielo gira ~2 px)
        self.t_c0 = t_c
        self._fijas, self._lineas = {}, {}  # lo que ya no cambia, a fuerza 1: {estrella o nombre: sprite}, {línea: sprite}
        self._textos = None
        self.describir_txt = f.nombre

    def describir(self):
        return f"constelación: {self.describir_txt}" if self.ok else "constelación: ninguna a la vista"

    def fase(self, e):
        """(estrellas 0–1, líneas 0–1, nombre 0–1, lo que queda 0–1) a los e s."""
        ti = np.arange(self.n, dtype=F32) * CADA
        est = np.clip((e - ti) / ENCENDER, 0, 1)
        est = est * est * (3 - 2 * est)
        lin = np.clip((e - self.t_seg) / LINEA, 0, 1)
        lin = 1 - (1 - lin) ** 2  # (el trazo, deprisa al principio y frenando al llegar)
        nom = ss(self.t_nombre, self.t_nombre + 1.6, e)
        queda = 1 - ss(self.t_apagar, self.dur, e)
        return est.astype(F32), lin.astype(F32), float(nom), float(queda)

    def sprites(self, t):
        if not self.ok:
            return []
        e = t - self.t0
        if not 0 <= e <= self.dur:
            return []
        est, lin, nom, queda = self.fase(e)
        animando = e < self.t_nombre + 1.6 or e > self.t_apagar
        self.fps = 20 if animando else 4
        # dónde está ahora (el cielo gira): la figura se dibuja una vez y se desliza con él
        x, y, _ = self.cielo_.posiciones(self.f, getattr(self.c, "t_cielo", self.t_c0 + e))
        dx, dy = float(np.mean(x - self.forma[0])), float(np.mean(y - self.forma[1]))
        return [Sprite(s_.x + dx, s_.y + dy, s_.arr, opacidad=min(1.0, f)) for s_, f in self._piezas(est, lin, nom, queda)
                if s_ is not None and f > 0.002]

    def _textos_(self):
        """Las máscaras del nombre y de las de sus estrellas (una vez)."""
        if self._textos is None:
            k = self.c.k
            nom = mascara_texto(self.f.nombre, TAM_NOMBRE * k)
            est = []
            cand = [(float(self.mag[i]), i) for i in range(self.n)
                    if NOMBRES_ESTRELLAS.get(self.f.bayer[i]) and self.mag[i] < NOMBRES_MAG]
            for _, i in sorted(cand)[:NOMBRES_MAX]:
                est.append((i, mascara_texto(NOMBRES_ESTRELLAS[self.f.bayer[i]], TAM_ESTRELLA * k)))
            self._textos = (nom, est)
        return self._textos

    def _sitio_nombre(self, x, y, w, h):
        """Dónde va el nombre: debajo de la figura, centrado; si allí hay loma (o se sale), encima."""
        c, k = self.c, self.c.k
        cx = float(np.clip((x.min() + x.max()) / 2 - w / 2, 4, c.W - w - 4))
        yb = float(y.max()) + 14 * k
        xi = np.clip(np.arange(int(cx), int(cx + w)), 0, c.W - 1)
        if yb + h > float(np.min(np.asarray(c.perfil, F32)[xi])) - 6 * k or yb + h > c.H - 4:
            yb = float(y.min()) - 14 * k - h
        return cx, yb

    def _piezas(self, est, lin, nom, queda):
        """[(sprite, fuerza)]: cada estrella, cada línea y cada nombre, en su trocito, que se pinta una vez a fuerza 1 (al
        encenderse y al apagarse solo cambia la opacidad). En cada fotograma se pinta nada más que la línea que se está
        trazando y su punta. Todo se suma al cielo: es la misma imagen que pintar la figura entera (d7)."""
        k, f = self.c.k, self._fijas
        x, y = self.forma
        out = []
        for i in np.nonzero(est > 0.003)[0]:  # las estrellas: un halo suave que crece y el núcleo, algo más vivo
            if i not in f:
                b = float(np.clip(1.25 - 0.18 * self.mag[i], 0.45, 1.2))
                f[i] = self._luz(x[i], y[i], ((4.6 * k, 0.12 * b, 3.5), (1.2 * k, 0.45 * b, 3)), self.col[i])
            out.append((f[i], float(est[i]) * queda))
        # las líneas: con un hueco junto a cada estrella (como en las cartas); la que se está trazando, con su punta
        hueco = 5.5 * k
        for j, (a, b) in enumerate(self.f.segs):
            p = float(lin[j])
            if p <= 0.003:
                continue
            hecha = self._lineas.get(j)
            if hecha is not None:
                out.append((hecha, queda))
                continue
            d = math.hypot(x[b] - x[a], y[b] - y[a])
            if d < 2 * hueco + 2:
                continue
            ux, uy = (x[b] - x[a]) / d, (y[b] - y[a]) / d
            largo = hueco + (d - 2 * hueco) * p
            fin = (x[a] + ux * largo, y[a] + uy * largo)
            linea = self._trazo((x[a] + ux * hueco, y[a] + uy * hueco), fin)
            out.append((linea, queda))
            if p < 0.999:  # la punta del trazo, un poco más viva
                out.append((self._luz(*fin, ((1.6 * k, 0.22 * (0.4 + 0.6 * (1 - p)), 3.5),), COLOR_LINEA), queda))
            elif p >= 1.0:
                self._lineas[j] = linea
        if nom > 0.003 and (ajuste("nombres") or ajuste("nombres_estrellas")):  # el nombre y los de sus estrellas
            nom_m, est_m = self._textos_()
            if ajuste("nombres"):
                if "nombre" not in f:
                    hn, wn = nom_m.shape
                    f["nombre"] = self._letrero(nom_m, *self._sitio_nombre(x, y, wn, hn), LUZ_NOMBRE)
                out.append((f["nombre"], nom * queda))
            if ajuste("nombres_estrellas"):
                for i, m_ in est_m:
                    if ("nombre", i) not in f:
                        f["nombre", i] = self._letrero(m_, x[i] + 6 * k, y[i] - 5 * k - m_.shape[0] * 0.5, LUZ_NOMBRE_ESTRELLA)
                    out.append((f["nombre", i], nom * queda))
        return out

    def _sprite(self, x0, y0, capa):
        """Esa luz (h, w, 3) en (x0, y0), sin lo que tapa el cielo (la loma, los árboles, la montaña) ni lo que se sale."""
        c = self.c
        h, w = capa.shape[:2]
        a0, b0, a1, b1 = max(0, -y0), max(0, -x0), min(h, c.H - y0), min(w, c.W - x0)
        if a0 >= a1 or b0 >= b1:
            return None
        vis = np.asarray(c.visible[y0 + a0 : y0 + a1, x0 + b0 : x0 + b1], F32)
        capa = capa[a0:a1, b0:b1] * vis.reshape(a1 - a0, b1 - b0, 1)
        return Sprite(x0 + b0, y0 + a0, rgba(capa, np.zeros(capa.shape[:2], F32)))

    def _luz(self, x, y, puntos, color):
        """Uno o varios brillos (σ, fuerza, corte) en el mismo sitio."""
        r = max(sig * corte for sig, _, corte in puntos)
        x0, y0 = int(math.floor(x - r)) - 2, int(math.floor(y - r)) - 2
        n = int(math.ceil(2 * r)) + 6
        capa = np.zeros((n, n, 3), F32)
        for sig, amp, corte in puntos:
            g.gauss(capa, x - x0, y - y0, sig, amp, color, corte=corte)
        return self._sprite(x0, y0, capa)

    def _trazo(self, p0, p1):
        m = 3 + self.c.k
        x0, y0 = int(math.floor(min(p0[0], p1[0]) - m)), int(math.floor(min(p0[1], p1[1]) - m))
        w, h = int(math.ceil(max(p0[0], p1[0]) + m)) - x0, int(math.ceil(max(p0[1], p1[1]) + m)) - y0
        surf = cairo.ImageSurface(cairo.FORMAT_A8, w, h)
        ctx = cairo.Context(surf)
        ctx.set_line_width(1.05 * self.c.k)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.move_to(p0[0] - x0, p0[1] - y0)
        ctx.line_to(p1[0] - x0, p1[1] - y0)
        ctx.stroke()
        surf.flush()
        m_l = np.ndarray((h, surf.get_stride()), np.uint8, surf.get_data())[:, :w].astype(F32) / 255
        return self._sprite(x0, y0, (m_l * F32(LUZ_LINEA))[..., None] * np.asarray(COLOR_LINEA, F32))

    def _letrero(self, m, x, y, luz):
        capa = np.pad((m * F32(luz))[..., None] * np.asarray(COLOR_NOMBRE, F32), ((2, 2), (2, 2), (0, 0)))
        return self._sprite(int(round(x)) - 2, int(round(y)) - 2, capa)


# ─────────────────────────── cuándo ───────────────────────────


class Vivas:
    """Decide cuándo se dibuja una y cuál (ver el principio); guarda las últimas en constelaciones.json del estado."""

    def __init__(self, c, ruta_estado=None, rng=None):
        self.c = c
        er_obj = getattr(c, "estrellas_obj", None)
        self.cielo = Cielo(c, er_obj) if er_obj is not None else None  # (sin estrellas reales, nada)
        c.constelaciones_vivas = self
        self.rng = rng or np.random.default_rng()
        self.ruta = ruta_estado
        self.recientes = []  # [(nombre, t)]
        try:
            self.recientes = [tuple(r) for r in json.loads(open(ruta_estado).read()).get("recientes", [])]
        except (OSError, ValueError, TypeError):
            pass
        self.proxima, self.t_ant, self.contemplando = None, None, False
        self.lista, self.t_lista = [], -1e9

    def _guardar(self):
        if self.ruta:
            try:
                import cielo as cl
                cl.guardar_estado(self.ruta, {"recientes": [list(r) for r in self.recientes[-12:]]})
            except OSError:
                pass

    def visibles(self, t_cielo, cada=30.0):
        """Las que se ven ahora (para el menú: «Estado» y elegir una), rehechas como mucho cada `cada` s."""
        if self.cielo is None:
            return []
        if abs(t_cielo - self.t_lista) >= cada:
            self.t_lista, self.lista = t_cielo, self.cielo.visibles(t_cielo, nubes=True)
        return self.lista

    def elegir(self, t_cielo, rng=None, nubes=True, t=None):
        """Una al azar de las que se ven, pesando lo reconocible y lo alta que está; sin repetir la última ni una de
        hace poco (si hay otra)."""
        if self.cielo is None:
            return None
        rng = rng or self.rng
        t = time.time() if t is None else t
        cand = [(n, a) for n, a, tapa in self.cielo.visibles(t_cielo, nubes=nubes) if tapa <= ajuste("nubes_max")]
        if not cand:
            return None
        ultima = self.recientes[-1][0] if self.recientes else None
        hace = {n: t - tr for n, tr in self.recientes}
        frescas = [(n, a) for n, a in cand if n != ultima and hace.get(n, 1e12) > ajuste("reciente_min") * 60]
        if not frescas:  # todas salieron hace poco: la que hace más (que no sea la última)
            resto = [(n, a) for n, a in cand if n != ultima] or cand
            return max(resto, key=lambda r: hace.get(r[0], 1e12))[0]
        p = np.array([self.cielo.fig[n].fama * (0.35 + 0.65 * ss(12, 50, a)) for n, a in frescas])
        return frescas[int(rng.choice(len(frescas), p=p / p.sum()))][0]

    def apuntar(self, nombre, t):
        self.recientes = [r for r in self.recientes if r[0] != nombre] + [(nombre, t)]
        self._guardar()

    def _plazo(self, contemplando):
        a, b = ajuste("contemplando_min" if contemplando else "cada_min")
        return float(self.rng.uniform(a, b)) * 60

    def empezar(self, plan, t, figura=None):
        """Empieza a dibujarse (figura: su nombre; None: una de las que se ven). El evento, o None si no hay ninguna."""
        ev = Dibujo(self.c, self.rng, t, figura)
        if not ev.ok:
            return None
        plan.eventos.append(ev)
        self.apuntar(ev.f.nombre, t)
        return ev

    def actualizar(self, t, plan, permitir=True, contemplando_s=None, mensaje=False, sol_alt=-90.0, lim=8.0):
        """Llamar ~1 vez por segundo. contemplando_s: s contemplando (None si no); mensaje: si «Párate a mirar» está
        en las estrellas (o deshaciéndose). Devuelve el evento si empieza uno."""
        if self.cielo is None:
            return None
        salto = self.t_ant is None or not 0 <= t - self.t_ant < 60  # (al arrancar o tras una pausa: desde ahora)
        self.t_ant = t
        cont = contemplando_s is not None
        if salto or self.proxima is None:
            self.proxima = t + self._plazo(cont)
        elif cont and not self.contemplando:  # empieza a contemplar: antes, si le toca más tarde
            self.proxima = min(self.proxima, t + self._plazo(True))
        self.contemplando = cont
        if not permitir or not ajuste("activa") or t < self.proxima:
            return None
        reintentar = t + 20.0
        if any(isinstance(e, Dibujo) for e in plan.eventos if e.t0 <= t <= e.fin()):
            self.proxima = reintentar
            return None
        if sol_alt > ajuste("sol_max") or lim < ajuste("magnitud"):
            self.proxima = reintentar
            return None
        if any(e.grande for e in plan.eventos if e.t0 <= t <= e.fin()) or getattr(plan, "bloqueo", False):
            self.proxima = reintentar
            return None
        # (K6.2) «Párate a mirar» tiene prioridad: ni a la vez ni justo antes de que empiece
        import mensajes
        if mensaje or (cont and contemplando_s > mensajes.ajuste("estrellas_tras_min") * 60 - 45):
            self.proxima = reintentar
            return None
        nombre = self.elegir(getattr(self.c, "t_cielo", t), t=t)
        if nombre is None:  # ninguna a la vista (o todas tapadas): luego
            self.proxima = t + 60.0
            return None
        self.proxima = t + self._plazo(cont)
        return self.empezar(plan, t, nombre)
