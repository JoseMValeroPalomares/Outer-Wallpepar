"""
Las nubes reales del lugar (tiempo.py): tres capas con su tipo y su cantidad real (0 % despejado … 100 % cubierto).

- Bajas → cúmulos y estratocúmulos: algodonosos, con volumen (y un manto continuo si cubren todo).
- Medias → altocúmulos: bancos de nubecillas.
- Altas → cirros: finos, en hebras; dejan entrever lo de detrás.

Vistas en perspectiva (grandes arriba, pequeñas y apretadas cerca del horizonte), iluminadas con el Sol real: de día
blancas con los bordes iluminados y las bases grises; al amanecer y al atardecer, las bases naranjas y rosas desde el
lado del Sol y lo de arriba en sombra; al anochecer, oscuras con un último borde rojizo; de noche casi negras (tapan
las estrellas), plateadas en los bordes si hay Luna. Van encima de todo lo lejano (estrellas, la estrella del ciclo, sus
planetas, el agujero negro, los eventos del cielo) y debajo del paisaje.

Rendimiento: el ruido (fBm) se calcula en otro hilo, solo cuando cambian los datos del tiempo o toca que cambien de
forma (cada ~8 min, con un fundido). Con la GPU (fase H, shaders/nubes.frag) la luz se pone en cada fotograma y cada
capa se desliza con el viento de forma continua; sin ella (numpy), el color se rehace en el hilo cuando cambia la luz
y las capas se deslizan de celda en celda (cada fila a su velocidad: cerca del horizonte, más despacio).
"""

SUAVE = True  # GPU: deslizar con fracciones de celda (las pruebas contra numpy lo apagan)

import math
import os
import threading
import time
from typing import NamedTuple

import numpy as np

import cielo as cl
import cielofisico as cf
import escena
import estilo
import generate as g
import gl
import gpu
import luz_zodiacal
from generate import F32, smoothstep, ss

Q = 3  # las nubes son suaves: a 1/3 de resolución (GTK las escala con filtro lineal)
CADA_ALTA = 0.06  # s: las nubes no se repintan más a menudo (15 fps), aunque un evento pida 30
MARGEN = 420  # px de más a cada lado: lo que se pueden deslizar antes de rehacerlas
TIPOS = {  # tamaño aparente, opacidad máxima y velocidad aparente (las altas parecen ir más despacio)
    "altas": dict(tam=1.0, opac=0.5, vel=0.55),
    "medias": dict(tam=1.0, opac=0.86, vel=0.8),
    "bajas": dict(tam=1.0, opac=0.96, vel=1.0),
}
ORDEN = ("altas", "medias", "bajas")  # de atrás adelante
# K2 bis: con la GPU, a resolución completa (shaders/nubes_alta.frag): las formas a 1/Q leídas con filtro bicúbico y
# el borde deshilachado con ruido fino que va con la nube: escala del ruido en el plano de las nubes (U, V: px a la
# altura del cénit) y fuerza. Sin ella (DETALLE_BORDE = False: las pruebas contra numpy), a 1/Q como numpy.
DETALLE = {"altas": (70.0, 12.0, 0.45), "medias": (26.0, 10.0, 0.9), "bajas": (48.0, 20.0, 1.2)}
DETALLE_BORDE = os.environ.get("OUTER_NUBES_ALTA", "1") != "0"  # (OUTER_NUBES_ALTA=0: a 1/Q, como antes)
# (R8, elegido por el usuario el 2026-12-13) por monitor: en la panorámica física, cada monitor sus nubes a su resolución (el externo enseña
# 1920 px de 3036); paso: no repintarlas hasta que se muevan esos px (de cada monitor). Con 0, la escena entera y siempre.
POR_MONITOR = os.environ.get("OUTER_NUBES_MONITOR", "1") != "0"
PASO_MIN = float(os.environ.get("OUTER_NUBES_PASO", 0.25))
FRANJAS = 12  # cada repintado (~10 ms por monitor), en trozos de menos de 1 ms (gl.dibujar)
QS = 1  # (a qué escala pinta la GPU con detalle: pruebas/nubes_solas.py)
CUERPO = float(os.environ.get("OUTER_NUBES_CUERPO", 1))  # (L5) cúmulos con más cuerpo y sin migas (0: como antes)
if estilo.VIVA:
    DETALLE = {"altas": (80., 11., .62), "medias": (45., 15., .86), "bajas": (56., 29., 1.)}
elif estilo.SIERRA:
    DETALLE = {"altas": (77., 9., .55), "medias": (34., 7., .74), "bajas": (55., 13., .86)}
SOL_BAJO = (1., .64, .48) if estilo.SIERRA else (1., .56, .36)
SOMBRA_BAJA = (.78, .56, .78) if estilo.SIERRA else (.58, .42, .52)
MIGA = 130  # celdas de Q × Q px
BANDA = 1.4  # (K2 bis) los tamaños de las nubes por alturas: cada uno, este factor más pequeño que el anterior
VDEF = float(os.environ.get("OUTER_NUBES_VDEF", 0.12))  # cuánto deforma el ruido en V (antes de K2 bis, 1: nubes giradas)


def suavizar(a, r=1):
    return cf._borrosa(a.astype(F32), r)


def caja(a, rx, ry):
    """Media en una caja de (2·rx+1) × (2·ry+1), dos veces (casi una gaussiana), con sumas acumuladas."""
    for _ in range(2):
        for eje, r in ((1, rx), (0, ry)):
            p = np.pad(a, [(r + 1, r) if i == eje else (0, 0) for i in (0, 1)], mode="edge")
            s = np.cumsum(p, axis=eje, dtype=np.float64)
            n = a.shape[eje]
            a = ((np.take(s, range(2 * r + 1, 2 * r + 1 + n), axis=eje) - np.take(s, range(n), axis=eje)) / (2 * r + 1)).astype(F32)
    return a


class Campos(NamedTuple):
    """Un dibujo completo conserva su estilo mientras se funde con el siguiente."""
    x: float
    y: float
    cobertura: dict
    capas: dict
    colores: dict
    clave: object
    modo: str
    cine: bool


class NubesReales:
    def __init__(self, c, cfg=None):
        self.c, self.cfg = c, cfg if cfg is not None else {}
        k = c.k
        perfil = np.asarray(c.perfil, F32)
        self.ymax = int(min(c.H, perfil.max() + 2))
        self.h = self.ymax // Q + 1
        self.w = (c.W + 2 * MARGEN) // Q + 1
        yh = float(np.median(perfil))  # un horizonte llano de referencia (para la perspectiva)
        y = (np.arange(self.h, dtype=F32) + 0.5) * Q
        alt = np.asarray(escena.altura(c, yh, y), F32)  # (K2: la proyección de la fase F)
        self.alt_real = alt.astype(F32)
        self.alt = np.clip(alt, 0.6, 89).astype(F32)
        d = 1 / np.sin(np.radians(self.alt + 1.5))
        self.dist = (d / (1 + d / 5)).astype(F32)  # cuánto más lejos (más pequeñas) cerca del horizonte (sin pasarse)
        ct = 1 / np.tan(np.radians(self.alt + 1.5))
        self.cot = (ct / (1 + ct / 9)).astype(F32)
        bajo = np.nonzero(alt < 0.6)[0]  # donde la loma baja más que el horizonte de referencia: seguir igual (sin rayas)
        if len(bajo) and bajo[0] >= 2:
            i0 = bajo[0]
            paso = self.cot[i0 - 1] - self.cot[i0 - 2]
            self.cot[i0:] = self.cot[i0 - 1] + paso * np.arange(1, len(self.cot) - i0 + 1, dtype=F32)
            self.dist[i0:] = self.dist[i0 - 1]
        wq = (c.W + Q - 1) // Q
        self.vis = cl.a_celdas(np.asarray(c.visible_fondo), Q, self.h, wq, como=np.min)  # solo donde todo es cielo
        self.wq = wq
        self.R = {n: g.Ruido(400 + i) for i, n in enumerate(ORDEN)}
        self.lock = threading.Lock()
        self.campos = None
        self.anteriores = None  # los de antes, mientras se funden
        self.despejado = None  # los últimos, sin ninguna capa: las próximas nubes entran fundidas desde ahí
        self.t_fundido, self.dura_fundido = 0.0, 25  # s
        self.colores = {}  # {id de campos: (clave de luz, {tipo: rgba premultiplicado})}
        self.hilo = None
        self.pedido = None
        self.Xoff = self.Yoff = 0.0
        self.t_ant = None
        self._t_alta = {}  # (papel, monitor) → (lo que no es el viento, cuándo se pintó, el desliz)
        self._t_turno, self._papeles = None, 1  # cuándo fue el último repintado, y cuántos juegos hay (dos mientras se funden)
        self.fase = 0.0
        self.t_regen = 0.0
        self.cache = (None, None)
        self.k = k

    # ── en otro hilo: el ruido y el color ──
    @property
    def cine(self):
        return estilo.LUMBRE and self.cfg.get("nubes_cine", True)

    def _campos(self, Xoff, Yoff, cob, fase, cine=None):
        c = self.c
        if cine is None:
            cine = self.cine
        x = (np.arange(self.w, dtype=F32) + 0.5) * Q - MARGEN - c.W / 2
        out = {}
        for tipo in ORDEN:
            cv = float(cob.get(tipo, 0.0))
            if cv < 0.01:
                continue
            vel = TIPOS[tipo]["vel"]  # cada capa, a su velocidad aparente
            n, borde = self._ruido_bandas(tipo, x, Xoff * vel, Yoff * vel, fase * 0.35, cine)
            if CUERPO and tipo != "altas" and cv < 0.9:
                n = self._con_cuerpo(n, borde, cv)
            muestra = n[::5, ::7].ravel()
            cv = cv ** 1.5 if cv < 0.99 else cv  # a medias se ve más cielo (y no todo a la vez: las capas se solapan)
            th = float(np.quantile(muestra, 1 - cv)) if cv < 0.99 else float(muestra.min()) - 0.2
            if CUERPO and tipo != "altas" and cv < 0.8:
                n = self._sin_migas(n, th, borde)
            alfa = suavizar(smoothstep(th, th + borde, n) ** 1.4, 1)  # bordes finos y desflecados
            grosor = np.clip((n - th) / 0.3, 0, 1)
            if cv >= 0.9:  # un manto: con estructura (más claro y más oscuro), no un gris plano
                grosor = np.clip(0.5 + (n - float(np.median(muestra))) / (4 * float(muestra.std()) + 1e-3), 0, 1)
            cerca = smoothstep(0.8, 5.0, self.alt_real)[:, None]
            cerca = 1 - (1 - cerca) * (1 - min(1.0, cv) ** 2)  # despejado: se pierden en la calima; cubierto: hasta el horizonte
            alfa = alfa * cerca
            if tipo == "altas":
                alfa = alfa * 0.85
            # la densidad (en anchos de borde: 0 en el umbral), para que la GPU trace el borde nítido a su resolución
            dens = np.clip((n - th) / borde, -3.0, 4.0) if cv < 0.99 else np.full_like(n, 4.0)
            out[tipo] = (alfa.astype(np.float16), grosor.astype(np.float16), dens.astype(np.float16))
        return out

    def _con_cuerpo(self, n, borde, cv):
        """(L5) Fuera las migas: lo que asoma del umbral donde alrededor no hay nube se hunde, y lo que está dentro de una nube
        grande se rellena. «Alrededor», unas 40 celdas a lo ancho arriba y menos cuanto más cerca del horizonte."""
        th = float(np.quantile(n[::5, ::7], 1 - cv ** 1.5))
        lejos = np.clip((self.dist / self.dist.min() - 1.2) / 2.0, 0, 1)[:, None]
        ancho, corto = caja(n, 15, 6), caja(n, 6, 2)
        alrededor = ancho + (corto - ancho) * lejos
        falta = np.clip((th - 0.30 * borde - alrededor) / borde, 0, 3)
        dentro = np.clip((alrededor - th) / borde, 0, 1.5)
        return (n - F32(CUERPO) * borde * (1.9 * falta - 0.2 * dentro)).astype(F32)

    def _sin_migas(self, n, th, borde):
        """(L5) Los trozos sueltos más pequeños que MIGA (en celdas; la mitad junto al horizonte, donde todo es más pequeño), bajo el
        umbral. Con el umbral ya puesto: si se quitan antes, al recalcularlo asoman otros. Se hunden reflejados en el nivel del
        corte (sin escalón) y poco a poco según su tamaño (sin saltos de un campo al siguiente)."""
        import filtros
        niveles = (th - 0.5 * borde, th, th + 0.22 * borde) if estilo.SIERRA else (th - 0.5 * borde, th)
        for nivel in niveles:  # primero los que están solos del todo; luego, los que rozan una nube
            e, cuantos = filtros.label(n > nivel)
            if not cuantos:
                break
            area = np.bincount(e.ravel(), weights=np.repeat((self.dist / self.dist.min()) ** 0.5, n.shape[1]))
            quita = (1 - smoothstep(0.75 * MIGA, 1.35 * MIGA, area)).astype(F32)
            quita[0] = 0.0
            n = n - F32(1.6) * quita[e] * (n - F32(nivel))
        return n.astype(F32)

    def _ruido_bandas(self, tipo, x, ox, oy, f, cine=False):
        """El ruido de la capa con perspectiva y sin inclinar (K2 bis). Encoger cada fila según su distancia (U = x · dist)
        inclina las nubes a los lados hacia el centro de la panorámica (el punto de fuga cae en el hueco: «\\» en el
        portátil, «/» en el externo). Aquí, cada tamaño es una banda de filas con su propia escala fija (sin inclinar),
        cada una BANDA veces más pequeña, y entre bandas se funden (en log de la distancia, con la varianza igualada):
        grandes arriba, pequeñas junto al horizonte, todas derechas."""
        d = self.dist
        t = np.log(d / d.min()) / math.log(BANDA)
        acc = np.zeros((len(d), len(x)), F32)
        w2 = np.zeros(len(d), F32)
        borde = 0.16
        for kb in range(int(math.ceil(float(t.max()))) + 1):
            w = np.clip(1 - np.abs(t - kb), 0, 1).astype(F32)
            filas = np.nonzero(w > 0)[0]
            if not len(filas):
                continue
            sl = slice(filas[0], filas[-1] + 1)
            esc = float(d.min()) * BANDA ** kb
            n, borde = self._ruido_capa(tipo, x * F32(esc) - F32(ox), self.cot[sl] * 420 - F32(oy), f, cine)
            n = n - np.median(n[::5, ::7])
            acc[sl] += w[sl, None] * n
            w2[sl] += w[sl] ** 2
        return acc / np.sqrt(np.maximum(w2, 1e-6))[:, None], borde

    def _ruido_capa(self, tipo, Ux, Vy, f, cine=False):
        """U (por columna) y V (por fila) en el plano de las nubes (px a la altura del cénit) → (ruido, borde)."""
        U = np.broadcast_to(Ux[None, :], (len(Vy), len(Ux)))
        V = np.broadcast_to(Vy[:, None], U.shape)
        R = self.R[tipo]
        if cine:
            if tipo == "altas":
                # Cirros. Cada haz se curva como una sola pieza, incluso en los claros.
                curva = R.fbm(U / 1450 + f, V / 390, 3)
                v = V / 48 + curva * 1.65
                velo = R.fbm(U / 1370 + .6 * curva, v, 4)
                hilos = R.cresta(U / 540 + 4.7, v * 3.8 + .5 * velo, 3)
                return velo + .23 * (hilos - .5), .26
            # Un banco ancho une los lóbulos. Las capas medias se estiran más
            # y los cúmulos cercanos crecen en vertical.
            ancho, alto = (795, 197) if tipo == "bajas" else (725, 64)
            banco = R.fbm(U / 1480 + f, V / 330, 3)
            curva = R.fbm(U / 590 + 8.3, V / 215 - f, 3)
            v = V / alto + .5 * banco + .35 * curva
            masa = R.fbm(U / ancho + .55 * curva, v - f, 5, .47)
            lobulos = R.fbm(U / 235 + .25 * masa, v * 2.8 + .55 * masa, 3)
            return .68 * masa + .56 * banco + .16 * lobulos, .175
        if estilo.VIVA and tipo != "altas":
            # Bancos con claros entre ellos. Las hebras siguen la curva del banco.
            ancho, alto = (670, 145) if tipo == "bajas" else (500, 60)
            banco = R.fbm(U / 1170 + f, V / 305, 3)
            oleaje = R.fbm(U / 470 + 8.3, V / 190 - f, 3)
            v = V / alto + .68 * banco + .37 * oleaje
            masa = R.fbm(U / ancho + .55 * oleaje, v - f, 5, .55)
            fibras = R.fbm(U / 180 + .24 * masa, v * 5 + .8 * masa, 3)
            return .61 * masa + .56 * banco + .18 * fibras, .19
        if estilo.SIERRA and tipo != "altas":
            # Bancos alargados. La hilacha y el volumen se mueven en el mismo plano.
            ancho, alto = (605, 151) if tipo == "bajas" else (410, 75)
            banco = R.fbm(U / 1050 + f, V / 330, 3)
            masa = R.fbm(U / ancho + banco * .58, V / alto - f + banco * .32, 5)
            fibras = R.fbm(U / 97 + 2.4, V / 17 + masa * 1.3, 3)
            return .68 * masa + .42 * banco + .16 * fibras, .185
        if tipo == "bajas":  # cúmulos: grandes, algodonosos
            w_ = R.fbm(U / 700 + f, V / 300, 2) * 0.9
            # (K2 bis) la deformación, casi solo a lo largo (U): si también mueve en V según U, cada nube alargada
            # sale girada a su manera y parece que el viento sopla en direcciones distintas
            n = R.fbm(U / 380 + w_ + 3.7, V / 130 + VDEF * w_ - f, 5) + 0.22 * R.fbm(U / 70 + 1.3, V / 30, 3)
            borde = 0.16
        elif tipo == "medias":  # altocúmulos: bancos de nubecillas
            banco = R.fbm(U / 700 + f, V / 240, 3)
            puf = R.fbm(U / 110 + 9.1, V / 40 - f, 3)
            n = 0.6 * banco + 0.4 * puf
            borde = 0.12
        else:
            w_ = R.fbm(U / 700 + f, V / 300, 2) * 1.3
            n = R.fbm(U / 900 + w_, V / 55 + VDEF * w_, 4) + 0.35 * (R.cresta(U / 260 + 5.0, V / 11 + VDEF * w_ * 3, 3) - 0.5)
            borde = 0.25
        return n.astype(F32), borde

    def _colorear(self, campos, luz, campos_cob=None, cine=False):
        h_s, xs, ys, B, luna = luz["h"], luz["xs"], luz["ys"], luz["B"], luz["luna"]
        c = self.c
        an, az_, at, di = cf.pesos_luz(h_s)
        campos_cob = campos_cob or {}
        noche = 1 - ss(-15, -8, h_s)
        x = (np.arange(self.w, dtype=F32) + 0.5) * Q - MARGEN
        y = (np.arange(self.h, dtype=F32) + 0.5) * Q
        # hacia el Sol (aunque esté bajo el horizonte): una dirección para todo el cielo (está muy lejos)
        dx, dy = xs - c.W / 2, ys - self.ymax * 0.45
        n_ = math.hypot(dx, dy) or 1.0
        ux, uy = dx / n_, dy / n_
        lado = np.exp(-(((x[None, :] - xs) / (0.5 * c.W)) ** 2))  # del lado del Sol
        hz = np.exp(-self.alt / 12.0)[:, None]
        out = {}
        for tipo, (alfa, grosor, *_) in campos.items():
            a = alfa.astype(F32)
            T = grosor.astype(F32)
            s = 3 if tipo != "altas" else 2
            b_ = suavizar(a, 2)
            hacia = np.roll(b_, (int(round(-uy * s)), int(round(-ux * s))), axis=(0, 1))  # lo que hay hacia el Sol
            b_ = suavizar(b_, 2)
            rel = np.clip((b_ - hacia) * 0.9, -1, 1)  # > 0: el borde que mira al Sol; < 0: el que queda a la sombra
            borde = np.clip(rel * 1.6, 0, 1)
            ilum = np.clip(0.92 + 0.45 * rel - 0.3 * T, 0, 1)
            gris = 1 - 0.3 * float(campos_cob.get(tipo, 0.0)) ** 2  # un manto entero es más gris
            # día: blancas, bordes iluminados, bases algo más grises
            L_d, S_d = np.array((1.0, 1.0, 1.0), F32) * min(0.95, 2.9 * B) * gris, np.array((0.60, 0.63, 0.69), F32) * (1.75 * B) * gris
            # atardecer / amanecer: naranja y rosa desde el lado del Sol; arriba, en sombra (malva)
            L_a = np.array(SOL_BAJO, F32) * min(1.0, 3.2 * B)
            S_a = np.array(SOMBRA_BAJA, F32) * (1.35 * B)
            # hora azul: rosadas abajo y del lado del Sol; el resto, azul oscuro
            L_h, S_h = np.array((0.95, 0.52, 0.50), F32) * (1.7 * B), cf.AZUL_HORA * F32(0.55 * B)
            # anochecer / noche: oscuras, con un último borde rojizo hacia el horizonte; de noche casi negras
            L_n = cf.ROJIZO * F32(1.3 * B)
            S_n = cf.INDIGO * F32(0.38 * B) + np.array((0.012, 0.013, 0.018), F32) + luz_zodiacal.tinte_nubes(h_s)  # (K6.3g)
            fil = lambda L_, S_, m: S_ + (L_ - S_) * m[..., None]  # noqa: E731
            i_a = np.clip(0.35 + 1.2 * rel + 0.5 * lado + 0.35 * hz - 0.25 * T, 0, 1)  # desde el lado del Sol, por abajo
            i_h = np.clip(0.1 + 1.5 * rel * lado + 0.6 * hz * lado, 0, 1)
            i_n = np.clip((2.0 * np.clip(rel, 0, 1) + 0.6) * lado * hz * (1 - noche), 0, 1)
            col = (F32(di) * fil(L_d, S_d, np.clip(ilum + 0.4 * borde, 0, 1)) + F32(at) * fil(L_a, S_a, i_a)
                   + F32(az_) * fil(L_h, S_h, i_h) + F32(an) * fil(L_n, S_n, i_n))
            if luna is not None and noche > 0.02:  # bordes plateados hacia la Luna
                lx, ly, fase = luna
                mx, my = lx - c.W / 2, ly - self.ymax * 0.45
                m = math.hypot(mx, my) or 1.0
                hl = np.roll(b_, (int(round(-my / m * 3)), int(round(-mx / m * 3))), axis=(0, 1))
                plata = np.clip((b_ - hl) * 3.5, 0, 1) * a * F32(0.16 * fase * noche)
                col = col + plata[..., None] * np.array((0.62, 0.66, 0.74), F32)
            col = col * (1 - 0.22 * T[..., None])  # lo más grueso, algo más oscuro
            if di > 0 or at > 0:  # el Sol intuido tras las nubes: más claras a su alrededor
                ds = np.hypot((x[None, :] - xs) / c.W, (y[:, None] - ys) / c.W)
                col = col + (np.exp(-(ds / 0.12) ** 2) * F32(1.2 * B * (di + 0.6 * at)))[..., None] * np.array((1.0, 0.95, 0.85), F32) * (1 - 0.5 * a[..., None])
            if cine:
                # Sin el trazado de alta resolución, el grosor y la cara iluminada
                # estiman la luz que atraviesa el borde de la nube (nubes.frag).
                filo = borde * (1 - .65 * T) * (.32 + .68 * lado) * gris
                col += filo[..., None] * np.array((.45 * at + .19 * di, .30 * at + .18 * di, .16 * at + .15 * di), F32)
            al = a * F32(TIPOS[tipo]["opac"])
            out[tipo] = cl.rgba((col * al[..., None]).astype(F32), al.astype(F32)).astype(np.float16)
        return out

    def _preparar_gpu(self, campos):
        """Para la GPU: (alfa, grosor y sus dos desenfoques) de cada capa; el color lo pone el shader."""
        out = {}
        for tipo, (alfa, grosor, *resto) in campos.items():
            a = alfa.astype(F32)
            b1 = suavizar(a, 2)
            r = resto[0].astype(F32) if DETALLE_BORDE and resto else a  # (con detalle: la densidad; el alfa, en el shader)
            out[tipo] = np.stack([r, grosor.astype(F32), b1, suavizar(b1, 2)], -1).astype(np.float16)
        return out

    def _trabajar(self, Xoff, Yoff, cob, fase, luz, nuevos, modo="numpy", fundido=25):
        try:
            os.setpriority(os.PRIO_PROCESS, threading.get_native_id(), 15)  # que no robe tiempo al dibujo
        except (OSError, AttributeError):
            pass
        try:
            def colorear(dibujo):
                if modo == "gpu":
                    colores = self._preparar_gpu(dibujo.capas)
                else:
                    colores = self._colorear(dibujo.capas, luz, dibujo.cobertura, dibujo.cine)
                return dibujo._replace(colores=colores, clave=luz["clave"], modo=modo)

            with self.lock:
                dibujo = self.campos
            if nuevos:
                cine = self.cine
                capas = self._campos(Xoff, Yoff, cob, fase, cine)
                dibujo = Campos(Xoff, Yoff, dict(cob), capas, {}, None, modo, cine)
            if dibujo is None:
                return
            pintado = colorear(dibujo)
            with self.lock:
                if nuevos:
                    self.anteriores = self.campos if self.campos is not None else self.despejado
                    self.despejado = None
                    self.campos = pintado
                    self.dura_fundido = fundido
                    self.t_fundido = time.time()
                elif self.campos is dibujo:
                    self.campos = pintado
                    if self.anteriores is not None and not any(v[1] is None for v in self.anteriores.capas.values()):
                        self.anteriores = colorear(self.anteriores)
        except Exception as e:  # nunca tumbar la capa por las nubes
            print(f"nubes reales: {type(e).__name__}: {e}", flush=True)

    # ── en vivo ──
    def sprites(self, t, tiempo, luz):
        """tiempo: dict de tiempo.py (o None); luz: dict(h, xs, ys, B, luna, clave)."""
        c = self.c
        cob = {} if tiempo is None else {n: round(float(tiempo.get(n, 0.0)) * 20) / 20 for n in ORDEN}
        if not any(v > 0 for v in cob.values()) and self.campos is None:
            return []
        dt = 0.0 if self.t_ant is None else min(30.0, max(0.0, t - self.t_ant))
        self.t_ant = t
        if tiempo is not None:  # el viento: de dónde sopla → hacia dónde van (x: oeste a la derecha; y: hacia nosotros)
            v = float(tiempo.get("viento_kmh", 0.0)) / 3.6  # m/s
            d = math.radians(float(tiempo.get("viento_dir", 0.0)) + 180)  # hacia dónde
            ve, vn = v * math.sin(d), v * math.cos(d)  # hacia el este, hacia el norte (hacia nosotros)
            self.Xoff += -ve * 0.3 * dt * self.k  # hacia el oeste = a la derecha (15 km/h ≈ 1,2 px/s arriba)
            self.Yoff += -vn * 0.12 * dt * self.k  # hacia nosotros: se acercan (suben desde el horizonte)
            self.fase += dt / 1500.0
        ocupado = self.hilo is not None and self.hilo.is_alive()
        actual = self.campos
        desliz = 0.0 if actual is None else (self.Xoff - actual.x)
        cambia_cob = actual is None or actual.cobertura != cob
        cambia_estilo = actual is not None and actual.cine != self.cine
        tarde = t - self.t_regen > 480 or abs(desliz) > (MARGEN - 3 * Q) * 0.9 or abs(self.Yoff - (actual.y if actual else 0)) > 120
        modo = "gpu" if gpu.activa("nubes") else "numpy"
        vacio = actual is not None and not actual.capas and not any(v > 0 for v in cob.values())  # despejado del todo
        if not ocupado and (cambia_cob or cambia_estilo or tarde) and not vacio:
            fundido = 3 if cambia_estilo else 8 if tiempo and tiempo.get("origen") == "claro" else 25
            self.t_regen = t
            self.hilo = threading.Thread(target=self._trabajar, args=(self.Xoff, self.Yoff, cob, self.fase, luz, True, modo, fundido), daemon=True)
            self.hilo.start()
        elif not ocupado and actual is not None and (actual.modo != modo or (modo == "numpy" and actual.clave != luz["clave"])):
            sueltos = any(v[1] is None for v in actual.capas.values())  # (de la GPU a numpy: los campos se hacen otra vez)
            self.hilo = threading.Thread(target=self._trabajar, args=(self.Xoff, self.Yoff, cob, self.fase, luz, sueltos, modo), daemon=True)
            self.hilo.start()
        with self.lock:
            actual, ant = self.campos, self.anteriores
            f = ss(0, self.dura_fundido, time.time() - self.t_fundido) if ant is not None else 1.0
            if f >= 1:
                self.anteriores = ant = None
                if vacio and not ocupado:  # ya no queda nada que pintar ni que rehacer, hasta que vuelva a haber nubes
                    self.campos, self.despejado = None, actual
        if actual is None:
            return []
        # cada fila se desliza lo suyo (cerca del horizonte las nubes están más lejos: van más despacio)
        filas = []
        for campos, peso in ((actual, f), (ant, 1 - f)):
            if campos is None or peso <= 0.001 or not campos.capas:  # (sin capas: nada que pintar)
                continue
            despl = (self.Xoff - campos.x) / self.dist  # px por fila (luego, por la velocidad de cada capa)
            filas.append((campos, peso, despl / Q))
        # cada juego de nubes se compone solo cuando se desliza una celda; el fundido entre juegos lo hace GTK con la
        # opacidad de cada uno (nada que recalcular en cada fotograma)
        cache = self.cache if isinstance(self.cache, dict) else {}
        nuevo, out = {}, []
        if modo == "gpu":
            try:
                self._papeles = len(filas)
                for papel, (campos, peso, s) in enumerate(sorted(filas, key=lambda r: r[0] is actual)):
                    if campos.modo == "gpu":
                        spr = self._pintar_gpu(campos, papel, luz)
                        for s_ in spr if isinstance(spr, list) else [spr]:
                            s_.opacidad = float(peso)
                            out.append(s_)
                self._soltar_gpu({id(f[0]) for f in filas})
                self.cache = (None, None)
                return out
            except Exception as e:  # noqa: BLE001 (el plan B: numpy)
                gpu.caer("nubes", e)
                return []
        for campos, peso, s in sorted(filas, key=lambda r: r[0] is actual):  # el de antes debajo
            if campos.modo != "numpy":
                continue
            clave = (id(campos), int(round(s[0])), int(round(s[-1] * 0.55)))
            spr = cache.get(id(campos))
            if spr is None or spr[0] != clave:
                total = self._componer(campos, s)
                spr = (clave, None if total is None else cl.Sprite(0, 0, total, escala=Q))
            nuevo[id(campos)] = spr
            if spr[1] is not None:
                spr[1].opacidad = float(peso)
                out.append(spr[1])
        self.cache = nuevo
        return out

    def _pintar_gpu(self, campos, papel, luz):
        """Las capas de estos campos, iluminadas y deslizadas en la GPU (shaders/nubes.frag), a 1/Q como numpy."""
        G, c = gpu.obtener(), self.c
        texs = self.__dict__.setdefault("_tex_gpu", {})
        if id(campos) not in texs:
            G.actual()
            texs[id(campos)] = (campos, {t_: gl.textura(a, filtro=gl.LINEAR) for t_, a in campos.colores.items()})
            campos.colores.clear()  # ya en la GPU (~13 MB)
            for t_, v in campos.capas.items():  # y el grosor y la densidad (~11 MB): aquí solo se usa ya el alfa (tapa)
                campos.capas[t_] = (v[0], None, None)
        tt = texs[id(campos)][1]
        if DETALLE_BORDE:
            return self._pintar_alta(campos, papel, luz, tt)
        filas = G.fija(("nubes_filas", id(self)), lambda: np.stack([self.dist, self.alt, np.zeros_like(self.dist), np.zeros_like(self.dist)], -1)[None].astype(F32), filtro=gl.NEAREST)
        vis = G.fija(("nubes_vis", id(self)), lambda: self.vis.astype(np.float16), filtro=gl.NEAREST)
        lz = G.lienzo(("nubes", id(self), papel), self.wq, self.h)
        prog = G.programa("nubes", f"const int Q = {Q};\nconst int MARGEN = {MARGEN};\n")
        h_s, xs, ys, B, luna = luz["h"], luz["xs"], luz["ys"], luz["B"], luz["luna"]
        pesos = cf.pesos_luz(h_s)
        noche = 1 - ss(-15, -8, h_s)
        dx, dy = xs - c.W / 2, ys - self.ymax * 0.45
        n_ = math.hypot(dx, dy) or 1.0
        ux, uy = dx / n_, dy / n_
        rodar = lambda s_, vx, vy: (int(round(-vy * s_)), int(round(-vx * s_)))  # noqa: E731  (como np.roll en _colorear)
        if luna is not None:
            mx, my = luna[0] - c.W / 2, luna[1] - self.ymax * 0.45
            m = math.hypot(mx, my) or 1.0
            r_luna, u_luna = rodar(3, mx / m, my / m), (luna[0], luna[1], luna[2], 1.0)
        else:
            r_luna, u_luna = (0, 0), (0.0, 0.0, 0.0, 0.0)
        cob = campos.cobertura
        gris = tuple(1 - 0.3 * float(cob.get(t_, 0.0)) ** 2 for t_ in ORDEN)
        desliz = (self.Xoff - campos.x) / Q
        cols = dict(L_d=np.array((1.0, 1.0, 1.0)) * min(0.95, 2.9 * B), S_d=np.array((0.60, 0.63, 0.69)) * (1.75 * B),
                    L_a=np.array(SOL_BAJO) * min(1.0, 3.2 * B), S_a=np.array(SOMBRA_BAJA) * (1.35 * B),
                    L_h=np.array((0.95, 0.52, 0.50)) * (1.7 * B), S_h=cf.AZUL_HORA * (0.55 * B),
                    L_n=cf.ROJIZO * (1.3 * B), S_n=cf.INDIGO * (0.38 * B) + np.array((0.012, 0.013, 0.018)) + luz_zodiacal.tinte_nubes(h_s))
        clave = (id(campos), round(desliz, 2) if SUAVE else int(round(desliz * 100)), round(h_s, 2), round(xs), round(ys),
                 round(B, 4), None if luna is None else tuple(round(v, 2) for v in luna), SUAVE)

        def poner(p):
            for i, t_ in enumerate(ORDEN):
                p.tex(f"capa{i}", i, tt.get(t_, next(iter(tt.values()))))
            p.u("hay", *[1.0 if t_ in tt else 0.0 for t_ in ORDEN])
            p.u("gris", *gris)
            p.tex("filas", 3, filas)
            p.tex("vis", 4, vis)
            p.u("desliz", desliz)
            p.u("suave", 1.0 if SUAVE else 0.0)
            p.u("cine", float(campos.cine))
            p.u("pesos", *map(float, pesos))
            p.u("B", B)
            p.u("noche", noche)
            p.u("Wesc", c.W)
            p.u("ymax", self.ymax)
            p.u("x0", MARGEN // Q)
            p.u("solp", xs, ys)
            for nombre, r in (("roll3", rodar(3, ux, uy)), ("roll2", rodar(2, ux, uy)), ("roll_luna", r_luna)):
                gl.glUniform2i(p.loc(nombre), *r)
            p.u("luna", *u_luna)
            for k_, v in cols.items():
                p.u(k_, *map(float, v))

        spr = gpu.SpriteGL(0, 0, lz, lz.pintar(prog, poner, clave))
        spr.escala = Q
        return spr

    def _pintar_alta(self, campos, papel, luz, tt):
        """Las capas a resolución completa (shaders/nubes_alta.frag): misma forma y misma luz, con borde fino."""
        G, c = gpu.obtener(), self.c
        filas = G.fija(("nubes_filas_alta", id(self)), lambda: np.stack(
            [self.dist, self.alt, self.cot, np.zeros_like(self.dist)], -1)[None].astype(F32), filtro=gl.LINEAR)

        vis = G.visible_fondo(c)
        rects = getattr(c, "rects", None) if POR_MONITOR else None
        vistas = [(0.0, 0.0, 1.0, c.W, self.ymax)] if not rects else [
            (float(x), float(y), float(z), int(w), int(min(h, math.ceil((self.ymax - y) / z)))) for x, y, z, w, h in rects if y < self.ymax]
        prog = G.programa("nubes_alta", estilo.GLSL + f"const int Q = {Q};\nconst int MARGEN = {MARGEN};\nconst float CUERPO = {CUERPO:.2f};\nconst bool SIERRA = {str(estilo.SIERRA).lower()};\n")
        # el plano de cada capa (el detalle va con la nube): su desplazamiento, módulo el periodo del ruido del shader
        # (256 celdas de su escala: sin saltos), para no perder precisión en float
        ou = tuple(float(math.fmod(campos.x * TIPOS[t_]["vel"], 256 * DETALLE[t_][0])) for t_ in ORDEN)
        ov = tuple(float(math.fmod(campos.y * TIPOS[t_]["vel"], 256 * DETALLE[t_][1])) for t_ in ORDEN)
        h_s, xs, ys, B, luna = luz["h"], luz["xs"], luz["ys"], luz["B"], luz["luna"]
        pesos = cf.pesos_luz(h_s)
        noche = 1 - ss(-15, -8, h_s)
        dx, dy = xs - c.W / 2, ys - self.ymax * 0.45
        n_ = math.hypot(dx, dy) or 1.0
        if luna is not None:
            mx, my = luna[0] - c.W / 2, luna[1] - self.ymax * 0.45
            m = math.hypot(mx, my) or 1.0
            u_luna, d_luna = (luna[0], luna[1], luna[2], 1.0), (mx / m, my / m)
        else:
            u_luna, d_luna = (0.0, 0.0, 0.0, 0.0), (0.0, 0.0)
        gris = tuple(1 - 0.3 * float(campos.cobertura.get(t_, 0.0)) ** 2 for t_ in ORDEN)
        desliz = (self.Xoff - campos.x) / Q
        cols = dict(L_d=np.array((1.0, 1.0, 1.0)) * min(0.95, 2.9 * B), S_d=np.array((0.60, 0.63, 0.69)) * (1.75 * B),
                    L_a=np.array(SOL_BAJO) * min(1.0, 3.2 * B), S_a=np.array(SOMBRA_BAJA) * (1.35 * B),
                    L_h=np.array((0.95, 0.52, 0.50)) * (1.7 * B), S_h=cf.AZUL_HORA * (0.55 * B),
                    L_n=cf.ROJIZO * (1.3 * B), S_n=cf.INDIGO * (0.38 * B) + np.array((0.012, 0.013, 0.018)) + luz_zodiacal.tinte_nubes(h_s))
        # (la Luna, solo cuando el shader la usa y a píxeles enteros, como el Sol: con centésimas, y también de día, las repintaba en cada
        # fotograma mientras estaba sobre el horizonte)
        clave = ("alta", tuple(round(float(v), 3) for v in luz.get("aire", ())), id(campos), round(desliz, 3), round(h_s, 2), round(xs), round(ys), round(B, 4),
                 None if luna is None or noche <= 0.02 else (round(luna[0]), round(luna[1]), round(luna[2], 2)))
        # un evento a 20–30 fps no las acelera a ellas: siguen a su ritmo (≤ 15 fps, unos 0,1 px por fotograma). Si cambia
        # algo más que el viento, se repintan ya
        fija, t = clave[:3] + clave[4:], self.t_ant

        def poner(p):
            for i, t_ in enumerate(ORDEN):
                p.tex(f"capa{i}", i, tt.get(t_, next(iter(tt.values()))))
            p.u("hay", *[1.0 if t_ in tt else 0.0 for t_ in ORDEN])
            p.u("gris", *gris)
            p.tex("filas", 3, filas)
            p.tex("vis", 4, vis)
            p.u("lim", c.W - 1, self.ymax - 1)
            p.u("desliz", desliz)
            p.u("ou", *ou)
            p.u("ov", *ov)
            p.u("cine", float(campos.cine))
            for i, t_ in enumerate(ORDEN):
                p.u(f"escala_det{i}", *DETALLE[t_])
            p.u("pesos", *map(float, pesos))
            p.u("B", B)
            p.u("noche", noche)
            p.u("Wesc", c.W)
            p.u("solp", xs, ys)
            p.u("usol", dx / n_, dy / n_)
            p.u("luna", *u_luna)
            p.u("uluna", *d_luna)
            p.u("aire", *map(float, luz.get("aire", (0.0, 0.0, 0.0))))
            cv = [float(campos.cobertura.get(t_, 0.0)) for t_ in ORDEN]
            p.u("cobs", *[min(1.0, v ** 1.5 if v < 0.99 else v) for v in cv])
            for k_, v in cols.items():
                p.u(k_, *map(float, v))
            p.u("vista", *vista[:3])

        out = []
        # por el viento, un solo repintado por fotograma, el del que lleva más tiempo sin él: los dos monitores a la vez, y el doble mientras
        # se funden dos juegos de nubes (25 s cada pocos minutos con viento fuerte), eran tirones en el escritorio
        self._t_alta = {q: a for q, a in self._t_alta.items() if q[0] < self._papeles and q[1] < len(vistas)}
        for i_, vista in enumerate(vistas):  # (en la capa, cada monitor se salta lo que no cae en él)
            lz, cl_v = G.lienzo(("nubes", id(self), papel, i_), *vista[3:]), clave
            antes = self._t_alta.get((papel, i_))
            if lz.ultimo is not None and antes is not None and antes[0] == fija and t >= antes[1] \
                    and (t - antes[1] < CADA_ALTA or abs(desliz - antes[2]) * Q < PASO_MIN * vista[2]
                         or self._t_turno == t or antes[1] > min(a[1] for a in self._t_alta.values())):
                cl_v = lz.ultimo[0]
            if lz.ultimo is None or lz.ultimo[0] != cl_v:
                self._t_alta[papel, i_] = (fija, t, desliz)
                self._t_turno = t
            spr = gpu.SpriteGL(vista[0], vista[1], lz, lz.pintar(prog, poner, cl_v, franjas=FRANJAS))
            spr.escala = vista[2]
            out.append(spr)
        return out

    def soltar_gpu(self):
        """Todas sus texturas (no las lleva GPU.olvidar): al soltar la escena."""
        if gpu.puesta() is None:
            return
        self._soltar_gpu(())
        gpu.puesta().actual()
        for tid in (self.__dict__.pop("_tex_alfa", None) or (None, {}))[1].values():
            gl.borrar_textura(tid)

    def _soltar_gpu(self, vivos):
        """Las texturas de campos que ya no se ven, fuera de la GPU."""
        texs = self.__dict__.get("_tex_gpu", {})
        for k_ in [k_ for k_ in texs if k_ not in vivos]:
            gpu.obtener().actual()
            for tid in texs.pop(k_)[1].values():
                gl.borrar_textura(tid)

    def _componer(self, campos, s):
        x0 = MARGEN // Q
        cols = np.arange(self.wq)[None, :]
        filas = (np.arange(self.h) * self.w)[:, None]  # índices planos: np.take es ~2,5× más rápido que take_along_axis
        acc = None
        for tipo in ORDEN:  # de atrás adelante
            arr = campos.colores.get(tipo)
            if arr is None:
                continue
            idx = np.clip(cols + x0 - np.rint(s * TIPOS[tipo]["vel"]).astype(np.intp)[:, None], 0, self.w - 1)
            cap = np.take(arr.reshape(-1, 4), (idx + filas).ravel(), axis=0).reshape(self.h, self.wq, 4).astype(F32)
            if acc is None:
                acc = cap
            else:
                acc *= 1 - cap[..., 3:4]
                acc += cap
        if acc is None:
            return None
        acc *= self.vis[..., None]
        return acc

    def tapa(self, xs, ys):
        """(K6.5) Cuánto tapan las nubes de ahora cada punto (x, y) de la pantalla: 0 despejado … 1 opaco (las capas,
        cada una con su deslizamiento, como _componer)."""
        with self.lock:
            actual = self.campos
        xs, ys = np.asarray(xs, np.float64), np.asarray(ys, np.float64)
        if actual is None:
            return np.zeros(xs.shape, F32)
        r = np.clip((ys // Q).astype(np.intp), 0, self.h - 1)
        s = (self.Xoff - actual.x) / self.dist[r] / Q
        pasa = np.ones(xs.shape, F32)
        for tipo in ORDEN:
            par = actual.capas.get(tipo)
            if par is None:
                continue
            col = np.clip((xs // Q).astype(np.intp) + MARGEN // Q - np.rint(s * TIPOS[tipo]["vel"]).astype(np.intp), 0, self.w - 1)
            pasa *= 1 - np.asarray(par[0][r, col], F32) * F32(TIPOS[tipo]["opac"])
        return (1 - pasa) * self.vis[r, np.clip((xs // Q).astype(np.intp), 0, self.wq - 1)]

    def encendidas_gpu(self, focos):
        """(J1) Lo que tapan las nubes de ahora (tapa) por la luz de los focos [(x, y, 1 / 2σ², rgb)…], con shaders/
        encendidas.frag, a 1/4 (en numpy, 70 ms por fotograma en la panorámica). None si no hay nubes."""
        with self.lock:
            actual = self.campos
        if actual is None or not actual.capas:
            return None
        G, c = gpu.obtener(), self.c
        G.actual()
        texs = self.__dict__.get("_tex_alfa")
        if texs is None or texs[0] is not actual.capas:  # el alfa de los campos, una vez por juego (~5 MB)
            for tid in texs[1].values() if texs else ():
                gl.borrar_textura(tid)
            texs = self._tex_alfa = (actual.capas, {t_: gl.textura(v[0], filtro=gl.NEAREST) for t_, v in actual.capas.items()})
        tt = texs[1]
        filas = G.fija(("nubes_dist", id(self)), lambda: np.asarray(self.dist, F32)[None], filtro=gl.NEAREST)
        vis = G.fija(("nubes_vis", id(self)), lambda: self.vis.astype(np.float16), filtro=gl.NEAREST)
        lz = G.lienzo(("encendidas", id(self)), -(-c.W // 4), -(-c.H // 4))
        prog = G.programa("encendidas", f"const int Q = {Q};\nconst int MARGEN = {MARGEN};\n")

        def poner(p):
            for i, t_ in enumerate(ORDEN):
                p.tex(f"capa{i}", i, tt.get(t_, next(iter(tt.values()))))
            p.tex("filas", 3, filas)
            p.tex("vis", 4, vis)
            p.u("hay", *[1.0 if t_ in tt else 0.0 for t_ in ORDEN])
            p.u("opac", *[TIPOS[t_]["opac"] for t_ in ORDEN])
            p.u("vel", *[TIPOS[t_]["vel"] for t_ in ORDEN])
            p.u("corrido", self.Xoff - actual.x)
            p.u("foco", np.array([(x, y, i2, 0.0) for x, y, i2, _ in focos], F32))
            p.u("luz", np.array([rgb for *_, rgb in focos], F32).reshape(-1, 3))
            p.u("n", len(focos))
        spr = gpu.SpriteGL(0, 0, lz, lz.pintar(prog, poner, None))
        spr.escala = 4
        return spr

    def cobertura(self):
        """0 despejado … 1 cubierto (lo que tapan las bajas y las medias): para el cielo gris y la luz plana."""
        if self.campos is None:
            return 0.0
        cob = self.campos.cobertura
        return float(np.clip(1 - (1 - cob.get("bajas", 0)) * (1 - 0.8 * cob.get("medias", 0)), 0, 1)) ** 1.6
