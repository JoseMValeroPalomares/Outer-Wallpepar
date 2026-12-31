#!/usr/bin/env python3
"""
«Párate a mirar» (v2): fondo animado para awww con un ciclo de 22 minutos.

Cada paso del ciclo (30 s) es un bucle animado corto (WebP sin pérdida) en el que viven el fuego, el
humo, las chispas, las luciérnagas y el titileo de las estrellas. La estrella del ciclo cambia de un
paso al siguiente. El último paso es la supernova, una animación sin bucle. Con batería, rotar.sh pone
una imagen fija por paso.

Uso:
  python3 generate.py --prueba               prueba_normal.png y prueba_supernova*.png (+ _realce)
  python3 generate.py --prueba-bucle         bucle de la hoguera recortado → prueba_bucle.webp
  python3 generate.py                        todo → frames/<monitor>/paso_XX.webp|png
  python3 generate.py --solo 5,43            solo esos pasos (43 = supernova)
  python3 generate.py --resolucion 2560x1440 --monitor eDP-1
Mismos parámetros y SEMILLA = mismos píxeles. La versión 1 (imágenes fijas) está en git (etiqueta antes-de-revision, v1/).
"""

# ══════════════════════════════════ PARÁMETROS ══════════════════════════════════

FRASE = "El tiempo que quise ahorrarme era lo único que de verdad valía la pena vivir. Párate a mirar."
FUENTE = "Noto Serif Display Light Italic"  # cualquier familia y estilo de `fc-list`
TAM_FUENTE = 16  # px a 1080p (escala con la resolución)
ESPACIADO_LETRAS = 0.8

SEMILLA = 2211
RESOLUCION = "auto"  # "auto" o "1920x1080"
MONITORES = ["eDP-1", "HDMI-A-1"]  # rotar.sh usa las carpetas frames/<monitor>

# Tiempo
PASOS = 44  # pasos del ciclo; el último es la supernova
SEGUNDOS_CICLO = 22 * 60
BUCLE_S = 5.0  # duración de cada bucle animado (divide exactamente a los 30 s de un paso)
FPS = 12
SUPERNOVA_S = 34  # algo más que un paso: rotar.sh pasa al siguiente a los 30 s
# K6.1: la supernova, su nebulosa y el rojo de la gigante los pinta la capa en vivo (ciclo_estrella.py); el último
# paso es uno más (sin la animación de 34 s) y ciclo.json lleva «supernova»: −1. True: como antes (para comparar)
SUPERNOVA_EN_FOTOGRAMAS = __import__("os").environ.get("OUTER_SUPERNOVA_FOTOGRAMAS", "0") == "1"
PASOS_PALPITANDO = 6  # antes de la supernova la gigante roja se vuelve inestable
PROCESOS = int(__import__("os").environ.get("OUTER_PROCESOS", 12))  # (por tandas, con poca memoria: menos procesos a la vez)

# Visibilidad de lo oculto: diferencia de brillo (luminancia 0–1) con el fondo que tienen detrás.
CONTRASTE = {
    "siluetas": 0.050,  # árboles, hamaca, figura, telescopio (contra el cielo del horizonte)
    "constelaciones": 0.045,
    "planetas": 0.065,  # cara iluminada
    "frase": 0.060,
    "espiral": 0.040,
    "via_lactea": 0.042,  # donde es más brillante
    "nebulosas": 0.030,  # filamentos de color
    "orbitas": 0.030,  # líneas de las órbitas
}
CONTRASTE_POR_MONITOR = {  # lo que cambie en un monitor, p. ej. {"frase": 0.07}
    "eDP-1": {},
    "HDMI-A-1": {},
}

# Luz del día (la real del lugar, con el Sol de verdad). También en ajustes.toml, sección [mundo]:
# brillo_maximo_dia = 0.36, saturacion_dia = 0.90 (lo de ajustes.toml manda sobre esto).
BRILLO_MAXIMO_DIA = 0.36  # luminancia (0–1) del cénit con el Sol alto en verano; en invierno (Sol a 30°), un 10 % menos
SATURACION_DIA = 0.90  # color del cielo y de la luz de día: 1 = el del modelo físico; menos = más apagado

LUZ_HOGUERA = 0.85  # cuánto ilumina el fuego
ALCANCE_LUZ = 60  # px a los que la luz del fuego cae a la mitad
LUZ_SUPERNOVA = 0.42  # cuánto ilumina la explosión la escena

# Colores (RGB 0–1)
CIELO_ALTO = (0.005, 0.007, 0.016)
CIELO_HORIZONTE = (0.046, 0.060, 0.096)
SUELO = (0.009, 0.010, 0.014)
SUELO_ALBEDO = (0.34, 0.27, 0.20)
VIA_LACTEA = (0.84, 0.84, 0.86)
VIA_LACTEA_EN_VIVO = True  # la Vía Láctea no va en los fotogramas: la capa en vivo la pone en su sitio real (hora y estación)
NEBULOSAS = [(0.42, 0.30, 0.62), (0.20, 0.42, 0.52), (0.72, 0.28, 0.32)]
TINTA_FRASE = (0.93, 0.89, 0.80)
TINTA_ESPIRAL = (0.75, 0.80, 0.95)
TINTA_GRABADO = (1.00, 0.86, 0.62)  # K6.2: la luz de los surcos de la roca al contemplar (cálida, como un rescoldo)
TINTA_CONSTELACIONES = (0.62, 0.72, 0.96)
LUZ_FUEGO = (1.00, 0.56, 0.26)
LUZ_EXPLOSION = (0.82, 0.88, 1.00)
HUMO = (0.046, 0.044, 0.043)
LUCIERNAGA = (0.78, 1.00, 0.42)

# Composición (fracciones de ancho/alto; px a 1080p donde se dice)
HORIZONTE_Y = float(__import__("os").environ.get("OUTER_HORIZONTE", 0.817))  # +5,5 % (fase D; antes 0.872). OUTER_HORIZONTE: probar otra
RADIO_PLANETA = float(__import__("os").environ.get("OUTER_RADIO", 2.9))  # en anchos (fase E: cúpula; antes 2.3)
PLANETA_X = float(__import__("os").environ.get("OUTER_PLANETA_X", 0.40))  # la cresta (antes 0.30)
CUPULA_D = (2.3, 0.30)  # la cúpula de la fase D: el campamento se queda a la altura que se eligió con ella
# colinas lejanas (fase E, docs/estilo.md §3.4): solo asoman por debajo de la curva, a los lados. Por banda, de la más
# lejana a la más cercana: (bajo la cresta, en fracción del alto; ondulación; bruma 0…1; semilla)
COLINAS = [(0.050, 0.020, 0.72, 61), (0.088, 0.024, 0.55, 62), (0.130, 0.028, 0.38, 63)]
COLINAS_ON = __import__("os").environ.get("OUTER_COLINAS", "1") != "0"
# la montaña (E11, elegida por el usuario: posición B, al oeste-suroeste, con el aspecto de
# pruebas/referencia/referencia_montaña.png): crestas escalonadas detrás de las colinas, de la más lejana (más alta, más
# bruma, más roca) a la más cercana (con coníferas al pie). De noviembre a febrero el Sol se esconde tras ella antes de
# la puesta oficial: tapa el cielo (visible) pero no mueve los 0° (perfil). Por cresta: (picos [(x, alto en px a
# 1080p, medio ancho en fracción del ancho)], bruma, roca, semilla)
MONTANA = [
    ([(0.85, 235, 0.11), (0.915, 175, 0.07), (0.79, 140, 0.08), (0.96, 110, 0.06)], 0.66, 0.85, 81),
    ([(0.815, 150, 0.08), (0.88, 130, 0.075), (0.935, 90, 0.06)], 0.5, 0.55, 82),
    ([(0.765, 78, 0.07), (0.86, 88, 0.08), (0.945, 62, 0.06)], 0.36, 0.2, 83),
]
MONTANA_ON = __import__("os").environ.get("OUTER_MONTANA", "1") != "0"
# en la panorámica física (fase F) el externo ya no lo amplía todo ×1,58: la montaña se queda a su tamaño real (lo que
# mide en el portátil, en mm), como pidió el usuario tras verla ×1,5; este factor la agranda alrededor de su centro
MONTANA_ESCALA = float(__import__("os").environ.get("OUTER_MONTANA_ESCALA", 1.0))
MONTANA_CENTRO = 0.86
# K3: una sola composición para un monitor y la panorámica. La cúpula, con el mismo perfil en las dos: medido desde la
# cresta hasta cada borde (lo que en un monitor va de la cresta al borde, en la panorámica va de la cresta al borde de
# la escena), y lo que cae, en alturas del monitor donde cae (a la derecha, el externo). CAIDA_DER: cuánto más cae por la
# derecha que la cúpula de antes (para que en un monitor asome algo más de fondo)
CAIDA_DER = float(__import__("os").environ.get("OUTER_CAIDA", 1.6))
ASPECTO = 16 / 9  # (la cúpula de antes, en anchos de un monitor 16:9 → en alturas)
OLIVARES = (0.60, 0.985)  # dónde hay hileras de olivos en la colina más cercana (fracción del ancho)
ELEMENTOS_ON = __import__("os").environ.get("OUTER_ELEMENTOS", "1") != "0"  # valla, farola, rocas, flores, primer plano (E5)
LOMAS = [(0.80, 30, 150), (0.57, 10, 90), (0.04, 14, 110), (0.965, 9, 70)]  # (x, alto px, ancho px)
HOGUERA_X = 0.17
ESPIRAL_CENTRO = (0.86, 0.49)  # en una zona tranquila del cielo, fuera de la Vía Láctea
ESTRELLA_POS = (0.74, 0.27)  # la estrella que envejece y su sistema (por encima de la Vía Láctea)
ESPIRAL_EN_FOTOGRAMAS = __import__("os").environ.get("OUTER_ESPIRAL", "0") == "1"  # K6.2: fuera la espiral (OUTER_ESPIRAL=1, como antes)
# K6.2: los tres mensajes (también en ajustes.toml, sección [mensajes], con las mismas claves)
MENSAJES = dict(
    roca="El tiempo que quise ahorrarme era lo único que de verdad valía la pena vivir",
    estrellas="Párate a mirar",
    luciernagas="Todavía estás a tiempo",
)
# la roca grabada: dónde (fracción del ancho; en la panorámica, en el portátil: lejos del hueco entre monitores), cuánto más abajo que la cresta del suelo cercano (· alto), y el tallado
GRABADO = dict(x=0.42, abajo=0.05, fuente="Noto Serif Medium", tam=11.0, espaciado=0.25, paso=13.5, r_in=9,
               aspecto=0.7, margen=1.25, alto=0.62, centro=0.4,
               filo=0.26, surco=0.42)
ESPIRAL_RADIO_INTERIOR = 40
ESPIRAL_PASO = 26
ESPIRAL_COLA_VUELTAS = 1.0
PLANETAS = []  # planetas lejanos fijos (x, y, radio px, color, "gas"|"roca"); los del sistema van abajo
CONSTELACIONES = 4
# K6.3: las estrellas y constelaciones de verdad, en la capa (estrellas_reales.py); en los fotogramas, ni las inventadas,
# ni su polvo, ni las que se apagan (OUTER_ESTRELLAS_INVENTADAS=1: como antes)
ESTRELLAS_REALES = __import__("os").environ.get("OUTER_ESTRELLAS_INVENTADAS", "0") != "1"
ESTRELLAS_POR_MPX = 6500  # ley de potencias: muchísimas diminutas, pocas grandes
POLVO_ESTRELLAS_POR_MPX = 16000  # casi invisibles, sobre todo en la Vía Láctea
ESTRELLAS_APAGADAS = 16
ESTRELLAS_QUE_SE_APAGAN = 4
ESTRELLAS_TITILANTES = 260
LUCIERNAGAS = 16
HUMO_PARTICULAS = 230
CHISPAS = 46
RADIO_SUPERNOVA = 620  # px que alcanza la onda expansiva
AMP_SUPERNOVA = 1.0  # brillo de la onda expansiva
AMP_RESTO = 0.36  # brillo de la nebulosa que queda al empezar el ciclo siguiente
VIÑETA = 0.20

# Estrella del ciclo y su sistema (los dibuja la capa en vivo, cielo_vivo.py)
ESTRELLA_RADIO = (32.5, 70.5)  # px a 1080p: al nacer → gigante roja (algo mayor que la hoguera)
ESTRELLA_BRILLO = 0.86
ROTACION_ESTRELLA_S = 300  # una vuelta cada 5 min (se ve en las manchas)
ACTIVIDAD = (0.25, 3.0)  # manchas y eventos de la estrella: tranquila al nacer → violenta antes de la supernova
GIRO_SISTEMA = -0.16  # rad: inclinación del plano de las órbitas en pantalla
PLANETAS_SISTEMA = [  # a: radio de la órbita (px); b: aplanamiento visto (0 = de canto); periodo en s
    dict(a=66, b=0.30, periodo=150, radio=6.2, tipo="roca", color=(0.78, 0.6, 0.5), brillo=0.55, fase=0.4),
    dict(a=124, b=0.11, periodo=420, radio=11.6, tipo="gas", color=(0.9, 0.74, 0.55), brillo=0.42, fase=2.0),
    dict(a=172, b=0.30, periodo=960, radio=8.0, tipo="hielo", color=(0.82, 0.92, 1.0), brillo=0.38, fase=4.1),
    dict(a=226, b=0.26, periodo=1900, radio=12.0, tipo="anillos", color=(0.86, 0.78, 0.62), brillo=0.34, fase=1.1),
    dict(a=282, b=0.22, periodo=3700, radio=9.0, tipo="roca", color=(0.55, 0.64, 0.74), brillo=0.32, fase=5.3,
         luna=dict(a=21, radio=2.8, periodo=95, color=(0.75, 0.72, 0.7))),
]
# Eventos: cada cuánto ocurren de media (min), cuánto duran (s; en fugaz, bólido y pájaros la marca su
# velocidad), espera mínima tras uno igual (min) y si es «grande» (nunca dos grandes a la vez). Los de la
# estrella se multiplican por su actividad. Cada aparición sortea dirección, forma y comportamiento.
# Dos versiones (se cambian sin reiniciar con outer-version):
#  · «contemplativa»: discreta; si te paras a mirar (sin tocar teclado ni ratón), el fondo despierta.
#  · «normal»: como siempre, igual de generosa se mire o no.
VERSION = "contemplativa"
CONTEMPLACION = dict(
    frecuencia_reposo=0.5,  # contemplativa: eventos comunes y poco comunes a la mitad que en la normal
    despertar_s=150,  # de dormida a despierta, desde que hypridle avisa de la inactividad
    dormir_s=4,  # al volver a usar el ordenador, vuelve a lo discreto en estos segundos
    con_ventanas=0.6,  # si en ese monitor hay ventanas abiertas, despierta solo hasta aquí
    fugaces=4.0,  # despierta: estrellas fugaces ×4
    actividad=2.0,  # despierta: actividad de la estrella ×2
    luciernagas=14,  # luciérnagas de más
    chispas=12,  # chispas de más (según lo viva que esté la hoguera)
    frase=0.10,  # contraste que se añade a la frase al final (de 6 % a 16 %: se lee con facilidad)
    grabado=0.16,  # K6.2: luz que se añade a los surcos de la roca, despierta del todo (se lee)
    grabado_desde=0.3,  # la luz empieza a recorrer la frase con este nivel de contemplación…
    grabado_hasta=0.95,  # …y llega a la última letra con este
    estrellas_tras_min=4.0,  # K6.2: «Párate a mirar» en las estrellas, tras este rato contemplando
    luciernagas_prob=0.5,  # K6.2: lo probable que las luciérnagas escriban su frase en una contemplación (de noche)
    sonido=False,  # sonido ambiente (fuego y una melodía sencilla) solo mientras se contempla
    volumen=0.12,
)
CLASE_EVENTO = {"fugaz": "común", "satelite": "común", "bolido": "poco común", "pajaros": "poco común",
                "nave": "poco común"}  # el resto: raros o de la estrella
LUZ_GIGANTE = 0.10  # cuánto tiñe de rojo la escena la luz de la gigante roja

# Calendario real. Fechas «MM-DD» (ambos días incluidos). El fondo no sabe dónde está el norte: el radiante
# (x, y en fracción de pantalla) es la zona aproximada donde quedaría.
LLUVIAS_REALES = [
    dict(nombre="Cuadrántidas", desde="01-03", hasta="01-04", radiante=(0.28, 0.08)),  # Boötes, muy alto
    dict(nombre="Perseidas", desde="08-12", hasta="08-13", radiante=(0.80, 0.10)),  # Perseo, al noreste
    dict(nombre="Gemínidas", desde="12-13", hasta="12-14", radiante=(0.12, 0.30)),  # Géminis, saliendo por el este
]
LLUVIA_REAL = dict(
    lluvias=40,  # en esas fechas, la lluvia de estrellas sale 40 veces más (de media, cada ~30 min)
    espera_min=20,  # y su espera mínima baja a 20 min
    fugaces=3.0,  # las estrellas fugaces sueltas, ×3
    desde_radiante=0.75,  # y tres de cada cuatro vienen del radiante
)
# Cumpleaños y fechas especiales (aurora segura al pararte a mirar): ahora en fechas.toml (outer-fecha add …)

# Lo irreversible (estado en ~/.local/state/outer-wallpaper/irreversible.json; borrarlo es empezar de cero)
ESTRELLA_DEL_ANYO = dict(
    dias=365,  # envejece a lo largo de un año real desde la instalación y explota en el aniversario
    hora_si_no_miras=21,  # si ese día no te paras a mirar, explota igualmente a esta hora (con la pantalla encendida)
    radio_resto=150,  # px que alcanza su nebulosa, que ya se queda para siempre
    brillo=0.32,  # discreta: bastante menos que las estrellas brillantes
)

EVENTOS = {
    "fugaz": dict(cada_min=3, dura=(0.5, 5), espera_min=0.7, grande=False),
    "satelite": dict(cada_min=7, dura=(40, 90), espera_min=4, grande=False),
    "bolido": dict(cada_min=22, dura=(14, 22), espera_min=10, grande=True),
    "pajaros": dict(cada_min=20, dura=(25, 45), espera_min=8, grande=True),
    "nave": dict(cada_min=25, dura=(32, 60), espera_min=12, grande=True),
    "cometa": dict(cada_min=900, dura=(360, 600), espera_min=480, grande=True),
    "lluvia": dict(cada_min=1200, dura=(120, 240), espera_min=600, grande=True),
    "sonda": dict(cada_min=800, dura=(12, 18), espera_min=360, grande=False),
    "protuberancia": dict(cada_min=12, dura=(25, 60), espera_min=3, grande=False, estrella=True),
    "llamarada": dict(cada_min=18, dura=(8, 20), espera_min=4, grande=False, estrella=True),
    "cme": dict(cada_min=1000, dura=(90, 150), espera_min=360, grande=True, estrella=True),
    # (L4) los animales (fauna.py): solo a su hora y en su época (fauna.su_hora)
    "zorro": dict(cada_min=75, dura=(45, 60), espera_min=40, grande=False),
    "conejos": dict(cada_min=22, dura=(45, 75), espera_min=18, grande=False),
    "erizo": dict(cada_min=80, dura=(45, 60), espera_min=45, grande=False),
    "ciervos": dict(cada_min=26, dura=(80, 130), espera_min=25, grande=False),
    "aurora": dict(tras_cme_min=(3, 6), dura=(200, 360), grande=True),  # solo después de una eyección
    "disrupcion": dict(cada_min=1500, dura=(58, 58), espera_min=600, grande=True),  # el agujero negro se traga una estrella
    # K6.5: una constelación que se dibuja sola (sin cada_min: cuándo, constelacion_viva.Vivas); grande: nada grande a la vez
    "constelacion": dict(dura=(20, 32), grande=True),
}

# ════════════════════════════════════════════════════════════════════════════════

import argparse  # noqa: E402
import os  # noqa: E402
import json  # noqa: E402
import math  # noqa: E402
import multiprocessing as mp  # noqa: E402
import re  # noqa: E402
import shutil  # noqa: E402
import subprocess  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
import types  # noqa: E402
from pathlib import Path  # noqa: E402

import cairo  # noqa: E402
import gi  # noqa: E402
import numpy as np  # noqa: E402
class _Perezoso:
    """Importa un módulo la primera vez que se usa (la capa en vivo no carga scipy, PIL ni Pango)."""

    def __init__(self, cargar):
        self._cargar, self._mod = cargar, None

    def __getattr__(self, nombre):
        if self._mod is None:
            self._mod = self._cargar()
        return getattr(self._mod, nombre)


def _pango(nombre):
    def cargar():
        gi.require_version("Pango", "1.0")
        gi.require_version("PangoCairo", "1.0")
        import importlib
        return importlib.import_module(f"gi.repository.{nombre}")
    return cargar


Image = _Perezoso(lambda: __import__("PIL.Image", fromlist=["Image"]))
ndimage = _Perezoso(lambda: __import__("scipy.ndimage", fromlist=["ndimage"]))

Pango = _Perezoso(_pango("Pango"))
PangoCairo = _Perezoso(_pango("PangoCairo"))

AQUI = Path(__file__).resolve().parent
import escena  # noqa: E402
import rutas  # noqa: E402

SALIDAS = rutas.SALIDAS  # las pruebas de generate.py (prueba_*.png|webp) dejan aquí lo que hacen
TAU = 2 * math.pi
LUMA = np.array([0.2126, 0.7152, 0.0722], np.float32)
F32 = np.float32


# ─────────────────────────── utilidades ───────────────────────────


def lum(c):
    return float(np.dot(LUMA, c))


def con_lum(color, luminancia):
    c = np.asarray(color, F32)
    return c * (luminancia / lum(c))


def rng_de(n):
    """Un generador por componente: tocar uno no baraja los demás."""
    return np.random.default_rng([SEMILLA, n])


ESCALAR = (float, int)


def smoothstep(a, b, x):
    if type(x) in ESCALAR and type(a) in ESCALAR and type(b) in ESCALAR:  # (un número: lo mismo, diez veces más deprisa)
        t = min(max((F32(x) - a) / (b - a), F32(0)), F32(1))
        return t * t * (3 - 2 * t)
    t = np.clip((np.asarray(x, F32) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def ss(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def mezcla_paradas(paradas, u):
    for (u0, c0), (u1, c1) in zip(paradas, paradas[1:]):
        if u <= u1:
            f = (u - u0) / (u1 - u0)
            return tuple(a + (b - a) * f for a, b in zip(c0, c1))
    return paradas[-1][1]


def rampa(valor, paradas):
    """Mapa de color vectorizado: valor (…) → (…, 3)."""
    xs = [p[0] for p in paradas]
    return np.stack([np.interp(valor, xs, [p[1][c] for p in paradas]) for c in range(3)], -1).astype(F32)


class Ruido:
    """Perlin 2D vectorizado (con periodo opcional en cada eje) y fBm."""

    def __init__(self, semilla):
        rng = np.random.default_rng([SEMILLA, 9000 + semilla])
        self.perm = np.tile(rng.permutation(256), 2).astype(np.int64)
        a = rng.uniform(0, TAU, 256)
        self.gx, self.gy = np.cos(a).astype(F32), np.sin(a).astype(F32)

    def perlin(self, x, y, px=0, py=0):
        x = np.asarray(x, F32)
        y = np.asarray(y, F32)
        x0f, y0f = np.floor(x), np.floor(y)
        fx, fy = x - x0f, y - y0f
        x0, y0 = x0f.astype(np.int64), y0f.astype(np.int64)
        x1, y1 = x0 + 1, y0 + 1
        if px:
            x0, x1 = x0 % px, x1 % px
        if py:
            y0, y1 = y0 % py, y1 % py
        p = self.perm

        def g(ix, iy, dx, dy):
            h = p[p[ix & 255] + (iy & 255)]
            return self.gx[h] * dx + self.gy[h] * dy

        n00, n10 = g(x0, y0, fx, fy), g(x1, y0, fx - 1, fy)
        n01, n11 = g(x0, y1, fx, fy - 1), g(x1, y1, fx - 1, fy - 1)
        u = fx * fx * fx * (fx * (fx * 6 - 15) + 10)
        v = fy * fy * fy * (fy * (fy * 6 - 15) + 10)
        a = n00 + u * (n10 - n00)
        b = n01 + u * (n11 - n01)
        return (a + v * (b - a)) * 1.41

    def fbm(self, x, y, octavas=5, ganancia=0.5, px=0, py=0):
        total, amp, norma, f = 0.0, 1.0, 0.0, 1
        for _ in range(octavas):
            total = total + amp * self.perlin(np.asarray(x) * f, np.asarray(y) * f, px * f, py * f)
            norma += amp
            amp *= ganancia
            f *= 2
        return (total / norma).astype(F32)

    def cresta(self, x, y, octavas=5):
        return (1 - np.abs(self.fbm(x, y, octavas))).astype(F32)


def gauss(img, x, y, sigma, amp, color, sy=None, mascara=None, corte=3.5):
    sy = sigma if sy is None else sy
    H, W = img.shape[:2]
    x0, x1 = max(0, int(x - sigma * corte)), min(W, int(x + sigma * corte) + 2)
    y0, y1 = max(0, int(y - sy * corte)), min(H, int(y + sy * corte) + 2)
    if x0 >= x1 or y0 >= y1 or amp == 0:
        return
    gx = np.exp(-((np.arange(x0, x1, dtype=F32) + 0.5 - x) ** 2) / (2 * sigma**2))
    gy = np.exp(-((np.arange(y0, y1, dtype=F32) + 0.5 - y) ** 2) / (2 * sy**2))
    k = np.outer(gy, gx) * F32(amp)
    if mascara is not None:
        k *= mascara[y0:y1, x0:x1]
    img[y0:y1, x0:x1] += k[..., None] * np.asarray(color, F32)


def picos(img, x, y, largos, amp, color, ang0, ancho=0.6, mascara=None):
    """Picos de difracción suaves: cuatro brazos de largo desigual."""
    H, W = img.shape[:2]
    for j, L in enumerate(largos):
        a = ang0 + j * math.pi / 2
        ext = L * 4.5
        xs = (x, x + math.cos(a) * ext)
        ys = (y, y + math.sin(a) * ext)
        x0, x1 = max(0, int(min(xs) - 3 * ancho - 1)), min(W, int(max(xs) + 3 * ancho + 2))
        y0, y1 = max(0, int(min(ys) - 3 * ancho - 1)), min(H, int(max(ys) + 3 * ancho + 2))
        if x0 >= x1 or y0 >= y1:
            continue
        yy, xx = np.mgrid[y0:y1, x0:x1].astype(F32)
        dx, dy = xx + 0.5 - x, yy + 0.5 - y
        a_lo = dx * math.cos(a) + dy * math.sin(a)
        perp = -dx * math.sin(a) + dy * math.cos(a)
        v = amp * np.exp(-np.maximum(a_lo, 0) / L) * np.exp(-(perp**2) / (2 * ancho**2)) * smoothstep(0, 2.5, a_lo)
        if mascara is not None:
            v *= mascara[y0:y1, x0:x1]
        img[y0:y1, x0:x1] += v[..., None] * np.asarray(color, F32)


def salpicar(capa, x, y, val):
    """Deposita puntos con reparto bilineal (vectorizado)."""
    H, W = capa.shape[:2]
    C = capa.shape[2] if capa.ndim == 3 else 0
    plana = capa.reshape(-1) if C and capa.flags.c_contiguous else None  # (una vista: se escribe en capa)
    x, y = x - 0.5, y - 0.5
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = (x - x0)[:, None], (y - y0)[:, None]
    for dx, dy, w in ((0, 0, (1 - fx) * (1 - fy)), (1, 0, fx * (1 - fy)), (0, 1, (1 - fx) * fy), (1, 1, fx * fy)):
        xi, yi = x0 + dx, y0 + dy
        ok = (xi >= 0) & (xi < W) & (yi >= 0) & (yi < H)
        v = (val * w)[ok]
        if plana is None or v.ndim != 2 or v.shape[1] != C:
            np.add.at(capa, (yi[ok], xi[ok]), v)
        else:  # (lo mismo, en el mismo orden, con índices planos: numpy tiene un camino mucho más rápido)
            i = (yi[ok] * W + xi[ok]) * C
            np.add.at(plana, (i[:, None] + np.arange(C)).ravel(), v.astype(capa.dtype, copy=False).ravel())


def estrella(img, x, y, b, col, sig, hs=0.0, ha=0.0):
    gauss(img, x, y, sig, b, col, corte=3.2)
    if hs and ha:
        gauss(img, x, y, hs, ha, col)


def medir(antes, despues, mascara):
    sel = mascara > 0.5
    if not sel.any():
        return 0.0
    d = np.abs((despues[sel] - antes[sel]) @ LUMA)
    return float(np.percentile(d, 90))


def detectar_salidas():
    salidas = {}
    for prog in ("awww", "swww"):
        if shutil.which(prog):
            try:
                txt = subprocess.run([prog, "query"], capture_output=True, text=True, timeout=5).stdout
            except (OSError, subprocess.TimeoutExpired):
                txt = ""
            for m in re.finditer(r"([\w.-]+): (\d+)x(\d+)", txt):
                salidas[m[1]] = (int(m[2]), int(m[3]))
            if salidas:
                return salidas
    if shutil.which("hyprctl"):
        try:
            for mon in json.loads(subprocess.run(["hyprctl", "monitors", "-j"], capture_output=True, text=True).stdout):
                salidas[mon["name"]] = (mon["width"], mon["height"])
        except (OSError, ValueError, KeyError):
            pass
        if salidas:
            return salidas
    if shutil.which("wlr-randr"):
        txt = subprocess.run(["wlr-randr"], capture_output=True, text=True).stdout
        nombre = None
        for linea in txt.splitlines():
            if linea and not linea.startswith(" "):
                nombre = linea.split()[0]
            m = re.search(r"(\d+)x(\d+) px.*current", linea)
            if m and nombre:
                salidas[nombre] = (int(m[1]), int(m[2]))
    return salidas


def vida_fuego(paso):
    """Lo viva que está la hoguera en un paso: 1 = arde viva … 0,12 = solo brasas. Se consume con la estrella
    y renace con la nueva (la ignición es a los ~112 s del ciclo)."""
    tc = (paso + 0.5) * SEGUNDOS_CICLO / PASOS
    renace = 0.12 + 0.88 * ss(100, 330, tc)
    u = tc / ((PASOS - 1) * SEGUNDOS_CICLO / PASOS)
    gasta = 1 - 0.88 * ss(0.3, 1.0, u) ** 1.5
    return max(0.12, min(renace, gasta))


# ─────────────────────────── lienzo y terreno ───────────────────────────


class Lienzo:
    def __init__(self, w, h, marco=None, solo_curvas=False):
        """solo_curvas: nada más que las líneas por columna (cúpula, colinas y montaña), sin mapas (laguna.py)."""
        self.W, self.H = w, h
        self.m = m = marco or escena.Marco(w, h)  # (fase F: el lienzo físico; sin él, el de antes)
        self.k = k = m.k
        if not solo_curvas:
            yy, xx = np.mgrid[0:h, 0:w].astype(F32)
            self.xx, self.yy = xx + 0.5, yy + 0.5
        x = np.arange(w, dtype=F32) + 0.5
        self.x = x
        # la cúpula del planeta: el campamento, a la altura de la fase D (HORIZONTE_Y con la cúpula de entonces)
        pcx = m.fx(PLANETA_X)
        r0, x0 = CUPULA_D[0] * m.x_esc, m.fx(CUPULA_D[1])
        fx = m.fx(HOGUERA_X)
        y_campamento = m.fy(HORIZONTE_Y) + r0 - math.sqrt(r0**2 - (fx - x0) ** 2)
        # (K3) v: la x en las coordenadas de un monitor (en anchos, 0 en la cresta, −PLANETA_X en el borde izquierdo y
        # 1 − PLANETA_X en el derecho); la caída, la de la cúpula de siempre en esas coordenadas, en alturas del monitor
        # que se ve a cada lado (escala_v: px por altura), y por la derecha CAIDA_DER veces más
        v = np.where(x < pcx, (x - pcx) / pcx * PLANETA_X, (x - pcx) / max(w - pcx, 1.0) * (1 - PLANETA_X))
        h_izq, h_der = self._altos_bordes()
        self.escala_v = (h_izq + (h_der - h_izq) * smoothstep(-0.1, 0.4, v)).astype(F32)
        caida = (RADIO_PLANETA - np.sqrt(RADIO_PLANETA**2 - v**2)) * ASPECTO * self.escala_v
        caida = caida * (1 + (CAIDA_DER - 1) * smoothstep(0.0, 0.3, v))
        d_fuego = float(np.interp(fx, x, caida))
        self.cresta_y = y_campamento - d_fuego
        perfil = self.cresta_y + caida
        for lx, alto, ancho in LOMAS:
            perfil -= alto * k * np.exp(-(((x - m.fx(lx)) / (ancho * k)) ** 2))
        r = Ruido(1)
        rug = r.fbm(x / (150 * k), np.full_like(x, 3.7), 5) * 8 * k + r.fbm(x / (21 * k), np.full_like(x, 9.1), 3) * 1.8 * k
        calma = 1 - 0.8 * np.exp(-(((x - (m.fx(HOGUERA_X) + 170 * k)) / (330 * k)) ** 2))  # campamento en llano
        # cupula: el suelo de cerca (donde se apoyan los objetos y le da la luz del suelo); perfil: la línea que se ve
        # contra el cielo (la cúpula o, a los lados, una colina lejana): ahí acaba el cielo y van los 0° (escena.py)
        self.cupula = (perfil + rug * calma).astype(F32)
        self.e_montana = float(np.interp(m.fx(MONTANA_CENTRO), x, self.escala_v)) / m.h_ref  # (K3: 1 en un monitor)
        self.colinas = self._colinas() if COLINAS_ON else []
        self.montana = self._montana() if (MONTANA_ON and COLINAS_ON) else []
        if solo_curvas:
            return
        self.perfil = self.cupula.copy()
        for yc, _ in self.colinas:  # lo más alto de las dos, con la esquina suavizada (~4 px)
            s_ = 4 * k
            a, b = self.perfil, yc
            self.perfil = (np.minimum(a, b) - s_ * np.log1p(np.exp(-np.abs(a - b) / s_)) * 0.6).astype(F32)
        self.perfil = np.minimum(self.perfil, self.cupula).astype(F32)
        self.altura = self.perfil[None, :] - self.yy  # > 0: cielo
        self.terreno = np.clip(0.5 - self.altura, 0, 1).astype(F32)
        self.terreno_cupula = np.clip(0.5 - (self.cupula[None, :] - self.yy), 0, 1).astype(F32)
        self.lejos_a, self.lejos_h, self.lejos_lado, self.lejos_roca = self._lejos()

    def _altos_bordes(self):
        """(K3) El alto, en px del lienzo, del monitor que se ve en el borde izquierdo y en el derecho (en un monitor,
        el suyo en los dos)."""
        m = self.m
        if not m.monitores:
            return float(m.h_ref), float(m.h_ref)
        izq = min(m.monitores.values(), key=lambda r: r[0])
        der = max(m.monitores.values(), key=lambda r: r[0] + r[3] * r[2])
        return float(izq[4] * izq[2]), float(der[4] * der[2])

    def _colinas(self):
        """Las bandas de colinas: [(y de su cima por columna, bruma)]. Lejos del campamento: a los lados. (K3) Bajo la
        cresta, en alturas del monitor que las ve (escala_v), como la cúpula."""
        h, k, x, m = self.escala_v, self.k, self.x, self.m
        lados = smoothstep(0.12, 0.30, np.abs(m.ux(x) - PLANETA_X))  # junto a la cresta, nunca (ni sobre el campamento)
        out = []
        for baja, onda, bruma, sem in COLINAS:
            r = Ruido(sem)
            o = r.fbm(x / (420 * k), np.full_like(x, 1.3 * sem), 4) * 1.4 + 0.35 * r.fbm(x / (90 * k), np.full_like(x, 2.1), 3)
            y = self.cresta_y + baja * h + onda * h * o + (1 - lados) * 0.12 * h
            out.append((y.astype(F32), bruma))
        return out

    def _montana(self):
        """Las crestas de la montaña: [(y de su cima por columna, bruma, roca, semilla)]. Picos con laderas rectas
        (no lomas redondas), dentados con ruido de crestas; la base, por debajo de las colinas (que la tapan)."""
        k, x, m = self.k, self.x, self.m
        base = np.min([yc for yc, _ in self.colinas], axis=0) if self.colinas else self.cupula
        self._base_m = base + 10 * k  # (la colina más lejana tapa su pie)
        out = []
        xc = m.fx(MONTANA_CENTRO)  # (el centro, en su acimut de siempre: el Sol de invierno se pone tras ella)
        # (K3) como todo el fondo, en alturas del monitor que la ve (en la panorámica, el externo: ×1,5 aprox.), y los
        # anchos en px de un monitor (antes, del ancho de la panorámica: el doble de ancha que alta)
        e = (MONTANA_ESCALA if m.fisico else 1.0) * self.e_montana
        if len(m.monitores) > 1:  # (K3, el usuario) en la panorámica, sobre las colinas de la derecha: su ladera
            xc, e = self._montana_al_borde(e)  # derecha acaba justo en el borde de la pantalla
        ke = k * e
        ancho = 1920 * k * e
        ref = 1920 * k * MONTANA_CENTRO  # (el dentado, con la montaña: la misma forma que en un monitor)
        for picos, bruma, roca, sem in MONTANA:
            r = Ruido(sem)
            alto = np.zeros_like(x)
            for px, al, an in picos:
                d = np.abs(x - (xc + (px - MONTANA_CENTRO) * ancho)) / (an * ancho)
                alto = np.maximum(alto, al * ke * np.clip(1 - d, 0, 1) ** 1.25)
            xm = (x - xc) / e + ref  # (el dentado, a su escala y con ella)
            dentado = r.cresta(xm / (38 * k), np.full_like(x, 0.37 * sem), 4) - 0.55
            alto = alto + (14 * ke * dentado + 16 * ke * r.fbm(xm / (110 * k), np.full_like(x, 2.9), 3)
                           + 3 * ke * r.fbm(xm / (9 * k), np.full_like(x, 1.7), 2)) * smoothstep(4 * ke, 40 * ke, alto)
            y = base + 10 * k - alto  # desde algo más abajo que las colinas (que tapan su base)
            out.append((y.astype(F32), bruma, roca, sem))
        return out

    def _montana_al_borde(self, e):
        """(K3) El centro de la montaña en la panorámica para que lo que asoma de su ladera derecha (sobre la colina
        más lejana) acabe en el borde derecho de la escena; y su escala, la del monitor que la ve allí."""
        k, x = self.k, self.x
        e = (MONTANA_ESCALA if self.m.fisico else 1.0) * float(self.escala_v[-1]) / self.m.h_ref
        ancho = 1920 * k * e
        alto = np.zeros_like(x)
        x0 = float(self.W) / 2  # (de prueba: la forma no depende de dónde esté)
        for picos, _b, _r, _s in MONTANA:
            for px, al, an in picos:
                d = np.abs(x - (x0 + (px - MONTANA_CENTRO) * ancho)) / (an * ancho)
                alto = np.maximum(alto, al * k * e * np.clip(1 - d, 0, 1) ** 1.25)
        asoma = np.nonzero(alto > 16 * k * e)[0]  # (por encima de la colina que tapa su pie, con el dentado)
        derecha = float(x[asoma[-1]]) if len(asoma) else x0
        return x0 + (self.W - 1 - derecha), e

    def _lejos(self):
        """Lo que se ve de la montaña y las colinas (cobertura, con sus arbolitos) y, por píxel, su bruma (la
        perspectiva atmosférica que pone la capa con el color del cielo del horizonte: luz.frag), hacia dónde mira la
        ladera (−1 al este … +1 al oeste: la luz rasante) y cuánto es roca (E11)."""
        a = np.zeros((self.H, self.W), F32)
        hz = np.zeros((self.H, self.W), F32)
        lado = np.zeros((self.H, self.W), F32)
        roca = np.zeros((self.H, self.W), F32)
        if not self.colinas:
            return a, hz, lado, roca
        k = self.k
        rng = rng_de(64)
        delante = self.terreno_cupula  # la cúpula tapa a las colinas
        km = k * (MONTANA_ESCALA if self.m.fisico else 1.0) * self.e_montana  # (la montaña, a su escala: K3)
        for yc, bruma, ro, sem in self.montana:  # la montaña, detrás de todo: de la cresta más lejana a la más cercana
            cob = np.clip(0.5 - (yc[None, :] - self.yy), 0, 1)
            r = Ruido(sem + 10)
            prof = np.clip((self.yy - yc[None, :]) / (150 * km), 0, 1)  # bajando desde la cima
            # las laderas: hacia dónde mira el perfil de la cresta, y los espolones y barrancos que bajan (ruido de
            # crestas estirado hacia abajo, algo inclinado)
            pend = np.gradient(ndimage.gaussian_filter1d(yc, 6 * km))[None, :]
            espolon = r.cresta(self.xx / (26 * km) + self.yy / (70 * km) * 0.6, self.yy / (85 * km), 3)
            ld = np.clip(pend * 1.6, -1, 1) * (1 - 0.5 * prof) + (espolon - 0.6) * 2.2 * (0.4 + 0.6 * prof)
            ld = np.clip(ld, -1, 1)
            # la niebla de los valles: más bruma hacia abajo y en lo hondo de los barrancos
            br = bruma + (1 - bruma) * (0.5 * smoothstep(0.35, 1.0, prof) + 0.3 * (1 - espolon) * prof) - 0.12 * (espolon - 0.6) * (1 - bruma)
            rc = ro * np.clip(1 - prof * 1.3, 0, 1) * (0.6 + 0.4 * espolon)
            if ro < 0.3:  # la cresta de delante: coníferas al pie y por la ladera

                def coniferas(ctx, yc=yc):
                    xs = 0.0
                    while xs < self.W:
                        xs += rng.uniform(4, 16) * km
                        xi = int(min(xs, self.W - 1))
                        if yc[xi] > self._base_m[xi] - 4 * km:
                            continue
                        y0_ = yc[xi] + rng.uniform(6, 90) * km
                        al_ = rng.uniform(7, 16) * km
                        ctx.move_to(xs, y0_ - al_)
                        ctx.line_to(xs - al_ * 0.22, y0_)
                        ctx.line_to(xs + al_ * 0.22, y0_)
                        ctx.close_path()
                        ctx.fill()
                con = self.mascara(coniferas) * cob
                br = br * (1 - 0.55 * con)
                ld = ld * (1 - con) + 0.4 * con * np.sign(ld + 1e-3)
                rc = rc * (1 - con)
            cob = cob * (1 - delante)
            a = a * (1 - cob) + cob
            hz = hz * (1 - cob) + np.clip(br, 0, 1) * cob
            lado = lado * (1 - cob) + ld * cob
            roca = roca * (1 - cob) + rc * cob
        for i, (yc, bruma) in enumerate(self.colinas):  # de la más lejana a la más cercana: cada una tapa a la de detrás
            cob = np.clip(0.5 - (yc[None, :] - self.yy), 0, 1)

            def arbolitos(ctx, yc=yc):
                xs = 0.0
                while xs < self.W:
                    xs += rng.uniform(25, 140) * k
                    xi = int(min(xs, self.W - 1))
                    if yc[xi] > self.cupula[xi] - 6 * k:  # solo donde la colina se ve
                        continue
                    alto = rng.uniform(8, 20) * k * (0.55 + 0.45 * (1 - bruma))
                    ctx.set_line_width(max(0.8, 0.12 * alto))
                    ctx.move_to(xs, yc[xi] + 2 * k)
                    ctx.line_to(xs, yc[xi] - alto * 0.45)
                    ctx.stroke()
                    ctx.arc(xs, yc[xi] - alto * 0.62, alto * rng.uniform(0.24, 0.36), 0, TAU)
                    ctx.fill()
            cob = np.maximum(cob, self.mascara(arbolitos))
            br = np.full_like(cob, bruma)
            if self.montana and i == len(self.colinas) - 1:  # olivares: hileras de olivos en la colina más cercana
                ro_ = rng_de(65)

                def olivos(ctx, yc=yc):
                    for fila in range(7):
                        dy_ = (3 + fila * 5.5) * k
                        paso = (11 + fila * 1.3) * k
                        xs = self.m.fx(OLIVARES[0]) + (fila % 2) * paso * 0.5
                        while xs < self.m.fx(OLIVARES[1]):
                            xi = int(min(xs, self.W - 1))
                            rr = (1.5 + 0.25 * fila) * k * ro_.uniform(0.8, 1.2)
                            ctx.arc(xs + ro_.normal(0, 0.6 * k), yc[xi] + dy_, rr, 0, TAU)
                            ctx.fill()
                            xs += paso * ro_.uniform(0.9, 1.1)
                oli = self.mascara(olivos)
                bajo = np.clip((self.yy - yc[None, :]) / k + 3, 0, 1)  # solo por debajo de la cima de la colina
                oli = oli * bajo
                cob = np.maximum(cob, oli)
                br = br * (1 - 0.45 * oli)
            cob = cob * (1 - delante)
            a = a * (1 - cob) + cob
            hz = hz * (1 - cob) + br * cob
            lado = lado * (1 - cob)
            roca = roca * (1 - cob)
        # una sola cobertura para lo que no es cielo (si no, en el píxel del borde asoma el suelo: una raya oscura)
        self.terreno = np.maximum(self.terreno, np.clip(a + self.terreno_cupula, 0, 1)).astype(F32)
        a = np.clip(self.terreno - self.terreno_cupula, 0, 1)
        return a.astype(F32), hz.astype(F32), lado.astype(F32), roca.astype(F32)

    def suelo_y(self, x):
        """El suelo de cerca (la cúpula) en esa x: donde se apoyan los objetos."""
        return float(np.interp(x, self.x, self.cupula))

    def horizonte_y(self, x):
        """La línea que se ve contra el cielo en esa x (la cúpula o una colina)."""
        return float(np.interp(x, self.x, self.perfil))

    def mascara(self, dibujar):
        surf = cairo.ImageSurface(cairo.FORMAT_A8, self.W, self.H)
        ctx = cairo.Context(surf)
        ctx.set_source_rgba(0, 0, 0, 1)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        dibujar(ctx)
        surf.flush()
        datos = np.ndarray((self.H, surf.get_stride()), np.uint8, surf.get_data())
        return datos[:, : self.W].astype(F32) / 255


# ─────────────────────────── espiral y frase ───────────────────────────


class Espiral:
    """Espiral recorrida en el sentido de las agujas del reloj hacia dentro: la frase termina junto a la
    estrella. Paso constante bajo la frase; por fuera se abre y se desvanece."""

    def __init__(self, lz):
        self.cx, self.cy = lz.m.fx(ESPIRAL_CENTRO[0]), lz.m.fy(ESPIRAL_CENTRO[1])
        # (fase F: una inscripción, no un objeto del paisaje: con los píxeles de antes en su monitor, para que se lea)
        self.k = k = lz.k * lz.m.escala_en(self.cx, self.cy)
        self.b = ESPIRAL_PASO * k / TAU
        self.r_in = ESPIRAL_RADIO_INTERIOR * k
        self.fd = Pango.FontDescription.from_string(f"{FUENTE} {TAM_FUENTE * k:.2f}px")
        self.fo = cairo.FontOptions()
        self.fo.set_hint_style(cairo.HINT_STYLE_NONE)
        self.fo.set_hint_metrics(cairo.HINT_METRICS_OFF)
        self.fo.set_antialias(cairo.ANTIALIAS_GRAY)
        surf = cairo.ImageSurface(cairo.FORMAT_A8, 8, 8)
        lay = self._layout(cairo.Context(surf), FRASE)
        self.letras = []
        byte = 0
        for i, ch in enumerate(FRASE):
            pos = lay.index_to_pos(byte)
            self.letras.append((ch, pos.x / Pango.SCALE + i * ESPACIADO_LETRAS * k, pos.width / Pango.SCALE))
            byte += len(ch.encode())
        self.largo = self.letras[-1][1] + self.letras[-1][2]
        self.r_texto = math.sqrt(2 * self.b * self.largo + self.r_in**2) + 2 * k
        self.r_fin = 11 * k
        dpsi = 0.0005
        r, rs = self.r_fin, []
        while len(rs) < 200000:
            rs.append(r)
            if len(rs) * dpsi > (self.r_texto - self.r_fin) / self.b + TAU * ESPIRAL_COLA_VUELTAS:
                break
            r += self.b * (1 + 1.6 * max(0.0, r - self.r_texto) / (ESPIRAL_PASO * k)) * dpsi
        self.r = np.array(rs)
        self.psi = np.arange(len(rs)) * dpsi
        self.dr = np.gradient(self.r, dpsi)
        self.s = np.concatenate([[0], np.cumsum(np.sqrt(self.r**2 + self.dr**2)[:-1] * dpsi)])
        self.r_fuera = float(self.r[-1])
        self.s_fin_texto = float(np.interp(self.r_in, self.r, self.s))
        self.fase = math.pi * 0.9 + (self.r_fin - 11 * k) / self.b  # misma orientación aunque cambie r_fin

    def _layout(self, ctx, texto):
        lay = PangoCairo.create_layout(ctx)
        PangoCairo.context_set_font_options(lay.get_context(), self.fo)
        lay.set_font_description(self.fd)
        lay.set_text(texto, -1)
        return lay

    def punto_s(self, s):
        psi = float(np.interp(s, self.s, self.psi))
        r = float(np.interp(psi, self.psi, self.r))
        dr = float(np.interp(psi, self.psi, self.dr))
        a = self.fase - psi
        x, y = self.cx + r * math.cos(a), self.cy + r * math.sin(a)
        return x, y, math.atan2(-dr * math.sin(a) + r * math.cos(a), -dr * math.cos(a) - r * math.sin(a))

    def trazo(self, lz):
        def dibujar(ctx):
            ctx.set_line_width(0.75 * self.k)
            for i, s in enumerate(np.linspace(0, self.s[-1], 2000)):
                x, y, _ = self.punto_s(s)
                (ctx.move_to if i == 0 else ctx.line_to)(x, y)
            ctx.stroke()

        m = lz.mascara(dibujar)
        r = np.hypot(lz.xx - self.cx, lz.yy - self.cy)
        cola = 1 - smoothstep(self.r_texto - 4 * self.k, self.r_fuera, r) ** 0.7
        return m * smoothstep(self.r_fin, self.r_fin + 22 * self.k, r) * cola

    def texto(self, lz):
        k = self.k

        def dibujar(ctx):
            for ch, x, w in self.letras:
                if ch == " ":
                    continue
                px, py, ang = self.punto_s(self.s_fin_texto + self.largo - (x + w / 2))
                ctx.save()
                ctx.translate(px, py)
                ctx.rotate(ang)
                lay = self._layout(ctx, ch)
                ctx.move_to(-w / 2, -lay.get_baseline() / Pango.SCALE - 2.6 * k)
                PangoCairo.show_layout(ctx, lay)
                ctx.restore()

        return lz.mascara(dibujar)


# ─────────────────────────── K6.2: la frase grabada en la roca ───────────────────────────


def mensajes():
    """Los tres mensajes de K6.2 (MENSAJES), con lo que diga [mensajes] de ajustes.toml por encima."""
    try:
        import avisos as av
        cfg = av.config().get("mensajes", {})
    except Exception:  # (sin configuración legible, los de siempre)
        cfg = {}
    return {**MENSAJES, **{k_: v for k_, v in cfg.items() if k_ in MENSAJES}}


class Grabado:
    """La frase tallada en espiral en la cara de la roca grande del primer plano (K6.2), como dejada hace mucho: letras
    romanas pequeñas; cada surco, oscuro por arriba (la luz viene de arriba) y con su filo claro por abajo; gastadas a
    trozos (unas casi borradas). Se lee de fuera hacia dentro, en el sentido de las agujas del reloj, en una cara algo
    inclinada (la espiral, achatada: GRABADO["aspecto"]). Va en los fotogramas, casi invisible; la capa en vivo enciende
    los surcos al contemplar (máscara: grabado, grabado_xy en cielo.npz)."""

    def __init__(self, cx, cy, k, texto):
        G = GRABADO
        self.cx, self.cy, self.k, self.texto = cx, cy, k, texto
        self.asp = G["aspecto"]
        self.fd = Pango.FontDescription.from_string(f"{G['fuente']} {G['tam'] * k:.2f}px")
        self.fo = cairo.FontOptions()
        self.fo.set_hint_style(cairo.HINT_STYLE_NONE)
        self.fo.set_hint_metrics(cairo.HINT_METRICS_OFF)
        self.fo.set_antialias(cairo.ANTIALIAS_GRAY)
        lay = self._layout(cairo.Context(cairo.ImageSurface(cairo.FORMAT_A8, 8, 8)), texto)
        self.letras, byte = [], 0
        for i, ch in enumerate(texto):
            pos = lay.index_to_pos(byte)
            self.letras.append((ch, pos.x / Pango.SCALE + i * G["espaciado"] * k, pos.width / Pango.SCALE))
            byte += len(ch.encode())
        self.largo = self.letras[-1][1] + self.letras[-1][2]
        b = G["paso"] * k / TAU
        dpsi = 0.002
        psi = np.arange(0, 200, dpsi)
        r = G["r_in"] * k + b * psi
        s_c = np.concatenate([[0], np.cumsum(np.sqrt(r**2 + b**2)[:-1] * dpsi)])  # (en círculo, para la orientación)
        self.fase = -math.pi * 0.5 + float(psi[int(np.searchsorted(s_c, self.largo))])  # la primera letra, arriba
        a = self.fase - psi  # la espiral, achatada (la cara, inclinada hacia atrás); las letras, no (que se lean)
        dx, dy = b * np.cos(a) + r * np.sin(a), self.asp * (b * np.sin(a) - r * np.cos(a))
        s = np.concatenate([[0], np.cumsum(np.hypot(dx, dy)[:-1] * dpsi)])
        n = int(np.searchsorted(s, self.largo + 2 * k)) + 2
        self.psi, self.r, self.s, self.b = psi[:n], r[:n], s[:n], b
        self.r_fuera = float(self.r[-1]) + G["tam"] * k  # (con la altura de las letras)
        rng = np.random.default_rng([SEMILLA, 620])
        # lo gastado: cada letra, su hondura (unas casi borradas, a rachas: el agua y el liquen no van letra a letra)
        racha = np.convolve(rng.uniform(0, 1, len(texto) + 6), np.ones(5) / 5, "same")[3 : 3 + len(texto)]
        self.hondo = np.clip(0.35 + 1.1 * racha + rng.normal(0, 0.12, len(texto)), 0.15, 1.0)

    def _layout(self, ctx, texto):
        lay = PangoCairo.create_layout(ctx)
        PangoCairo.context_set_font_options(lay.get_context(), self.fo)
        lay.set_font_description(self.fd)
        lay.set_text(texto, -1)
        return lay

    def ancho_roca(self):
        """El ancho que pide la roca para que la cara quepa (con margen)."""
        return 2 * self.r_fuera * GRABADO["margen"]

    def alto_cara(self):
        return 2 * self.r_fuera * self.asp

    def letras_en(self, ctx, dx=0.0, dy=0.0, color=None, alfa=1.0, solo=None):
        """Las letras (rellenas) en ctx, desplazadas (dx, dy) en la pantalla; con color, cada una con su hondura. solo:
        solo esa letra (su índice)."""
        k = self.k
        for i, (ch, x, w) in enumerate(self.letras):
            if ch == " " or (solo is not None and i != solo):
                continue
            s_ = self.largo - (x + w / 2)  # de dentro (s = 0) hacia fuera: la primera letra, la de fuera
            psi = float(np.interp(s_, self.s, self.psi))
            r = float(np.interp(psi, self.psi, self.r))
            a = self.fase - psi
            b, q = self.b, self.asp
            ang = math.atan2(q * (-b * math.sin(a) + r * math.cos(a)), -b * math.cos(a) - r * math.sin(a))
            ctx.save()
            ctx.translate(self.cx + dx + r * math.cos(a), self.cy + dy + q * r * math.sin(a))
            ctx.rotate(ang)
            lay = self._layout(ctx, ch)
            ctx.move_to(-w / 2, -lay.get_baseline() / Pango.SCALE + 0.35 * GRABADO["tam"] * k)
            if color is not None:
                ctx.set_source_rgba(*color, alfa * float(self.hondo[i]))
            PangoCairo.show_layout(ctx, lay)
            ctx.restore()

    def tallar(self, ctx):
        """Sobre la roca ya pintada (solo donde hay roca: ATOP): filo claro abajo, surco oscuro encima."""
        k, G = self.k, GRABADO
        ctx.save()
        ctx.set_operator(cairo.OPERATOR_ATOP)
        self.letras_en(ctx, 0, 0.6 * k, (0.80, 0.77, 0.70), G["filo"])
        self.letras_en(ctx, 0, -0.15 * k, (0.10, 0.09, 0.08), G["surco"])
        ctx.restore()

    def mascara(self):
        """(máscara uint8 de las letras con su hondura, orden uint8, x0, y0): lo que la capa enciende al contemplar, y
        en qué orden (de la primera letra, 0, a la última, 255: la luz recorre la frase)."""
        R = int(self.r_fuera + 4 * self.k)
        x0, y0 = int(self.cx) - R, int(self.cy - R * self.asp) - 2
        w, h = 2 * R, int(2 * R * self.asp) + 4

        def pintar(solo=None):
            surf = cairo.ImageSurface(cairo.FORMAT_A8, w, h)
            self.letras_en(cairo.Context(surf), -x0, -y0, (0, 0, 0), 1.0, solo)
            surf.flush()
            return np.ndarray((h, surf.get_stride()), np.uint8, surf.get_data())[:, :w].copy()

        m = pintar()
        orden = np.zeros((h, w), F32)
        mejor = np.zeros((h, w), np.uint8)
        n = max(1, len(self.letras) - 1)
        for i, (ch, _, _) in enumerate(self.letras):
            if ch != " ":
                mi = pintar(i)
                sel = mi > mejor
                orden[sel], mejor[sel] = i / n, mi[sel]
        return m, (orden * 255).astype(np.uint8), x0, y0


# ─────────────────────────── formas orgánicas ───────────────────────────


def blob(ctx, rng, cx, cy, rx, ry, rugosidad=0.18, ang=0.0, n=40):
    """Contorno cerrado irregular (rocas, piedras, matas)."""
    armonicos = [(h, rng.normal(0, rugosidad / h), rng.uniform(0, TAU)) for h in range(2, 7)]
    ca, sa = math.cos(ang), math.sin(ang)
    for i in range(n + 1):
        t = TAU * i / n
        r = 1 + sum(a * math.sin(h * t + f) for h, a, f in armonicos)
        x, y = math.cos(t) * rx * r, math.sin(t) * ry * r
        px, py = cx + x * ca - y * sa, cy + x * sa + y * ca
        (ctx.move_to if i == 0 else ctx.line_to)(px, py)
    ctx.close_path()
    ctx.fill()


def racimo(ctx, rng, x, y, tam, k, color):
    """Hojas en un racimo irregular: muchas hojitas con huecos."""
    for _ in range(int(rng.integers(7, 18))):
        c = np.clip(np.asarray(color) * rng.uniform(0.75, 1.2), 0, 1)
        ctx.set_source_rgb(*c)
        ox, oy = rng.normal(0, tam * 0.7), rng.normal(0, tam * 0.45) - tam * 0.2
        ctx.save()
        ctx.translate(x + ox, y + oy)
        ctx.rotate(rng.uniform(0, TAU))
        ctx.scale(rng.uniform(1.1, 2.4) * k, rng.uniform(0.6, 1.1) * k)
        ctx.arc(0, 0, 1, 0, TAU)
        ctx.restore()
        ctx.fill()


def arbol(ctx, rng, x, yb, alto, grosor, k, niveles=4, hojas=True, sesgo=0.0, copa=(0.45, 0.97),
          corteza=(0.30, 0.22, 0.16), hoja=(0.17, 0.25, 0.12), hijos=(2, 4)):
    """Árbol de ramas asimétricas: tronco que serpentea, ramas que tienden a subir y racimos de hojas."""

    def rama(x, y, ang, largo, ancho, nivel):
        n = max(3, int(largo / (5 * k)))
        pts, angs = [(x, y)], [ang]
        a = ang
        for _ in range(n):
            a += rng.normal(0, 0.11) + (-math.pi / 2 - a) * (0.06 if nivel else 0.12) + sesgo * 0.015
            x += math.cos(a) * largo / n
            y += math.sin(a) * largo / n
            pts.append((x, y))
            angs.append(a)
        ctx.set_source_rgb(*corteza)
        for i in range(n):
            ctx.set_line_width(max(0.5 * k, ancho * (1 - 0.7 * i / n)))
            ctx.move_to(*pts[i])
            ctx.line_to(*pts[i + 1])
            ctx.stroke()
        if nivel < niveles and largo > 7 * k:
            lo, hi = copa if nivel == 0 else (0.3, 0.95)
            for _ in range(int(rng.integers(*hijos)) + (2 if nivel == 0 else 0)):
                t = rng.uniform(lo, hi)
                i = min(n, int(t * n))
                lado = 1 if rng.random() < 0.5 + sesgo * 0.3 else -1
                da = lado * rng.uniform(0.3, 0.95) * (1.15 if lado > 0 else 0.85)
                rama(*pts[i], angs[i] + da, largo * rng.uniform(0.38, 0.7) * (1.1 - 0.4 * t),
                     ancho * (1 - 0.7 * t) * rng.uniform(0.45, 0.7), nivel + 1)
        if hojas and nivel >= niveles - 1:
            for _ in range(int(rng.integers(1, 4))):
                i = n - int(rng.integers(0, max(1, n // 2)))
                racimo(ctx, rng, *pts[min(i, n)], rng.uniform(3, 6.5) * k, k, hoja)

    rama(x, yb, -math.pi / 2 + rng.normal(0, 0.04), alto, grosor, 0)


def arbusto(ctx, rng, x, yb, ancho, alto, k, hoja=(0.15, 0.22, 0.11)):
    ctx.set_source_rgb(0.25, 0.19, 0.13)
    for _ in range(int(rng.integers(4, 8))):
        a = -math.pi / 2 + rng.normal(0, 0.6)
        largo = alto * rng.uniform(0.5, 1.1)
        ctx.set_line_width(0.8 * k)
        ctx.move_to(x + rng.normal(0, ancho * 0.15), yb)
        ctx.line_to(x + math.cos(a) * largo, yb + math.sin(a) * largo)
        ctx.stroke()
    for _ in range(int(ancho * alto / (14 * k * k)) + 6):
        u, v = rng.uniform(-1, 1), rng.uniform(0, 1)
        if u * u + (1 - v) ** 2 * 0.9 > 1.05:
            continue
        racimo(ctx, rng, x + u * ancho, yb - v * alto, rng.uniform(2, 4) * k, k, hoja)


def tronco(ctx, a, b, r, k, corteza=(0.38, 0.27, 0.18), corte=True):
    ctx.set_source_rgb(*corteza)
    ctx.set_line_width(2 * r)
    ctx.set_line_cap(cairo.LINE_CAP_BUTT)
    ctx.move_to(*a)
    ctx.line_to(*b)
    ctx.stroke()
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_source_rgb(*(np.array(corteza) * 0.75))  # vetas
    ctx.set_line_width(0.5 * k)
    for o in (-0.5, 0.15, 0.6):
        ctx.move_to(a[0], a[1] + o * r)
        ctx.line_to(b[0], b[1] + o * r)
        ctx.stroke()
    if corte:  # la cara cortada, con anillos
        ang = math.atan2(b[1] - a[1], b[0] - a[0])
        ctx.save()
        ctx.translate(*a)
        ctx.rotate(ang)
        ctx.scale(0.45, 1)
        ctx.set_source_rgb(0.62, 0.48, 0.32)
        ctx.arc(0, 0, r, 0, TAU)
        ctx.fill()
        ctx.set_source_rgb(0.48, 0.36, 0.24)
        ctx.set_line_width(0.45 * k / 0.45)
        for rr in (0.35, 0.7):
            ctx.new_sub_path()
            ctx.arc(0, 0, r * rr, 0, TAU)
            ctx.stroke()
        ctx.restore()


def taza(ctx, x, y, k):
    ctx.set_source_rgb(0.55, 0.22, 0.18)
    ctx.rectangle(x - 1.8 * k, y - 4 * k, 3.6 * k, 4 * k)
    ctx.fill()
    ctx.set_line_width(0.6 * k)
    ctx.arc(x + 2.4 * k, y - 2 * k, 1.1 * k, -1.3, 1.3)
    ctx.stroke()


# ─────────────────────────── elementos de la loma (fase E, paso E5) ───────────────────────────

VALLA_DESDE = 430  # dónde empieza la valla (px a 1080p desde la hoguera; el telescopio está a 338)
MADERA = (0.40, 0.29, 0.19)


def valla(ctx, rng, xs, suelo_y, k, alto=17.0, fin=False):
    """Valla de madera por la cresta (docs/estilo.md §4): postes (alguno algo torcido) con dos travesaños. fin: el
    primer poste es donde se acaba (a la izquierda): más bajo y vencido hacia fuera, y el travesaño de abajo de ese tramo,
    caído (de un extremo al suelo)."""
    postes = []
    for i, x in enumerate(xs):
        yb = suelo_y(x) + 1.5 * k
        inc = rng.normal(0, 0.035) + (rng.choice((-1, 1)) * rng.uniform(0.07, 0.13) if rng.random() < 0.12 else 0)
        al = alto * k * rng.uniform(0.92, 1.08)
        if fin and i == 0:
            inc, al = -0.32, al * 0.82
        elif fin and i == 1:
            inc = -0.06
        postes.append((x, yb, x + math.sin(inc) * al, yb - math.cos(inc) * al))
    for f, ancho in ((0.36, 1.5), (0.76, 1.7)):  # los travesaños, de poste en poste
        for j, ((xa, ya, txa, tya), (xb, yb, txb, tyb)) in enumerate(zip(postes, postes[1:])):
            ctx.set_source_rgb(*np.clip(np.array(MADERA) * rng.uniform(0.8, 1.1), 0, 1))
            ctx.set_line_width(ancho * k)
            pa = (xa + (txa - xa) * f, ya + (tya - ya) * f)
            pb = (xb + (txb - xb) * f, yb + (tyb - yb) * f)
            if fin and j == 0 and f < 0.5:  # el de abajo del último tramo, caído: colgando del poste y apoyado en el suelo
                xs_ = xa + (xb - xa) * 0.12
                pa = (xs_, suelo_y(xs_) + 0.6 * k)
            ctx.move_to(*pa)
            ctx.line_to(pb[0], pb[1] + rng.normal(0, 0.4) * k)
            ctx.stroke()
    for x, yb, tx, ty in postes:
        ctx.set_source_rgb(*np.clip(np.array(MADERA) * rng.uniform(0.75, 1.05), 0, 1))
        ctx.set_line_width(2.6 * k)
        ctx.set_line_cap(cairo.LINE_CAP_BUTT)
        ctx.move_to(x, yb)
        ctx.line_to(tx, ty)
        ctx.stroke()
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    return postes


def farola(ctx, x, y, k):
    """El poste de madera con brazo y el farol colgado (su luz la pone la capa al anochecer; en Navidad, su corona)."""
    ctx.set_source_rgb(0.30, 0.21, 0.13)
    ctx.rectangle(x - 2 * k, y - 62 * k, 4 * k, 62 * k)
    ctx.fill()
    ctx.rectangle(x - 4 * k, y - 60 * k, 26 * k, 3 * k)
    ctx.fill()
    ctx.set_line_width(1.1 * k)  # el tirante
    ctx.move_to(x + 1.5 * k, y - 48 * k)
    ctx.line_to(x + 13 * k, y - 58.5 * k)
    ctx.stroke()
    lx, ly = x + 19 * k, y - 57 * k
    ctx.set_source_rgb(0.12, 0.12, 0.12)
    ctx.set_line_width(0.8 * k)
    ctx.move_to(lx, ly)
    ctx.line_to(lx, ly + 5 * k)
    ctx.stroke()
    ctx.set_source_rgb(0.62, 0.52, 0.34)  # el cristal (de noche, encendido por la capa)
    ctx.rectangle(lx - 3.2 * k, ly + 6 * k, 6.4 * k, 9 * k)
    ctx.fill()
    ctx.set_source_rgb(0.14, 0.13, 0.12)
    ctx.set_line_width(0.9 * k)
    ctx.rectangle(lx - 3.5 * k, ly + 5.5 * k, 7 * k, 10 * k)
    ctx.stroke()
    ctx.move_to(lx, ly + 5.5 * k)
    ctx.line_to(lx, ly + 15.5 * k)
    ctx.stroke()
    ctx.rectangle(lx - 4.5 * k, ly + 4 * k, 9 * k, 2 * k)  # el sombrerete y la base
    ctx.fill()
    ctx.rectangle(lx - 4 * k, ly + 15 * k, 8 * k, 1.5 * k)
    ctx.fill()


def _contorno_roca(rng, x, yb, rx, ry, n, cara=False):
    """El contorno de una roca con aristas (E10): un polígono sobre la elipse, con los radios desiguales y la parte de
    arriba algo aplanada (caras), no un pan liso. K3: asimétrica (un lado más alto, la cara de arriba inclinada, la
    joroba fuera del centro) y con los lados quebrados (cada arista, partida y desplazada: no rectas de regla)."""
    pts = []
    a0 = rng.uniform(0, TAU)
    alto_lado = rng.uniform(-0.4, 0.4) * (0.3 if cara else 1)  # un lado más alto que el otro
    plano = rng.uniform(0.6, 0.85) if not cara else 0.97  # dónde empieza la cara de arriba
    inclina = rng.uniform(-0.25, 0.25) * (0.4 if cara else 1)  # y lo inclinada que va
    for i in range(n):
        a = a0 + TAU * i / n + rng.uniform(-0.3, 0.3) * TAU / n
        r = rng.uniform(0.78, 1.1) if not cara else rng.uniform(0.9, 1.07)  # (la grabada: una cara ancha, de frente)
        if cara:  # (más cuadrada: la cara llega a los lados)
            ca, sa = math.cos(a), math.sin(a)
            r /= max(1e-3, (abs(ca) ** 2.6 + abs(sa) ** 2.6) ** (1 / 2.6))
            r = min(r, 1.18)
        px, py = math.cos(a) * rx * r, math.sin(a) * ry * r
        if py < 0:
            py *= 1 + alto_lado * px / rx
        tope = -(plano + inclina * px / rx) * ry
        if py < tope:  # lo de arriba, más plano (una cara)
            py = tope + (py - tope) * 0.45
        pts.append((x + px, yb + ry * 0.1 + py))
    out = []
    for i in range(n):  # las aristas, quebradas
        (ax, ay), (bx, by) = pts[i], pts[(i + 1) % n]
        dx, dy = bx - ax, by - ay
        L = math.hypot(dx, dy) + 1e-6
        t = rng.uniform(0.35, 0.65)
        d = rng.normal(0, 0.07) * L
        out.append((ax, ay))
        out.append((ax + dx * t - dy / L * d, ay + dy * t + dx / L * d))
    return out


def roca(ctx, rng, x, yb, ancho, k, alto=None, pegada=True, despues=None):
    """Roca medio enterrada (E10: textura, aristas, grietas, liquen y musgo): un contorno con caras, cada cara con su
    tono (las de arriba más claras), grietas oscuras con su filo claro, motas, manchas de liquen arriba y musgo al pie.
    La parte de abajo, cortada por el suelo (la luz del Sol le encenderá el borde del lado del Sol; la capa, su
    sombra). alto: el alto fijo (· ancho); pegada: con otra piedra pegada si es grande; despues(ctx): lo que se pinta
    sobre la roca antes de las motas (el grabado de K6.2)."""
    rx, ry = ancho / 2, ancho * (rng.uniform(0.28, 0.56) if alto is None else alto)  # (K3: unas más chatas, otras más altas)
    col = np.array((0.48, 0.45, 0.41)) * rng.uniform(0.82, 1.12) + rng.normal(0, 0.015, 3)
    gr = cairo.LinearGradient(0, yb - ry, 0, yb)
    gr.add_color_stop_rgb(0, *np.clip(col * 1.12, 0, 1))
    gr.add_color_stop_rgb(1, *np.clip(col * 0.62, 0, 1))
    ctx.save()
    ctx.rectangle(x - 2 * rx, yb - 3 * ry, 4 * rx, 3 * ry + 0.5 * k)
    ctx.clip()
    piezas = [(x, yb, rx, ry)]
    if ancho > 60 * k and pegada:  # las grandes, con otra piedra pegada (que no sean panes)
        u = rng.choice((-1, 1))
        piezas.append((x + u * rx * 0.6, yb + ry * 0.12, rx * rng.uniform(0.4, 0.55), ry * rng.uniform(0.6, 0.8)))
    detalle = ancho > 22 * k
    for (px_, py_, rx_, ry_) in piezas:
        n = int(np.clip(ancho / k / 14, 5, 9)) if detalle else 16
        n = n + 3 if not pegada else n
        pts = _contorno_roca(rng, px_, py_, rx_, ry_, n, cara=not pegada) if detalle else None
        n = len(pts) if pts else n
        ctx.set_source(gr)
        if pts is None:
            blob(ctx, rng, px_, py_ + ry_ * 0.12, rx_, ry_, 0.15, rng.uniform(-0.08, 0.08))
            continue
        ctx.move_to(*pts[0])
        for q in pts[1:]:
            ctx.line_to(*q)
        ctx.close_path()
        ctx.fill_preserve()
        ctx.save()
        ctx.clip()
        # las caras: un vértice interior (la arista de arriba) unido a cada lado del contorno, con tonos distintos
        cxv, cyv = px_ + rng.uniform(-0.25, 0.25) * rx_, py_ - ry_ * rng.uniform(0.35, 0.6)
        for i in range(n):
            a, b = pts[i], pts[(i + 1) % n]
            mx, my = (a[0] + b[0]) / 2 - cxv, (a[1] + b[1]) / 2 - cyv
            arriba = max(0.0, -my / (abs(mx) + abs(my) + 1e-6))  # las que miran arriba, más claras
            f = 0.86 + 0.24 * arriba + rng.uniform(-0.06, 0.06)
            ctx.set_source_rgba(*np.clip(col * f, 0, 1), 0.55)
            ctx.move_to(cxv, cyv)
            ctx.line_to(*a)
            ctx.line_to(*b)
            ctx.close_path()
            ctx.fill()
        ctx.set_source_rgba(*np.clip(col * 1.2, 0, 1), 0.22)  # las aristas, un filo claro
        ctx.set_line_width(max(0.5 * k, 0.008 * ancho))
        for i in range(0, n, 2):
            ctx.move_to(cxv, cyv)
            ctx.line_to(*pts[i])
            ctx.stroke()
        if ancho > 40 * k:  # grietas: oscuras, con su filo claro debajo
            for _ in range(int(rng.integers(1, 4))):
                gx, gy = px_ + rng.uniform(-0.6, 0.6) * rx_, py_ - ry_ * rng.uniform(0.1, 0.8)
                tr = [(gx, gy)]
                ang = rng.uniform(0.3, 1.2) * rng.choice((-1, 1))
                for _ in range(int(rng.integers(3, 6))):
                    ang += rng.normal(0, 0.5)
                    l_ = rng.uniform(0.06, 0.14) * ancho
                    tr.append((tr[-1][0] + math.cos(ang) * l_, tr[-1][1] + abs(math.sin(ang)) * l_ * 0.6))
                for dy_, c_, w_ in ((0.7 * k, col * 1.3, 0.6), (0.0, col * 0.35, 1.0)):
                    ctx.set_source_rgba(*np.clip(c_, 0, 1), 0.8)
                    ctx.set_line_width(max(0.5 * k, 0.011 * ancho * w_))
                    ctx.move_to(tr[0][0], tr[0][1] + dy_)
                    for q in tr[1:]:
                        ctx.line_to(q[0], q[1] + dy_)
                    ctx.stroke()
        if ancho > 30 * k:  # liquen: manchas pálidas (verde amarillento, algo de ocre) por lo alto
            for _ in range(int(rng.integers(2, 6))):
                lx, ly = px_ + rng.uniform(-0.6, 0.6) * rx_, py_ - ry_ * rng.uniform(0.35, 0.85)
                tono = np.array((0.62, 0.64, 0.42)) if rng.random() < 0.7 else np.array((0.72, 0.56, 0.3))
                for _ in range(int(rng.integers(5, 14))):
                    ctx.set_source_rgba(*np.clip(tono * col / 0.46 * rng.uniform(0.8, 1.0), 0, 1), rng.uniform(0.25, 0.5))
                    ctx.arc(lx + rng.normal(0, 0.04 * ancho), ly + rng.normal(0, 0.02 * ancho),
                            ancho * rng.uniform(0.004, 0.012), 0, TAU)
                    ctx.fill()
            ctx.set_source_rgba(0.2, 0.27, 0.11, 0.6)  # musgo al pie
            for _ in range(int(ancho / k / 4)):
                u = rng.uniform(-0.95, 0.95)
                ctx.arc(px_ + u * rx_, py_ - rng.uniform(0.0, 0.18) * ry_, ancho * rng.uniform(0.008, 0.025), 0, TAU)
                ctx.fill()
        ctx.restore()
        ctx.new_path()
    ctx.restore()
    if despues is not None:
        despues(ctx)
    if ancho > 40 * k:  # de cerca: motas
        for _ in range(int(ancho / k / 3)):
            u, v_ = rng.uniform(-0.8, 0.8), rng.uniform(0.15, 0.9)
            ctx.set_source_rgba(*np.clip(col * rng.choice((0.72, 1.15, 0.9)), 0, 1), 0.45)
            ctx.arc(x + u * rx * math.sqrt(1 - v_ * 0.5), yb - ry * v_ * 0.8, ancho * rng.uniform(0.004, 0.012), 0, TAU)
            ctx.fill()


def contacto(ctx, x, yb, ancho, k):
    """La sombra de contacto de una roca: el suelo, oscuro donde la toca y un poco alrededor (la oclusión)."""
    rx, ry = ancho * 0.62, max(1.5 * k, ancho * 0.12)
    gr = cairo.RadialGradient(0, 0, 0, 0, 0, 1)
    gr.add_color_stop_rgba(0, 0.0, 0.0, 0.0, 0.75)
    gr.add_color_stop_rgba(0.6, 0.0, 0.0, 0.0, 0.4)
    gr.add_color_stop_rgba(1, 0.0, 0.0, 0.0, 0.0)
    ctx.save()
    ctx.translate(x, yb)
    ctx.scale(rx, ry)
    ctx.set_source(gr)
    ctx.arc(0, 0, 1, 0, TAU)
    ctx.fill()
    ctx.restore()


def mata(ctx, rng, x, yb, alto, k, color=(0.22, 0.27, 0.13), n=None):
    """Mata de hierba: briznas curvas desde un punto."""
    for _ in range(n or int(rng.integers(5, 11))):
        h = alto * rng.uniform(0.45, 1.0)
        a = -math.pi / 2 + rng.normal(-0.1, 0.38)
        ctx.set_source_rgb(*np.clip(np.array(color) * rng.uniform(0.7, 1.3), 0, 1))
        ctx.set_line_width(max(0.45 * k, alto * rng.uniform(0.04, 0.08)))
        bx = x + rng.normal(0, alto * 0.12)
        ctx.move_to(bx, yb)
        ctx.curve_to(bx, yb - h * 0.5, bx + math.cos(a) * h * 0.6, yb + math.sin(a) * h * 0.8,
                     bx + math.cos(a) * h, yb + math.sin(a) * h)
        ctx.stroke()


def flores(ctx, rng, x, yb, tam, k):
    """Una mata de flores blancas (docs/estilo.md §3): 5–12 puntos sobre tallos finos; tam = el de una flor (px)."""
    n = int(rng.integers(5, 13))
    pts = [(x + rng.normal(0, tam * 2.2), yb - rng.uniform(0.6, 2.6) * tam) for _ in range(n)]
    ctx.set_source_rgb(0.20, 0.26, 0.12)
    ctx.set_line_width(max(0.4 * k, tam * 0.12))
    for px, py in pts:
        ctx.move_to(px + rng.normal(0, tam * 0.3), yb)
        ctx.line_to(px, py)
        ctx.stroke()
    for px, py in pts:
        blanco = np.clip(np.array((0.93, 0.92, 0.86)) * rng.uniform(0.85, 1.05), 0, 1)
        if rng.random() < 0.12:
            blanco = np.array((0.86, 0.80, 0.92))  # alguna, lila
        ctx.set_source_rgb(*blanco)
        if tam >= 3.5 * k:  # cerca: cinco pétalos y el centro amarillo
            for i in range(5):
                a = TAU * i / 5 + rng.uniform(0, 1)
                ctx.new_sub_path()
                ctx.arc(px + math.cos(a) * tam * 0.3, py + math.sin(a) * tam * 0.24, tam * 0.27, 0, TAU)
            ctx.fill()
            ctx.set_source_rgb(0.92, 0.75, 0.25)
            ctx.arc(px, py, tam * 0.13, 0, TAU)
            ctx.fill()
        else:
            ctx.new_sub_path()
            ctx.arc(px, py, tam * 0.5, 0, TAU)
            ctx.fill()


def hierba_alta(ctx, rng, x, yb, alto, k, color=(0.10, 0.13, 0.06)):
    """Una brizna alta del primer plano: ancha abajo, curva y acabada en punta."""
    a = -math.pi / 2 + rng.normal(0, 0.22)
    curva = rng.normal(0, 0.35)
    wb = alto * rng.uniform(0.035, 0.06)
    tx, ty = x + math.cos(a) * alto + curva * alto * 0.25, yb + math.sin(a) * alto
    cx, cy = x + math.cos(a) * alto * 0.5, yb + math.sin(a) * alto * 0.5
    ctx.set_source_rgb(*np.clip(np.array(color) * rng.uniform(0.75, 1.25), 0, 1))
    ctx.move_to(x - wb, yb)
    ctx.curve_to(cx - wb * 0.6, cy, cx + curva * alto * 0.12, cy, tx, ty)
    ctx.curve_to(cx + curva * alto * 0.12 + wb * 0.5, cy, cx + wb * 0.6, cy, x + wb, yb)
    ctx.close_path()
    ctx.fill()


# ─────────────────────────── banda de objetos iluminables ───────────────────────────


class Banda:
    """Franja inferior de la pantalla donde viven los objetos. Por píxel guarda cobertura, qué parte es
    «oculta» (silueta contra el cielo), lo que refleja de la luz del fuego (AF) y de la explosión (AS) y lo
    que tapa la luz (para las sombras)."""

    def __init__(self, lz, y0, fuego, estrella_):
        self.lz, self.y0 = lz, y0
        self.h, self.W = lz.H - y0, lz.W
        self.cob = np.zeros((self.h, self.W), F32)
        self.ocu = np.zeros((self.h, self.W), F32)
        self.tapa = np.zeros((self.h, self.W), F32)
        self.AF = np.zeros((self.h, self.W, 3), F32)
        self.AS = np.zeros((self.h, self.W, 3), F32)
        self.D = {n: np.zeros((self.h, self.W, 3), F32) for n in DIRECCIONES_SOL}  # luz del día (este, oeste, arriba)
        self.AMB = np.zeros((self.h, self.W, 3), F32)  # luz ambiente del cielo
        self.fuego, self.estrella = fuego, estrella_
        # los objetos vivos (árboles y hamaca, que mueve el viento en la capa en vivo): no entran en los fotogramas;
        # cada uno guarda su recorte (lo mismo que los demás, pero aparte) y lo que tapan del cielo y de la luz
        self.vivos = {}  # nombre → dict(x0, y0, a, ocu, AF, AS, D, AMB)
        self.cob_vivos = np.zeros((self.h, self.W), F32)

    def _vivo(self, nombre, bx0, by0, a, ocu, AF, AS, D, AMB):
        """Añade un objeto vivo (o lo compone encima del que ya tenga ese nombre: la figura sobre la hamaca)."""
        nuevo = dict(x0=bx0, y0=by0, a=a, ocu=ocu, AF=AF, AS=AS, D=D, AMB=AMB)
        v = self.vivos.get(nombre)
        if v is None:
            self.vivos[nombre] = nuevo
            return
        h0, w0 = v["a"].shape
        h1, w1 = a.shape
        X0, Y0 = min(v["x0"], bx0), min(v["y0"], by0)
        X1, Y1 = max(v["x0"] + w0, bx0 + w1), max(v["y0"] + h0, by0 + h1)

        def ampliar(d, arr):
            out = np.zeros((Y1 - Y0, X1 - X0) + arr.shape[2:], F32)
            out[d["y0"] - Y0 : d["y0"] - Y0 + arr.shape[0], d["x0"] - X0 : d["x0"] - X0 + arr.shape[1]] = arr
            return out
        viejo = {n: ampliar(v, v[n]) for n in ("a", "ocu", "AF", "AS", "AMB")}
        nue = {n: ampliar(nuevo, nuevo[n]) for n in ("a", "ocu", "AF", "AS", "AMB")}
        inv = 1 - nue["a"]
        r = {n: viejo[n] * (inv if viejo[n].ndim == 2 else inv[..., None]) + nue[n] for n in viejo}
        r["D"] = {n: ampliar(v, v["D"][n]) * inv[..., None] + ampliar(nuevo, D[n]) for n in D}
        r.update(x0=X0, y0=Y0)
        self.vivos[nombre] = r

    def _tapar_vivos(self, bx0, by0, a):
        """Un objeto que no es vivo, dibujado después (la hierba, la mochila): tapa a los vivos que tenga detrás."""
        h, w = a.shape
        for v in self.vivos.values():
            vh, vw = v["a"].shape
            x0, y0 = max(bx0, v["x0"]), max(by0, v["y0"])
            x1, y1 = min(bx0 + w, v["x0"] + vw), min(by0 + h, v["y0"] + vh)
            if x0 >= x1 or y0 >= y1:
                continue
            inv = 1 - a[y0 - by0 : y1 - by0, x0 - bx0 : x1 - bx0]
            sv = (slice(y0 - v["y0"], y1 - v["y0"]), slice(x0 - v["x0"], x1 - v["x0"]))
            for n in ("a", "ocu"):
                v[n][sv] *= inv
            for n in ("AF", "AS", "AMB"):
                v[n][sv] *= inv[..., None]
            for n in v["D"]:
                v["D"][n][sv] *= inv[..., None]

    def objeto(self, dibujar, tipo="oculto", tapa=True, grosor=2.0, vivo=None, desenfoque=0.0, ganancia=None,
               volumen=False):
        """desenfoque (px a 1080p): lo de muy cerca, fuera de foco (la hierba del primer plano). ganancia: cuánta más
        luz del día recibe que una silueta: un número, o («suelo», abajo, extra) para lo que está sobre el suelo, que
        se ilumina como él (más en la cresta y menos abajo: «abajo», lo que queda abajo; lo que sobresale, como las
        rocas, se apaga menos; lo fino, como las matas, casi no tiene cara al Sol y pide un extra)."""
        k = self.lz.k
        rec = cairo.RecordingSurface(cairo.CONTENT_COLOR_ALPHA, None)
        ctx = cairo.Context(rec)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        dibujar(ctx)
        ex, ey, ew, eh = rec.ink_extents()
        if ew <= 0 or eh <= 0:
            return
        pad = int(4 * grosor * k + 3 * desenfoque * k) + 3
        bx0, by0 = max(0, int(ex) - pad), max(self.y0, int(ey) - pad)
        bx1, by1 = min(self.W, int(ex + ew) + pad + 1), min(self.lz.H, int(ey + eh) + pad + 1)
        if bx1 - bx0 < 3 or by1 - by0 < 3:  # fuera de la pantalla (o casi: tras la curva del planeta)
            return
        w, h = bx1 - bx0, by1 - by0
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
        c2 = cairo.Context(surf)
        c2.set_source_surface(rec, -bx0, -by0)
        c2.paint()
        surf.flush()
        px = np.ndarray((h, surf.get_stride() // 4, 4), np.uint8, surf.get_data())[:, :w].astype(F32) / 255
        if desenfoque > 0:  # premultiplicado: se desenfoca tal cual
            px = ndimage.gaussian_filter(px, (desenfoque * k, desenfoque * k, 0))
        a = px[..., 3]
        rgb = px[..., [2, 1, 0]]  # premultiplicado
        # orientación aproximada: el borde de la forma mira hacia fuera
        mb = ndimage.gaussian_filter(a, grosor * k)
        gy, gx = np.gradient(mb)
        mag = np.hypot(gx, gy) + 1e-6
        nx, ny = -gx / mag, -gy / mag
        s = np.clip(mag * grosor * k * 3.2, 0, 1)
        yy, xx = np.mgrid[by0:by1, bx0:bx1].astype(F32) + 0.5

        def cara(lx, ly):
            dx, dy = lx - xx, ly - yy
            d = np.hypot(dx, dy) + 1e-6
            return (1 - s) * 0.42 + s * (0.08 + 1.0 * np.clip((nx * dx + ny * dy) / d, 0, 1))

        ff, fs = cara(*self.fuego), cara(*self.estrella)
        n3 = volumen_normales(a, k) if volumen else None  # (revisión de E5, punto 3) las rocas, con cuerpo
        if n3 is not None:
            vx, vy, vz = n3

            def cara3(lx, ly):
                dx, dy = lx - xx, ly - yy
                d = np.hypot(dx, dy) + 1e-6
                L = np.array((0.8, 0.45), F32)
                lam = (vx * dx / d * L[0] + vy * dy / d * L[0] + vz * L[1]) / float(np.hypot(*L))
                return 0.1 + 1.05 * np.clip(lam, 0, 1)

            ff, fs = cara3(*self.fuego), cara3(*self.estrella)
        sl = (slice(by0 - self.y0, by1 - self.y0), slice(bx0, bx1))
        rgb_d = rgb  # lo que refleja de la luz del día
        if isinstance(ganancia, tuple):  # («suelo», lo que queda abajo frente a la cresta, un extra)
            _, abajo, extra = ganancia
            prof = np.clip((yy - self.lz.cupula[bx0:bx1][None, :]) / (PROF_SUELO * k), 0, 1)
            rgb_d = rgb * (GANANCIA_SUELO * extra * (abajo + (1 - abajo) * (1 - prof) ** 2.6))[..., None]
        elif ganancia is not None:
            rgb_d = rgb * F32(ganancia)
        if vivo is not None and VIVOS:
            D = {}
            for n, (dx, dy) in DIRECCIONES_SOL.items():
                fd = (1 - s) * 0.42 + s * (0.08 + 1.0 * np.clip(nx * dx + ny * dy, 0, 1))
                D[n] = rgb * fd[..., None]
            self._vivo(vivo, bx0, by0, a.copy(), a * (tipo == "oculto"), rgb * ff[..., None], rgb * fs[..., None], D, rgb * 0.55)
            self.cob_vivos[sl] = np.maximum(self.cob_vivos[sl], a)
            if tapa:  # su sombra sigue en el suelo (la de la hoguera y la del Sol)
                self.tapa[sl] = np.maximum(self.tapa[sl], a)
            return
        if self.vivos:
            self._tapar_vivos(bx0, by0, a)
        inv = 1 - a
        self.cob[sl] = self.cob[sl] * inv + a
        self.ocu[sl] = self.ocu[sl] * inv + a * (tipo == "oculto")
        self.AF[sl] = self.AF[sl] * inv[..., None] + rgb * ff[..., None]
        self.AS[sl] = self.AS[sl] * inv[..., None] + rgb * fs[..., None]
        for n, (dx, dy) in DIRECCIONES_SOL.items():  # un sol lejano: la misma dirección en todos los píxeles
            if n3 is not None:  # cara al Sol, cara en sombra y el filo que lo mira
                lx, ly, lz_ = DIRECCIONES_3D[n]
                lam = vx * lx + vy * ly + vz * lz_
                filo = np.clip((vx * lx + vy * ly) / (np.hypot(vx, vy) + 1e-4), 0, 1) * (1 - vz) ** 2
                fd = 0.05 + 1.25 * np.clip(lam, 0, 1) ** 1.2 + 0.7 * filo
            else:
                fd = (1 - s) * 0.42 + s * (0.08 + 1.0 * np.clip(nx * dx + ny * dy, 0, 1))
            self.D[n][sl] = self.D[n][sl] * inv[..., None] + rgb_d * fd[..., None]
        amb = 0.55 if n3 is None else 0.2 + 0.55 * np.clip(0.55 - 0.6 * vy + 0.2 * vz, 0, 1)[..., None]  # el cielo, arriba
        self.AMB[sl] = self.AMB[sl] * inv[..., None] + rgb_d * amb
        if tapa:
            self.tapa[sl] = np.maximum(self.tapa[sl], a)


VIVOS = os.environ.get("OUTER_VIVOS", "1") != "0"  # árboles y hamaca en la capa en vivo (se mueven con el viento)

_n = math.hypot(1, 0.35)
DIRECCIONES_SOL = {"este": (-1 / _n, -0.35 / _n), "oeste": (1 / _n, -0.35 / _n), "arriba": (0.0, -1.0)}  # hacia la luz
# lo mismo, en 3D (z: hacia nosotros), para lo que tiene volumen: el Sol del este o del oeste, bajo y algo de frente
DIRECCIONES_3D = {n: tuple(np.array(v, F32) / np.linalg.norm(v)) for n, v in
                  (("este", (-0.85, -0.3, 0.42)), ("oeste", (0.85, -0.3, 0.42)), ("arriba", (0.0, -0.75, 0.66)))}


def volumen_normales(a, k):
    """La normal de una forma con cuerpo (una roca): una cúpula sobre su silueta (lo más alto, lejos del borde), algo
    aplastada y con bultos. → (nx, ny, nz); None si la forma es demasiado pequeña para que se note."""
    m = a > 0.5
    if m.sum() < 30:
        return None
    d = ndimage.distance_transform_edt(m).astype(F32)
    R = float(d.max())
    if R < 2.5:
        return None
    u = np.clip(d / R, 0, 1)
    h = R * 0.8 * np.sqrt(1 - (1 - u) ** 2)
    h = ndimage.gaussian_filter(h, max(0.8, 0.12 * R))
    rr = Ruido(int(R * 1000) % 9973)
    yy, xx = np.mgrid[0 : a.shape[0], 0 : a.shape[1]].astype(F32)
    h = h + R * 0.12 * rr.fbm(xx / (0.5 * R), yy / (0.5 * R), 3) * u  # facetas
    gy, gx = np.gradient(h)
    nz = 1 / np.sqrt(1 + gx * gx + gy * gy)
    return (-gx * nz).astype(F32), (-gy * nz).astype(F32), nz.astype(F32)


def sombras(banda, sel, hacia, n=30, desde=2.5, largo=70):
    """Oclusión de cada píxel seleccionado mirando hacia una luz (un punto, o una función que da la
    dirección y el alcance)."""
    k = banda.lz.k
    ys, xs = np.nonzero(sel)
    px, py = xs.astype(F32) + 0.5, ys.astype(F32) + 0.5 + banda.y0
    if callable(hacia):
        dx, dy, dist = hacia(px, py)
    else:
        dx, dy = hacia[0] - px, hacia[1] - py
        dist = np.hypot(dx, dy) + 1e-6
        dx, dy = dx / dist, dy / dist
        dist = dist - 24 * k  # lo que está pegado al fuego no cuenta
    dist = np.minimum(dist, largo * k)  # sombras de largo limitado (objetos bajos)
    occ = np.zeros(len(xs), F32)
    for f in np.linspace(0, 1, n):
        t = desde * k + f * np.maximum(dist - desde * k, 0)
        sx, sy = px + dx * t, py + dy * t - banda.y0
        v = ndimage.map_coordinates(banda.tapa, [sy - 0.5, sx - 0.5], order=1, mode="constant", cval=0)
        occ = np.maximum(occ, v * (t < dist))
    out = np.zeros(banda.cob.shape, F32)
    out[ys, xs] = occ
    return ndimage.gaussian_filter(out, 1.2 * k)


def briznas(lz, y0):
    """La textura de la hierba en perspectiva (fase E, docs/estilo.md §3): briznas verticales, anchas y altas abajo
    (cerca) y finas y bajas hacia la cresta; donde una brizna ocuparía menos de ~1 px, se funden en su media (como el
    mipmapping). Multiplica al albedo: ~0,7–1,3."""
    k = lz.k
    W = lz.W
    yy = np.arange(y0, lz.H, dtype=F32)[:, None] + 0.5
    prof = np.clip((yy - lz.cupula[None, :]) / (PROF_SUELO * k), 0, 1.2)
    z = np.minimum(1 / (0.12 + 0.88 * prof), 9.0)
    ancho = 5.0 * k / z ** 1.25  # px de una brizna a esa distancia (cerca, gruesas); de alto, 6 veces más
    xx = np.arange(W, dtype=F32)[None, :] + 0.5
    r = Ruido(47)
    peina = 0.55 * r.fbm(xx / (420 * k), yy / (160 * k) + 3.1, 2)  # hacia dónde se inclinan (a manchas, como peinada)
    dy = yy - lz.cupula[None, :]  # bajo la cresta (en cada columna)

    def textura(an, sl):  # con un ancho fijo por nivel: sin cizalla (E10: lejos de x = 0 salían rayas)
        d_, p_ = dy[sl], peina[sl]
        b = r.fbm(xx / an + (d_ / an) * p_, d_ / (6 * an) + xx * 0.013, 2)
        b2 = r.fbm(xx / (an * 0.55) + 17 + (d_ / an) * p_, d_ / (4.2 * an), 1)
        return 0.24 * b + 0.11 * b2

    tex = por_niveles(ancho, textura)
    lod = np.clip((ancho - 0.8) / 1.6, 0, 1)
    fuerza = 0.75 + 0.5 * np.clip(prof, 0, 1)  # más marcada cerca
    return (1 + tex * lod * fuerza).astype(F32)


def por_niveles(escala, f):
    """Un ruido cuya escala cambia de un píxel a otro sin cizallarlo (E10): se evalúa con la escala fija de cada nivel
    (potencias de 2) y se mezclan los dos niveles vecinos (como el mipmapping trilineal). Con la escala por píxel
    dentro de las coordenadas, lejos del origen el ruido cambiaba más deprisa en y que en x y salía a rayas."""
    L = np.log2(np.maximum(np.asarray(escala, F32), 1e-6))
    l0 = np.floor(L)
    fr = (L - l0).astype(F32)
    out = np.zeros(np.broadcast_shapes(L.shape), F32)
    for n in np.unique(l0):
        dentro = l0 == n
        if not np.any(dentro):
            continue
        filas = np.nonzero(dentro.any(axis=1))[0]
        sl = slice(int(filas[0]), int(filas[-1]) + 1)
        v0, v1 = f(F32(2.0 ** n), sl), f(F32(2.0 ** (n + 1)), sl)
        m = dentro[sl]
        out[sl] = np.where(m, v0 * (1 - fr[sl]) + v1 * fr[sl], out[sl])
    return out


PROF_SUELO = 200  # px (a 1080p) bajo la cresta en los que el suelo pasa de lo lejano (la cresta) a lo cercano
GANANCIA_SUELO = 3.8  # lo que está sobre el suelo (rocas, flores, matas) recibe la luz del día como él (cielofisico.SUELO_E)


def relieve_suelo(lz, y0, tapa, suelo):
    """El suelo en profundidad (fase E, docs/estilo.md §2–3), para la luz del suelo (cielofisico.LuzDia y luz.frag).
    Por píxel de la banda: R = hacia dónde mira en horizontal (+1 al oeste, a la derecha; −1 al este), G = cuánto mira
    hacia arriba/al cielo (−1…1), B = oclusión (1 libre; menos al pie de los objetos y en los pliegues) y A = profundidad
    (0 en la cresta, lejos; 1 abajo, cerca). El relieve es ruido sobre el plano del suelo en perspectiva: los bultos se
    aprietan hacia la cresta y, donde ocuparían menos de ~4 px, se apagan (como el mipmapping: si no, salen rayas)."""
    k = lz.k
    h, W = suelo.shape
    yy = np.arange(y0, y0 + h, dtype=F32)[:, None] + 0.5
    bajo = yy - lz.cupula[None, :]
    prof = np.clip(bajo / (PROF_SUELO * k), 0, 1.2)
    z = np.minimum(1 / (0.12 + 0.88 * prof), 9.0)  # distancia: 1 abajo, ~8 en la cresta
    Xp = (np.arange(W, dtype=F32)[None, :] + 0.5 - lz.m.fx(HOGUERA_X)) / (260 * k)
    Z = z * 0.9
    dZ = np.abs(np.gradient(Z, axis=0)) + 1e-4
    r = Ruido(31)
    # lo de lado se aprieta con la distancia (× z), pero con z fija por nivel (por_niveles): si no, lejos de la hoguera
    # (la mitad derecha de la panorámica) la coordenada se cizallaba con la profundidad y salían rayas
    Z = np.broadcast_to(Z, (h, W))
    alto = (por_niveles(z, lambda zn, sl: r.fbm(Xp * zn, Z[sl], 4)) * np.clip((1 / dZ - 3) / 10, 0, 1)
            + 0.4 * por_niveles(z, lambda zn, sl: r.fbm(Xp * zn * 2.7 + 3, Z[sl] * 2.7, 3)) * np.clip((1 / (dZ * 2.7) - 3) / 10, 0, 1))
    alto = ndimage.gaussian_filter(alto.astype(F32), 0.8 * k)
    gy, gx = np.gradient(alto)
    cerca = 0.3 + 0.7 * np.clip(prof, 0, 1)
    lado = np.clip(-gx * 4 * cerca, -1, 1)
    arriba = np.clip(-gy * 2 * cerca, -1, 1)
    pliegue = np.clip(ndimage.laplace(ndimage.gaussian_filter(alto, 2.5 * k)) * 15 * cerca, -0.1, 0.1)
    pie = ndimage.gaussian_filter(tapa.astype(F32), (6 * k, 10 * k))  # al pie de los objetos
    pie = ndimage.shift(pie, (6 * k, 0), order=1)
    oclusion = np.clip(1 - 0.55 * pie - pliegue, 0.35, 1.15)
    rel = np.stack([lado, arriba, oclusion, np.clip(prof, 0, 1)], -1) * (suelo > 0.01)[..., None]
    rel[..., 2] += (suelo <= 0.01)  # fuera del suelo, sin oclusión (no se usa)
    return rel.astype(F32)


# ─────────────────────────── la escena ───────────────────────────

ROJO_FINAL = (1.0, 0.40, 0.28)
EVOLUCION = [(0.0, (0.74, 0.85, 1.0)), (0.22, (0.95, 0.97, 1.0)), (0.48, (1.0, 0.90, 0.72)),
             (0.74, (1.0, 0.66, 0.42)), (1.0, ROJO_FINAL)]
COLORES_ESTRELLA = np.array([(1.00, 0.52, 0.40), (1.00, 0.72, 0.50), (1.00, 0.90, 0.76), (0.97, 0.97, 1.00),
                             (0.72, 0.82, 1.00)], F32)
PESOS_ESTRELLA = np.array([0.20, 0.24, 0.26, 0.18, 0.12])
COLORES_LLAMA = [(0.0, (0.0, 0.0, 0.0)), (0.12, (0.45, 0.04, 0.01)), (0.3, (0.92, 0.22, 0.04)),
                 (0.55, (1.0, 0.50, 0.10)), (0.78, (1.0, 0.78, 0.36)), (1.0, (1.0, 0.95, 0.80))]


def textura_cascara(n=1000, ext=1.5):
    """Onda expansiva normalizada (radio 1): borde irregular y filamentos de gas de colores."""
    g = np.linspace(-ext, ext, n, dtype=F32)
    U, V = np.meshgrid(g, g)
    rho = np.hypot(U, V)
    th = np.arctan2(V, U)
    R = Ruido(60)
    cth, sth = np.cos(th), np.sin(th)
    rr = 1 + 0.2 * R.fbm(cth * 1.3 + 3, sth * 1.3 - 2, 4) + 0.07 * R.fbm(cth * 5, sth * 5, 3)
    w = 0.06 * (1 + 1.4 * (0.5 + 0.5 * R.fbm(cth * 2.5, sth * 2.5 + 5, 3)))
    dentro = rho < rr
    capa = np.where(dentro, np.exp(-(((rho - rr) / w) ** 2)), np.exp(-(((rho - rr) / (w * 0.45)) ** 2)))
    q1, q2 = R.fbm(U * 1.5, V * 1.5, 3), R.fbm(U * 1.5 + 4, V * 1.5 - 1, 3)
    fil = R.cresta(U * 3.4 + 1.6 * q1, V * 3.4 + 1.6 * q2, 5) ** 5
    rad = R.cresta(cth * 4 + rho * 1.6, sth * 4 + rho * 1.6, 4) ** 6
    interior = smoothstep(0, 1, rho / rr) * dentro * 0.22
    jirones = np.exp(-np.clip(rho - rr, 0, None) / 0.22) * (rho > rr) * rad**1.5 * 0.7
    emis = capa * (0.08 + 2.2 * fil + 1.3 * rad) + interior * (0.2 + 1.4 * fil) + jirones
    m1 = smoothstep(-0.2, 0.2, R.fbm(U * 1.6, V * 1.6 + 7, 3))[..., None]
    m2 = smoothstep(0.05, 0.35, R.fbm(U * 1.8 - 3, V * 1.8 + 2, 3))[..., None]
    radial = np.clip(rho / rr + 0.35 * R.fbm(U * 2, V * 2 - 9, 3), 0, 1.2)[..., None] ** 1.5
    rojo, azul = np.array((0.95, 0.30, 0.36), F32), np.array((0.35, 0.72, 0.98), F32)
    violeta, verde = np.array((0.62, 0.40, 0.96), F32), np.array((0.40, 0.92, 0.58), F32)
    col = rojo * (1 - radial) + (azul * m1 + violeta * (1 - m1)) * radial
    col = col * (1 - 0.6 * m2) + verde * 0.6 * m2
    rgb = (emis[..., None] * col).astype(F32)
    rgb *= 0.10 / max(1e-6, np.percentile(rgb @ LUMA, 99.5))
    return rgb, (ndimage.gaussian_filter(rgb, (8, 8, 0)) * 1.15).astype(F32)


class Escena:
    def __init__(self, w, h, informe, marco=None):
        t0 = time.time()
        self.lz = lz = Lienzo(w, h, marco)
        self.m = m = lz.m
        self.W, self.H, self.k = w, h, lz.k
        k = self.k
        self._fondo_columnas()
        self.esp = Espiral(lz)
        self.sx, self.sy = m.fx(ESTRELLA_POS[0]), m.fy(ESTRELLA_POS[1])  # la estrella del ciclo
        self.fx = m.fx(HOGUERA_X)
        self.fy = lz.suelo_y(self.fx) + 16 * k  # base del fuego, algo por delante del horizonte
        self.luz = (self.fx, self.fy - 16 * k)  # centro de la luz (mitad de las llamas)
        self.informe = informe
        self.cielo_y_estrellas()
        self.objetos()
        self.preparar_dinamica()
        r = np.hypot((lz.xx - w / 2) / (w / 2), (lz.yy - h / 2) / (h / 2))
        self.estatica *= (1 - VIÑETA * smoothstep(0.4, 1.45, r))[..., None]
        print(f"  escena lista en {time.time() - t0:.0f} s", flush=True)

    # ── el lienzo físico (fase F) ──
    def _fondo_columnas(self):
        """Por columna, el borde de abajo de lo que se ve (el monitor más bajo que la cubre; en el lienzo de antes, H) y
        cuánto suelo hay fuera del marco de antes (para repartir ahí la decoración con otra semilla: lo de antes, igual)."""
        m, W = self.m, self.W
        fondo = np.full(W, m.fy(1.0), F32)
        for x, y, e, w, h in m.monitores.values():
            a, b = max(0, int(x)), min(W, int(math.ceil(x + w * e)))
            fondo[a:b] = np.maximum(fondo[a:b], y + h * e)
        self.fondo_col = fondo
        u = m.ux(np.arange(W, dtype=F32) + 0.5)
        dentro = (u >= 0) & (u <= 1)
        suelo = np.maximum(0, fondo - self.lz.cupula)
        viejo = np.maximum(0, np.minimum(fondo, m.fy(1.0)) - self.lz.cupula) * dentro
        self.suelo_viejo = float(viejo.sum())
        self.suelo_nuevo = float(suelo.sum() - viejo.sum())
        self.u_max = float(m.ux(W))

    def fondo_y(self, x):
        return float(self.fondo_col[int(min(max(x, 0), self.W - 1))])

    def nuevo(self, x, y=None):
        """¿Fuera del marco de antes (a los lados o por debajo)? Ahí va la decoración extra."""
        u = self.m.ux(x)
        return u < 0 or u > 1 or (y is not None and y > self.m.fy(1.0))

    def veces_extra(self, n, solo_x=False):
        """Cuánto más, con otra semilla, para que lo nuevo tenga la misma densidad que n en el marco de antes. solo_x:
        intentos por todo el ancho (quien llama se queda con los de fuera); si no, sitios en el suelo nuevo (quien
        llama reintenta hasta caer en él)."""
        if not self.m.fisico:
            return 0
        if solo_x:
            return int(round(n * self.W / self.m.x_esc))
        return int(round(n * self.suelo_nuevo / max(1.0, self.suelo_viejo)))

    # ── cielo ──
    def via_lactea(self, cielo):
        """La Vía Láctea y las nebulosas (polvo, densidad) y el cielo con ellas, si van en los fotogramas."""
        lz, W, H, k = self.lz, self.W, self.H, self.k
        # calculadas a media resolución
        h2, w2 = (H + 1) // 2, (W + 1) // 2
        yy, xx = np.mgrid[0:h2, 0:w2].astype(F32) * 2 + 1
        R = Ruido(2)
        m_ = self.m
        p0, p1 = np.array([m_.fx(0.0), m_.fy(0.12)]), np.array([m_.fx(1.0), m_.fy(0.76)])
        dv = (p1 - p0) / np.linalg.norm(p1 - p0)
        along = ((xx - p0[0]) * dv[0] + (yy - p0[1]) * dv[1]) / m_.h_ref
        d = ((xx - p0[0]) * -dv[1] + (yy - p0[1]) * dv[0]) / m_.h_ref
        wx, wy = xx / (300 * k), yy / (300 * k)
        q1, q2 = R.fbm(wx, wy, 4), R.fbm(wx + 5.2, wy + 1.3, 4)
        ancho = 0.085 + 0.03 * R.fbm(along * 2.0, np.full_like(along, 7.7), 3)
        dd = d + 0.03 * q1
        perfil = np.exp(-(dd**2) / (2 * ancho**2))
        perfil_ancho = np.exp(-(dd**2) / (2 * (ancho * 1.8) ** 2))
        nubes = np.clip(0.5 + 0.55 * R.fbm(wx * 2.2 + 0.5 * q1, wy * 2.2 + 0.5 * q2, 6), 0, 1)
        grano = np.clip(0.5 + 0.6 * R.fbm(wx * 8, wy * 8, 3), 0, 1)
        bulbo = np.exp(-((along - 0.68) ** 2) / (2 * 0.25**2))
        brillo = perfil * (0.3 + 0.7 * nubes**1.4) * (0.8 + 0.2 * grano) * (0.55 + 0.45 * bulbo)
        cresta = R.cresta(wx * 1.9 + 1.2 * q2, wy * 1.9 + 1.2 * q1, 5)
        grupos = smoothstep(-0.15, 0.35, R.fbm(wx * 0.7 + 2, wy * 0.7 - 6, 3))
        nubes_oscuras = smoothstep(0.2, 0.55, R.fbm(wx * 1.3 + 8, wy * 1.3 + 1, 4)) * 0.6
        carriles = np.maximum(smoothstep(0.84, 0.98, cresta) * grupos, nubes_oscuras) * perfil_ancho
        central = np.exp(-(((dd - 0.008 + 0.018 * q2) / (0.012 + 0.009 * np.abs(q1))) ** 2))
        central *= smoothstep(-0.25, 0.2, R.fbm(along * 3.0, np.full_like(along, 2.2), 3))
        absorcion = np.clip(0.8 * carriles + 0.8 * central, 0, 0.93)
        vl = brillo * (1 - absorcion)
        col_vl = np.asarray(VIA_LACTEA, F32) * (1 - 0.25 * bulbo[..., None]) + np.array(
            (1.0, 0.82, 0.62), F32) * 0.25 * bulbo[..., None]
        vl_rgb = vl[..., None] * col_vl
        vl_rgb *= CONTRASTE["via_lactea"] / max(1e-6, np.percentile(vl_rgb @ LUMA, 99.7))
        fil = R.cresta(wx * 1.6 + q1 + 11, wy * 1.6 + q2, 5) ** 4
        manchas = smoothstep(0.1, 0.5, R.fbm(wx * 0.6 + 3, wy * 0.6 - 2, 3))
        neb = fil * manchas * perfil_ancho**1.5 * (1 - 0.6 * absorcion)
        t1 = smoothstep(-0.4, 0.4, R.fbm(wx * 0.5 + 9, wy * 0.5, 3))[..., None]
        t2 = smoothstep(0.1, 0.5, R.fbm(wx * 0.7 - 4, wy * 0.7 + 6, 3))[..., None]
        cn = [np.asarray(c, F32) for c in NEBULOSAS]
        neb_rgb = neb[..., None] * ((cn[0] * t1 + cn[1] * (1 - t1)) * (1 - t2) + cn[2] * t2)
        neb_rgb *= CONTRASTE["nebulosas"] / max(1e-6, np.percentile(neb_rgb @ LUMA, 99.7))

        def subir(a):
            z = ndimage.zoom(a, (2, 2) + (1,) * (a.ndim - 2), order=1)
            out = np.zeros((H, W) + a.shape[2:], F32)
            out[: min(H, z.shape[0]), : min(W, z.shape[1])] = z[:H, :W]
            return out

        vl_rgb, neb_rgb, absorcion, perfil = subir(vl_rgb), subir(neb_rgb), subir(absorcion), subir(perfil)
        cielo_ = 1 - lz.terreno
        self.informe["via_lactea"] = float(np.percentile((vl_rgb @ LUMA)[cielo_ > 0.5], 99.7))
        self.informe["nebulosas"] = float(np.percentile((neb_rgb @ LUMA)[cielo_ > 0.5], 99.7))
        if not VIA_LACTEA_EN_VIVO:
            cielo = cielo * (1 - 0.3 * absorcion[..., None]) + vl_rgb + neb_rgb
        if SUPERNOVA_EN_FOTOGRAMAS:
            self.polvo = ((vl_rgb + neb_rgb) * cielo_[..., None]).astype(F32)  # para el eco de luz
        if not ESTRELLAS_REALES:
            self.densidad = (0.3 + 0.7 * perfil * (1 - absorcion)).astype(F32)
        return cielo

    def cielo_y_estrellas(self):
        lz, W, H, k = self.lz, self.W, self.H, self.k
        g = np.exp(-np.maximum(lz.altura, 0) / (0.24 * self.m.h_ref))[..., None]
        cielo = np.asarray(CIELO_ALTO, F32) + (np.asarray(CIELO_HORIZONTE, F32) - np.asarray(CIELO_ALTO, F32)) * g
        # la Vía Láctea y las nebulosas las pone la capa: aquí solo se calculan si se pintan o alguien usa sus datos (el eco
        # de luz de la supernova, dónde hay más estrellas inventadas)
        if not VIA_LACTEA_EN_VIVO or SUPERNOVA_EN_FOTOGRAMAS or not ESTRELLAS_REALES:
            cielo = self.via_lactea(cielo)
        self.cielo = cielo.astype(F32)
        # suelo
        tex = Ruido(3).fbm(lz.xx / (45 * k), lz.yy / (18 * k), 4)
        self.tex_suelo = tex
        suelo = np.asarray(SUELO, F32) * (0.85 + 0.3 * (0.5 + 0.5 * tex[..., None]))
        t = lz.terreno[..., None]
        img = self.cielo * (1 - t) + suelo * t
        if lz.colinas:  # las colinas lejanas: el suelo, aclarado hacia el cielo según su bruma (de noche, añil)
            a, hz, tc = lz.lejos_a[..., None], lz.lejos_h[..., None], lz.terreno_cupula[..., None]
            img = self.cielo * (1 - t) + suelo * tc + (suelo * (1 - 0.6 * hz) + self.cielo * (0.6 * hz)) * a
        self.fondo = img.copy()
        self.zonas = [(self.esp.cx, self.esp.cy, self.esp.r_fuera + 45 * k),
                      (self.sx, self.sy, (max(p["a"] for p in PLANETAS_SISTEMA) + 20) * k)]
        self.zonas += [(self.m.fx(x), self.m.fy(y), 40 * k) for x, y, *_ in PLANETAS]
        self.estrellas(img)
        self.planetas(img)
        for nombre, mascara, tinta in (("espiral", self.esp.trazo(lz), TINTA_ESPIRAL),
                                       ("frase", self.esp.texto(lz), TINTA_FRASE)):
            if ESPIRAL_EN_FOTOGRAMAS:  # (K6.2: ya no se pinta; su máscara sigue en cielo.npz para quien la use)
                antes = img.copy()
                img += mascara[..., None] * con_lum(tinta, CONTRASTE[nombre])
                self.informe[nombre] = medir(antes, img, mascara)
            if nombre == "frase":
                self.frase_mascara = mascara
            else:
                self.espiral_mascara = mascara
        self.estatica = img

    def libre(self, x, y, margen=0.0):
        W, H, k = self.W, self.H, self.k
        if not (0.03 * W < x < 0.97 * W and 0.06 * H < y):
            return False
        if self.fx - 140 * k < x < self.fx + 420 * k and y > self.lz.suelo_y(x) - 300 * k:
            return False
        if self.lz.horizonte_y(min(max(x, 1), W - 1)) - y < 100 * k:
            return False
        return all(math.hypot(x - zx, y - zy) > zr + margen for zx, zy, zr in self.zonas)

    def estrellas(self, img):
        if ESTRELLAS_REALES:  # (K6.3) las de verdad las pinta la capa (estrellas_reales.py) y gira con el cielo
            self.titilantes, self.apagandose = [], []
            self.lineas_const = np.zeros((0, 4), F32)
            self.const_mascara = np.zeros((self.H, self.W), F32)
            return
        lz, W, H, k = self.lz, self.W, self.H, self.k
        rng = rng_de(4)
        r_esp = self.esp.r_fuera + 20 * k

        def colores(n):
            base = COLORES_ESTRELLA[rng.choice(len(COLORES_ESTRELLA), n, p=PESOS_ESTRELLA / PESOS_ESTRELLA.sum())]
            sat = rng.uniform(0.35, 1.0, (n, 1)).astype(F32)
            return 1 - sat * (1 - base)

        def filtrar(x, y):
            xi, yi = np.clip(x.astype(int), 0, W - 1), np.clip(y.astype(int), 0, H - 1)
            alt = lz.altura[yi, xi]
            ext = smoothstep(0, 170 * k, alt)
            atenua = np.where(np.hypot(x - self.esp.cx, y - self.esp.cy) < r_esp, 0.45, 1.0).astype(F32)
            return (alt > 2 * k) & (lz.terreno[yi, xi] < 0.1), ext, atenua, xi, yi  # (no sobre la montaña)

        # polvo de estrellas: diminutas, concentradas en la Vía Láctea
        n = int(POLVO_ESTRELLAS_POR_MPX * W * H / 1e6)
        x, y = rng.uniform(0, W, n), rng.uniform(0, H, n)
        ok, ext, aten, xi, yi = filtrar(x, y)
        ok &= rng.random(n) < self.densidad[yi, xi] ** 1.3
        b = rng.uniform(0.008, 0.03, n) * (0.4 + 0.6 * ext) * aten
        capa = np.zeros((H, W, 3), F32)
        salpicar(capa, x[ok], y[ok], (colores(n) * b[:, None])[ok])
        img += ndimage.gaussian_filter(capa, (0.6 * k, 0.6 * k, 0)) * 2.6
        # estrellas: brillo con ley de potencias
        n = int(ESTRELLAS_POR_MPX * W * H / 1e6)
        x, y = rng.uniform(0, W, n), rng.uniform(0, H, n)
        ok, ext, aten, xi, yi = filtrar(x, y)
        ok &= rng.random(n) < 0.45 + 0.55 * self.densidad[yi, xi]
        b = np.minimum(0.018 * rng.random(n) ** (-1 / 1.55), 1.3) * (0.35 + 0.65 * ext) * aten
        cols = colores(n)
        cols *= np.stack([np.ones(n), 0.9 + 0.1 * ext, 0.72 + 0.28 * ext], -1).astype(F32)  # se enrojecen abajo
        borrosa = 1 + 1.4 * (1 - ext)  # turbulencia cerca del horizonte
        pequenas = ok & (b < 0.07)
        capa[:] = 0
        salpicar(capa, x[pequenas], y[pequenas], (cols * b[:, None])[pequenas])
        img += ndimage.gaussian_filter(capa, (0.75 * k, 0.75 * k, 0)) * 3.2
        grandes = np.nonzero(ok & (b >= 0.07))[0]
        elegibles = [i for i in grandes if 0.07 <= b[i] < 0.6 and aten[i] == 1]
        titilan = set(rng.choice(elegibles, min(ESTRELLAS_TITILANTES, len(elegibles)), replace=False).tolist())
        orden = grandes[np.argsort(-b[grandes])]
        con_picos = set(orden[:6].tolist())
        ang_picos = rng.uniform(0.15, 0.35)
        self.titilantes = []
        for i in grandes:
            sig = (0.48 + 0.22 * math.log2(b[i] / 0.07 + 1)) * k * borrosa[i]
            hs = rng.uniform(1.6, 5.5) * k * (0.6 + b[i]) * borrosa[i] if b[i] > 0.1 else 0
            ha = rng.uniform(0.015, 0.075) * b[i] if hs else 0
            e = (float(x[i]), float(y[i]), float(b[i]), cols[i], sig, hs, ha)
            if i in titilan:
                self.titilantes.append(e + (rng.uniform(0.06, 0.2) * (1.6 - 0.6 * ext[i]),
                                            int(rng.integers(1, 4)), rng.uniform(0, TAU)))
                continue
            estrella(img, *e)
            if i in con_picos:
                largos = [b[i] * rng.uniform(4, 13) * k for _ in range(4)]
                picos(img, x[i], y[i], largos, 0.09 * b[i], cols[i], ang_picos + rng.normal(0, 0.05), 0.45 * k)
        # estrellas que ya se apagaron: un halo débil y rojizo
        rng = rng_de(5)
        puestas = 0
        while puestas < ESTRELLAS_APAGADAS:
            x0, y0 = rng.uniform(0, W), rng.uniform(0, H)
            if not self.libre(x0, y0):
                continue
            gauss(img, x0, y0, rng.uniform(3.5, 7) * k, rng.uniform(0.010, 0.02), (1.0, 0.45, 0.34))
            if rng.random() < 0.5:
                gauss(img, x0, y0, 0.55 * k, rng.uniform(0.03, 0.07), (1.0, 0.42, 0.32))
            puestas += 1
        # las que se apagan durante el ciclo
        self.apagandose = []
        ventanas = [(0.05, 0.62), (0.28, 0.93), (0.12, 0.80), (0.50, 0.98)]
        while len(self.apagandose) < ESTRELLAS_QUE_SE_APAGAN:
            x0, y0 = rng.uniform(0, W), rng.uniform(0, H * 0.7)
            if self.libre(x0, y0):
                c = colores(1)[0]
                self.apagandose.append((x0, y0, rng.uniform(0.3, 0.48), c, ventanas[len(self.apagandose) % 4]))
        self.constelaciones(img)

    def constelaciones(self, img):
        W, H, k = self.W, self.H, self.k
        rng = rng_de(6)
        lineas = []
        hechas = intentos = 0
        zonas = []
        while hechas < CONSTELACIONES and intentos < 5000:
            intentos += 1
            x, y = rng.uniform(0.06 * W, 0.94 * W), rng.uniform(0.08 * H, 0.6 * H)
            pts, ang = [(x, y)], rng.uniform(0, TAU)
            for _ in range(int(rng.integers(4, 7))):
                ang += rng.uniform(-1.2, 1.2)
                paso = rng.uniform(42, 95) * k
                pts.append((pts[-1][0] + math.cos(ang) * paso, pts[-1][1] + math.sin(ang) * paso))
            if not all(self.libre(px, py, 25 * k) and all(math.hypot(px - zx, py - zy) > zr for zx, zy, zr in zonas)
                       for px, py in pts):
                continue
            for px, py in pts:
                c = 1 - rng.uniform(0.3, 0.8) * (1 - COLORES_ESTRELLA[int(rng.integers(0, 5))])
                bb = rng.uniform(0.22, 0.5)
                estrella(img, px, py, bb, c, (0.6 + 0.4 * bb) * k, rng.uniform(2, 5) * k, 0.04 * bb)
            lineas += list(zip(pts, pts[1:]))
            zonas.append((sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts), 150 * k))
            hechas += 1

        def dibujar(ctx):
            ctx.set_line_width(0.85 * k)
            hueco = 7 * k
            for (ax, ay), (bx, by) in lineas:
                d = math.hypot(bx - ax, by - ay)
                ux, uy = (bx - ax) / d, (by - ay) / d
                ctx.move_to(ax + ux * hueco, ay + uy * hueco)
                ctx.line_to(bx - ux * hueco, by - uy * hueco)
                ctx.stroke()

        self.lineas_const = np.array([(a[0], a[1], b[0], b[1]) for a, b in lineas], F32).reshape(-1, 4)
        m = self.lz.mascara(dibujar)
        self.const_mascara = m
        antes = img.copy()
        img += m[..., None] * con_lum(TINTA_CONSTELACIONES, CONTRASTE["constelaciones"])
        self.informe["constelaciones"] = medir(antes, img, m)

    def planetas(self, img):
        W, H, k = self.W, self.H, self.k
        antes = img.copy()
        mp_ = np.zeros((H, W), F32)
        for i, (px, py, pr, col, tipo) in enumerate(PLANETAS):
            px, py, pr = self.m.fx(px), self.m.fy(py), pr * k
            R = Ruido(20 + i)
            S = 8
            pad = pr * 1.9 + 3
            x0, y0 = int(px - pad), int(py - pad)
            n = int(2 * pad) + 1
            g = (np.arange(n * S, dtype=F32) + 0.5) / S
            X, Y = np.meshgrid(x0 + g, y0 + g)
            giro = 0.38 if tipo == "gas" else -0.2
            achat = 0.075 if tipo == "gas" else 0.025
            dx, dy = X - px, Y - py
            u = (dx * math.cos(giro) + dy * math.sin(giro)) / pr
            v = (-dx * math.sin(giro) + dy * math.cos(giro)) / (pr * (1 - achat))
            rho = np.sqrt(u * u + v * v)
            dentro = (rho < 1).astype(F32)
            nz = np.sqrt(np.clip(1 - rho**2, 0, 1))
            L = np.array([self.sx - px, self.sy - py], F32)
            L /= np.linalg.norm(L)
            Lu, Lv = L[0] * math.cos(giro) + L[1] * math.sin(giro), -L[0] * math.sin(giro) + L[1] * math.cos(giro)
            Lz = 0.35
            nl = math.sqrt(Lu * Lu + Lv * Lv + Lz * Lz)
            Lu, Lv, Lz = Lu / nl, Lv / nl, Lz / nl
            ndl = u * Lu + v * Lv + nz * Lz
            term = smoothstep(-0.2, 0.42, ndl)  # terminador difuso
            lat, lon = np.arcsin(np.clip(v, -1, 1)), np.arctan2(u, nz + 1e-6)
            if tipo == "gas":
                bandas = 0.5 + 0.5 * np.sin(lat * 9 + 2.4 * R.fbm(lon * 1.4, lat * 3.5, 3))
                tex = 0.72 + 0.42 * (bandas - 0.5) + 0.18 * R.fbm(lon * 4, lat * 11, 3)
                tinte = np.asarray(col, F32) * (0.85 + 0.3 * bandas[..., None] * np.array((0.9, 1.0, 1.1), F32))
            else:
                tex = 0.72 + 0.5 * R.fbm(lon * 2.6, lat * 2.6, 4)
                tex = tex - 0.25 * smoothstep(0.25, 0.55, R.fbm(lon * 1.5 + 4, lat * 1.5, 3))
                tinte = np.broadcast_to(np.asarray(col, F32), tex.shape + (3,))
            cara = (term * tex)[..., None] * tinte * (CONTRASTE["planetas"] / lum(col))
            borde = np.clip((u * Lu + v * Lv) / (rho + 1e-6), 0, 1)
            fuera = np.clip(rho - 1, 0, None)
            atm = np.exp(-fuera / 0.07) * (1 - dentro) * borde**1.5 * (0.6 if tipo == "gas" else 0.3)
            atm_rgb = atm[..., None] * con_lum((0.55, 0.75, 1.0), CONTRASTE["planetas"] * 0.6)

            def red(a):
                return a.reshape(n, S, n, S, *a.shape[2:]).mean(axis=(1, 3))

            cob = red(dentro)
            luz = red(cara * dentro[..., None]) + red(atm_rgb)
            sl = (slice(y0, y0 + n), slice(x0, x0 + n))
            img[sl] = img[sl] * (1 - cob[..., None]) + self.fondo[sl] * 0.75 * cob[..., None] + luz
            mp_[sl] = np.maximum(mp_[sl], cob * (red(term) > 0.5))
            if tipo == "roca":  # una luna diminuta
                gauss(img, px + 13 * k, py - 6 * k, 0.8 * k, 0.05, col)
        self.informe["planetas"] = medir(antes, img, mp_)

    # ── objetos de la escena ──
    def objetos(self):
        lz, W, k = self.lz, self.W, self.k
        fx, fy = self.fx, self.fy
        y0 = max(0, int(lz.perfil.min() - 340 * k))
        self.banda = B = Banda(lz, y0, self.luz, (self.sx, self.sy))
        rng = rng_de(7)
        sy_ = lz.suelo_y
        oc = "oculto"

        def en(xr, yr):  # relativo a la base del fuego, en px a 1080p
            return fx + xr * k, fy + yr * k

        rng_x = rng_de(170)  # (fase F: lo de fuera del marco de antes, con otra semilla)
        rng_ = rng

        def rocas_horizonte(ctx):
            for i in range(10 + self.veces_extra(10, solo_x=True)):  # (K3: menos)
                rr = rng if i < 10 else rng_x
                x = self.m.fx(rr.uniform(0, 1)) if i < 10 else rr.uniform(0, W)
                if abs(x - fx) < 420 * k or (i >= 10 and not self.nuevo(x)):
                    continue
                rx = rr.uniform(3, 12) * k
                ctx.set_source_rgb(0.3, 0.29, 0.28)
                blob(ctx, rr, x, sy_(x) + rx * 0.3, rx, rx * rr.uniform(0.45, 0.8), 0.2, rr.uniform(-0.2, 0.2))

        B.objeto(rocas_horizonte, "oscuro", grosor=2)
        for xf, an, al in ((0.07, 20, 12), (0.47, 17, 11), (0.655, 24, 14), (0.885, 15, 10), (0.31, 13, 9)):
            x = self.m.fx(xf)
            B.objeto(lambda c, x=x, an=an, al=al: arbusto(c, rng, x, sy_(x) + 2 * k, an * k, al * k, k), "oscuro")
        if ELEMENTOS_ON:  # la valla por la cresta: viene de la derecha y se acaba pasado el telescopio (el campamento,
            # libre), con el último poste vencido y un travesaño caído; y la farola
            rv = rng_de(70)
            paso = 55 * k
            xs = np.arange(fx + VALLA_DESDE * k, W + paso, paso)
            xs = list(xs + rv.uniform(-4, 4, len(xs)) * k)
            self.valla_postes = []
            B.objeto(lambda c: self.valla_postes.extend(valla(c, rv, xs, sy_, k, fin=True)), oc, grosor=1.2)
            self.farola_xy = (fx - 120 * k, sy_(fx - 120 * k) + 4 * k)
            B.objeto(lambda c: farola(c, *self.farola_xy, k), oc, grosor=1.5)
        # árboles: los dos de la hamaca, uno grande en la loma, uno joven y uno seco
        t1x, t2x = fx + 150 * k, fx + 285 * k
        self.arbol_hamaca = np.array([t1x, sy_(t1x)], F32)
        # (nombre, x, base, alto, frecuencia propia en Hz, cuánto se mueve): la capa en vivo los mece con el viento real
        self.vivos_geo = {"t1": (t1x, sy_(t1x) + 2 * k, 196 * k, 0.45, 1.0), "t2": (t2x, sy_(t2x) + 2 * k, 170 * k, 0.5, 1.0)}
        B.objeto(lambda c: arbol(c, rng, t1x, sy_(t1x) + 2 * k, 196 * k, 3.6 * k, k, niveles=3, sesgo=-0.6,
                                 copa=(0.5, 0.98), hijos=(2, 3)), oc, grosor=2, vivo="t1")
        B.objeto(lambda c: arbol(c, rng, t2x, sy_(t2x) + 2 * k, 170 * k, 3.1 * k, k, niveles=3, sesgo=0.7,
                                 copa=(0.48, 0.98), hijos=(2, 3)), oc, grosor=2, vivo="t2")
        xg = self.m.fx(0.795)
        self.vivos_geo["grande"] = (xg, sy_(xg) + 3 * k, 150 * k, 0.25, 0.55)
        B.objeto(lambda c: arbol(c, rng, xg, sy_(xg) + 3 * k, 150 * k, 8.5 * k, k, niveles=4, sesgo=0.35,
                                 copa=(0.28, 0.9), hijos=(2, 4)), oc, grosor=3, vivo="grande")
        xj = self.m.fx(0.585)
        self.vivos_geo["joven"] = (xj, sy_(xj) + 2 * k, 72 * k, 0.7, 1.3)
        B.objeto(lambda c: arbol(c, rng, xj, sy_(xj) + 2 * k, 72 * k, 2.4 * k, k, niveles=3, sesgo=-0.3), oc, vivo="joven")
        xs_ = self.m.fx(0.935)
        self.vivos_geo["seco"] = (xs_, sy_(xs_) + 2 * k, 105 * k, 0.4, 0.55)
        B.objeto(lambda c: arbol(c, rng, xs_, sy_(xs_) + 2 * k, 105 * k, 3.4 * k, k, niveles=3, hojas=False,
                                 sesgo=0.8, corteza=(0.28, 0.25, 0.22)), oc, vivo="seco")

        def hierba(ctx):
            x = 0.0
            xe = self.m.fx(1.0)
            while x < W:
                rng = rng_ if x < xe else rng_x  # (lo de antes, con su semilla; lo nuevo, con otra)
                x += rng.uniform(0.6, 2.2) * k
                parche = 0.5 + 0.5 * math.sin(x / (37 * k)) * math.sin(x / (91 * k) + 1.3)
                if rng.random() > 0.25 + 0.75 * parche:
                    continue
                yb = sy_(x) + 1.5 * k
                h = 7 * k * (0.3 + 1.5 * rng.random() ** 1.8) * (0.5 + parche)
                a = -math.pi / 2 - 0.22 + rng.normal(0, 0.32)
                tx, ty = x + math.cos(a) * h, yb + math.sin(a) * h
                cx, cy = x + math.cos(a + rng.normal(0, 0.25)) * h * 0.55, yb + math.sin(a) * h * 0.55
                wb = rng.uniform(0.5, 1.0) * k
                ctx.set_source_rgb(*np.clip(np.array((0.20, 0.26, 0.13)) * rng.uniform(0.7, 1.3), 0, 1))
                ctx.move_to(x - wb, yb)
                ctx.curve_to(cx - wb * 0.5, cy, cx, cy, tx, ty)
                ctx.curve_to(cx, cy, cx + wb * 0.5, cy, x + wb, yb)
                ctx.close_path()
                ctx.fill()

        B.objeto(hierba, "oscuro", tapa=False, grosor=1)

        # hamaca y figura
        g1, g2 = sy_(t1x), sy_(t2x)
        A, Bp = (t1x + 1.5 * k, g1 - 52 * k), (t2x - 1.5 * k, g2 - 48 * k)
        p1, p2 = (t1x + 18 * k, A[1] + 10 * k), (t2x - 18 * k, Bp[1] + 10 * k)
        rh = rng_de(8)

        def borde(t, comba):
            ond = 0.8 * k * math.sin(t * 9 + 1.3)
            return (p1[0] + (p2[0] - p1[0]) * t,
                    p1[1] + (p2[1] - p1[1]) * t + 4 * comba * t * (1 - t) + ond * t * (1 - t) * 4)

        def hamaca(ctx):
            ctx.set_source_rgb(0.62, 0.55, 0.42)
            ctx.set_line_width(0.75 * k)
            for e, p in ((A, p1), (Bp, p2)):
                for off in (-2.2, 0, 2.2):
                    ctx.move_to(*e)
                    ctx.line_to(p[0], p[1] + off * k)
                    ctx.stroke()
            ts = np.linspace(0, 1, 50)
            ctx.set_source_rgb(0.55, 0.30, 0.22)
            ctx.move_to(*p1)
            for t in ts:
                ctx.line_to(*borde(t, 12 * k))
            for t in ts[::-1]:
                ctx.line_to(*borde(t, 23 * k))
            ctx.close_path()
            ctx.fill()
            ctx.set_source_rgb(0.70, 0.55, 0.30)  # una franja del tejido
            ctx.set_line_width(1.1 * k)
            for i, t in enumerate(ts):
                (ctx.move_to if i == 0 else ctx.line_to)(*borde(t, 18 * k))
            ctx.stroke()

        def figura(ctx):
            hx, hy = borde(0.17, 12 * k)
            ctx.set_source_rgb(0.30, 0.34, 0.44)  # ropa
            ctx.move_to(*borde(0.19, 12 * k))
            for t in np.linspace(0.19, 0.62, 24):
                x, y = borde(t, 12 * k)
                ctx.line_to(x, y - 5.2 * k * math.sin(math.pi * (t - 0.19) / 0.43) ** 0.8 - 1.5 * k)
            ctx.line_to(*borde(0.62, 12 * k))
            ctx.close_path()
            ctx.fill()
            ctx.set_line_width(4.4 * k)  # piernas: una doblada
            cad, rod, pie = borde(0.58, 12 * k), borde(0.735, 12 * k), borde(0.885, 12 * k)
            ctx.move_to(cad[0], cad[1] - 3.2 * k)
            ctx.curve_to(rod[0] - 3 * k, rod[1] - 9 * k, rod[0], rod[1] - 11.5 * k, rod[0] + 1.5 * k, rod[1] - 10.5 * k)
            ctx.line_to(pie[0], pie[1] - 2.2 * k)
            ctx.stroke()
            ctx.set_line_width(3.6 * k)
            ctx.move_to(cad[0] + 2 * k, cad[1] - 1.5 * k)
            ctx.line_to(pie[0] + 3 * k, pie[1] + 1.5 * k)
            ctx.stroke()
            # cabeza y brazos los dibuja la capa en vivo (cielo.py), que puede moverlos al contemplar
            hom, codo, hom2 = borde(0.27, 12 * k), borde(0.10, 12 * k), borde(0.33, 12 * k)
            self.figura = np.array([hx, hy - 4.6 * k, 4.4 * k, hom[0], hom[1] - 3.8 * k, codo[0], codo[1] - 10.5 * k,
                                    hx + 1.5 * k, hy - 8 * k, hom2[0], hom2[1] - 2 * k, k], F32)

        # la hamaca (con quien está en ella) cuelga de los árboles: se mece como un péndulo, más abajo más
        self.vivos_geo["hamaca"] = ((p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2 + 23 * k, min(A[1], Bp[1]), 0.38, 1.0)
        B.objeto(hamaca, oc, grosor=2, vivo="hamaca")
        if VIVOS:  # (L4) y sin nadie, para cuando quien está en ella se levanta (persona.py): aparte, en hamaca.npz
            B.objeto(hamaca, oc, grosor=2, vivo="hamaca_vacia")
        B.objeto(figura, oc, grosor=2.5, vivo="hamaca")

        # telescopio apuntando a la estrella que envejece
        tx = fx + 338 * k
        gt = sy_(tx) + 6 * k
        mx, my = tx, gt - 36 * k
        ang = math.atan2(self.sy - my, self.sx - mx)
        ux, uy = math.cos(ang), math.sin(ang)
        nx_, ny_ = -uy, ux

        def telescopio(ctx):
            ctx.set_source_rgb(0.30, 0.30, 0.32)
            ctx.set_line_width(1.1 * k)
            for lx, ly in ((-11, 1), (10, 2), (1, 6)):
                ctx.move_to(mx, my)
                ctx.line_to(tx + lx * k, gt + ly * k)
                ctx.stroke()
            ctx.arc(mx, my, 1.6 * k, 0, TAU)  # la montura; el tubo lo dibuja la capa en vivo (se reorienta)
            ctx.fill()

        B.objeto(telescopio, oc, grosor=1.5)
        self.telescopio = np.array([mx, my, k], F32)

        def mochila(ctx):
            bx, by = t1x + 9 * k, sy_(t1x) + 4 * k
            ctx.set_source_rgb(0.32, 0.30, 0.20)
            ctx.save()
            ctx.translate(bx, by - 8 * k)
            ctx.rotate(-0.18)
            ctx.rectangle(-5.5 * k, -8 * k, 11 * k, 16 * k)
            ctx.restore()
            ctx.fill()
            ctx.set_source_rgb(0.45, 0.25, 0.20)  # esterilla enrollada
            ctx.set_line_width(4.2 * k)
            ctx.move_to(bx - 6 * k, by - 17.5 * k)
            ctx.line_to(bx + 6 * k, by - 19.5 * k)
            ctx.stroke()

        B.objeto(mochila, oc, grosor=2)

        # campamento (instrumentos y troncos un 20 % mayores; el anillo de la hoguera, no)
        k = self.k * 1.2
        B.objeto(lambda c: tronco(c, en(-50, -3), en(-98, 1), 5.6 * k, k), grosor=3)  # tronco con el banjo
        B.objeto(lambda c: (c.set_source_rgb(0.40, 0.39, 0.37), blob(c, rng, *en(-106, 7), 6 * k, 3.5 * k, 0.2)),
                 grosor=2)
        B.objeto(lambda c: taza(c, *en(-106, 4), k), grosor=1)

        def banjo(ctx):
            cx, cy = en(-80, 9)
            a = math.radians(-118)
            cuello = (cx + math.cos(a) * 31 * k, cy + math.sin(a) * 31 * k)
            ctx.set_source_rgb(0.40, 0.25, 0.13)
            ctx.set_line_width(2.4 * k)
            ctx.move_to(cx, cy)
            ctx.line_to(*cuello)
            ctx.stroke()
            ctx.save()  # pala con clavijas
            ctx.translate(*cuello)
            ctx.rotate(a + math.pi / 2)
            ctx.rectangle(-2.2 * k, -4.5 * k, 4.4 * k, 5 * k)
            ctx.fill()
            ctx.set_source_rgb(0.75, 0.72, 0.66)
            for py in (-3.5, -1.2):
                for px in (-2.8, 2.8):
                    ctx.new_sub_path()
                    ctx.arc(px * k, py * k, 0.6 * k, 0, TAU)
                    ctx.fill()
            ctx.restore()
            ctx.save()  # caja: aro metálico y parche claro
            ctx.translate(cx, cy)
            ctx.rotate(a + math.pi / 2)
            ctx.scale(1, 0.92)
            ctx.set_source_rgb(0.55, 0.55, 0.58)
            ctx.arc(0, 0, 8.2 * k, 0, TAU)
            ctx.fill()
            ctx.set_source_rgb(0.84, 0.80, 0.68)
            ctx.arc(0, 0, 7.0 * k, 0, TAU)
            ctx.fill()
            ctx.set_source_rgb(0.4, 0.38, 0.36)
            for i in range(14):
                a2 = TAU * i / 14
                ctx.new_sub_path()
                ctx.arc(math.cos(a2) * 7.7 * k, math.sin(a2) * 7.7 * k, 0.35 * k, 0, TAU)
                ctx.fill()
            ctx.set_source_rgb(0.25, 0.18, 0.1)  # puente
            ctx.rectangle(-1.6 * k, 2.2 * k, 3.2 * k, 0.8 * k)
            ctx.fill()
            ctx.restore()
            ctx.set_source_rgb(0.80, 0.80, 0.78)  # cuerdas
            ctx.set_line_width(0.22 * k)
            for o in (-0.6, -0.2, 0.2, 0.6):
                ctx.move_to(cx + o * k - math.cos(a) * 4 * k, cy - math.sin(a) * 4 * k)
                ctx.line_to(cuello[0] + o * k, cuello[1])
                ctx.stroke()

        B.objeto(banjo, grosor=2)

        def tambor(ctx):
            cx, cy = en(-46, 14)
            ctx.set_source_rgb(0.46, 0.18, 0.12)
            ctx.rectangle(cx - 6.5 * k, cy - 11 * k, 13 * k, 11 * k)
            ctx.fill()
            ctx.save()
            ctx.translate(cx, cy)
            ctx.scale(1, 0.32)
            ctx.arc(0, 0, 6.5 * k, 0, TAU)
            ctx.restore()
            ctx.fill()
            ctx.set_source_rgb(0.72, 0.66, 0.52)  # cuerdas en zigzag
            ctx.set_line_width(0.4 * k)
            for i in range(7):
                xa = cx - 6 * k + i * 2 * k
                ctx.move_to(xa, cy - 10 * k)
                ctx.line_to(xa + 1 * k, cy - 0.8 * k)
                ctx.stroke()
            ctx.save()
            ctx.translate(cx, cy - 11 * k)
            ctx.scale(1, 0.32)
            ctx.set_source_rgb(0.80, 0.72, 0.56)
            ctx.arc(0, 0, 6.5 * k, 0, TAU)
            ctx.restore()
            ctx.fill()

        B.objeto(tambor, grosor=2)
        # anillo de piedras y leños de la hoguera (no hacen sombra: están dentro de la luz)
        k = self.k
        anillo = []
        for i in range(11):
            a2 = TAU * i / 11 + rng.normal(0, 0.1)
            anillo.append((fx + math.cos(a2) * 25 * k, fy + 1.5 * k + math.sin(a2) * 7 * k, rng.uniform(3.4, 5.2) * k))
        atras = [p for p in anillo if p[1] <= fy + 1.5 * k]
        delante = [p for p in anillo if p[1] > fy + 1.5 * k]

        def piedras(lista):
            def f(ctx):
                for x, y, r in lista:
                    ctx.set_source_rgb(*np.clip(np.array((0.42, 0.40, 0.38)) * rng.uniform(0.75, 1.15), 0, 1))
                    blob(ctx, rng, x, y, r, r * 0.72, 0.18, rng.uniform(-0.3, 0.3))
            return f

        B.objeto(piedras(atras), tapa=False, grosor=1.5)
        self.leños = leños = [(en(-21, 5), en(17, -7)), (en(20, 5), en(-16, -8)), (en(-5, 6), en(4, -12))]
        B.objeto(lambda c: [tronco(c, a, b, 2.7 * k, k, (0.24, 0.17, 0.11), corte=False) for a, b in leños],
                 tapa=False)
        B.objeto(piedras(delante), tapa=False, grosor=1.5)

        def palo_nube(ctx):
            a, b = en(36, 12), en(15, -26)
            ctx.set_source_rgb(0.52, 0.40, 0.27)
            ctx.set_line_width(0.9 * k)
            ctx.move_to(*a)
            ctx.line_to(*b)
            ctx.stroke()
            ctx.save()
            ctx.translate(*b)
            ctx.rotate(math.atan2(b[1] - a[1], b[0] - a[0]))
            ctx.set_source_rgb(0.88, 0.80, 0.62)
            ctx.rectangle(-0.5 * k, -1.5 * k, 3.6 * k, 3.0 * k)
            ctx.fill()
            ctx.set_source_rgb(0.55, 0.32, 0.14)  # la cara tostada, hacia el fuego
            ctx.rectangle(-0.5 * k, 0.6 * k, 3.6 * k, 0.9 * k)
            ctx.fill()
            ctx.restore()

        B.objeto(palo_nube, grosor=1)
        k = self.k * 1.2
        B.objeto(lambda c: tronco(c, en(44, 22), en(92, 18), 6 * k, k), grosor=3)  # el tronco vacío
        a_, b_ = en(44, 22), en(92, 18)  # un sitio en él, del lado del fuego (para quien venga a sentarse)
        self.asiento = np.array([a_[0] + (b_[0] - a_[0]) * 0.2, a_[1] + (b_[1] - a_[1]) * 0.2 - 6 * k, k], F32)
        B.objeto(lambda c: (c.set_source_rgb(0.40, 0.39, 0.37), blob(c, rng, *en(-30, 30), 7 * k, 4 * k, 0.2)),
                 grosor=2)

        def armonica(ctx):
            ctx.save()
            ctx.translate(*en(-30, 25.5))
            ctx.rotate(-0.12)
            ctx.set_source_rgb(0.76, 0.76, 0.80)
            ctx.rectangle(-4.5 * k, -1.4 * k, 9 * k, 2.8 * k)
            ctx.fill()
            ctx.set_source_rgb(0.22, 0.16, 0.12)
            ctx.rectangle(-4.2 * k, -0.35 * k, 8.4 * k, 0.7 * k)
            ctx.fill()
            ctx.restore()

        B.objeto(armonica, grosor=1)

        def flauta(ctx):
            a, b = en(-8, 40), en(22, 36)
            ctx.set_source_rgb(0.70, 0.70, 0.74)
            ctx.set_line_width(1.4 * k)
            ctx.move_to(*a)
            ctx.line_to(*b)
            ctx.stroke()
            ctx.set_source_rgb(0.2, 0.2, 0.22)
            for t in (0.45, 0.55, 0.65, 0.78, 0.86):
                ctx.new_sub_path()
                ctx.arc(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t - 0.2 * k, 0.35 * k, 0, TAU)
                ctx.fill()

        B.objeto(flauta, grosor=1)

        def teclado(ctx):
            ox, oy = en(104, 8)
            sesgo = 5 * k
            ctx.set_source_rgb(0.20, 0.20, 0.22)
            ctx.move_to(ox, oy)
            ctx.line_to(ox + 30 * k, oy - 2 * k)
            ctx.line_to(ox + 30 * k + sesgo, oy - 9 * k)
            ctx.line_to(ox + sesgo, oy - 7 * k)
            ctx.close_path()
            ctx.fill()
            ctx.set_source_rgb(0.86, 0.85, 0.82)
            ctx.move_to(ox + 1 * k, oy - 0.8 * k)
            ctx.line_to(ox + 29 * k, oy - 2.6 * k)
            ctx.line_to(ox + 29 * k + sesgo * 0.55, oy - 6.6 * k)
            ctx.line_to(ox + 1 * k + sesgo * 0.55, oy - 4.8 * k)
            ctx.close_path()
            ctx.fill()
            ctx.set_source_rgb(0.08, 0.08, 0.09)
            for i in range(1, 16):
                t = i / 16
                x0_, y0_ = ox + 1 * k + 28 * k * t, oy - 0.8 * k - 1.8 * k * t
                ctx.set_line_width(0.25 * k)
                ctx.move_to(x0_, y0_)
                ctx.line_to(x0_ + sesgo * 0.55, y0_ - 4 * k)
                ctx.stroke()
                if i % 7 not in (3, 0):
                    ctx.set_line_width(0.9 * k)
                    ctx.move_to(x0_ + sesgo * 0.3, y0_ - 2.2 * k)
                    ctx.line_to(x0_ + sesgo * 0.55, y0_ - 4 * k)
                    ctx.stroke()

        B.objeto(teclado, grosor=1.5)
        k = self.k

        def matas_campamento(ctx):
            sitios = [(fx + rng.uniform(-260, 330) * k, rng.uniform(4, 52)) for _ in range(70)]
            # E10: el mismo detalle por toda la cresta (antes, solo junto al campamento: la mitad derecha, pelada)
            manchas_c = Ruido(74)
            n_ = int(150 * self.m.x_esc / (1920 * k))
            for i in range(n_ + self.veces_extra(n_, solo_x=True)):
                rr = rng if i < n_ else rng_x
                x = self.m.fx(rr.uniform(0, 1)) if i < n_ else rr.uniform(0, W)
                if i >= n_ and not self.nuevo(x):
                    continue
                if abs(x - fx) < 330 * k or rr.random() > 0.35 + 1.6 * float(manchas_c.fbm(np.array([x / (140 * k)]), np.array([0.5]), 2)[0]):
                    continue
                sitios.append((x, rr.uniform(3, 46) * rr.uniform(0.5, 1.0)))
            for x, dy_ in sitios:
                y = sy_(x) + dy_ * k
                if math.hypot(x - fx, (y - fy) * 2.5) < 80 * k:
                    continue
                for _ in range(int(rng.integers(4, 10))):
                    h = rng.uniform(2.5, 8) * k * (0.45 + 0.55 * min(1.0, dy_ / 46))  # junto a la cresta (lejos), menores
                    a = -math.pi / 2 + rng.normal(-0.15, 0.4)
                    ctx.set_source_rgb(*np.clip(np.array((0.24, 0.27, 0.14)) * rng.uniform(0.7, 1.3), 0, 1))
                    ctx.set_line_width(rng.uniform(0.4, 0.75) * k)
                    bx = x + rng.normal(0, 1.5 * k)
                    ctx.move_to(bx, y)
                    ctx.curve_to(bx, y - h * 0.5, bx + math.cos(a) * h * 0.6, y + math.sin(a) * h * 0.8,
                                 bx + math.cos(a) * h, y + math.sin(a) * h)
                    ctx.stroke()

        B.objeto(matas_campamento, "oscuro", tapa=False, grosor=1)
        if ELEMENTOS_ON:
            self.plano_medio(B)
            self.primer_plano(B)
        self.componer_banda()

    def plano_medio(self, B):
        """El cuerpo de la loma (docs/estilo.md §3): rocas medio enterradas, matas de flores blancas y de hierba, más
        pequeñas y apretadas hacia la cresta. De lejos a cerca (lo de delante tapa lo de detrás)."""
        lz, W, k, fx = self.lz, self.W, self.k, self.fx
        rng = rng_de(71)
        rng_x = rng_de(171)  # (fase F: lo de fuera del marco de antes)
        m_ = self.m
        cosas = []  # (y de la base, tipo, x, tamaño)
        rocas = []

        def libre(x, y, prof, r):
            if prof < 0.4 and fx - 170 * k < x < fx + 390 * k:  # el campamento
                return False
            for xa in (m_.fx(0.585), m_.fx(0.795), m_.fx(0.935), fx - 120 * k):  # los árboles de la loma y la farola
                if prof < 0.18 and abs(x - xa) < 30 * k + r:
                    return False
            return all(math.hypot(x - xr, (y - yr) * 2.2) > r + rr + 4 * k for xr, yr, rr in rocas)

        def sitio(sesgo, rr=None):
            """Un sitio en el suelo. Con rr (otra semilla): por todo el lienzo, solo fuera del marco de antes, y hasta
            el borde de abajo de cada monitor (más cerca: la profundidad pasa de 1)."""
            for _ in range(40):
                if rr is None:
                    x = m_.fx(rng.uniform(0, 1))
                    prof = rng.random() ** sesgo
                else:
                    x = rr.uniform(0, W)
                    hondo = max(1.0, (self.fondo_y(x) - lz.suelo_y(x)) / (PROF_SUELO * k))
                    prof = rr.random() ** sesgo * hondo
                y = lz.suelo_y(x) + prof * PROF_SUELO * k
                if y < self.fondo_y(x) - 2 * k and (rr is None or self.nuevo(x, y)):
                    return x, y, prof
            return None

        def escala(prof):  # cuánto mide algo a esa profundidad frente a lo de abajo del todo (perspectiva marcada)
            return (0.06 + 0.94 * min(prof, 1.15)) ** 1.8

        # K6.2: la roca grabada, la grande del primer plano (una de las dos grandes de K3), a su tamaño: el que pide la frase
        xg = m_.fx(GRABADO["x"])
        yg = self.fondo_y(xg) - GRABADO["abajo"] * m_.h_ref
        self.grabado = gr_ = Grabado(xg, 0.0, k, mensajes()["roca"])
        ancho_g = gr_.ancho_roca()
        gr_.cy = yg - ancho_g * GRABADO["alto"] * GRABADO["centro"]
        rocas.append((xg, yg, ancho_g / 2))
        cosas.append((yg, "grabada", xg, ancho_g))
        cerca_ = []  # dónde caben las grandes: abajo, donde el suelo está cerca, lejos del campamento y de las esquinas
        for _ in range(400):
            x = m_.fx(rng.uniform(0.1, 0.9))
            y = self.fondo_y(x) - rng.uniform(0.02, 0.08) * m_.h_ref
            prof = (y - lz.suelo_y(x)) / (PROF_SUELO * k)
            if (prof > 0.8 and not fx - 260 * k < x < fx + 460 * k and abs(x - xg) > 0.2 * m_.x_esc
                    and all(abs(x - c_[0]) > 0.16 * m_.x_esc for c_ in cerca_)):
                cerca_.append((x, y, prof))
            if len(cerca_) == 1:  # (K3: dos, y más pequeñas; K6.2: una de ellas, la grabada)
                break
        n_cerca = len(cerca_)
        for _ in range(400 if m_.fisico else 0):  # (y en lo nuevo, a la misma densidad)
            if len(cerca_) >= n_cerca + round(2 * self.suelo_nuevo / max(1.0, self.suelo_viejo)):
                break
            x = rng_x.uniform(0, W)
            y = self.fondo_y(x) - rng_x.uniform(0.02, 0.08) * m_.h_ref
            prof = (y - lz.suelo_y(x)) / (PROF_SUELO * k)
            if prof > 0.8 and self.nuevo(x, y) and all(abs(x - c_[0]) > 0.16 * m_.x_esc for c_ in cerca_):
                cerca_.append((x, y, prof))
        # E11: menos rocas (parte de su sitio es para las flores de temporada, que pone la capa: flora.py); K3: aún menos,
        # y hacia la derecha cada vez menos (la loma cae: allí, casi solo hierba)
        n_rocas = 10 + n_cerca
        rng_d = rng_de(172)
        for i in range(n_rocas + self.veces_extra(10) + len(cerca_) - n_cerca):  # rocas: hasta 3 grandes delante, luego de todas las distancias
            if i < n_cerca or n_rocas <= i < n_rocas + len(cerca_) - n_cerca:
                x, y, prof = cerca_[i if i < n_cerca else n_cerca + i - n_rocas]
                ancho = (rng if i < n_cerca else rng_x).uniform(85, 165) * k
            else:
                s_ = sitio(1.25, None if i < n_rocas else rng_x)
                if s_ is None:
                    continue
                x, y, prof = s_
                if rng_d.random() < 0.85 * smoothstep(0.35, 0.8, x / W):
                    continue
                ancho = (rng if i < n_rocas else rng_x).uniform(70, 170) * k * escala(prof)
            esc = escala(prof)
            if ancho < 4 * k or not libre(x, y, prof, ancho / 2):
                continue
            rocas.append((x, y, ancho / 2))
            cosas.append((y, "roca", x, ancho))
            for _ in range(int(rng.integers(0, 3))):  # flores y hierba al pie
                cosas.append((y + rng.uniform(-0.1, 0.25) * ancho, "flores" if rng.random() < 0.6 else "mata",
                              x + rng.choice((-1, 1)) * rng.uniform(0.45, 0.9) * ancho, esc))
        fw = m_.x_esc / (1920 * k)  # lo mismo por píxel en un monitor y en la panorámica (E10)
        n_ = int(14 * fw)
        for i in range(n_ + self.veces_extra(n_)):  # matas de flores blancas (pocas: las de cada época las pone la capa, flora.py)
            s_ = sitio(1.3, None if i < n_ else rng_x)
            if s_ and libre(s_[0], s_[1], s_[2], 0):
                cosas.append((s_[1], "flores", s_[0], escala(s_[2]) ** 0.8))
        manchas = Ruido(73)
        n_ = int(480 * fw)
        for i in range(n_ + self.veces_extra(n_)):  # matas de hierba, por manchas (donde el ruido sube; si no, parecen sellos)
            rr = rng if i < n_ else rng_x
            s_ = sitio(1.6, None if i < n_ else rng_x)
            if not s_:
                continue
            x, y, prof = s_
            z = 1 / (0.12 + 0.88 * min(prof, 1.0))
            m = float(manchas.fbm(np.array([(x / k - m_.fx(HOGUERA_X) / k) * z / 300]), np.array([z * 0.8]), 2)[0])
            if rr.random() < 0.15 + 2.2 * m and libre(x, y, prof, 0):
                cosas.append((y, "mata", x, escala(prof) ** 0.8 * rr.uniform(0.6, 1.3)))
        self.rocas_pos = rocas  # (x, y de la base, radio): la flora de la capa no las pisa
        cosas.sort()
        # lo pequeño (flores y matas) en tandas entre roca y roca: menos llamadas, el mismo orden
        tanda = []

        def soltar():
            if tanda:
                def dib(c, items=list(tanda)):
                    for y, tipo, x, esc in items:
                        if tipo == "flores":
                            flores(c, rng, x, y, max(1.4 * k, 5.2 * k * esc), k)
                        else:
                            mata(c, rng, x, y, max(3 * k, 24 * k * esc), k)
                B.objeto(dib, "oscuro", tapa=False, grosor=1, ganancia=("suelo", 0.36, 1.9))
                tanda.clear()

        for y, tipo, x, t in cosas:
            if tipo == "grabada":  # (K6.2) tallada: la cara, ancha y sin otra piedra pegada
                soltar()
                gr_ = self.grabado
                B.objeto(lambda c, x=x, y=y, t=t: contacto(c, x, y, t, k), "oscuro", tapa=False, grosor=1, ganancia=0.0)
                B.objeto(lambda c, x=x, y=y, t=t: roca(c, rng_de(621), x, y, t, k, alto=GRABADO["alto"], pegada=False,
                                                       despues=gr_.tallar),
                         "oscuro", grosor=max(1.0, t / (12 * k)), ganancia=("suelo", 0.62, 1.0), volumen=True)
                continue
            if tipo == "roca":
                soltar()
                B.objeto(lambda c, x=x, y=y, t=t: contacto(c, x, y, t, k), "oscuro", tapa=False, grosor=1, ganancia=0.0)
                B.objeto(lambda c, x=x, y=y, t=t: roca(c, rng, x, y, t, k), "oscuro", grosor=max(1.0, t / (12 * k)),
                         ganancia=("suelo", 0.62, 1.0), volumen=True)
            else:
                tanda.append((y, tipo, x, t))
        soltar()

    def primer_plano(self, B):
        """Hierba alta, oscura y desenfocada abajo, sobre todo en las esquinas (docs/estilo.md §3); a contraluz, la luz
        del Sol le enciende el borde."""
        lz, W, k = self.lz, self.W, self.k
        rng = rng_de(72)
        rng_x = rng_de(172)

        def dib(c):  # (la de las esquinas, grande, va en la capa en vivo: hierba_cerca)
            for _ in range(28):  # alguna suelta por abajo
                x = self.m.fx(rng.uniform(0.1, 0.9))
                hierba_alta(c, rng, x, self.fondo_y(x) + 6 * k, rng.uniform(18, 42) * k, k)
            for _ in range(self.veces_extra(28, solo_x=True)):  # (fase F: también en lo nuevo, a los lados)
                x = rng_x.uniform(self.m.fx(0.1), W - 0.1 * self.m.x_esc)
                al = rng_x.uniform(18, 42) * k
                if self.nuevo(x):
                    hierba_alta(c, rng_x, x, self.fondo_y(x) + 6 * k, al, k)

        B.objeto(dib, "oscuro", tapa=False, grosor=1.5, desenfoque=2.6, ganancia=2.2)

    def hierba_cerca(self):
        """La hierba de las esquinas, muy cerca y desenfocada (punto 2 de la revisión de E5): entra desde fuera de la
        pantalla y llega a ~28 % del alto en la esquina izquierda (matas anchas) y ~24 % en la derecha (más fina, con
        espigas y vencida hacia dentro). Dos capas por esquina (detrás, menos desenfocada; delante, mucho), cada una con
        su vaivén (la capa en vivo las mece con el viento real, como los árboles, y les pone la luz: hierba_cerca.py).
        → hc<i> (alto, ancho, 4) float16: alfa, borde que mira a la izquierda, a la derecha y arriba; hc_meta:
        [x0, y0, base, alto, frecuencia, amplitud, tono, lado]."""
        if not ELEMENTOS_ON:
            return {}
        lz, W, k = self.lz, self.W, self.k
        H = self.m.h_ref  # (los tamaños: los de antes; la base, el borde de abajo de la esquina: fondo_y)
        out, meta = {}, []
        # (lado, semilla, briznas, alto mín, alto máx (· H), ancho (· alto), hasta dónde (· H), desenfoque (px a 1080p),
        #  frecuencia, amplitud, tono, inclinación hacia dentro, espigas)
        capas = ((0, 81, 75, 0.10, 0.25, (0.03, 0.055), 0.45, 2.2, 1.25, 4.0, 1.0, 0.05, 0),  # (la hierba se dobla más
                 (0, 82, 30, 0.18, 0.37, (0.04, 0.07), 0.32, 6.5, 0.85, 3.2, 0.7, 0.10, 0),    # que un árbol: amplitud 3–4,5)
                 (1, 83, 60, 0.08, 0.21, (0.022, 0.04), 0.38, 1.8, 1.4, 4.5, 1.0, 0.16, 5),
                 (1, 84, 18, 0.14, 0.31, (0.03, 0.05), 0.26, 5.5, 0.95, 3.5, 0.7, 0.22, 0))
        for lado, sem, n, h0, h1, (w0, w1), lejos, des, f, amp, tono, inc, espigas in capas:
            rng = rng_de(sem)
            briznas = []
            for _ in range(n):
                d = (rng.random() ** 1.6) * lejos * H - 0.05 * H  # desde la esquina (algunas, desde fuera)
                cerca = 1 - max(0.0, d) / (lejos * H)
                al = rng.uniform(h0, h1) * H * (0.4 + 0.6 * cerca ** 0.8)
                x = d if lado == 0 else W - d
                a = -math.pi / 2 + rng.normal(0, 0.16) + (inc if lado == 0 else -inc) * rng.uniform(0.3, 1.4)
                briznas.append((x, al, a, rng.uniform(w0, w1) * al, rng.normal(0, 0.3)))
            altos = [b_[1] for b_ in briznas]
            abajo = self.fondo_y(0 if lado == 0 else W - 1)
            yb = abajo + 0.035 * H
            ymin = yb - max(max(altos), 0.3 * H if espigas else 0) * 1.05 - 20 * k  # (las espigas, hasta 0,3 H)
            pad = int(3 * des * k) + 6
            xs_ = [b_[0] for b_ in briznas]
            x0 = int(min(xs_) - 0.6 * max(altos) - pad)  # (las vencidas se salen de su base)
            x1 = int(max(xs_) + 0.6 * max(altos) + pad)
            x0, x1 = max(0, x0), min(W, x1)
            y0 = max(0, int(ymin) - pad)
            w, h = x1 - x0, int(math.ceil(abajo)) - y0
            surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
            ctx = cairo.Context(surf)
            ctx.translate(-x0, -y0)
            ctx.set_source_rgb(1, 1, 1)
            for x, al, a, wb, curva in briznas:  # una hoja: ancha abajo, curva, en punta
                tx, ty = x + math.cos(a) * al + curva * al * 0.25, yb + math.sin(a) * al
                cx, cy = x + math.cos(a) * al * 0.5, yb + math.sin(a) * al * 0.5
                ctx.move_to(x - wb, yb)
                ctx.curve_to(cx - wb * 0.6, cy, cx + curva * al * 0.12, cy, tx, ty)
                ctx.curve_to(cx + curva * al * 0.12 + wb * 0.5, cy, cx + wb * 0.6, cy, x + wb, yb)
                ctx.close_path()
                ctx.fill()
            for _ in range(espigas):  # tallos finos con su espiga (solo en la derecha)
                d = rng.uniform(0.02, 0.22) * H
                x = W - d
                al = rng.uniform(0.2, 0.3) * H
                a = -math.pi / 2 - rng.uniform(0.05, 0.3)
                tx, ty = x + math.cos(a) * al, yb + math.sin(a) * al
                ctx.set_line_width(1.6 * k)
                ctx.move_to(x, yb)
                ctx.curve_to(x, yb - al * 0.5, tx + 6 * k, ty + al * 0.3, tx, ty)
                ctx.stroke()
                for j in range(9):  # la espiga: granos alternos hacia la punta
                    u = j / 8
                    gx, gy = tx - math.cos(a) * u * 0.13 * al, ty - math.sin(a) * u * 0.13 * al  # de la punta hacia abajo
                    ctx.save()
                    ctx.translate(gx + (2.2 if j % 2 else -2.2) * k, gy)
                    ctx.rotate(a + math.pi / 2 + (0.5 if j % 2 else -0.5))
                    ctx.scale(1.6 * k, 4.2 * k * (0.6 + 0.4 * u))
                    ctx.arc(0, 0, 1, 0, TAU)
                    ctx.restore()
                    ctx.fill()
            surf.flush()
            a0 = np.ndarray((h, surf.get_stride() // 4, 4), np.uint8, surf.get_data())[:, :w, 3].astype(F32) / 255
            sm = ndimage.gaussian_filter(a0, 0.8 * k)
            gy, gx = np.gradient(sm)
            mag = np.hypot(gx, gy) + 1e-6
            borde = np.clip(mag * 1.6 * k, 0, 1) * a0  # un filo de ~1,5 px por dentro
            ch = [a0, borde * np.clip(gx / mag, 0, 1), borde * np.clip(-gx / mag, 0, 1), borde * np.clip(gy / mag, 0, 1)]
            ch = [ndimage.gaussian_filter(c_, des * k) for c_ in ch]
            out[f"hc{len(meta)}"] = np.stack(ch, -1).astype(np.float16)
            meta.append([x0, y0, yb, max(altos), f, amp, tono, lado])
        out["hc_meta"] = np.array(meta, F32)
        return out

    def componer_banda(self):
        lz, B, k = self.lz, self.banda, self.k
        y0 = B.y0
        img = self.estatica
        sl = slice(y0, None)
        cielo = self.cielo[sl]
        fondo = self.fondo[sl]
        Lc = np.maximum(cielo @ LUMA, 1e-6)[..., None]
        sil = cielo * np.clip((Lc - CONTRASTE["siluetas"]) / Lc, 0, 1)
        sil = np.minimum(np.maximum(sil, np.asarray(SUELO, F32)), fondo)
        oscuro = np.minimum(np.asarray(SUELO, F32) * 0.95, fondo)
        img[sl] = img[sl] * (1 - B.cob[..., None]) + sil * B.ocu[..., None] + oscuro * (B.cob - B.ocu)[..., None]
        self.informe["siluetas"] = medir(fondo, img[sl], B.ocu * (lz.altura[sl] > 2 * k))
        # suelo: albedo con textura y manchas de hierba
        terr = lz.terreno_cupula[sl]
        tex = self.tex_suelo[sl][..., None]
        verde = smoothstep(0.1, 0.5, tex)
        alb = np.asarray(SUELO_ALBEDO, F32) * (0.65 + 0.7 * (0.5 + 0.5 * tex))
        alb = alb * (1 - 0.35 * verde) + np.array((0.16, 0.2, 0.1), F32) * 0.35 * verde
        alb = alb * briznas(lz, y0)[..., None]  # la hierba, en perspectiva (fase E)
        suelo = (1 - B.cob) * terr
        print("  sombras…", flush=True)
        lx, ly = self.luz
        yy, xx = np.mgrid[y0 : lz.H, 0 : lz.W].astype(F32) + 0.5
        dist = np.hypot(xx - lx, yy - ly)
        som_f = sombras(B, (suelo > 0.3) & (dist < 560 * k) & (dist > 26 * k), (lx, ly))
        dirx, diry = self.sx - lx, self.sy - ly
        n = math.hypot(dirx, diry)
        som_s = sombras(B, suelo > 0.3, lambda px, py: (np.full_like(px, dirx / n), np.full_like(py, diry / n),
                                                          np.full_like(px, 60 * k)), n=24, largo=60)
        self.AF = ((B.AF + (suelo * 0.42 * (1 - 0.6 * som_f))[..., None] * alb)
                   * np.asarray(LUZ_FUEGO, F32)).astype(F32)
        self.AS = ((B.AS + (suelo * 0.5 * (1 - 0.5 * som_s))[..., None] * alb)
                   * np.asarray(LUZ_EXPLOSION, F32)).astype(F32)
        # luz del día: los objetos (cada cara según hacia dónde mira) y el suelo (su albedo) por separado; las sombras
        # las proyecta la capa en vivo con el Sol real (altura y acimut): cada punto de un objeto, desde su base
        self.DIA = {n: B.D[n].astype(F32) for n in DIRECCIONES_SOL}
        self.DIA["ambiente"] = B.AMB.astype(F32)
        self.DIA["suelo"] = (suelo[..., None] * alb).astype(F32)
        self.DIA["relieve"] = relieve_suelo(lz, y0, B.tapa, suelo)
        la = lz.lejos_a[sl] * (1 - B.cob)  # las colinas: cobertura y cobertura · bruma (la capa les pone el cielo)
        self.DIA["lejos"] = np.stack([la, la * lz.lejos_h[sl], la * lz.lejos_lado[sl], la * lz.lejos_roca[sl]], -1).astype(F32)
        tapa = B.tapa > 0.3
        altura = np.zeros(tapa.shape, np.int16)  # cuánto sube cada punto de un objeto sobre su base (su pie en el suelo)
        base = np.full(tapa.shape[1], -1, np.int32)
        for fila in range(tapa.shape[0] - 1, -1, -1):
            dentro = tapa[fila]
            base = np.where(dentro, np.where(base < 0, fila, base), -1)
            altura[fila] = np.where(dentro, base - fila, 0)
        self.dia_tapa, self.dia_altura = (B.tapa * 255).astype(np.uint8), altura
        self.cielo_visible = (1 - lz.terreno).astype(F32)
        self.cielo_visible[sl] *= 1 - B.cob
        self.visible_fondo = self.cielo_visible.copy()  # con el sitio de los vivos: lo que va debajo de ellos lo cubre
        self.cielo_visible[sl] *= 1 - B.cob_vivos  # sin los vivos: lo de siempre
        # los vivos, como se verían en los fotogramas: su silueta y la luz de la hoguera en reposo (la capa la hace parpadear)
        self.vivos = {}
        for nombre, v in B.vivos.items():
            h_, w_ = v["a"].shape
            ys_, xs_ = slice(v["y0"] - y0, v["y0"] - y0 + h_), slice(v["x0"], v["x0"] + w_)
            col = sil[ys_, xs_] * v["ocu"][..., None] + oscuro[ys_, xs_] * (v["a"] - v["ocu"])[..., None]
            Xv, Yv = xx[ys_, xs_], yy[ys_, xs_]
            luz0 = LUZ_HOGUERA / (1 + ((Xv - lx) ** 2 + ((Yv - ly) * 1.15) ** 2) / (ALCANCE_LUZ * k) ** 2)
            self.vivos[nombre] = dict(x0=v["x0"], y0=v["y0"], base=np.concatenate([col, v["a"][..., None]], -1),
                                      fuego=v["AF"] * np.asarray(LUZ_FUEGO, F32) * luz0[..., None], aviva=v["AF"],
                                      cielo=v["AS"], ambiente=v["AMB"], **v["D"])
        self.hamaca_vacia = self.vivos.pop("hamaca_vacia", None)
        x0, x1 = max(0, int(lx - 760 * k)), min(lz.W, int(lx + 760 * k))  # donde llega la luz del fuego
        self.zona_luz = (x0, x1)
        X, Y = xx[:, x0:x1], yy[:, x0:x1]
        self.ang_luz = np.arctan2(Y - ly, X - lx).astype(F32)
        self.XY_luz = (X, Y)
        self.banda = types.SimpleNamespace(y0=y0)  # (R4: lo demás ya está en AF, AS y DIA; eran ~280 MB toda la generación)

    # ── lo que se mueve ──
    def preparar_dinamica(self):
        k, fx, fy = self.k, self.fx, self.fy
        lz = self.lz
        S = 3  # llamas sobremuestreadas
        self.ll_S = S
        x0, x1 = int(fx - 34 * k), int(fx + 34 * k) + 1
        y0, y1 = int(fy - 120 * k), int(fy + 6 * k) + 1
        self.ll_caja = (x0, x1, y0, y1)
        gx = x0 + (np.arange((x1 - x0) * S, dtype=F32) + 0.5) / S
        gy = y0 + (np.arange((y1 - y0) * S, dtype=F32) + 0.5) / S
        self.ll_X, self.ll_Y = np.meshgrid(gx, gy)
        self.ll_R = [Ruido(40 + i) for i in range(3)]
        # brasas y grietas encendidas de los leños
        bx0, bx1, by0, by1 = int(fx - 30 * k), int(fx + 30 * k) + 1, int(fy - 16 * k), int(fy + 9 * k) + 1
        self.br_caja = (bx0, bx1, by0, by1)
        yy, xx = np.mgrid[by0:by1, bx0:bx1].astype(F32) + 0.5
        Rb = Ruido(44)
        lecho = np.exp(-(((xx - fx) / (19 * k)) ** 2 + ((yy - fy - 1 * k) / (4.5 * k)) ** 2))
        self.br_base = (lecho * smoothstep(-0.1, 0.5, Rb.fbm(xx / (2.4 * k), yy / (2.4 * k), 3))).astype(F32)

        def grietas(ctx):
            rg = rng_de(45)
            ctx.set_line_width(0.55 * k)
            for a, b in self.leños:
                for _ in range(6):
                    t0 = rg.uniform(0.15, 0.85)
                    px, py = a[0] + (b[0] - a[0]) * t0, a[1] + (b[1] - a[1]) * t0
                    ctx.move_to(px, py + rg.normal(0, 1) * k)
                    ctx.line_to(px + rg.uniform(-3, 3) * k, py + rg.normal(0, 1.2) * k)
                    ctx.stroke()

        self.grietas = lz.mascara(grietas)[by0:by1, bx0:bx1]
        self.br_n1 = Rb.fbm(xx / (3 * k) + 7, yy / (3 * k), 2)
        self.br_n2 = Rb.fbm(xx / (3 * k) - 5, yy / (3 * k) + 3, 2)
        # humo: trayectorias en un campo de rizo (curl noise) que solo dependen de la edad
        rng = rng_de(30)
        n = HUMO_PARTICULAS
        vida = 3 * BUCLE_S
        pasos = int(vida * FPS) + 2
        hx0, hx1 = fx - 260 * k, fx + 700 * k
        hy0, hy1 = fy - 820 * k, fy + 10 * k
        self.humo_caja = (max(0, int(hx0)), min(self.W, int(hx1)), max(0, int(hy0)), min(self.H, int(hy1)))
        paso_r = 6 * k
        GX, GY = np.meshgrid(np.arange(hx0, hx1, paso_r, dtype=F32), np.arange(hy0, hy1, paso_r, dtype=F32))
        psi = Ruido(31).fbm(GX / (115 * k), GY / (115 * k), 4)
        dpy, dpx = np.gradient(psi, paso_r)
        cvx, cvy = dpy, -dpx
        esc = 24 * k / max(1e-6, np.percentile(np.hypot(cvx, cvy), 90))
        cvx, cvy = cvx * esc, cvy * esc
        pos = np.stack([fx + rng.normal(0, 4 * k, n), fy - 34 * k - rng.uniform(0, 10 * k, n)], -1).astype(F32)
        traj = np.zeros((n, pasos, 2), F32)
        dt = 1 / FPS
        for i in range(pasos):
            traj[:, i] = pos
            age = i * dt
            gi_ = [(pos[:, 1] - hy0) / paso_r, (pos[:, 0] - hx0) / paso_r]
            vx_c = ndimage.map_coordinates(cvx, gi_, order=1, mode="nearest")
            vy_c = ndimage.map_coordinates(cvy, gi_, order=1, mode="nearest")
            alt = fy - pos[:, 1]
            vx = 3 * k + 18 * k * smoothstep(0, 400 * k, alt) + vx_c * (0.35 + 0.65 * smoothstep(0, 140 * k, alt))
            vy = -(30 * k * math.exp(-age / 6) + 9 * k) + vy_c * 0.8
            pos = pos + np.stack([vx, vy], -1) * dt
        self.humo_traj = traj
        self.humo_fase = rng.uniform(0, BUCLE_S, n)
        self.humo_r0 = rng.uniform(3, 6.5, n) * k
        self.humo_d0 = rng.lognormal(0, 0.55, n)
        cx0, cx1, cy0, cy1 = self.humo_caja
        hh, hw = cy1 - cy0, cx1 - cx0
        yy, xx = np.mgrid[0:hh, 0:hw].astype(F32)
        Rh = Ruido(32)
        self.humo_w = [Rh.fbm(xx / (38 * k) + o1, yy / (38 * k) + o2, 4) * 24 * k
                       for o1, o2 in ((0, 0), (9, -4), (-3, 8), (5, 2))]
        self.humo_yx = (yy, xx)
        # jirones: textura periódica en vertical que sube con el humo (8 periodos de ruido por bucle)
        P = int(round(8 * 18 * k))
        ty, tx = np.mgrid[0:P, 0:hw].astype(F32)
        self.humo_tex = (1 - np.abs(Rh.fbm(tx / (18 * k), ty * (8 / P), 4, py=8))) ** 2.2
        self.humo_altura = np.exp(-np.maximum(fy - (yy + cy0), 0) / (85 * k)).astype(F32)
        # chispas
        rng = rng_de(33)
        n = CHISPAS
        self.chispas = dict(
            fase=rng.uniform(0, BUCLE_S, n), vida=rng.uniform(0.6, 2.4, n),
            x0=fx + rng.normal(0, 6 * k, n), y0=fy - rng.uniform(4, 24, n) * k,
            vx=rng.normal(0, 9, n) * k, vy=-rng.uniform(42, 95, n) * k,
            wa=rng.uniform(2, 7, n) * k, wf=rng.uniform(1.5, 4, n), wp=rng.uniform(0, TAU, n),
            br=rng.uniform(0.35, 0.9, n))
        # luciérnagas
        rng = rng_de(34)
        self.luciernagas = []
        for _ in range(LUCIERNAGAS):
            x = fx + rng.uniform(-260, 720) * k
            if abs(x - fx) < 60 * k:
                x += 120 * k
            self.luciernagas.append(dict(
                x=x, y=lz.suelo_y(x) + rng.uniform(-40, 34) * k, ax=rng.uniform(10, 34) * k, ay=rng.uniform(5, 14) * k,
                mx=int(rng.integers(1, 3)), my=int(rng.integers(1, 4)), px=rng.uniform(0, TAU), py=rng.uniform(0, TAU),
                mb=int(rng.integers(1, 4)), pb=rng.uniform(0, TAU), b=rng.uniform(0.35, 0.6)))
        self.pulsos = rng_de(35).uniform(0, TAU, (PASOS, 3))
        if SUPERNOVA_EN_FOTOGRAMAS:
            print("  supernova…", flush=True)
            self.cascara, self.cascara_suave = textura_cascara()

    # ── piezas por fotograma ──
    @staticmethod
    def intensidad_fuego(fase):
        return (1 + 0.07 * math.sin(TAU * 2 * fase + 0.4) + 0.05 * math.sin(TAU * 5 * fase + 1.9)
                + 0.035 * math.sin(TAU * 11 * fase + 0.7) + 0.02 * math.sin(TAU * 17 * fase + 2.6))

    def iluminar(self, img, fase, explosion=0.0, vida=1.0):
        k, y0 = self.k, self.banda.y0
        x0, x1 = self.zona_luz
        I = self.intensidad_fuego(fase) * (0.22 + 0.78 * vida)
        lx = self.luz[0] + 2.5 * k * math.sin(TAU * 3 * fase + 1)
        ly = self.luz[1] + 2 * k * math.sin(TAU * 4 * fase)
        X, Y = self.XY_luz
        d2 = ((X - lx) ** 2 + ((Y - ly) * 1.15) ** 2) / (ALCANCE_LUZ * k) ** 2
        mod = 1 + 0.10 * np.sin(2 * self.ang_luz + TAU * 2 * fase) + 0.06 * np.sin(3 * self.ang_luz - TAU * 3 * fase + 1)
        luz = (LUZ_HOGUERA * I) * mod / (1 + d2)
        img[y0:, x0:x1] += self.AF[:, x0:x1] * luz[..., None]
        if explosion > 0:
            img[y0:] += self.AS * F32(explosion * LUZ_SUPERNOVA)

    def titilar(self, img, fase):
        for x, y, b, col, sig, hs, ha, tau, m, ph in self.titilantes:
            f = 1 + tau * math.sin(TAU * m * fase + ph)
            estrella(img, x, y, b * f, col, sig, hs, ha * f)

    def dibujar_cascara(self, img, radio, amp, suave=0.0):
        if amp <= 1e-4:
            return
        n = self.cascara.shape[0]
        ext = 1.5
        R = radio * ext
        x0, x1 = max(0, int(self.sx - R)), min(self.W, int(self.sx + R) + 1)
        y0, y1 = max(0, int(self.sy - R)), min(self.H, int(self.sy + R) + 1)
        yy, xx = np.mgrid[y0:y1, x0:x1].astype(F32) + 0.5
        iu = ((xx - self.sx) / radio + ext) / (2 * ext) * (n - 1)
        iv = ((yy - self.sy) / radio + ext) / (2 * ext) * (n - 1)
        out = np.zeros(xx.shape + (3,), F32)
        for c in range(3):
            a = ndimage.map_coordinates(self.cascara[..., c], [iv, iu], order=1, mode="constant")
            if suave > 0:
                b = ndimage.map_coordinates(self.cascara_suave[..., c], [iv, iu], order=1, mode="constant")
                a = a * (1 - suave) + b * suave
            out[..., c] = a
        img[y0:y1, x0:x1] += out * F32(amp) * self.cielo_visible[y0:y1, x0:x1, None]

    def restos(self, img, paso):
        """La nebulosa de la supernova anterior se disuelve durante el ciclo."""
        r = RADIO_SUPERNOVA * self.k * (1 + 0.3 * paso / PASOS)
        self.dibujar_cascara(img, r, AMP_RESTO * math.exp(-paso / 9), min(1.0, paso / 14))

    def humo(self, img, fase, explosion=0.0, vida=1.0):
        k = self.k
        t = fase * BUCLE_S
        cx0, cx1, cy0, cy1 = self.humo_caja
        D = np.zeros((cy1 - cy0, cx1 - cx0, 1), F32)
        fuerza = 0.3 + 0.7 * vida  # con brasas, un hilo de humo
        vida = 3 * BUCLE_S
        n = len(self.humo_fase)
        for rep in range(3):
            age = (t - self.humo_fase) % BUCLE_S + rep * BUCLE_S
            idx = np.clip(np.round(age * FPS).astype(int), 0, self.humo_traj.shape[1] - 1)
            pos = self.humo_traj[np.arange(n), idx]
            r = self.humo_r0 + 2.5 * k * age
            a = self.humo_d0 * smoothstep(0, 1.0, age) * (1 - age / vida) ** 1.6 * (5 * k / r) ** 0.85 * 0.34 * fuerza
            for (px, py), rr, aa in zip(pos, r, a):
                if aa > 0.002:
                    gauss(D, px - cx0, py - cy0, rr, aa, (1.0,), corte=2.4)
        P = self.humo_tex.shape[0]
        filas = (np.arange(D.shape[0]) + int(round(fase * P))) % P
        D[..., 0] *= 0.3 + 1.4 * self.humo_tex[filas]
        c, s = math.cos(TAU * fase), math.sin(TAU * fase)
        yy, xx = self.humo_yx
        w1, w2, w3, w4 = self.humo_w
        D = ndimage.map_coordinates(D[..., 0], [yy + w1 * c + w2 * s, xx + w3 * c + w4 * s], order=1, mode="constant")
        alfa = np.minimum(1 - np.exp(-D), 0.6)[..., None]
        I = self.intensidad_fuego(fase)
        col = (np.asarray(HUMO, F32) + np.asarray(LUZ_FUEGO, F32) * 0.20 * I * self.humo_altura[..., None]
               + np.asarray(LUZ_EXPLOSION, F32) * 0.22 * explosion)
        zona = img[cy0:cy1, cx0:cx1]
        zona[:] = zona * (1 - alfa) + col * alfa

    def hoguera(self, img, fase, vida=1.0):
        k, fx, fy = self.k, self.fx, self.fy
        I = self.intensidad_fuego(fase)
        gauss(img, fx, fy - 12 * k, 30 * k, 0.05 * I * (0.25 + 0.75 * vida), LUZ_FUEGO)  # aire caliente
        gauss(img, fx, fy - 14 * k, 120 * k, 0.012 * I * (0.2 + 0.8 * vida), LUZ_FUEGO)
        bx0, bx1, by0, by1 = self.br_caja  # brasas y grietas
        c, s = math.cos(TAU * fase), math.sin(TAU * fase)
        e = np.clip(self.br_base * (0.75 + 0.45 * (self.br_n1 * c + self.br_n2 * s)), 0, 1)
        e = np.maximum(e, self.grietas * np.clip(0.55 + 0.6 * (self.br_n2 * c - self.br_n1 * s), 0, 1))
        img[by0:by1, bx0:bx1] += rampa(e, [(0, (0, 0, 0)), (0.3, (0.35, 0.04, 0.01)), (0.6, (0.9, 0.25, 0.04)),
                                           (1, (1.0, 0.62, 0.2))]) * 0.95
        x0, y0, col, alfa = self.llamas(fase, vida=vida, I=I)
        h_, w_ = alfa.shape
        zona = img[y0 : y0 + h_, x0 : x0 + w_]
        zona[:] = zona * (1 - 0.8 * alfa[..., None]) + col
        zona += ndimage.gaussian_filter(col, (5 * k, 5 * k, 0)) * 0.55

    def llamas(self, fase, vida=1.0, I=1.0, alto=1.0):
        """Las llamas en un parche: (x0, y0, color premultiplicado, alfa)."""
        k, fx, fy = self.k, self.fx, self.fy
        S = self.ll_S
        X, Y = self.ll_X, self.ll_Y
        u = (X - fx) / (15 * k)
        v = (fy + 1 * k - Y) / (54 * k * (0.3 + 0.7 * vida) * alto)
        F = np.zeros_like(X)
        for (u0, h, wsc), R in zip(((0.0, 1.0, 1.0), (-0.42, 0.72, 0.62), (0.46, 0.8, 0.6)), self.ll_R):
            n1 = R.fbm(X / (9 * k), Y / (9 * k) + 16 * 2 * fase, 4, py=16)
            n2 = R.fbm(X / (9 * k) + 31, Y / (9 * k) + 16 * 2 * fase, 3, py=16)
            n3 = R.fbm(X / (5 * k) + 7, Y / (5 * k) + 16 * 3 * fase, 3, py=16)
            uu = (u - u0) / wsc + 0.55 * n1 * (0.12 + np.clip(v, 0, None))
            vv = v / h + 0.16 * n2
            prof = 1.55 * np.sqrt(np.clip(vv + 0.05, 0, None)) * np.clip(1 - vv, 0, None) ** 1.15
            f = np.clip(1 - np.abs(uu) / (prof + 1e-3), 0, 1) * (1 - smoothstep(0.5, 1.0, vv + 0.24 * n3))
            F = np.maximum(F, f)
        calor = F**0.75 * (1.12 - 0.5 * np.clip(v, 0, 1)) * (0.92 + 0.08 * I)
        alfa = smoothstep(0.02, 0.3, F) * ss(0.13, 0.4, vida)  # al final solo brasas
        col = rampa(np.clip(calor, 0, 1), COLORES_LLAMA) * alfa[..., None]
        h_, w_ = col.shape[0] // S, col.shape[1] // S
        col = col[: h_ * S, : w_ * S].reshape(h_, S, w_, S, 3).mean(axis=(1, 3))
        alfa = alfa[: h_ * S, : w_ * S].reshape(h_, S, w_, S).mean(axis=(1, 3))
        x0, _, y0, _ = self.ll_caja
        return x0, y0, col, alfa

    def chispas_(self, img, fase, vida=1.0):
        k = self.k
        t = fase * BUCLE_S
        c = self.chispas
        age = (t - c["fase"]) % BUCLE_S
        cuantas = int(round(len(age) * (0.1 + 0.9 * vida)))
        for i in np.nonzero(age < c["vida"])[0]:
            if i >= cuantas:
                continue
            for j, retraso in enumerate((0, 0.035, 0.07)):  # una estela corta
                a = age[i] - retraso
                if a < 0:
                    continue
                x = (c["x0"][i] + c["vx"][i] * a + 9 * k * a * a
                     + c["wa"][i] * math.sin(TAU * c["wf"][i] * a + c["wp"][i]))
                y = c["y0"][i] + c["vy"][i] * a + 16 * k * a * a
                vida = a / c["vida"][i]
                col = mezcla_paradas([(0, (1.0, 0.82, 0.45)), (1, (1.0, 0.32, 0.08))], min(1, vida))
                gauss(img, x, y, 0.55 * k, c["br"][i] * (1 - vida) ** 1.5 * (1, 0.5, 0.25)[j], col, corte=3)

    def luciernagas_(self, img, fase):
        k = self.k
        for l_ in self.luciernagas:
            x = (l_["x"] + l_["ax"] * math.sin(TAU * l_["mx"] * fase + l_["px"])
                 + 0.4 * l_["ax"] * math.sin(TAU * 3 * fase + l_["py"]))
            y = l_["y"] + l_["ay"] * math.sin(TAU * l_["my"] * fase + l_["py"])
            env = ss(0.55, 0.9, 0.5 + 0.5 * math.sin(TAU * l_["mb"] * fase + l_["pb"]))
            if env > 0.01:
                gauss(img, x, y, 0.75 * k, l_["b"] * env, LUCIERNAGA)
                gauss(img, x, y, 4.5 * k, 0.05 * env, LUCIERNAGA)

    def supernova(self, img, ts):
        """Pinta la supernova en el segundo ts de su animación; devuelve el destello (ilumina la escena)."""
        k, x, y = self.k, self.sx, self.sy
        # hasta el colapso (5,6 s) la estrella la dibuja la capa en vivo
        S = 0.0
        if ts >= 5.6:
            sube = ss(5.6, 6.05, ts)
            dt = max(0.0, ts - 6.05)
            S = sube * (0.8 * math.exp(-dt / 1.5) + 0.2 * math.exp(-dt / 9))
            blanco = (0.88, 0.92, 1.0)
            gauss(img, x, y, 2.8 * k, 1.0 * S, blanco)  # destello; después no queda nada: renace en el ciclo siguiente
            gauss(img, x, y, 14 * k, 0.36 * S, blanco)
            gauss(img, x, y, 55 * k, 0.15 * S, blanco)
            gauss(img, x, y, 180 * k, 0.09 * S, (0.8, 0.86, 1.0))
            gauss(img, x, y, 600 * k, 0.03 * S, (0.8, 0.86, 1.0))
            if S > 0.02:
                largos = [L * k * math.sqrt(S) for L in (70, 48, 62, 40)]
                picos(img, x, y, largos, 0.30 * S, blanco, 0.26, 1.6 * k)
                picos(img, x, y, [L * 0.5 for L in largos], 0.12 * S, blanco, 0.26 + math.pi / 4, 1.1 * k)
        if ts > 5.8:  # onda expansiva
            r = RADIO_SUPERNOVA * k * (1 - math.exp(-(ts - 5.8) / 3.2))
            amp = AMP_SUPERNOVA * ss(5.8, 6.9, ts) * (0.35 + 0.65 * math.exp(-max(0, ts - 6.5) / 6))
            self.dibujar_cascara(img, max(r, 4 * k), amp)
        if ts > 6.0:  # eco de luz: el destello ilumina el polvo al pasar
            re = 120 * k * (ts - 6.0)
            amp = 4.0 * math.exp(-(ts - 6.0) / 9)
            w = 55 * k
            R_ = re + 3 * w
            x0, x1 = max(0, int(x - R_)), min(self.W, int(x + R_) + 1)
            y0, y1 = max(0, int(y - R_)), min(self.H, int(y + R_) + 1)
            yy, xx = np.mgrid[y0:y1, x0:x1].astype(F32) + 0.5
            anillo = np.exp(-(((np.hypot(xx - x, yy - y) - re) / w) ** 2))
            img[y0:y1, x0:x1] += self.polvo[y0:y1, x0:x1] * (anillo * amp)[..., None] * np.array((0.85, 0.92, 1.1), F32)
        return S

    def datos_fuego(self):
        """Para que la capa en vivo avive la hoguera: unas llamas más altas (24 fotogramas en bucle) y cómo responde el
        campamento a la luz del fuego."""
        fr = []
        for i in range(24):
            x0, y0, col, alfa = self.llamas(i / 24, vida=1.0, alto=1.45)
            fr.append(np.clip(col * 255, 0, 255).astype(np.uint8))
        x0z, x1z = self.zona_luz
        return dict(llamas_extra=np.stack(fr), llamas_xy=np.array([x0, y0]),
                    luz_fuego=(self.AF[:, x0z:x1z] / np.asarray(LUZ_FUEGO, F32)).astype(np.float16),
                    luz_fuego_x0=x0z)

    def via_lactea_galactica(self):
        """La Vía Láctea en coordenadas galácticas (l de 0 a 360°, b de −36° a +36°): la capa en vivo la pone en su sitio
        real para la hora y la estación (con su curvatura). El ruido se repite en l: cierra sin costura."""
        PX = 5.0  # px por grado (la escena tiene ~9,6 px/grado: media resolución, como antes)
        wl, hb = int(360 * PX), int(72 * PX)
        L, B_ = np.meshgrid((np.arange(wl, dtype=F32) + 0.5) / PX, 36 - (np.arange(hb, dtype=F32) + 0.5) / PX)
        R = Ruido(2)
        per = 14  # periodo del ruido a lo largo de l (entero: la textura cierra en 0°/360°)
        wx, wy = L / 360 * per, B_ / 360 * per

        def fbm(x, y, o, m=1):
            return R.fbm(x, y, o, px=per * m)
        dl = (L + 180) % 360 - 180  # distancia al centro galáctico (en l)
        q1, q2 = fbm(wx, wy, 4), fbm(wx + 5.2, wy + 1.3, 4)
        d = B_ * 9.6 / 1080  # en las mismas unidades que la de los fotogramas (alto de la pantalla)
        ancho = 0.085 + 0.03 * fbm(wx * 2, np.full_like(wx, 7.7), 3, 2)
        dd = d + 0.03 * q1
        perfil = np.exp(-(dd**2) / (2 * ancho**2))
        perfil_ancho = np.exp(-(dd**2) / (2 * (ancho * 1.8) ** 2))
        nubes = np.clip(0.5 + 0.55 * fbm(wx * 2 + 0.5 * q1, wy * 2 + 0.5 * q2, 6, 2), 0, 1)
        grano = np.clip(0.5 + 0.6 * fbm(wx * 8, wy * 8, 3, 8), 0, 1)
        bulbo = np.exp(-(dl**2) / (2 * 32.0**2)) * np.exp(-(B_**2) / (2 * 14.0**2))
        brillo = perfil * (0.3 + 0.7 * nubes**1.4) * (0.8 + 0.2 * grano) * (0.55 + 0.45 * bulbo) + 0.35 * bulbo
        cresta = 1 - np.abs(fbm(wx * 2 + 1.2 * q2, wy * 2 + 1.2 * q1, 5, 2))
        grupos = smoothstep(-0.15, 0.35, fbm(wx + 2, wy - 6, 3))
        nubes_oscuras = smoothstep(0.2, 0.55, fbm(wx + 8, wy + 1, 4)) * 0.6
        carriles = np.maximum(smoothstep(0.84, 0.98, cresta) * grupos, nubes_oscuras) * perfil_ancho
        central = np.exp(-(((dd - 0.008 + 0.018 * q2) / (0.012 + 0.009 * np.abs(q1))) ** 2))
        central *= smoothstep(-0.25, 0.2, fbm(wx * 3, np.full_like(wx, 2.2), 3, 3)) * (0.4 + 0.6 * np.exp(-(dl / 60) ** 2))
        absorcion = np.clip(0.8 * carriles + 0.8 * central, 0, 0.93)
        vl = brillo * (1 - absorcion)
        col_vl = np.asarray(VIA_LACTEA, F32) * (1 - 0.25 * bulbo[..., None]) + np.array((1.0, 0.82, 0.62), F32) * 0.25 * bulbo[..., None]
        vl_rgb = vl[..., None] * col_vl
        vl_rgb *= CONTRASTE["via_lactea"] / max(1e-6, np.percentile(vl_rgb @ LUMA, 99.7))
        fil = (1 - np.abs(fbm(wx * 2 + q1 + 11, wy * 2 + q2, 5, 2))) ** 4
        manchas = smoothstep(0.1, 0.5, fbm(wx + 3, wy - 2, 3))
        neb = fil * manchas * perfil_ancho**1.5 * (1 - 0.6 * absorcion)
        t1 = smoothstep(-0.4, 0.4, fbm(wx + 9, wy, 3))[..., None]
        t2 = smoothstep(0.1, 0.5, fbm(wx - 4, wy + 6, 3))[..., None]
        cn = [np.asarray(c, F32) for c in NEBULOSAS]
        neb_rgb = neb[..., None] * ((cn[0] * t1 + cn[1] * (1 - t1)) * (1 - t2) + cn[2] * t2)
        neb_rgb *= CONTRASTE["nebulosas"] / max(1e-6, np.percentile(neb_rgb @ LUMA, 99.7))
        return dict(via_rgb=(vl_rgb + neb_rgb).astype(np.float16), via_abs=(0.3 * absorcion).astype(np.float16),
                    via_px=np.float32(PX), via_b0=np.float32(36))

    def color_figura(self):
        """El color de la ropa de quien está en la hamaca (para la cabeza y los brazos de la capa en vivo)."""
        x, y = int(self.figura[3]), int(self.figura[4] + 2.5 * self.k)
        v = self.vivos.get("hamaca")
        if v is not None:
            h_, w_ = v["base"].shape[:2]
            if 0 <= y - v["y0"] < h_ and 0 <= x - v["x0"] < w_ and v["base"][y - v["y0"], x - v["x0"], 3] > 0.5:
                b = v["base"][y - v["y0"], x - v["x0"]]
                return (b[:3] / b[3]).astype(F32)  # como la estática de antes: sin la luz de la hoguera
        return self.estatica[y, x].astype(F32)

    def datos_vivos(self):
        """Los árboles y la hamaca para la capa en vivo: vivo<i>_<capa> (recortes en float16) y vivos_meta
        [x0, y0, x, base o fondo, alto o atado, frecuencia, amplitud, tipo (0 árbol, 1 hamaca)]."""
        if not self.vivos:
            return {}
        out, meta, nombres = {}, [], []
        for i, (nombre, v) in enumerate(self.vivos.items()):
            for capa in ("base", "fuego", "aviva", "cielo", "ambiente", *DIRECCIONES_SOL):
                out[f"vivo{i}_{capa}"] = v[capa].astype(np.float16)
            x, b, al, f, amp = self.vivos_geo[nombre]
            meta.append([v["x0"], v["y0"], x, b, al, f, amp, 1.0 if nombre == "hamaca" else 0.0])
            nombres.append(nombre)
        out["vivos_meta"] = np.array(meta, F32)
        out["vivos_nombres"] = np.array(nombres)
        out["visible_fondo"] = self.visible_fondo.astype(np.float16)
        return out

    def datos_hamaca(self):
        """(L4) La hamaca sin nadie, con las mismas capas que las de los vivos (hamaca.npz, al lado de cielo.npz)."""
        v = getattr(self, "hamaca_vacia", None) or {}
        return {n: np.array([v["x0"], v["y0"]]) if n == "xy" else v[n].astype(np.float16)
                for n in ("xy", "base", "fuego", "aviva", "cielo", "ambiente", *DIRECCIONES_SOL) if v}

    def datos_grabado(self):
        """(K6.2) La máscara de las letras de la roca, para encenderlas al contemplar."""
        gr_ = getattr(self, "grabado", None)
        if gr_ is None:
            return {}
        m, orden, x0, y0 = gr_.mascara()
        return dict(grabado=m, grabado_orden=orden, grabado_xy=np.array([x0, y0]))

    def datos_cielo(self):
        B = self.banda
        m = self.frase_mascara
        ys, xs = np.nonzero(m > 0.01)
        y0f, y1f, x0f, x1f = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
        return dict(W=self.W, H=self.H, k=self.k, sx=self.sx, sy=self.sy, fx=self.fx, fy=self.fy, **self.m.datos(),
                    perfil=self.lz.perfil.astype(F32), cupula=self.lz.cupula.astype(F32), y0=B.y0,
                    visible=self.cielo_visible.astype(np.float16), lum=(self.cielo @ LUMA).astype(np.float16),
                    luz_cielo=(self.AS / np.asarray(LUZ_EXPLOSION, F32)).astype(np.float16),
                    **{f"dia_{n}": v.astype(np.float16) for n, v in self.DIA.items()},
                    dia_tapa=self.dia_tapa, dia_altura=self.dia_altura,
                    ocultos=(np.clip((self.frase_mascara + 0.8 * self.espiral_mascara if ESPIRAL_EN_FOTOGRAMAS else 0)
                                     + self.const_mascara, 0, 1) * 255).astype(np.uint8),
                    **self.datos_grabado(),
                    **({"estrellas_reales": np.array(1, np.uint8)} if ESTRELLAS_REALES else {}),
                    **self.via_lactea_galactica(),
                    figura=self.figura, asiento=self.asiento,
                    figura_color=self.color_figura(),
                    **self.datos_vivos(), **self.hierba_cerca(),
                    telescopio=self.telescopio,
                    constelaciones=self.lineas_const, arbol_hamaca=self.arbol_hamaca,
                    valla=np.array(getattr(self, "valla_postes", []), F32).reshape(-1, 4),  # x, base, x e y de la punta
                    farola=np.array(getattr(self, "farola_xy", ()), F32),
                    rocas=np.array(getattr(self, "rocas_pos", []), F32).reshape(-1, 3),
                    **self.datos_fuego(),
                    telescopio_color=self.estatica[int(self.telescopio[1]), int(self.telescopio[0])].astype(F32),
                    frase=(m[y0f:y1f, x0f:x1f] * 255).astype(np.uint8), frase_xy=np.array([x0f, y0f]))

    # ── fotogramas ──
    def base_paso(self, paso):
        img = self.estatica.copy()
        t = paso / PASOS
        for x, y, b, col, (a, z) in self.apagandose:
            v = 1 - ss(a, z, t)
            c = tuple(c0 + (c1 - c0) * (1 - v) for c0, c1 in zip(col, ROJO_FINAL))
            if v > 0.01:
                estrella(img, x, y, b * v**1.4, c, (0.5 + 0.4 * b) * self.k, 3 * self.k, 0.03 * b * v)
            gauss(img, x, y, 4.5 * self.k, 0.016 * (1 - v), ROJO_FINAL)
        if paso < PASOS - 1 and SUPERNOVA_EN_FOTOGRAMAS:
            self.restos(img, paso)
            u = paso / (PASOS - 2)
            fuerza = ss(0.55, 1.0, u)
            if fuerza > 0:
                col = np.asarray(mezcla_paradas(EVOLUCION, u**0.9), F32)
                y0 = self.banda.y0
                img[y0:] += (self.AS / np.asarray(LUZ_EXPLOSION, F32)) * col * F32(LUZ_GIGANTE * fuerza)
                gauss(img, self.sx, self.sy, 650 * self.k, 0.022 * fuerza, col)  # el cielo, algo rojizo
        return img

    def zona_viva(self):
        """El rectángulo (x0, x1, y0, y1) del que no sale nada de lo que se mueve en un paso (la luz del fuego, el humo, la
        hoguera, las chispas y las luciérnagas), o None si puede ser en cualquier sitio (estrellas que titilan)."""
        if self.titilantes:
            return None
        k, c = self.k, self.chispas
        cajas = [(*self.zona_luz, self.banda.y0, self.H), self.humo_caja, self.br_caja, self.ll_caja,
                 (self.fx - 424 * k, self.fx + 424 * k, self.fy - 438 * k, self.fy + 410 * k)]  # (120k · 3,5: el aire caliente)
        v = c["vida"]
        cajas.append((float((c["x0"] + np.minimum(0, c["vx"] * v) - c["wa"]).min()), float((c["x0"] + np.maximum(0, c["vx"] * v) + 9 * k * v * v + c["wa"]).max()),
                      float((c["y0"] + c["vy"] * v).min()), float((c["y0"] + 16 * k * v * v).max())))
        for l_ in self.luciernagas:
            r = 4.5 * 3.5 * k
            cajas.append((l_["x"] - 1.4 * l_["ax"] - r, l_["x"] + 1.4 * l_["ax"] + r, l_["y"] - l_["ay"] - r, l_["y"] + l_["ay"] + r))
        m = 8 * k + 4
        return (max(0, int(min(b[0] for b in cajas) - m)), min(self.W, int(max(b[1] for b in cajas) + m) + 1),
                max(0, int(min(b[2] for b in cajas) - m)), min(self.H, int(max(b[3] for b in cajas) + m) + 1))

    def fotograma(self, base, paso, t, supernova_ts=None, vida=None, en=None):
        """en: (imagen, zona_viva()) del cuadro anterior de este paso, para repintar solo la zona sobre ella."""
        if en is not None:
            img, (x0, x1, y0, y1) = en
            img[y0:y1, x0:x1] = base[y0:y1, x0:x1]
        else:
            img = base.copy()
        fase = (t / BUCLE_S) % 1
        self.titilar(img, fase)
        S = 0.0
        if supernova_ts is not None:
            S = self.supernova(img, supernova_ts)
        vida = vida_fuego(paso) if vida is None else vida  # vida: forzarla (los fijos «en brasas», batería baja)
        self.iluminar(img, fase, S, vida)
        self.humo(img, fase, S, vida)
        self.hoguera(img, fase, vida)
        self.chispas_(img, fase, vida)
        self.luciernagas_(img, fase)
        return img


# ─────────────────────────── salida ───────────────────────────

BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], F32) / 16


def a_bytes(img, realce=1.0):
    H, W = img.shape[:2]
    out = np.empty(img.shape, np.uint8)
    umbral = np.tile(BAYER, (16, W // 4 + 1))[:, :W, None]
    for a in range(0, H, 64):  # (R4: por franjas, sin copias del tamaño de la imagen)
        tr = img[a : a + 64]
        v = np.clip(tr * realce, 0, 1) ** (0.6 if realce > 1 else 1)
        out[a : a + 64] = np.clip(np.floor(v * 255 + umbral[: len(tr)]), 0, 255)
    return out


def guardar_png(img, ruta, realce=1.0):
    """A un temporal (oculto: rotar.sh no lo coge) y se cambia de golpe, como los WebP: nunca queda uno a medias."""
    ruta = Path(ruta)
    tmp = ruta.with_name(f".{ruta.name}.tmp")
    Image.fromarray(img if img.dtype == np.uint8 else a_bytes(img, realce)).save(tmp, format="PNG", compress_level=6)
    os.replace(tmp, ruta)


class Webp:
    """WebP animado sin pérdida vía ffmpeg (libwebp guarda solo lo que cambia entre fotogramas)."""

    def __init__(self, ruta, w, h, fps=FPS):
        # (a un temporal y, al acabar bien, se cambia de golpe: si se mata el proceso, ffmpeg cierra igualmente el
        # WebP y quedaría uno válido pero cortado con el nombre de verdad, que nadie volvería a generar)
        self.ruta = Path(ruta)
        self.tmp = self.ruta.with_name(f".{self.ruta.name}.tmp")  # (oculto y sin .webp: rotar.sh no lo coge)
        self.p = subprocess.Popen(
            ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgra",
             "-s", f"{w}x{h}", "-r", str(fps), "-i", "-", "-c:v", "libwebp_anim", "-lossless", "1",
             "-quality", "10", "-loop", "0", "-f", "webp", str(self.tmp)], stdin=subprocess.PIPE)
        self.buf = np.empty((h, w, 4), np.uint8)
        self.buf[..., 3] = 255

    def añadir(self, img):
        rgb = img if img.dtype == np.uint8 else a_bytes(img)
        self.buf[..., 0], self.buf[..., 1], self.buf[..., 2] = rgb[..., 2], rgb[..., 1], rgb[..., 0]
        self.p.stdin.write(self.buf.tobytes())

    def cerrar(self):
        self.p.stdin.close()
        if self.p.wait() != 0:
            self.tmp.unlink(missing_ok=True)
            raise RuntimeError("ffmpeg falló")
        os.replace(self.tmp, self.ruta)


ESC = None  # la escena del proceso padre (los hijos la heredan al bifurcarse)


def recorte(img, corte):
    """Lo que va a un monitor. corte: (carpeta, x0, x1) —una franja, la panorámica de antes— o (carpeta, (x, y, escala,
    ancho, alto)): un rectángulo del lienzo físico, reducido a la resolución del monitor (Lanczos, por canal)."""
    if len(corte) == 3:
        return img[:, corte[1]:corte[2]]
    x, y, e, w, h = corte[1]
    if abs(e - 1) < 1e-6 and float(x).is_integer() and float(y).is_integer():
        return img[int(y):int(y) + h, int(x):int(x) + w]
    caja = (x, y, x + w * e, y + h * e)
    return np.stack([np.asarray(Image.fromarray(np.ascontiguousarray(img[..., c_])).resize(
        (w, h), Image.LANCZOS, box=caja), F32) for c_ in range(img.shape[2])], -1)


def zona_en_corte(corte, zona, w, h):
    """Los píxeles (X0, X1, Y0, Y1) de ese corte (w×h) a los que llega lo que cambie en esa zona del lienzo, o None."""
    zx0, zx1, zy0, zy1 = zona
    x, y, e = (corte[1], 0, 1.0) if len(corte) == 3 else corte[1][:3]
    m = 4 if e != 1 else 0  # (px de salida que alcanza el filtro de Lanczos)
    X0, X1 = max(0, math.floor((zx0 - x) / e) - m) // 4 * 4, min(w, math.ceil((zx1 - x) / e) + m)  # (múltiplo de 4: el tramado)
    Y0, Y1 = max(0, math.floor((zy0 - y) / e) - m) // 4 * 4, min(h, math.ceil((zy1 - y) / e) + m)
    return (X0, X1, Y0, Y1) if X0 < X1 and Y0 < Y1 else None


def repintar_corte(rgb, img, corte, zona):
    """Pone al día rgb (los bytes de ese corte) donde cae la zona de img que ha cambiado: sale lo mismo que
    a_bytes(recorte(img, corte)) entero."""
    caja = zona_en_corte(corte, zona, rgb.shape[1], rgb.shape[0])
    if caja is None:
        return
    X0, X1, Y0, Y1 = caja
    x, y, e = (corte[1], 0, 1.0) if len(corte) == 3 else corte[1][:3]
    if len(corte) == 3 or (abs(e - 1) < 1e-6 and float(x).is_integer() and float(y).is_integer()):
        sub = img[int(y) + Y0 : int(y) + Y1, int(x) + X0 : int(x) + X1]
    else:  # solo la parte del lienzo que hace falta, con margen para el filtro
        bx0, by0, bx1, by1 = x + X0 * e, y + Y0 * e, x + X1 * e, y + Y1 * e
        mg = int(3 * e) + 4
        ox, oy = max(0, int(bx0) - mg), max(0, int(by0) - mg)
        tr = img[oy : int(by1) + mg, ox : int(bx1) + mg]
        sub = np.stack([np.asarray(Image.fromarray(np.ascontiguousarray(tr[..., c_])).resize(
            (X1 - X0, Y1 - Y0), Image.LANCZOS, box=(bx0 - ox, by0 - oy, min(bx1 - ox, tr.shape[1]), min(by1 - oy, tr.shape[0]))), F32)
            for c_ in range(3)], -1)
    rgb[Y0:Y1, X0:X1] = a_bytes(sub)


def tam_corte(corte, esc):
    if len(corte) == 3:
        return (corte[2] or esc.W) - corte[1], esc.H
    return corte[1][3], corte[1][4]


QUIETO = "quieto.png"  # la imagen de un monitor en el que no se mueve nada: sus pasos son enlaces a ella


def enlazar(ruta, a):
    """ruta → a (en la misma carpeta), de golpe, haya lo que haya."""
    tmp = ruta.with_name(f".{ruta.name}.tmp")
    tmp.unlink(missing_ok=True)
    tmp.symlink_to(a)
    os.replace(tmp, ruta)


def apartar_quietos(esc, cortes, nombres):
    """(R5) A los monitores a los que no llega nada de lo que se mueve (en la panorámica, el externo: la hoguera está en el
    otro) les basta una imagen, la misma en todos los pasos: se guarda una vez y sus archivos (nombres) son enlaces a ella.
    → los cortes que sí se mueven. Con estrellas que titilan o la supernova en los fotogramas, todos."""
    zona = None if esc.apagandose or SUPERNOVA_EN_FOTOGRAMAS else esc.zona_viva()
    quietos = [c_ for c_ in cortes if zona is not None and zona_en_corte(c_, zona, *tam_corte(c_, esc)) is None]
    if quietos:
        img = esc.fotograma(esc.base_paso(0), 0, 0.0)
    for c_ in quietos:
        guardar_png(recorte(img, c_), c_[0] / QUIETO)
        for n in nombres:
            enlazar(c_[0] / n, QUIETO)
        print(f"  {c_[0].name}: no se mueve nada; una imagen para {len(nombres)} archivos", flush=True)
    return [c_ for c_ in cortes if c_ not in quietos]


def esperar_memoria():
    """OUTER_LIBRE_GB: antes de cada paso, espera a que haya esa memoria disponible (pruebas/regenerar_tandas.sh)."""
    libre = float(os.environ.get("OUTER_LIBRE_GB", 0))
    while libre > 0:
        with open("/proc/meminfo") as f:
            if next(int(l_.split()[1]) for l_ in f if l_.startswith("MemAvailable")) / 1048576 >= libre:
                return
        time.sleep(15)


def tarea(args):
    """Un paso del ciclo. carpeta: una carpeta, o [(carpeta, x0, x1)] para repartir cada fotograma entre monitores
    (panorámica: awww no reparte una imagen entre salidas, así que cada una tiene su mitad)."""
    tipo, paso, carpeta = args
    cortes = carpeta if isinstance(carpeta, list) else [(carpeta, 0, None)]  # (o (carpeta, rect): recorte())
    esperar_memoria()
    t0 = time.time()
    esc = ESC
    base = esc.base_paso(paso)
    if tipo == "brasas":  # solo el fijo del paso con la hoguera en brasas (batería muy baja): luz y humo coherentes
        png_ = f"brasas_{paso:02d}.png"  # (antes de abrir ningún WebP: no se toca nada más)
        img = esc.fotograma(base, paso, 0.0, vida=0.12)
        for c_ in cortes:
            guardar_png(recorte(img, c_), c_[0] / png_)
        return f"{png_} {time.time() - t0:.0f} s"
    nombre = f"paso_{paso:02d}.webp"
    ws = [Webp(c_[0] / nombre, *tam_corte(c_, esc)) for c_ in cortes]

    def añadir(img):
        for w, c_ in zip(ws, cortes):
            w.añadir(recorte(img, c_))

    def png(img):
        for c_ in cortes:
            guardar_png(recorte(img, c_), c_[0] / f"paso_{paso:02d}.png")
    if tipo == "supernova":
        for i in range(int(SUPERNOVA_S * FPS)):
            ts = i / FPS
            añadir(esc.fotograma(base, paso, ts, supernova_ts=ts))
        png(esc.fotograma(base, paso, 9.0, supernova_ts=9.0))
    else:
        # (R4) el fondo pasa a bytes una vez; luego, en cada cuadro, solo la zona que se mueve
        zona = esc.zona_viva() or (0, esc.W, 0, esc.H)
        img = esc.fotograma(base, paso, 0.0)
        rgbs = [a_bytes(recorte(img, c_)) for c_ in cortes]
        for c_, rgb in zip(cortes, rgbs):
            guardar_png(rgb, c_[0] / f"paso_{paso:02d}.png")
        for i in range(int(round(BUCLE_S * FPS))):
            if i > 0:
                esc.fotograma(base, paso, i / FPS, en=(img, zona))
            for w, c_, rgb in zip(ws, cortes, rgbs):
                if i > 0:
                    repintar_corte(rgb, img, c_, zona)
                w.añadir(rgb)
    for w in ws:
        w.cerrar()
    tam = sum((c_[0] / nombre).stat().st_size for c_ in cortes)
    return f"{nombre}{f' ×{len(cortes)}' if len(cortes) > 1 else ''} {tam / 1e6:.1f} MB {time.time() - t0:.0f} s"


def prueba_evento(esc, nombre, tc, fps=None, max_s=None, crear=None):
    import cielo as cl
    import fisica  # noqa: F401  (los eventos con física real)
    c = cl.Cielo(esc.datos_cielo())
    rng = np.random.default_rng()
    T0 = 2_000_000 * SEGUNDOS_CICLO + tc
    if crear:  # avisos y celebraciones: uno o varios eventos juntos
        evs = crear(c, rng, T0 + 1.0)

        class Grupo(cl.Evento):
            en_la_estrella = False
            fps = max(e.fps for e in evs)

            def __init__(self):
                self.c, self.t0, self.dur = c, T0 + 1.0, max(e.t0 + e.dur for e in evs) - (T0 + 1.0)

            def sprites(self, t):
                return sum((e.sprites(t) for e in evs if e.t0 <= t <= e.t0 + e.dur), [])

            def luces(self, t):
                return sum((e.luces(t) for e in evs if e.t0 <= t <= e.t0 + e.dur), [])

            def describir(self):
                return " + ".join(getattr(e, "nombre", "?") for e in evs)
        ev = Grupo()
    else:
        ev = cl.EVENTOS[nombre](c, rng, T0 + 1.0)
    print(f"  {ev.describir()}")
    fps = fps or min(15, max(4, ev.fps))
    n = int((min(ev.dur, max_s or 1e9) + 2.0) * fps)
    paso = int(tc // (SEGUNDOS_CICLO / PASOS))
    base = esc.base_paso(paso)
    k = esc.k
    if ev.en_la_estrella or nombre == "cme":
        r = 120 if nombre == "llamarada" else 160 if nombre == "protuberancia" else 300
        caja = (int(esc.sx - r * k), int(esc.sy - r * 0.6 * k), int(esc.sx + r * k), int(esc.sy + r * 0.6 * k))
        aumento = 3 if r < 200 else 2
    else:  # la zona por la que pasa el evento
        xs, ys = [], []
        for i in range(0, n, 3):
            t = T0 + i / fps
            for s_ in sum((e.sprites(t) for e in cl.activos_en([ev], t) if not e.en_la_estrella), []):
                xs += [s_.x, s_.x + s_.arr.shape[1] * s_.escala]
                ys += [s_.y, s_.y + s_.arr.shape[0] * s_.escala]
            for luz in ev.luces(t):
                if luz[0] == "borde" and luz[1]:
                    xs += [luz[1][0] - 80 * k, luz[1][0] + 80 * k]
                    ys += [luz[1][1] - 60 * k, luz[1][1] + 60 * k]
        if not xs:
            xs, ys = [0, esc.W], [0, esc.H]
        m = 40 * k
        caja = (int(max(0, min(xs) - m)), int(max(0, min(ys) - m)), int(min(esc.W, max(xs) + m)), int(min(esc.H, max(ys) + m)))
        aumento = 2 if (caja[2] - caja[0]) < 700 * k else 1
    x0, y0, x1, y1 = caja
    w = Webp(SALIDAS / f"prueba_evento_{nombre}.webp", (x1 - x0) * aumento, (y1 - y0) * aumento, fps)
    claves = set(np.linspace(0, n - 1, 6).astype(int).tolist())
    hoja = []
    for i in range(n):
        t = T0 + i / fps
        img = esc.fotograma(base, paso, (t - T0) % BUCLE_S)
        vivos = cl.activos_en([ev], t)
        cl.componer(img, c.sprites(t, vivos) + c.contemplacion(t, 0.0)[0])  # con la figura y el telescopio
        cl.componer(img, cl.luces_a_sprites(c, sum((e.luces(t) for e in vivos), [])))
        rec = img[y0:y1, x0:x1]
        if aumento > 1:
            rec = np.repeat(np.repeat(rec, aumento, 0), aumento, 1)
        w.añadir(rec)
        if i in claves:
            hoja.append(Image.fromarray(a_bytes(rec, 2.2)))
    w.cerrar()
    ancho = sum(h.width for h in hoja)
    tira = Image.new("RGB", (ancho, hoja[0].height))
    xx = 0
    for h in hoja:
        tira.paste(h, (xx, 0))
        xx += h.width
    tira.save(SALIDAS / f"prueba_evento_{nombre}_hoja.png")
    print(f"→ {SALIDAS}/prueba_evento_{nombre}.webp ({ev.dur:.0f} s)")


CONTRASTE_BASE = dict(CONTRASTE)


def preparar(w, h, monitor, marco=None):
    global ESC
    CONTRASTE.clear()
    CONTRASTE.update(CONTRASTE_BASE, **CONTRASTE_POR_MONITOR.get(monitor, {}))
    print(f"{monitor} {w}x{h}: preparando la escena…", flush=True)
    informe = {}
    ESC = Escena(w, h, informe, marco)
    print("  diferencia de brillo de lo oculto (percentil 90; Vía Láctea y nebulosas, en su máximo):")
    for clave, v in informe.items():
        if clave == "planetas" and not PLANETAS:
            continue
        pedido = CONTRASTE.get(clave)
        print(f"    {clave:15} {v * 100:4.1f} %" + (f"  (pedido {pedido * 100:.1f} %)" if pedido else ""))
    return ESC


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--prueba", action="store_true")
    ap.add_argument("--prueba-bucle", action="store_true")
    ap.add_argument("--evento", help="fuerza un evento y lo guarda como prueba_evento_<nombre>.webp")
    ap.add_argument("--en", type=float, default=610.0, help="segundo del ciclo para --evento")
    ap.add_argument("--fps", type=float, help="fotogramas por segundo de la prueba del evento")
    ap.add_argument("--max-s", type=float, help="solo los primeros segundos del evento")
    ap.add_argument("--aviso", nargs=2, metavar=("TIPO", "TITULO"), help="examen|entrega|cumpleaños y su título")
    ap.add_argument("--dias", type=int, default=3, help="días que faltan para el aviso (0 = hoy)")
    ap.add_argument("--celebrar", nargs="?", const="todas", help="una celebración (o todas, menos la legendaria)")
    ap.add_argument("--discreto", action="store_true", help="avisos y celebraciones sin texto")
    ap.add_argument("--nubes", nargs="?", const="viento", help="nubes del registro: cobertura 0…1, o «viento» (se despejan)")
    ap.add_argument("--agujero", nargs="?", const="1", help="el agujero negro con esa edad en años (o «disrupcion»)")
    ap.add_argument("--mundo", nargs="+", metavar="QUE", help="hora «AAAA-MM-DD HH:MM» | otoño | invierno | primavera | verano | musica | bateria")
    ap.add_argument("--cuidado", choices=["madrugada", "pausa"], help="la madrugada (se duerme, búho) o la invitación del tronco")
    ap.add_argument("--guino", choices=["cuantico", "senal", "aniversario"], help="los guiños al juego")
    ap.add_argument("--conocimiento", action="store_true", help="la constelación de tus notas (realzada) y un destello")
    ap.add_argument("--racha", type=int, nargs="?", const=12, help="piedras de la racha: N días (las 3 últimas, la racha)")
    ap.add_argument("--solo", help="pasos separados por comas (el último es la supernova)")
    ap.add_argument("--resolucion")
    ap.add_argument("--brasas", action="store_true", help="solo los fijos de la hoguera en brasas (batería muy baja)")
    ap.add_argument("--hamaca", action="store_true", help="(L4) solo hamaca.npz (la hamaca sin nadie), en uno y pano")
    ap.add_argument("--datos", action="store_true", help="solo cielo.npz (los datos de la capa en vivo), en uno y pano")
    ap.add_argument("--panoramica", action="store_true",
                    help="una sola escena estirada entre los monitores (frames/pano); outer-disposicion la elige")
    ap.add_argument("--monitor", help="solo este monitor")
    args = ap.parse_args()

    monitores = [args.monitor] if args.monitor else list(MONITORES)
    res = args.resolucion or RESOLUCION
    salidas = detectar_salidas() if res == "auto" else {}
    tamaños = {}
    for mon in monitores:
        if res != "auto":
            tamaños[mon] = tuple(map(int, res.lower().split("x")))
        elif mon in salidas:
            tamaños[mon] = salidas[mon]
        elif salidas:
            tamaños[mon] = next(iter(salidas.values()))
            print(f"Aviso: {mon} no está conectado; uso {tamaños[mon][0]}x{tamaños[mon][1]}")
        else:
            sys.exit("No he podido detectar la resolución: usa --resolucion 1920x1080")

    if args.evento:
        esc = preparar(*tamaños[monitores[0]], monitores[0])
        prueba_evento(esc, args.evento, args.en, args.fps, args.max_s)
        return
    if args.guino:
        import avisos as av
        import guinos as gu
        esc = preparar(*tamaños[monitores[0]], monitores[0])
        crear = lambda c, r, t0: [gu.GuinoEvento(c, r, t0, args.guino, av.config().get("guinos", {}))]  # noqa: E731
        prueba_evento(esc, f"guino_{args.guino}", args.en, args.fps, args.max_s, crear=crear)
        return
    if args.cuidado:
        import cuidado as cu
        esc = preparar(*tamaños[monitores[0]], monitores[0])
        carpeta = rutas.FRAMES / monitores[0]
        crear = lambda c, r, t0: [cu.CuidadoEvento(c, r, t0, args.cuidado, carpeta)]  # noqa: E731
        prueba_evento(esc, f"cuidado_{args.cuidado}", args.en, args.fps, args.max_s, crear=crear)
        return
    if args.mundo:
        import datetime as dt_
        import astro as as_
        import avisos as av
        import mundo as mu
        esc = preparar(*tamaños[monitores[0]], monitores[0])
        A = as_.Astro()
        if A.d is None:
            sys.exit("Falta la caché astronómica: python3 astro.py --calcular")
        que, valor = args.mundo[0], None
        if que == "hora":
            valor = dt_.datetime.strptime(" ".join(args.mundo[1:]), "%Y-%m-%d %H:%M").timestamp()
        carpeta = rutas.FRAMES / monitores[0]
        crear = lambda c, r, t0: [mu.MundoEvento(c, r, t0, A, av.config().get("mundo", {}), carpeta, que, valor)]  # noqa: E731
        prueba_evento(esc, "mundo_" + "_".join(args.mundo).replace(" ", "_").replace(":", ""), args.en, args.fps,
                      args.max_s, crear=crear)
        return
    if args.agujero:
        import agujero as an
        import avisos as av
        esc = preparar(*tamaños[monitores[0]], monitores[0])
        cfg = av.config().get("agujero_negro", {})
        carpeta = rutas.FRAMES / monitores[0]
        dis = args.agujero == "disrupcion"
        años = 1.0 if dis else float(args.agujero)
        crear = lambda c, r, t0: [an.AgujeroEvento(c, r, t0, años, cfg, carpeta, dis)]  # noqa: E731
        prueba_evento(esc, f"agujero_{args.agujero}", args.en, args.fps, args.max_s, crear=crear)
        return
    if args.conocimiento or args.racha:
        import avisos as av
        import conocimiento as co
        import panel
        esc = preparar(*tamaños[monitores[0]], monitores[0])
        cfg = av.config()
        if args.conocimiento:
            datos = panel.notas()
            if not datos:
                sys.exit("No puedo leer las notas de Panel Maestro (mira ~/.local/state/outer-wallpaper/panel.log)")
            crear = lambda c, r, t0: [co.ConocimientoEvento(c, r, t0, *datos, cfg.get("conocimiento", {}))]  # noqa: E731
            prueba_evento(esc, "conocimiento", args.en, args.fps, args.max_s, crear=crear)
        else:
            crear = lambda c, r, t0: [co.RachaEvento(c, r, t0, args.racha, min(3, args.racha), cfg.get("racha", {}))]  # noqa: E731
            prueba_evento(esc, f"racha_{args.racha}", args.en, args.fps, args.max_s, crear=crear)
        return
    if args.nubes:
        import nubes as nb
        esc = preparar(*tamaños[monitores[0]], monitores[0])
        if args.nubes == "viento":
            crear = lambda c, r, t0: [nb.NubesEvento(c, r, t0, cob=0.75, viento_en=4.0)]  # noqa: E731
        else:
            cob = float(args.nubes)
            crear = lambda c, r, t0: [nb.NubesEvento(c, r, t0, cob=cob, dur=6.0)]  # noqa: E731
        prueba_evento(esc, f"nubes_{args.nubes}", args.en, args.fps, args.max_s, crear=crear)
        return
    if args.aviso or args.celebrar:
        import avisos as av
        esc = preparar(*tamaños[monitores[0]], monitores[0])
        if args.aviso:
            tipo, titulo = args.aviso
            d = args.dias
            if tipo == "examen":
                texto = f"{titulo} · {av.cuando(d)}"
                crear = lambda c, r, t0: [av.Fuegos(c, r, t0, texto=texto, escala=1.35 if d == 0 else 1.0,  # noqa: E731
                                                    cohetes=3 if d == 0 else 0, discreto=args.discreto)]
            elif tipo == "entrega":
                texto = f"{titulo} · {av.cuando(d)}"
                crear = lambda c, r, t0: [av.Dirigible(c, r, t0, texto=texto, escala=1.3 if d == 0 else 1.0,  # noqa: E731
                                                       guirnalda=d == 0, discreto=args.discreto)]
            elif tipo in ("cumpleaños", "cumpleanos"):
                crear = ((lambda c, r, t0: [av.FarolillosEvento(c, r, t0)]) if d == 0 else  # noqa: E731
                         (lambda c, r, t0: [av.FugazNombre(c, r, t0, titulo, discreto=args.discreto)]))
            else:
                sys.exit("tipo de aviso: examen, entrega o cumpleaños")
            prueba_evento(esc, f"aviso_{tipo}", args.en, args.fps, args.max_s, crear=crear)
        else:
            nombres = list(av.CELEBRACIONES) + ["avivar"] if args.celebrar == "todas" else [args.celebrar]
            for n in nombres:
                if n == "legendaria":
                    sys.exit("La legendaria no se puede ver a propósito.")
                if n == "avivar":
                    crear = lambda c, r, t0: [av.Avivar(c, r, t0, minutos=0.4)]  # noqa: E731
                elif n in av.CELEBRACIONES:
                    texto = None if args.discreto else "¡Hecho!"
                    crear = lambda c, r, t0, n=n, texto=texto: av.crear_celebracion(c, r, t0, n, texto=texto)  # noqa: E731
                else:
                    sys.exit(f"celebraciones: {', '.join(av.CELEBRACIONES)}, avivar")
                prueba_evento(esc, f"celebrar_{n}", args.en, args.fps, args.max_s, crear=crear)
        return

    if args.prueba or args.prueba_bucle:
        mon = monitores[0]
        esc = preparar(*tamaños[mon], mon)
        if args.prueba:
            import cielo as cl
            c = cl.Cielo(esc.datos_cielo())
            T0 = 2_000_000 * SEGUNDOS_CICLO  # un inicio de ciclo cualquiera
            for nombre, tc in (("prueba_sistema", 610.0), ("prueba_gigante", 1255.0)):
                paso = int(tc // (SEGUNDOS_CICLO / PASOS))
                img = esc.fotograma(esc.base_paso(paso), paso, tc % BUCLE_S)
                cl.componer(img, c.sprites(T0 + tc))
                guardar_png(img, SALIDAS / f"{nombre}.png")
                x0, y0 = int(esc.sx - 290 * esc.k), int(esc.sy - 120 * esc.k)
                zoom = Image.fromarray(a_bytes(img[y0 : y0 + int(240 * esc.k), x0 : x0 + int(580 * esc.k)], 1.6))
                zoom.resize((zoom.width * 3, zoom.height * 3), Image.LANCZOS).save(SALIDAS / f"{nombre}_zoom.png")
            print(f"→ {SALIDAS}/prueba_sistema.png (+_zoom), prueba_gigante.png (+_zoom)")
            img = esc.fotograma(esc.base_paso(20), 20, 1.3)
            guardar_png(img, SALIDAS / "prueba_normal.png")
            guardar_png(img, SALIDAS / "prueba_normal_realce.png", 4.0)
            print(f"→ {SALIDAS}/prueba_normal.png, prueba_normal_realce.png")
            if SUPERNOVA_EN_FOTOGRAMAS:  # (si no, la pinta la capa: aquí no hay cáscara que dibujar)
                base = esc.base_paso(PASOS - 1)
                for nombre, ts in (("prueba_supernova", 6.3), ("prueba_supernova_onda", 11.0)):
                    guardar_png(esc.fotograma(base, PASOS - 1, ts, supernova_ts=ts), SALIDAS / f"{nombre}.png")
                print(f"→ {SALIDAS}/prueba_supernova.png, prueba_supernova_onda.png")
        if args.prueba_bucle:
            base = esc.base_paso(20)
            fx, fy, k = esc.fx, esc.fy, esc.k
            x0, y0 = max(0, int(fx - 300 * k)), max(0, int(fy - 520 * k))
            x1, y1 = min(esc.W, int(fx + 560 * k)), min(esc.H, int(fy + 90 * k))
            w = Webp(SALIDAS / "prueba_bucle.webp", x1 - x0, y1 - y0)
            for i in range(int(BUCLE_S * FPS)):
                w.añadir(esc.fotograma(base, 20, i / FPS)[y0:y1, x0:x1])
            w.cerrar()
            print(f"→ {SALIDAS}/prueba_bucle.webp")
        return

    pasos = [int(p) for p in args.solo.split(",")] if args.solo else list(range(PASOS))
    frames = rutas.FRAMES  # otra carpeta: regenerar sin tocar lo que se ve
    frames.mkdir(parents=True, exist_ok=True)
    if args.brasas:
        generar_brasas(frames)
        return
    if args.datos or args.hamaca:
        generar_datos(frames, monitores, tamaños, solo_hamaca=not args.datos)
        return
    if args.panoramica:
        generar_panoramica(frames, pasos)
        return
    raiz = frames / "uno"  # la versión de siempre: la misma escena en cada monitor
    raiz.mkdir(exist_ok=True)
    hechos = {}
    for mon in monitores:
        w, h = tamaños[mon]
        clave = (w, h, tuple(sorted({**CONTRASTE_BASE, **CONTRASTE_POR_MONITOR.get(mon, {})}.items())))
        destino = raiz / mon
        if clave in hechos:
            if destino.is_symlink() or destino.is_file():
                destino.unlink()
            elif destino.is_dir():
                shutil.rmtree(destino)
            destino.symlink_to(hechos[clave].name)
            print(f"{mon}: mismos fotogramas que {hechos[clave].name} (enlace)")
            continue
        if destino.is_symlink():
            destino.unlink()
        destino.mkdir(exist_ok=True)
        for viejo in list(destino.glob("frame_*.png")):  # restos de la versión 1
            viejo.unlink()
        preparar(w, h, mon)
        guardar_datos(destino)
        trabajos = []
        for p in pasos:
            trabajos.append(("supernova" if p == PASOS - 1 and SUPERNOVA_EN_FOTOGRAMAS else "paso", p, destino))
        trabajos.sort(key=lambda t: t[0] != "supernova")  # la larga primero
        t0 = time.time()
        with mp.get_context("fork").Pool(PROCESOS, maxtasksperchild=6) as pool:
            for i, msg in enumerate(pool.imap_unordered(tarea, trabajos), 1):
                print(f"  [{i}/{len(trabajos)}] {msg}", flush=True)
        print(f"  {time.time() - t0:.0f} s")
        hechos[clave] = destino
    escribir_ciclo(frames, monitores, pasos)
    limpiar_cache_awww(raiz)
    for mon in monitores:  # si aún no hay disposición elegida, la de un monitor
        if not (frames / mon).exists() and not (frames / mon).is_symlink():
            (frames / mon).symlink_to(Path("uno") / mon)
    print(f"Listo: {raiz}")


def guardar_datos(carpeta, solo_hamaca=False, datos=None):
    """cielo.npz y hamaca.npz de la escena preparada (ESC). → los datos del cielo (para otra carpeta igual)"""
    guardar_npz(carpeta / "hamaca.npz", ESC.datos_hamaca())
    if not solo_hamaca:
        datos = ESC.datos_cielo() if datos is None else datos
        guardar_npz(carpeta / "cielo.npz", datos)
    return datos


def generar_datos(frames, monitores, tamaños, solo_hamaca=False):
    """Rehace solo cielo.npz de cada disposición que exista (sin tocar los fotogramas): para la capa en vivo."""
    hechos = {}
    for mon in monitores:
        destino = frames / "uno" / mon
        if not destino.exists() or destino.is_symlink():
            continue
        w, h = tamaños[mon]
        clave = (w, h, tuple(sorted({**CONTRASTE_BASE, **CONTRASTE_POR_MONITOR.get(mon, {})}.items())))
        if clave not in hechos:
            preparar(w, h, mon)
            hechos[clave] = None if solo_hamaca else ESC.datos_cielo()
        guardar_datos(destino, solo_hamaca, hechos[clave])
        print(f"→ {destino}", flush=True)
    pano = frames / "pano"
    if (pano / "disposicion.json").exists():
        d = json.loads((pano / "disposicion.json").read_text())
        preparar(d["ancho"], d["alto"], "pano", marco_pano(d))
        guardar_datos(pano, solo_hamaca)
        print(f"→ {pano}", flush=True)


def guardar_npz(ruta, datos):
    """Escribe a un temporal y lo cambia de golpe: la capa en vivo nunca lee un archivo a medias."""
    tmp = ruta.with_suffix(".tmp.npz")
    np.savez_compressed(tmp, **{k_: np.asarray(v) for k_, v in datos.items()})
    os.replace(tmp, ruta)


def escribir_ciclo(frames, monitores, pasos):
    """ciclo.json dice, entre otras cosas, si el último paso es la supernova animada: se escribe al hacer ese paso (o si
    no está). Al rehacer solo otros, el que hay sigue valiendo."""
    if PASOS - 1 not in pasos and (frames / "ciclo.json").exists():
        return
    (frames / "ciclo.json").write_text(json.dumps({
        "pasos": PASOS, "segundos": SEGUNDOS_CICLO, "bucle": BUCLE_S,
        "supernova": PASOS - 1 if SUPERNOVA_EN_FOTOGRAMAS else -1,
        "monitores": monitores, "semilla": SEMILLA}))


def limpiar_cache_awww(raiz):
    """awww guarda en caché los fotogramas por ruta: sin esto enseñaría las animaciones viejas (solo los de raiz)."""
    prefijo = str(raiz.resolve()).replace("/", "_")
    for f in (Path.home() / ".cache" / "awww").glob(f"*/{prefijo}_*"):
        f.unlink()


def generar_brasas(frames):
    """brasas_XX.png en frames/uno/<monitor> y en frames/pano/<monitor> (si está): no toca ningún WebP."""
    global ESC
    hechas = []
    uno = frames / "uno" / MONITORES[0]
    if uno.is_dir():
        preparar(1920, 1080, MONITORES[0])  # la de un monitor (los dos comparten carpeta)
        hechas.append([(uno.resolve(), 0, None)])
        _brasas(hechas[-1])
    disp = frames / "pano" / "disposicion.json"
    if disp.exists():
        d = json.loads(disp.read_text())
        m = marco_pano(d)
        preparar(d["ancho"], d["alto"], "pano", m)
        if m is not None:  # (la física: los mismos rectángulos con los que se generó)
            cortes = [(frames / "pano" / n, r_) for n, r_ in m.monitores.items()]
        else:
            anchos = sorted(d["monitores"].items(), key=lambda m: m[1])
            cortes = [(frames / "pano" / n, x, (anchos[i + 1][1] if i + 1 < len(anchos) else d["ancho"])) for i, (n, x) in enumerate(anchos)]
        _brasas(cortes)
    print("Listo: fijos en brasas")


def _brasas(cortes):
    t0 = time.time()
    cortes = apartar_quietos(ESC, cortes, [f"brasas_{p:02d}.png" for p in range(PASOS)])
    n = PROCESOS_FISICA if any(len(c_) == 2 for c_ in cortes) else PROCESOS
    with mp.get_context("fork").Pool(min(PROCESOS, n)) as pool:
        for i, msg in enumerate(pool.imap_unordered(tarea, [("brasas", p, cortes) for p in range(PASOS)]), 1):
            pass
    print(f"  {PASOS} fijos en {time.time() - t0:.0f} s → {', '.join(str(c[0]) for c in cortes)}")


PROCESOS_FISICA = 6  # la panorámica física pinta un lienzo del doble de píxeles: menos procesos a la vez (RAM)


def marco_pano(d):
    """El marco de una panorámica ya generada (su disposicion.json), o None si es la de antes."""
    if not d.get("fisica"):
        return None
    x0, y0, xe, hr = d["marco"]
    return escena.Marco(d["ancho"], d["alto"], x0, y0, x_esc=xe, h_ref=hr,
                        monitores={n: tuple(v) for n, v in d["rect"].items()})


def generar_panoramica(frames, pasos):
    """Una sola escena del mundo, con los monitores donde están en la mesa (calibracion.py, outer-calibrar: fase F):
    se pinta el lienzo físico y cada monitor guarda su rectángulo, a su resolución, en frames/pano/<monitor>."""
    global ESC, PROCESOS
    import calibracion
    disp = calibracion.disposicion()
    if len(disp) < 2:
        sys.exit("La panorámica necesita los dos monitores conectados (hyprctl monitors)")
    m = escena.marco_fisico(disp)
    raiz = frames / "pano"
    raiz.mkdir(parents=True, exist_ok=True)
    cortes = []
    for nombre, rect in m.monitores.items():
        d = raiz / nombre
        if d.is_symlink():
            d.unlink()
        d.mkdir(exist_ok=True)
        cortes.append((d, rect))
    print(f"Panorámica física {m.W}x{m.H} ({'calibrada' if calibracion.calibrada() else 'sin calibrar'}): "
          + ", ".join(f"{n} en ({x:.0f}, {y:.0f}) ×{e:.3f}" for n, (x, y, e, *_r) in m.monitores.items()))
    preparar(m.W, m.H, "pano", m)
    guardar_datos(raiz)
    (raiz / "disposicion.json").write_text(json.dumps(dict(
        ancho=m.W, alto=m.H, fisica=True, marco=[m.x0, m.y0, m.x_esc, m.h_ref],
        monitores={n: int(round(r_[0])) for n, r_ in m.monitores.items()},  # (la x donde empieza: lo de antes)
        rect={n: list(r_) for n, r_ in m.monitores.items()},
        mm={d_["nombre"]: [d_["x_mm"], d_["y_mm"], d_["mm_px"]] for d_ in disp})))
    cortes = apartar_quietos(ESC, cortes, [f"paso_{p:02d}.{e}" for p in pasos for e in ("webp", "png")])
    trabajos = [("supernova" if p == PASOS - 1 and SUPERNOVA_EN_FOTOGRAMAS else "paso", p, cortes) for p in pasos] if cortes else []
    trabajos.sort(key=lambda t: t[0] != "supernova")
    t0 = time.time()
    PROCESOS = min(PROCESOS, PROCESOS_FISICA)
    with mp.get_context("fork").Pool(PROCESOS, maxtasksperchild=6) as pool:
        for i, msg in enumerate(pool.imap_unordered(tarea, trabajos), 1):
            print(f"  [{i}/{len(trabajos)}] {msg}", flush=True)
    print(f"  {time.time() - t0:.0f} s")
    escribir_ciclo(frames, MONITORES, pasos)
    limpiar_cache_awww(raiz)
    print(f"Listo: {raiz} (para usarla: outer-disposicion panoramica)")


if __name__ == "__main__":
    import tope
    tope.dentro_de_tope("generar")  # (K0) en su ámbito con tope de memoria: un pico lo frena a él, no al escritorio
    main()
