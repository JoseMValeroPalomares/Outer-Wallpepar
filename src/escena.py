"""La geometría de la escena en un solo sitio, para Python y para los shaders: cómo se pasa de una dirección del cielo
(altura, acimut) a un píxel y al revés. Miramos al sur: el este a la izquierda, el oeste a la derecha.

- El acimut va de AZ0 (izquierda) a AZ0 + AZ_RANGO (derecha), lineal en x.
- La altura 0° está en la línea que se ve contra el cielo en esa columna (c.perfil: la cúpula con sus lomas o, a los
  lados, una colina lejana; fase E) y ALT_TECHO en TECHO × H desde arriba; lineal entre medias. El suelo de cerca,
  donde se apoyan las cosas, es c.cupula.

La fase D (subir el terreno) solo debería tocar lo de aquí y los fotogramas.

Fase F (panorámica física): el lienzo cubre los monitores tal como están en la mesa (calibracion.py), a la densidad
del de referencia (1 px del lienzo = 1 px del portátil). Sus coordenadas son las de la panorámica de antes (3840 px de
ancho para 200° de acimut), prolongadas a la derecha, arriba y abajo: el portátil se ve como antes y el resto del mundo
sigue. El cielo, con la misma escala a lo ancho y a lo alto (proy: az0, grados por px en x, grados por px en y —0: el
modo de antes, estirado—, y del techo). Un Marco dice dónde va cada cosa: las fracciones del ancho y del alto de antes
(HOGUERA_X…) se miden sobre el monitor de referencia y su panorámica de antes (fx, fy); el tamaño, con k.
"""
import numpy as np

AZ0 = 80.0
AZ_RANGO = 200.0
ALT_TECHO = 72.0
TECHO = 0.05

F32 = np.float32


def proyeccion(c):
    """(az0, grados por px en x, grados por px en y —0: modo de antes—, y del techo) de una escena (cielo.npz: proy)."""
    p = getattr(c, "proy", None)
    if p is None:
        return AZ0, AZ_RANGO / c.W, 0.0, TECHO * c.H
    return tuple(float(v) for v in p)


def a_pantalla(c, alt, az):
    """Altura y acimut reales (escalares) → píxel (x, y)."""
    az0, gx, gy, techo = proyeccion(c)
    x = (az - az0) / gx
    xi = int(min(max(x, 0), c.W - 1))
    h = float(c.perfil[xi])
    if gy:  # (lo que quede por encima del techo, en el techo: que se vea)
        y = max(h - alt / gy, techo)
    else:
        y = h - min(alt, ALT_TECHO) / ALT_TECHO * (h - techo)
    return x, y


def altura(c, h, Y):
    """La altura en grados de la y Y en una columna cuyo horizonte está en h (escalares o arrays)."""
    _, _, gy, techo = proyeccion(c)
    if gy:
        return (h - Y) * gy
    return (h - Y) / np.maximum(h - techo, 1) * ALT_TECHO


def mirada(c, X, Y):
    """Píxeles (arrays) → (altura, acimut) en grados: la inversa de a_pantalla."""
    az0, gx, _, _ = proyeccion(c)
    xi = np.clip(X.astype(int), 0, c.W - 1)
    h = np.asarray(c.perfil, F32)[xi]
    alt = altura(c, h, Y)
    az = az0 + gx * X
    return np.asarray(alt, F32), np.asarray(az, F32)


class Marco:
    """Dónde va cada cosa en el lienzo. Sin monitores: el lienzo de antes (las fracciones, del lienzo entero)."""

    def __init__(self, W, H, x0=0.0, y0=0.0, x_esc=None, h_ref=None, monitores=None):
        self.W, self.H = int(W), int(H)
        self.x0, self.y0 = float(x0), float(y0)
        self.x_esc = float(x_esc or W)  # px que mide una fracción 1 del ancho (antes, el ancho del lienzo)
        self.h_ref = float(h_ref or H)  # px que mide una fracción 1 del alto (el alto del monitor de referencia)
        self.k = self.h_ref / 1080
        self.monitores = monitores or {}  # nombre → (x, y, escala: px del lienzo por px del monitor, ancho, alto)
        self.fisico = bool(monitores)

    def fx(self, f):
        return self.x0 + f * self.x_esc

    def fy(self, f):
        return self.y0 + f * self.h_ref

    def ux(self, x):
        """La inversa de fx (x del lienzo → fracción del ancho de antes)."""
        return (x - self.x0) / self.x_esc

    def escala_en(self, x, y):
        """px del lienzo por px de pantalla del monitor que ve (x, y) (1 en el lienzo de antes o fuera de todos)."""
        for mx, my, e, w, h in self.monitores.values():
            if mx <= x < mx + w * e and my <= y < my + h * e:
                return e
        return 1.0

    def proy(self):
        if not self.fisico:
            return np.array((AZ0, AZ_RANGO / self.W, 0.0, TECHO * self.H), F32)
        g = AZ_RANGO / self.x_esc
        return np.array((AZ0 - self.x0 * g, g, g, TECHO * self.H), F32)

    def datos(self):
        """Lo que se guarda en cielo.npz y disposicion.json para la capa en vivo."""
        return dict(proy=self.proy(), marco=np.array((self.x0, self.y0, self.x_esc, self.h_ref), F32))


def a_la_vista(c, x, medio=0.0):
    """(fase G) x, apartada del hueco entre los monitores de la panorámica física: algo que ocupa de x − medio a
    x + medio pasa entero al lado que le pille más cerca (c.rects: los de disposicion.json; sin ellos, x tal cual)."""
    r = sorted((float(q[0]), float(q[0] + q[2] * q[3])) for q in getattr(c, "rects", None) or ())
    for (_, a), (b, _) in zip(r, r[1:]):
        if b > a and a - medio < x < b + medio:
            return a - medio if x - a < b - x else b + medio
    return x


def en_monitor(c, x, y, medio=0.0):
    """Qué puntos (arrays o escalares) caen en algún monitor, a más de `medio` de su borde: en la panorámica física no se ve ni
    el hueco ni lo que queda encima y debajo del más pequeño (c.rects; sin ellos, todo el lienzo)."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    rects = getattr(c, "rects", None) or ((0, 0, 1.0, c.W, c.H),)
    ve = np.zeros(np.broadcast(x, y).shape, bool)
    for rx, ry, z, w, h in rects:
        ve |= (x >= rx + medio) & (x < rx + w * z - medio) & (y >= ry + medio) & (y < ry + h * z - medio)
    return ve


def marco_fisico(disp):
    """El lienzo de la panorámica física (disp: calibracion.disposicion()). El monitor de referencia, al píxel; una
    fracción del ancho, el ancho de todos los monitores en px (la panorámica de antes)."""
    ref = disp[0]
    s = ref["mm_px"]
    x0, y0, x1, y1 = (min(d["x_mm"] for d in disp), min(d["y_mm"] for d in disp),
                      max(d["x_mm"] + d["ancho_mm"] for d in disp), max(d["y_mm"] + d["alto_mm"] for d in disp))
    dx, dy = -((ref["x_mm"] - x0) / s) % 1, -((ref["y_mm"] - y0) / s) % 1  # el de referencia, en píxeles enteros
    mons = {d["nombre"]: ((d["x_mm"] - x0) / s + dx, (d["y_mm"] - y0) / s + dy, d["mm_px"] / s, d["px"][0], d["px"][1])
            for d in disp}
    W = int(np.ceil(max(x + w * e for x, _, e, w, _ in mons.values()) - 1e-6))
    H = int(np.ceil(max(y + h * e for _, y, e, _, h in mons.values()) - 1e-6))
    rx, ry = (round(v) for v in mons[ref["nombre"]][:2])
    return Marco(W, H, rx, ry, x_esc=sum(d["px"][0] for d in disp), h_ref=ref["px"][1], monitores=mons)


def glsl():
    """Lo mismo para los shaders. Necesita `uniform sampler2D perfil` (W × 1, en píxeles), `uniform vec2 escena`
    (W, H) y `uniform vec4 proy` (proyeccion()). mirada(p) recibe el centro del píxel (x + 0,5, y + 0,5) y devuelve (altura, acimut) en grados."""
    return f"""
const float AZ0 = {AZ0:.6f};
const float AZ_RANGO = {AZ_RANGO:.6f};
const float ALT_TECHO = {ALT_TECHO:.6f};
const float TECHO = {TECHO:.6f};
uniform sampler2D perfil;
uniform vec2 escena;
uniform vec4 proy;  // az0, grados por px en x, grados por px en y (0: el modo de antes), y del techo
float perfil_en(float x) {{
    int xi = clamp(int(x), 0, int(escena.x) - 1);
    return texelFetch(perfil, ivec2(xi, 0), 0).r;
}}
vec2 mirada(vec2 p) {{
    float h = perfil_en(p.x);
    float alt = proy.z > 0.0 ? (h - p.y) * proy.z : (h - p.y) / max(h - proy.w, 1.0) * ALT_TECHO;
    return vec2(alt, proy.x + proy.y * p.x);
}}
"""
