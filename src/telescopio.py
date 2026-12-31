"""K6.3h: a qué apunta el telescopio del campamento. De noche, a lo más interesante que se vea en ese momento (una
conjunción, Saturno, Júpiter, la Luna, Marte, Venus, la nebulosa de Orión, Andrómeda…); si no hay nada (o de día),
a la estrella del ciclo, como siempre (cielo.angulo_telescopio, con su búsqueda tras la supernova). Se decide cada
CADA_S s con algo de inercia (no cambia por poco) y el telescopio gira despacio hacia lo elegido (cielo.py). Lo que
mira sale en «Estado» del menú (estado.json → outer-menu)."""
import time

import numpy as np

import escena
from generate import ss

CADA_S = 300.0
SIN_NADA_S = 30.0  # si no había nada a lo que apuntar (de día), cada cuánto se vuelve a mirar
ALT_MIN = 12.0  # más bajo, el aire lo emborrona (y la loma lo tapa)
INERCIA = 25.0  # cuánto más interesante tiene que ser otro para cambiar
# (clave en astro, nombre, puntos)
PLANETAS = [("saturn", "Saturno", 80), ("jupiter", "Júpiter", 75), ("mars", "Marte", 50),
            ("venus", "Venus", 45)]
PROFUNDO = [("Orión", "la nebulosa de Orión", 62), ("Andrómeda", "la galaxia de Andrómeda", 58),
            ("Pléyades", "las Pléyades", 52), ("Hércules", "el cúmulo de Hércules", 50),
            ("h Persei", "el Doble Cúmulo de Perseo", 45), ("Laguna", "la nebulosa de la Laguna", 48)]


def _en_pantalla(c, alt, az):
    if alt < ALT_MIN:
        return None
    x, y = escena.a_pantalla(c, alt, az)
    if not (0.04 * c.W < x < 0.96 * c.W and 0 < y):
        return None
    return float(x), float(y)


def candidatos(c, astro, t, sol_alt, lugar):
    """[(puntos, nombre, x, y)] de lo que se ve ahora."""
    out = []
    noche = ss(-6.0, -12.0, sol_alt)  # (el cielo profundo y los planetas, de noche; la Luna, también al anochecer)
    luna = astro.luna(t)
    conj = set()
    for e in astro.en_curso(t, "conjuncion", margen=1.5 * 86400):  # (astro: «saturn», «jupiter», «luna»…)
        conj.update(e["cuerpos"])
    if luna and sol_alt < -3:
        p = _en_pantalla(c, luna["alt"], luna["az"])
        if p:
            f = float(luna.get("fase", 0))
            hoy = time.localtime(t)
            fiesta = 100 if (hoy.tm_mon, hoy.tm_mday) == (7, 20) else 0  # (fase G) el día de la llegada a la Luna, ella
            out.append((fiesta + (70 if 0.08 < f < 0.92 else 45) + (30 if "luna" in conj else 0), "la Luna", *p))  # (con fase, el terminador; llena, menos)
    if noche > 0.5:
        for clave, nombre, pts in PLANETAS:
            pos = astro.planeta(clave, t)
            if pos is None:
                continue
            p = _en_pantalla(c, *pos)
            if p:
                out.append((pts + (30 if clave in conj else 0), nombre, *p))
        lim_luna = float(luna.get("fase", 0)) * ss(-2, 20, float(luna.get("alt", -90))) if luna else 0.0
        if noche > 0.9 and lim_luna < 0.5:  # el cielo profundo, sin Luna que lo lave
            import cielo_profundo as cp
            import estrellas_reales as er
            obj = {o[0]: o for o in cp.OBJETOS}
            for clave, nombre, pts in PROFUNDO:
                o = obj.get(clave)
                if o is None:
                    continue
                alt, az = er.altaz(np.array([o[1]]), np.array([o[2]]), float(lugar["lat"]), float(lugar["lon"]), t)
                p = _en_pantalla(c, float(alt[0]), float(az[0]))
                if p:
                    out.append((pts, nombre, *p))
    return out


class Telescopio:
    def __init__(self, c, lugar):
        self.c, self.lugar = c, lugar
        self.t_eleccion = None
        self.t_seguir = -1e18
        self.nombre = None  # lo que mira (None: la estrella del ciclo)

    def actualizar(self, astro, t, sol_alt):
        """Pone c.objetivo_telescopio = (x, y) o None (la estrella del ciclo) y devuelve el nombre de lo que mira."""
        c = self.c
        if sol_alt is None or astro is None:
            c.objetivo_telescopio, self.nombre = None, None
            return None
        if self.t_eleccion is not None and 0 <= t - self.t_eleccion < CADA_S and self.nombre is not None:
            if 0 <= t - self.t_seguir < 5:  # (se mueve ~1 px por minuto: basta con seguirlo cada 5 s)
                return self.nombre
            self.t_seguir = t
            for pts, nombre, x, y in candidatos(c, astro, t, sol_alt, self.lugar):  # (sigue a lo elegido: se mueve)
                if nombre == self.nombre:
                    c.objetivo_telescopio = (x, y)
                    return nombre
        if self.nombre is None and self.t_eleccion is not None and 0 <= t - self.t_eleccion < SIN_NADA_S:
            c.objetivo_telescopio = None  # (no había nada: no se vuelve a buscar en cada fotograma)
            return None
        cand = sorted(candidatos(c, astro, t, sol_alt, self.lugar), reverse=True)
        actual = next((x for x in cand if x[1] == self.nombre), None)
        elegido = cand[0] if cand else None
        if actual and elegido and elegido[0] < actual[0] + INERCIA:
            elegido = actual
        self.t_eleccion = t
        if elegido is None:
            c.objetivo_telescopio, self.nombre = None, None
            return None
        c.objetivo_telescopio, self.nombre = (elegido[2], elegido[3]), elegido[1]
        return self.nombre
