"""K6.3d: el cielo profundo, tenue y en su sitio real (J2000): lo que se adivina a simple vista en una noche oscura.
Cada objeto, unas manchas gaussianas en coordenadas del cielo (se proyectan con las estrellas: giran y se deforman
con ellas) y, los cúmulos, sus estrellitas. Se apagan con la Luna y el crepúsculo antes que las estrellas.

- Galaxia de Andrómeda (M31): un huso de ~3° × 0,8° con su núcleo.
- Pléyades (M45): sus estrellas ya están en el catálogo; aquí, su nebulosidad azulada.
- Nebulosa de Orión (M42): un abanico rosado con el núcleo verdoso.
- Cúmulo de Hércules (M13): una bolita borrosa con estrellas finísimas.
- Doble Cúmulo de Perseo (h y χ): dos puñados de estrellitas juntos.
- Propuestos: el Pesebre (M44, en Cáncer), la Laguna (M8, rosada, en Sagitario) y el cúmulo de Ptolomeo (M7, en
  Escorpio, bajo sobre el horizonte en verano).
Lo pinta estrellas_reales.py en su imagen de las débiles. `[cielo] cielo_profundo` (0–1, por defecto 1) lo atenúa.
"""
import math

import numpy as np

import generate as g
from generate import F32

ESCALA = 1.6  # (licencia artística) más grandes de lo que miden: a su tamaño, en la pantalla se pierden en un punto
BRILLO = 4.0  # y más brillantes: lo que en el cielo se adivina con visión lateral, aquí se ve mirando de frente

# (nombre, ar, dec, [(desplazamiento a lo largo de su eje en grados, sigma en grados, brillo, color)], ángulo de
#  posición del eje (de norte hacia el este), estrellitas (cuántas, radio en grados, brillo))
OBJETOS = [
    ("Andrómeda", 10.685, 41.269, [(0.0, 0.10, 0.060, (1.0, 0.92, 0.80)), (0.0, 0.35, 0.026, (0.95, 0.92, 0.88)),
                                   (-0.7, 0.32, 0.016, (0.9, 0.9, 0.95)), (0.7, 0.32, 0.016, (0.9, 0.9, 0.95)),
                                   (-1.3, 0.25, 0.008, (0.85, 0.88, 1.0)), (1.3, 0.25, 0.008, (0.85, 0.88, 1.0))], 35, None),
    ("Pléyades", 56.75, 24.12, [(0.0, 0.45, 0.040, (0.62, 0.76, 1.0)), (0.25, 0.25, 0.024, (0.62, 0.76, 1.0)),
                                (-0.2, 0.3, 0.020, (0.62, 0.76, 1.0))], 60, None),
    ("Orión", 83.82, -5.39, [(0.0, 0.07, 0.050, (0.70, 0.95, 0.90)), (0.15, 0.20, 0.030, (1.0, 0.55, 0.62)),
                             (0.35, 0.28, 0.014, (1.0, 0.50, 0.60)), (-0.15, 0.18, 0.012, (1.0, 0.58, 0.62))], 20, None),
    ("Hércules", 250.42, 36.46, [(0.0, 0.05, 0.045, (1.0, 0.95, 0.85)), (0.0, 0.12, 0.014, (1.0, 0.95, 0.88))], 0,
     (45, 0.12, 0.035)),
    ("h Persei", 34.74, 57.13, [(0.0, 0.18, 0.010, (0.8, 0.88, 1.0))], 0, (45, 0.22, 0.05)),
    ("χ Persei", 35.58, 57.15, [(0.0, 0.18, 0.009, (0.8, 0.88, 1.0))], 0, (40, 0.22, 0.05)),
    ("Pesebre", 130.10, 19.67, [(0.0, 0.5, 0.006, (1.0, 0.95, 0.85))], 0, (45, 0.6, 0.06)),
    ("Laguna", 270.92, -24.38, [(0.0, 0.22, 0.028, (1.0, 0.50, 0.58)), (0.4, 0.25, 0.016, (1.0, 0.52, 0.6)),
                                (-0.35, 0.18, 0.012, (1.0, 0.55, 0.62))], 70, (15, 0.25, 0.04)),
    ("Ptolomeo", 268.47, -34.79, [(0.0, 0.5, 0.006, (1.0, 0.95, 0.88))], 0, (40, 0.55, 0.06)),
]


def componentes():
    """(manchas: ar, dec, sigma (grados), brillo, color) y (estrellitas: ar, dec, brillo, color) de todos los objetos."""
    rng = np.random.default_rng([g.SEMILLA, 640])
    m_ra, m_dec, m_s, m_b, m_c = [], [], [], [], []
    e_ra, e_dec, e_b, e_c = [], [], [], []
    for _, ra, dec, manchas, pa, estrellitas in OBJETOS:
        cd = math.cos(math.radians(dec))
        ue, un = math.sin(math.radians(pa)), math.cos(math.radians(pa))  # el eje: hacia el este y hacia el norte
        for d, s, b, col in manchas:
            d, s = d * ESCALA, s * ESCALA
            m_ra.append(ra + d * ue / cd)
            m_dec.append(dec + d * un)
            m_s.append(s)
            m_b.append(b * BRILLO)
            m_c.append(col)
        if estrellitas:
            n, r, b = estrellitas
            r *= ESCALA ** 0.5
            rr = r * np.sqrt(rng.uniform(0, 1, n)) * rng.uniform(0.3, 1.0, n)  # (más juntas en el centro)
            th = rng.uniform(0, 2 * math.pi, n)
            e_ra += list(ra + rr * np.cos(th) / cd)
            e_dec += list(dec + rr * np.sin(th))
            e_b += list(b * rng.uniform(0.35, 1.0, n))
            e_c += [(0.92, 0.94, 1.0)] * n
    return ((np.array(m_ra), np.array(m_dec), np.array(m_s, F32), np.array(m_b, F32), np.array(m_c, F32)),
            (np.array(e_ra), np.array(e_dec), np.array(e_b, F32), np.array(e_c, F32)))


def muestras(n=500):
    """Cada mancha, como n puntos al azar en el cielo con su reparto gaussiano (así se proyectan con las estrellas y
    se deforman igual que ellas), con el peso de cada punto relativo a su brillo de pico: (ar, dec, peso·σ², color,
    índice de mancha). El peso se multiplica luego por 2π·(σ en px)² para que el pico salga con su brillo."""
    (ra, dec, s, b, col), est = componentes()
    rng = np.random.default_rng([g.SEMILLA, 641])
    m = len(ra)
    dx, dy = rng.normal(0, 1, (2, m, n))
    p_dec = dec[:, None] + dy * s[:, None]
    p_ra = ra[:, None] + dx * s[:, None] / np.cos(np.radians(p_dec))
    peso = np.repeat((b * s * s / n)[:, None], n, 1)
    return (p_ra.ravel(), p_dec.ravel(), peso.ravel().astype(F32), np.repeat(col, n, 0)), est
