"""K6.1: la vida entera de la estrella del ciclo, de la nube a la nube. La dibuja la capa en vivo (antes, la supernova
y su nebulosa iban en los fotogramas de awww).

Un ciclo (SEGUNDOS_CICLO, 22 min), en segundos desde su principio (tc):
- 0–190: en la nebulosa de la supernova anterior, un glóbulo de gas oscuro se condensa;
- 80–205: dentro, una protoestrella rojiza con su disco de polvo y dos chorros finos;
- 200: se enciende. Brillante (núcleo casi blanco y halo de su color), de azul-blanca a blanca, amarilla y naranja;
- 120–440: el disco protoplanetario, del que salen los planetas (250–430);
- GIGANTE–FIN (los últimos 5,5 min): se hincha en una gigante roja cada vez más grande e inestable (pulsos
  irregulares, borde que se deforma, material que pierde), engulle los planetas de dentro y tiñe de rojo lo demás;
- FIN: se hunde en un segundo, destello (ilumina la escena, con sombras duras desde su dirección, y deslumbra) y una
  onda expansiva que arrasa los planetas;
- después: su nebulosa, con filamentos, que se expande y se apaga en VIDA_NEBULOSA ciclos (a la vez, como mucho tres,
  cada una más tenue) y, en su centro, un púlsar que parpadea con ritmo regular y se aleja despacio (lo que queda).

Tamaños en px a 1080p (× c.k). Todo son Sprites de cielo.py (RGBA premultiplicado: el RGB se suma, el alfa tapa).
"""
import math
import threading

import numpy as np

import generate as g
import hilos
from generate import F32, TAU, Ruido, mezcla_paradas, smoothstep, ss

SEG = g.SEGUNDOS_CICLO
PASO_S = SEG / g.PASOS
FIN = (g.PASOS - 1) * PASO_S  # 1290 s: empieza la supernova
GLOBULO = (0.0, 190.0)
N_ANG = 2048  # en cuántos pasos se da la vuelta al borde del glóbulo
PROTO = (80.0, 205.0)
IGNICION = 200.0
DISCO = (120.0, 440.0)
PLANETAS_SE_FORMAN = (250.0, 430.0)
GIGANTE = FIN - 330.0  # 960 s: empieza a hincharse
COLAPSO = 1.0  # s que tarda en hundirse
DESTELLO = 1.08  # s desde FIN: el destello
R_NUCLEO = (5.2, 4.4)  # el núcleo brillante: joven → vieja (antes de hincharse)
R_GIGANTE = 132.0  # la gigante al final: engulle los dos planetas de dentro (órbitas de 66 y 124)
R_ONDA = 440.0  # hasta dónde llega la onda expansiva
R_NEBULOSA = (0.78, 70.0)  # el radio de la nebulosa: la parte del de la onda (va justo detrás) y lo que crece cada ciclo
VIDA_NEBULOSA = 3.0  # ciclos que tarda en apagarse
BRILLO_NEBULOSA = 0.16
PULSAR_P = (0.75, 1.45)  # s: periodo de cada púlsar (fijo para cada uno)
EVOLUCION = [(0.0, (0.62, 0.76, 1.0)), (0.25, (0.86, 0.92, 1.0)), (0.5, (1.0, 0.97, 0.9)), (0.75, (1.0, 0.87, 0.6)),
             (1.0, (1.0, 0.70, 0.40))]
ROJA = [(0.0, (1.0, 0.70, 0.40)), (0.35, (1.0, 0.50, 0.28)), (1.0, (0.96, 0.32, 0.18))]
BLANCO = (0.88, 0.92, 1.0)
LUZ_GIGANTE = 0.16  # cuánto tiñe de rojo la escena al final
LUZ_DESTELLO = 0.9  # cuánto ilumina la escena el destello (desde el cielo; las sombras duras van aparte)


def destello(ts):
    """Lo fuerte que es el destello (0–1) a ts s de empezar la supernova."""
    if ts < DESTELLO - 0.08:
        return 0.0
    sube = ss(DESTELLO - 0.08, DESTELLO + 0.05, ts)
    dt = max(0.0, ts - DESTELLO)
    return sube * (0.72 * math.exp(-dt / 1.1) + 0.28 * math.exp(-dt / 7.0))


def deslumbra(ts):
    """El instante en que deslumbra (0–1): blanco que cubre la pantalla y se va enseguida."""
    if ts < DESTELLO - 0.06:
        return 0.0
    dt = ts - DESTELLO
    return ss(-0.06, 0.02, dt) * math.exp(-max(0.0, dt) / 0.32)


def onda(ts, k):
    """Radio de la onda expansiva (px) o −1 si aún no ha salido."""
    if ts < DESTELLO:
        return -1.0
    return R_ONDA * k * (1 - math.exp(-(ts - DESTELLO) / 3.6))


class Vida:
    """La estrella del ciclo de un Cielo: lo que se dibuja en cada momento (con sus cachés)."""

    def __init__(self, c):
        self.c, self.k = c, c.k
        self.R = Ruido(171)
        self.R_borde = Ruido(172)
        self.R_glob = Ruido(173)
        self._nucleo = {}
        self._picos = None
        self._picos_col = (None, None)  # (color, los picos con él)
        self._glob = self._protop = None  # lo fijo del glóbulo y del disco de polvo, mientras duran
        self._tex = {}  # semilla → textura de su nebulosa (n, n, 3)
        self._haciendo = set()
        self._muestreada = False  # ¿se ha rehecho ya una nebulosa en este fotograma?
        self._ap_neb = hilos.Aparte("nebulosas")
        self._azares = {}  # semilla → lo que le tocó (_azar_nebulosa)
        self._muestras = {}  # (clave) → (parámetros, sprite): lo muestreado de cada textura, mientras no cambie
        self._onda_tex = None
        # False con fotogramas de antes de K6.1 (ciclo.json «supernova» ≥ 0: ellos pintan la supernova, su nebulosa y
        # el rojo de la gigante): la capa no lo pinta otra vez
        self.activa = True

    # ── el tiempo ──
    @staticmethod
    def u(tc):
        """De 0 (al encenderse) a 1 (al empezar a hincharse)."""
        return min(1.0, max(0.0, (tc - IGNICION) / (GIGANTE - IGNICION)))

    @staticmethod
    def gig(tc):
        """De 0 a 1 mientras se hincha en gigante roja."""
        return min(1.0, max(0.0, (tc - GIGANTE) / (FIN - GIGANTE)))

    def color(self, tc):
        if tc < GIGANTE:
            return np.asarray(mezcla_paradas(EVOLUCION, self.u(tc)), F32)
        return np.asarray(mezcla_paradas(ROJA, self.gig(tc)), F32)

    def radio(self, tc):
        """El radio que se ve (px): el núcleo brillante y, al final, el disco de la gigante."""
        k = self.k
        if tc >= FIN:
            return R_NUCLEO[1] * k * 0.6
        rn = (R_NUCLEO[0] + (R_NUCLEO[1] - R_NUCLEO[0]) * self.u(tc)) * k
        if tc < IGNICION:
            return rn * 0.6
        return rn + (R_GIGANTE * k - rn) * self.gig(tc) ** 2.3

    def pulso(self, t, tc):
        """El pulso irregular de la gigante (1 = quieta): crece con ella, con espasmos."""
        gg = self.gig(tc)
        if gg <= 0:
            return 1.0
        A = 0.01 + 0.06 * gg**2
        n = float(self.R.fbm(np.array([tc / 3.1]), np.array([0.37]), 3)[0])  # (con tc: la época, en float32, no tiene decimales)
        osc = (0.45 * math.sin(TAU * (t % 7.3) / 7.3) + 0.3 * math.sin(TAU * (t % 2.9) / 2.9 + 1)
               + 0.15 * math.sin(TAU * (t % 1.37) / 1.37 + 2) + 0.9 * n)
        return 1 + A * osc

    def ts(self, t):
        """s desde que empezó la supernova de este ciclo (negativo antes)."""
        return t % SEG - FIN

    # ── la estrella encendida: el núcleo, el brillo y el disco de la gigante ──
    def brillo(self, t, tc, R, col):
        """El núcleo y su halo (aditivos; el núcleo tapa lo de detrás). Barato: casi todo, en caché."""
        from cielo import Sprite, en_8bits, halo_que_late, punto, rgba, malla, reducir  # noqa: PLC0415 (cielo importa este módulo)
        c, k = self.c, self.k
        gg = self.gig(tc)
        u = self.u(tc)
        out_opaco, out_luz = [], []
        enciende = ss(IGNICION - 1, IGNICION + 5, tc)
        b = (1.0 - 0.18 * u) * enciende
        if gg < 1 and R < 14 * k:  # el núcleo casi blanco (con la gigante ya grande, lo pone el disco)
            nuc = np.clip(col * 0.25 + 0.8, 0, 1.05)
            clave = (round(R / k, 1), tuple(np.round(nuc, 2)), round(b, 2))
            spr = self._nucleo.get(clave)
            if spr is None:
                S = 4
                x0, y0, n, X, Y = malla(c.sx, c.sy, R + 3, S)
                rho = np.hypot(X, Y) / R
                a = np.clip((1 - rho) * R * 1.5 + 0.5, 0, 1)  # el borde, suave en 2/3 de píxel
                rgb = nuc * (a * (0.9 + 0.1 * np.sqrt(np.clip(1 - rho**2, 0, 1))))[..., None] * b
                spr = Sprite(x0, y0, rgba(reducir(rgb, n, S), reducir(a * b, n, S)))
                if len(self._nucleo) > 64:
                    self._nucleo.clear()
                self._nucleo[clave] = spr
            out_opaco.append(spr)
        # el brillo de su color alrededor (como una estrella muy brillante, no un disco mate)
        fuerte = b * (1 - 0.6 * ss(0.3, 1.0, gg))
        for sig, amp in ((2.4, 0.7), (7.0, 0.2), (18.0, 0.05)):
            s_ = 1.001 ** round(math.log(max(sig * R, sig * 4.4 * k), 1.001)) if gg <= 0 else sig * R * (0.35 if sig > 2.2 else 0.6) + sig * 4.4 * k
            if gg > 0:  # (late: otro tamaño en cada fotograma)
                p = halo_que_late(c, c.sx, c.sy, s_, amp * fuerte, tuple(col))
            else:
                p = punto(c, c.sx, c.sy, s_, amp * fuerte, tuple(col), tapar=False)
            if p is not None:
                out_luz.append(p)
        if gg < 0.5 and fuerte > 0.05:  # picos de difracción finísimos: una estrella brillante, vista con los ojos
            if self._picos is None:
                img = np.zeros((int(120 * k), int(120 * k), 3), F32)
                m = img.shape[0] / 2
                g.picos(img, m, m, [L * k for L in (12, 9, 11, 8)], 0.16, (1, 1, 1), 0.26, 0.55 * k)
                self._picos = (m, rgba(img, np.zeros(img.shape[:2], F32)))
            m, arr = self._picos
            tinte = tuple(round(float(v) * 255) for v in col)  # (valen 0,16 como mucho: este redondeo no llega a la pantalla)
            if self._picos_col[0] != tinte:
                self._picos_col = (tinte, en_8bits(arr * (np.array(tinte + (255,), F32) / 255)))
            out_luz.append(Sprite(c.sx - m, c.sy - m, self._picos_col[1],
                                  opacidad=fuerte * (1 - ss(0.1, 0.5, gg))))
        return out_opaco, out_luz

    def disco(self, t, tc, R, col, pulso=1.0, colapso=0.0):
        """La gigante roja: un disco enorme con el borde oscurecido, celdas de convección gigantes, manchas, el borde
        que se deforma (inestable) y una corona; y el material que pierde. (opacos, aditivos)."""
        from cielo import Sprite, reducir, rgba  # noqa: PLC0415
        c, k = self.c, self.k
        gg = self.gig(tc)
        R = R * pulso * (1 - 0.95 * colapso)
        if R < 9 * k:
            return [], []
        vis = ss(9 * k, 16 * k, R)  # de punto a disco
        if colapso:
            col = np.asarray(mezcla_paradas([(0, tuple(col)), (1, BLANCO)], colapso), F32)
        brillo = (0.62 + 0.25 * (pulso - 1) * 8) * (1 + 0.8 * colapso)
        # sobremuestreo ×2 de pequeña; a su píxel; ya enorme, a media resolución (es suave)
        paso, S, q = (0.5, 2, 1) if R < 40 * k else (1.0, 1, 1) if R < 70 * k else (2.0, 1, 2)
        x0, y0, n2, X, Y = self._rejilla(R * 1.25 + 4, paso)
        n2 = n2 // S
        rho0 = np.hypot(X, Y) / R
        th = np.arctan2(Y, X)
        dx, dy = np.cos(th), np.sin(th)
        # el borde inestable: lóbulos que crecen y se mueven
        lob = self.R_borde.fbm(dx * 1.3 + tc * 0.013, dy * 1.3 - tc * 0.009, 3)
        rho = rho0 / (1 + (0.02 + 0.07 * gg) * lob)
        dentro = rho < 1
        a = np.clip((1 - rho) * R / q * 1.2 + 0.5, 0, 1)
        mu = np.sqrt(np.clip(1 - rho**2, 0, 1))
        rot = TAU * ((t / g.ROTACION_ESTRELLA_S) % 1)
        Xd, Yd = np.clip(X / R, -1, 1), np.clip(Y / R, -1, 1)
        lon = np.arctan2(Xd, mu + 1e-6) + rot * 0.4
        lat = np.arcsin(np.clip(-Yd, -1, 1))
        celdas = 7
        gran = self.R.fbm((lon / TAU % 1) * celdas, (lat / math.pi + 0.5) * celdas / 2 + 0.002 * tc * celdas, 3, px=celdas)
        manchas = smoothstep(0.25, 0.6, self.R.fbm((lon / TAU % 1) * 3 + 7, (lat / math.pi + 0.5) * 1.5 + tc * 0.002, 2, px=3))
        I = brillo * (1 - 0.72 * (1 - mu) ** 0.7) * (1 + 0.5 * gran) * (1 - 0.45 * manchas)
        rgb = col * np.clip(I, 0, None)[..., None] * (a * vis)[..., None]
        opaco = Sprite(x0, y0, rgba(reducir(rgb, n2, S), reducir(a * vis, n2, S)), escala=q)
        fuera = np.clip(rho - 1, 0, None)
        cor = (np.exp(-fuera / 0.08) * 0.12 + np.exp(-fuera / 0.22) * 0.1) * brillo * (rho >= 1) * (1 - smoothstep(0.17, 0.25, fuera))
        corona = Sprite(x0, y0, rgba(reducir(col * cor[..., None] * vis, n2, S), np.zeros((n2, n2), F32)), escala=q)
        luz = [corona]
        if gg > 0.05 and not colapso:
            luz.append(self.perdida(t, tc, R, col))
        return [opaco], luz

    def perdida(self, t, tc, R, col):
        """El material que pierde la gigante: cáscaras y jirones polvorientos que se alejan de ella."""
        from cielo import Sprite, rgba  # noqa: PLC0415
        c, k = self.c, self.k
        gg = self.gig(tc)
        q = 3
        L = R * 2.8
        x0, y0 = int(c.sx - L), int(c.sy - L)
        n = int(2 * L / q) + 1
        gg_ = (np.arange(n, dtype=F32) + 0.5) * q
        X, Y = np.meshgrid(x0 + gg_ - c.sx, y0 + gg_ - c.sy)
        r = np.hypot(X, Y) / R
        dx, dy = X / (r * R + 1e-6), Y / (r * R + 1e-6)
        v = 0.05  # en radios por segundo
        s = r - v * tc
        bandas = 0.5 + 0.5 * np.sin(TAU * s / 0.32 + 2.5 * self.R.fbm(dx * 1.8 + 3, dy * 1.8, 3))
        grumos = smoothstep(-0.1, 0.55, self.R_glob.fbm(dx * 2.6 + s * 1.1, dy * 2.6 - s * 0.7, 3))
        env = smoothstep(1.0, 1.15, r) * np.exp(-(r - 1) / 0.75) * (1 - smoothstep(2.4, 2.8, r))
        val = (0.25 + 0.75 * bandas**3) * grumos * env * (0.035 + 0.1 * gg**1.5)
        polvo = np.asarray(col, F32) * np.array((0.95, 0.62, 0.5), F32)
        return Sprite(x0, y0, rgba(val[..., None] * polvo, np.zeros_like(val)), escala=q)

    def _rejilla(self, medio, paso):
        """Rejilla alrededor de la estrella con celdas de `paso` px: origen entero, celdas por lado y coordenadas
        (desde la estrella) de sus centros."""
        c = self.c
        x0, y0 = int(math.floor(c.sx - medio)), int(math.floor(c.sy - medio))
        n = int(math.ceil(2 * medio / paso)) + 2
        n += n % 2  # (par: se puede reducir ×2)
        g_ = (np.arange(n, dtype=F32) + 0.5) * paso
        X, Y = np.meshgrid(x0 + g_ - c.sx, y0 + g_ - c.sy)
        return x0, y0, n, X, Y

    # ── la supernova ──
    def supernova(self, t, ts):
        """El destello (núcleo, halos y picos), el deslumbramiento y la onda. (cielo, encima de todo)."""
        from cielo import Sprite, punto, rgba  # noqa: PLC0415
        c, k = self.c, self.k
        out, encima = [], []
        S = destello(ts)
        if S > 0.004:
            for sig, amp, col in ((2.8, 1.0, BLANCO), (14, 0.4, BLANCO), (55, 0.2, BLANCO), (180, 0.11, (0.8, 0.86, 1.0)),
                                  (600, 0.05, (0.8, 0.86, 1.0))):
                p = punto(c, c.sx, c.sy, sig * k, amp * S, col, tapar=sig > 100)
                if p is not None:
                    out.append(p)
            if getattr(self, "_picos_sn", None) is None:
                L = int(560 * k)
                img = np.zeros((L, L, 3), F32)
                g.picos(img, L / 2, L / 2, [x * k for x in (70, 48, 62, 40)], 0.34, BLANCO, 0.26, 1.6 * k)
                g.picos(img, L / 2, L / 2, [x * k * 0.5 for x in (70, 48, 62, 40)], 0.14, BLANCO, 0.26 + math.pi / 4, 1.1 * k)
                self._picos_sn = (L / 2, rgba(img, np.zeros((L, L), F32)))
            m, arr = self._picos_sn
            out.append(Sprite(c.sx - m, c.sy - m, arr, opacidad=min(1.0, S)))
        D = deslumbra(ts)
        if D > 0.004:
            q = 8
            arr = np.zeros((-(-c.H // q), -(-c.W // q), 4), F32)
            arr[..., :3] = BLANCO
            encima.append(Sprite(0, 0, arr, escala=q, opacidad=0.85 * D))
        r = onda(ts, k)
        if r > 0:
            amp = ss(0, 0.5, ts - DESTELLO) * (0.3 + 0.7 * math.exp(-(ts - DESTELLO) / 3.5)) * (1 - ss(14, 26, ts))
            spr = self._textura_en("onda", self.textura_onda, c.sx, c.sy, r / 0.8, amp)
            if spr is not None:
                out.append(spr)
        return out, encima

    def restos_planetas(self, ciclo, i, x, y, ts):
        """Los trozos de un planeta arrasado por la onda: salen despedidos y se apagan."""
        from cielo import punto  # noqa: PLC0415
        c, k = self.c, self.k
        r_on = onda(ts, k)
        d = math.hypot(x, y)
        if r_on < d:
            return []
        # cuándo la alcanzó
        t_hit = DESTELLO - 3.6 * math.log(max(1e-6, 1 - d / (R_ONDA * k)))
        e = ts - t_hit
        if not 0 <= e < 6:
            return []
        rng = np.random.default_rng([g.SEMILLA, 404, ciclo, i])
        out = []
        ux, uy = x / (d + 1e-6), y / (d + 1e-6)
        for _ in range(9):
            a = rng.normal(0, 0.45)
            vx, vy = ux * math.cos(a) - uy * math.sin(a), ux * math.sin(a) + uy * math.cos(a)
            vel = rng.uniform(14, 40) * k
            px = c.sx + x + vx * vel * e
            py = c.sy + y + vy * vel * e
            b = 0.5 * math.exp(-e / 1.6) * rng.uniform(0.5, 1)
            p = punto(c, px, py, 0.9 * k, b, (1.0, 0.75, 0.55), tapar=False)
            if p is not None:
                out.append(p)
        return out

    # ── texturas (las nebulosas y la onda): se hacen una vez y se muestrean a su tamaño, tapadas por el paisaje ──
    def textura_onda(self, n=384):
        X, Y = np.meshgrid((np.arange(n, dtype=F32) + 0.5) / n * 2 - 1, (np.arange(n, dtype=F32) + 0.5) / n * 2 - 1)
        r = np.hypot(X, Y)
        dx, dy = X / (r + 1e-6), Y / (r + 1e-6)
        R = Ruido(181)
        rs = 0.8 * (1 + 0.035 * R.fbm(dx * 3, dy * 3, 3))
        fil = R.cresta(X * 7, Y * 7, 4) ** 4
        borde = np.exp(-(((r - rs) / 0.022) ** 2))
        franja = np.exp(-(((r - rs * 0.96) / 0.07) ** 2)) * (0.3 + 0.9 * fil)
        dentro = smoothstep(rs, rs * 0.2, r) * 0.06
        col = np.array(BLANCO, F32)
        cian = np.array((0.5, 0.85, 1.0), F32)
        rgb = borde[..., None] * col * 0.55 + franja[..., None] * cian * 0.3 + dentro[..., None] * cian
        return rgb.astype(np.float16)

    def textura_nebulosa(self, semilla, n=512):
        """La nebulosa de una supernova: cáscara irregular de filamentos (rojo del hidrógeno, verde azulado del
        oxígeno, rosa y naranja), más brillante hacia el borde y por un lado. La cáscara, en r ≈ 0,62."""
        rng = np.random.default_rng([g.SEMILLA, 505, semilla])
        R1, R2, R3 = Ruido(200 + semilla % 997), Ruido(1300 + semilla % 991), Ruido(2400 + semilla % 983)
        X, Y = np.meshgrid((np.arange(n, dtype=F32) + 0.5) / n * 2 - 1, (np.arange(n, dtype=F32) + 0.5) / n * 2 - 1)
        a = rng.uniform(0, TAU)
        X, Y = X * math.cos(a) - Y * math.sin(a), X * math.sin(a) + Y * math.cos(a)
        r = np.hypot(X, Y)
        dx, dy = X / (r + 1e-6), Y / (r + 1e-6)
        rs = 0.62 * (1 + 0.14 * R1.fbm(dx * 1.4 + 3, dy * 1.4, 3) + 0.05 * R2.fbm(dx * 4, dy * 4, 2))
        q1, q2 = R1.fbm(X * 2.2, Y * 2.2, 4), R2.fbm(X * 2.2 + 5.2, Y * 2.2 + 1.3, 4)
        Xw, Yw = X + 0.16 * q1, Y + 0.16 * q2
        fil = R1.cresta(Xw * 4.2, Yw * 4.2, 5) ** 7
        fil2 = R2.cresta(Xw * 8 + 11, Yw * 8, 4) ** 9
        fil3 = R3.cresta(Xw * 3 - 4, Yw * 3 + 2, 4) ** 6
        arcos = 0.2 + 0.8 * smoothstep(-0.25, 0.35, R3.fbm(dx * 1.3 - 2, dy * 1.3 + 5, 3))  # una cáscara rota, en arcos
        cascara = np.exp(-(((r - rs) / 0.085) ** 2)) * arcos
        dentro = smoothstep(rs * 1.02, rs * 0.25, r)
        fuera = 1 - smoothstep(rs * 1.05, rs * 1.5, r)
        lado = 0.55 + 0.45 * (dx * math.cos(a * 1.7) + dy * math.sin(a * 1.7))  # un lado, más brillante
        hidr = (fil * (1.1 * cascara + 0.28 * dentro) + 0.5 * fil2 * cascara) * fuera * lado
        cas_o = np.exp(-(((r - rs * 0.92) / 0.07) ** 2)) * arcos
        oxi = (fil3 * (cas_o + 0.18 * dentro) + 0.3 * fil2 * cas_o) * fuera * (1.3 - lado * 0.6)
        tono = smoothstep(-0.3, 0.4, R3.fbm(X * 1.5 + 9, Y * 1.5, 3))[..., None]
        c_h = np.array((1.0, 0.30, 0.36), F32) * (1 - tono) + np.array((1.0, 0.52, 0.42), F32) * tono
        c_o = np.array((0.32, 0.86, 0.88), F32)
        rgb = hidr[..., None] * c_h + oxi[..., None] * c_o * 0.55
        rgb += (dentro * smoothstep(0.5, -0.2, q1) * 0.06)[..., None] * np.array((0.55, 0.6, 1.0), F32)  # el polvo de dentro
        rgb /= max(1e-6, float(np.percentile(rgb @ np.array((0.2126, 0.7152, 0.0722), F32), 99.8)))
        rgb *= (1 - smoothstep(0.8, 0.97, r))[..., None]  # (a cero antes del borde de la textura: sin rectángulo)
        return np.clip(rgb, 0, 1.6).astype(np.float16)

    def _tex_nebulosa(self, semilla):
        """La textura de esa nebulosa, o None si se está haciendo (en un hilo: no frena la capa)."""
        tex = self._tex.get(semilla)
        if tex is not None:
            return tex
        import cielofisico as cf  # noqa: PLC0415

        def hacer():
            self._tex[semilla] = self.textura_nebulosa(semilla)
            self._haciendo.discard(semilla)
            while len(self._tex) > 5:
                self._tex.pop(next(iter(self._tex)))

        if not cf.EN_HILO:
            hacer()
            return self._tex[semilla]
        if semilla not in self._haciendo:
            self._haciendo.add(semilla)
            threading.Thread(target=hacer, daemon=True).start()
        return None

    def _textura_en(self, clave, tex, cx, cy, L, amp, q=2):
        """La textura (lado 2·L px en pantalla, centrada en cx, cy) muestreada a 1/q, tapada por el paisaje; amp, en
        la opacidad (no se rehace por eso). Se rehace solo si cambia de tamaño o de sitio medio píxel de su rejilla, y en otro
        hilo si el cambio es pequeño (~35 ms: era el tirón más frecuente de la capa)."""
        from cielo import Sprite  # noqa: PLC0415
        import cielofisico as cf  # noqa: PLC0415
        if callable(tex):
            if self._onda_tex is None:
                self._onda_tex = tex()
            tex = self._onda_tex
        if tex is None or amp <= 0.003:
            return None
        par = (round(L / (q * 0.5)), round(cx / q, 1), round(cy / q, 1))
        hit = self._muestras.get(clave)
        if hit is not None and hit[0] != par and clave != "onda":  # (como mucho una nebulosa por fotograma: crecen despacio)
            if abs(hit[0][0] - par[0]) < 8 and abs(hit[0][1] - par[1]) + abs(hit[0][2] - par[2]) < 1:
                if not self._muestreada and cf.EN_HILO:
                    self._ap_neb.pedir(lambda de=hit, par=par: (clave, de, self._muestrear(par, tex, cx, cy, L, q)))
                    par = hit[0]  # (mientras, la de antes)
                elif self._muestreada:
                    par = hit[0]
            self._muestreada = True
        if hit is None or hit[0] != par:
            hit = self._muestrear(par, tex, cx, cy, L, q)
            if hit is None:
                return None
            self._muestras[clave] = hit
        s = hit[1]
        return Sprite(s.x, s.y, s.arr, s.escala, opacidad=min(1.0, amp))

    def _muestrear(self, par, tex, cx, cy, L, q):
        """(par, sprite) de _textura_en, por franjas y ya en 8 bits; None si cae fuera de la escena."""
        from cielo import Sprite, tramar  # noqa: PLC0415
        c = self.c
        x0, x1 = max(0, int(cx - L)), min(c.W, int(cx + L) + 1)
        y0, y1 = max(0, int(cy - L)), min(c.H, int(cy + L) + 1)
        if x0 >= x1 or y0 >= y1:
            return None
        n = tex.shape[0]
        xs = np.arange(x0, x1, q, dtype=F32) + q / 2
        ys = np.arange(y0, y1, q, dtype=F32) + q / 2
        fx = np.clip(((xs - cx) / L + 1) / 2 * n - 0.5, 0, n - 1.001)
        fy = np.clip(((ys - cy) / L + 1) / 2 * n - 0.5, 0, n - 1.001)
        ix, iy = fx.astype(int), fy.astype(int)
        wx, wy = (fx - ix).astype(F32)[None, :, None], (fy - iy).astype(F32)[:, None, None]  # (float32 − entero daba float64)
        j0, j1 = int(ix[0]), int(ix[-1]) + 2
        ix = ix - j0
        vis = c.visible[y0:y1:q, x0:x1:q]

        def franja(a, b):
            i0 = int(iy[a])
            t32 = tex[i0 : int(iy[b - 1]) + 2, j0:j1].astype(F32)
            i = iy[a:b] - i0
            filas = t32[i] * (1 - wy[a:b]) + t32[i + 1] * wy[a:b]
            out = np.zeros((b - a, len(ix), 4), F32)
            out[..., :3] = (np.take(filas, ix, 1) * (1 - wx) + np.take(filas, ix + 1, 1) * wx) * np.asarray(vis[a:b], F32)[..., None]
            return out
        h, w = len(iy), len(ix)
        return par, Sprite(x0, y0, tramar(h, w, franja, np.empty((h, w, 4), np.uint8)), escala=q)

    def _azar_nebulosa(self, semilla):
        """Lo que le tocó a cada una: su sitio (algo descentrada), hacia dónde va su púlsar, a cuánto (px por ciclo) y su periodo."""
        hecho = self._azares.get(semilla)
        if hecho is not None:
            return hecho
        rng = np.random.default_rng([g.SEMILLA, 606, semilla])
        ox, oy = rng.normal(0, 10, 2) * self.k
        ang = rng.uniform(0, TAU)
        v = rng.uniform(6, 13) * self.k
        if len(self._azares) > 8:
            self._azares.clear()
        self._azares[semilla] = (ox, oy, ang, v, rng.uniform(*PULSAR_P))
        return self._azares[semilla]

    # ── lo que queda: nebulosas y púlsares de las supernovas de antes ──
    def nebulosas(self, t, ts_ahora):
        """Las nebulosas de las últimas supernovas (como mucho tres a la vez, cada una más tenue) y sus púlsares."""
        from cielo import punto, punto_vivo  # noqa: PLC0415
        c, k = self.c, self.k
        if self._onda_tex is not None and not 0 <= ts_ahora <= 27:  # la onda ya pasó (a los 26 s no queda nada)
            self._onda_tex = None
            self._muestras.pop("onda", None)
        ultima = math.floor((t - FIN) / SEG) * SEG + FIN  # cuándo empezó la última supernova (de época)
        por_edad, vivas = [], set()
        self._muestreada = False
        lista = self._ap_neb.tomar()
        if lista is not None:
            cl_, de, hit = lista[0]
            if hit is not None and self._muestras.get(cl_) is de:  # (si entretanto se rehizo aquí mismo, esa es la buena)
                self._muestras[cl_] = hit
        for i in reversed(range(4)):  # (las viejas primero: casi nunca les toca, y a la joven, casi siempre)
            out = []
            por_edad.append(out)
            t_sn = ultima - i * SEG
            edad = t - t_sn - DESTELLO  # s desde el destello
            if edad <= 1.0:
                continue
            ciclos = edad / SEG
            if ciclos >= VIDA_NEBULOSA:
                continue
            semilla = int(round(t_sn / SEG))
            vivas.add(semilla)
            ox, oy, ang, v, P = self._azar_nebulosa(semilla)
            frena = 1 - math.exp(-edad / 3.6)  # (como la onda)
            L = (R_NEBULOSA[0] * R_ONDA * frena + R_NEBULOSA[1] * ciclos) * k / 0.62
            b = BRILLO_NEBULOSA * (0.35 + 0.65 * ss(1, 10, edad)) * (1 + 1.2 * math.exp(-edad / 25)) * math.exp(-ciclos / 1.1) * (1 - ss(VIDA_NEBULOSA - 0.4, VIDA_NEBULOSA, ciclos))
            tex = self._tex_nebulosa(semilla)
            spr = self._textura_en(("neb", semilla), tex, c.sx + ox, c.sy + oy, L, b)
            if spr is not None:
                out.append(spr)
            # el púlsar: lo que queda de la estrella; se aleja despacio (la patada de la explosión)
            px = c.sx + math.cos(ang) * v * ciclos
            py = c.sy + math.sin(ang) * v * ciclos * 0.7
            fase = (t % P) / P
            pulso = math.exp(-((min(fase, 1 - fase) / 0.09) ** 2))  # un destello corto y regular
            bp = ss(1.5, 4, edad) * (0.85 * math.exp(-ciclos / 1.6)) * (1 - ss(VIDA_NEBULOSA - 0.4, VIDA_NEBULOSA, ciclos))
            if bp > 0.01:
                for sig, tope, late in ((0.9, 0.9, 0.12 + 0.88 * pulso), (4.0, 0.12, pulso)):
                    p = punto_vivo(c, px, py, sig * k, tope * bp, late, (0.82, 0.9, 1.0)) if late > 0.004 else None
                    if p is not None:
                        out.append(p)
                if ciclos < 1.2:  # el viento del púlsar: una nubecilla azulada que lo rodea (la joven)
                    p = punto(c, px, py, 14 * k, 0.05 * bp * (1 - ss(0.4, 1.2, ciclos)), (0.55, 0.65, 1.0))
                    if p is not None:
                        out.append(p)
        for cl_ in [k_ for k_ in self._muestras if isinstance(k_, tuple) and k_[0] == "neb" and k_[1] not in vivas]:
            del self._muestras[cl_]
        return [s_ for o_ in reversed(por_edad) for s_ in o_]

    # ── el renacer: el glóbulo, la protoestrella y la ignición ──
    def renacer(self, t, tc):
        """(detrás de la estrella, delante): el glóbulo oscuro que se condensa, la protoestrella con su disco y sus
        chorros, y la ignición."""
        from cielo import Sprite, punto, punto_vivo, rgba  # noqa: PLC0415
        c, k = self.c, self.k
        detras, delante = [], []
        if GLOBULO[0] <= tc < GLOBULO[1]:
            f = ss(GLOBULO[0], GLOBULO[1] - 30, tc)  # cuánto se ha condensado
            env = ss(GLOBULO[0], GLOBULO[0] + 25, tc) * (1 - ss(IGNICION - 2, IGNICION + 12, tc))
            Rg = (78 - 52 * f**0.8) * k
            q = 2
            x0, y0, dist, ith, grano, gas, lado = self._globulo(Rg * 3.2)
            r = dist / Rg
            # el borde solo depende del ángulo: el ruido, en una vuelta de N_ANG pasos
            a_ = np.arange(N_ANG, dtype=F32) * F32(TAU / N_ANG)
            rr = r / (1 + 0.28 * self.R_glob.fbm(np.cos(a_) * 1.6 + tc * 0.004, np.sin(a_) * 1.6, 3))[ith]
            dens = smoothstep(1.15, 0.2, rr) * grano
            alfa = np.clip(dens * (0.45 + 0.45 * f), 0, 0.92) * env
            # el borde, encendido por la luz de la nebulosa (más por un lado), y el gas que brilla detrás (para que
            # se recorte, oscuro, contra él)
            ilum = np.exp(-(((rr - 0.9) / 0.18) ** 2)) * (0.015 + 0.07 * lado) * env
            fondo = np.exp(-((r / 2.2) ** 2)) * 0.11 * env * gas
            rgb = np.array((1.0, 0.45, 0.42), F32) * ilum[..., None] + np.array((0.9, 0.38, 0.42), F32) * (fondo * (1 - alfa))[..., None]
            detras.append(Sprite(x0, y0, rgba(rgb, alfa.astype(F32)), escala=q))
        else:
            self._glob = None  # (hasta el próximo ciclo)
        if PROTO[0] <= tc < IGNICION + 6:  # la protoestrella: un ascua rojiza que se aviva, su disco y dos chorros
            f = ss(PROTO[0], IGNICION, tc)
            fuera_ = 1 - ss(IGNICION, IGNICION + 6, tc)
            for sig, amp in ((1.6, 0.5), (5.0, 0.12), (12.0, 0.04)):
                s_ = 1.002 ** round(math.log(sig * k * (0.8 + 0.4 * f), 1.002))  # (en pasos que no se ven: no una textura
                col = (1.0, round(0.55 + 0.25 * f, 2), round(0.35 + 0.3 * f, 2))  # nueva en cada fotograma)
                p = punto_vivo(c, c.sx, c.sy, s_, amp, f * fuera_, col, tapar=False)
                if p is not None:
                    delante.append(p)
            if f > 0.05:
                delante.append(self._disco_proto(tc, f * fuera_))
        if IGNICION - 0.5 <= tc < IGNICION + 22:  # se enciende: un destello suave y una onda que barre el glóbulo
            e = tc - IGNICION
            for spr in (punto(c, c.sx, c.sy, (10 + 34 * max(e, 0)) * k, 0.55 * math.exp(-max(e, 0) / 2.2) * ss(-0.5, 0.3, e),
                              (0.85, 0.92, 1.0), tapar=False),
                        punto(c, c.sx, c.sy, 150 * k, 0.07 * math.exp(-max(e, 0) / 5) * ss(-0.5, 0.8, e), (0.8, 0.88, 1.0),
                              tapar=False)):
                if spr is not None:
                    delante.append(spr)
        return detras, delante

    def _globulo(self, L):
        """Lo que no cambia del glóbulo mientras se encoge, en la caja de medio lado L: (x, y, distancia, ángulo en pasos de
        N_ANG, el grano de dentro, el del gas de detrás, el lado encendido). Se calcula una vez, a su tamaño mayor (b8)."""
        c, k = self.c, self.k
        q = 2
        if self._glob is None:
            Lm = 78 * k * 3.2
            x0, y0 = int(c.sx - Lm), int(c.sy - Lm)
            g_ = (np.arange(int(2 * Lm / q) + 1, dtype=F32) + 0.5) * q
            X, Y = np.meshgrid(x0 + g_ - c.sx, y0 + g_ - c.sy)
            r = np.hypot(X, Y)
            ith = np.round(np.arctan2(Y, X) / TAU * N_ANG).astype(int) % N_ANG
            grano = 0.7 + 0.3 * self.R_glob.fbm(X / (14 * k), Y / (14 * k), 3)
            gas = 0.6 + 0.4 * self.R_glob.fbm(X / (30 * k) + 4, Y / (30 * k), 3)
            lado = np.clip(0.5 + 0.5 * (X * 0.8 - Y * 0.6) / (r + 1e-6), 0, 1) ** 2
            self._glob = (x0, y0, r.astype(F32), ith.astype(np.int16), grano.astype(F32), gas.astype(F32), lado.astype(F32))
        x0, y0, *mapas = self._glob
        n = mapas[0].shape[0]
        i, j = max(0, int(c.sx - L - x0) // q), max(0, int(c.sy - L - y0) // q)
        m = int(2 * L / q) + 2
        return (x0 + i * q, y0 + j * q, *(v[j : min(n, j + m), i : min(n, i + m)] for v in mapas))

    def _disco_proto(self, tc, f):
        """El disco de polvo de la protoestrella, casi de canto (en el plano del sistema), con su banda oscura, y dos
        chorros finos perpendiculares."""
        from cielo import Sprite, rgba  # noqa: PLC0415
        c, k = self.c, self.k
        q = 1
        L = 46 * k
        x0, y0 = int(c.sx - L), int(c.sy - L)
        n = int(2 * L / q) + 1
        gg_ = (np.arange(n, dtype=F32) + 0.5) * q
        X, Y = np.meshgrid(x0 + gg_ - c.sx, y0 + gg_ - c.sy)
        cg, sg = math.cos(g.GIRO_SISTEMA), math.sin(g.GIRO_SISTEMA)
        U, V = X * cg + Y * sg, -X * sg + Y * cg
        Rd = 26 * k
        e = np.hypot(U / Rd, V / (Rd * 0.2))
        luz_d = smoothstep(1.0, 0.25, e) * (0.4 + 0.6 * np.exp(-(np.abs(V) / (Rd * 0.05))))
        banda = np.exp(-((V / (Rd * 0.045)) ** 2)) * smoothstep(1.0, 0.1, np.abs(U) / Rd)
        rgb = (luz_d * 0.06 * f)[..., None] * np.array((1.0, 0.62, 0.42), F32)
        alfa = banda * 0.75 * f
        chorro = np.exp(-((U / (1.1 * k)) ** 2)) * np.exp(-np.abs(V) / (14 * k)) * smoothstep(3 * k, 7 * k, np.abs(V))
        rgb = rgb + (chorro * 0.12 * f)[..., None] * np.array((0.7, 0.8, 1.0), F32)
        return Sprite(x0, y0, rgba(rgb * (1 - alfa[..., None]), alfa.astype(F32)))

    def disco_protoplanetario(self, tc):
        """Brazos de polvo que giran mientras se forman los planetas."""
        from cielo import Sprite, rgba  # noqa: PLC0415
        c, k = self.c, self.k
        if not DISCO[0] < tc < DISCO[1]:
            self._protop = None
            return None
        cg, sg = math.cos(g.GIRO_SISTEMA), math.sin(g.GIRO_SISTEMA)
        env = ss(DISCO[0], DISCO[0] + 45, tc) * (1 - ss(DISCO[1] - 110, DISCO[1], tc))
        q = 3
        amax = max(p_["a"] for p_ in g.PLANETAS_SISTEMA) * k * 1.12
        if self._protop is None:  # lo que no cambia (b9): la forma, y el giro de los brazos en cada punto (seno y coseno)
            w, h = int(2 * amax / q), int(amax * 1.25 / q)
            yy, xx = np.mgrid[0:h, 0:w].astype(F32)
            X, Y = xx * q + q / 2 - amax, yy * q + q / 2 - amax * 0.625
            U, V = X * cg + Y * sg, (-X * sg + Y * cg) / 0.42
            r = np.hypot(U, V)
            giro = 2 * np.arctan2(V, U) - np.log(r + 1) * 5
            R0 = R_NUCLEO[0] * k * 3
            forma = smoothstep(R0 * 1.1, R0 * 1.8, r) * (1 - smoothstep(amax * 0.8, amax, r)) * (amax / (r + amax * 0.3)) * 0.045
            self._protop = tuple(v.astype(F32) for v in (forma, np.sin(giro), np.cos(giro)))
        forma, sen, cos_ = self._protop
        a = (tc - DISCO[0]) * 0.12
        brazos = F32(0.5) + F32(0.5 * math.cos(a)) * sen + F32(0.5 * math.sin(a)) * cos_
        v = forma * (F32(0.35) + F32(0.65) * brazos * brazos) * F32(env)
        return Sprite(c.sx - amax, c.sy - amax * 0.625, rgba(v[..., None] * np.array((1.0, 0.78, 0.55), F32), np.zeros_like(v)),
                      escala=q)

    # ── la luz sobre la escena y el sonido ──
    def luces(self, t):
        """La luz de la estrella sobre la escena: el rojo de la gigante y el destello (("cielo", color, fuerza))."""
        if not self.activa:
            return []
        tc = t % SEG
        out = []
        gg = self.gig(tc)
        if gg > 0 and tc < FIN + COLAPSO:
            out.append(("cielo", tuple(float(v) for v in self.color(tc)), LUZ_GIGANTE * gg**1.6 * self.pulso(t, tc)))
        S = destello(tc - FIN)
        if S > 0.004:
            out.append(("cielo", BLANCO, LUZ_DESTELLO * S))
        return out

    def destello_dir(self, t):
        """(fuerza, x, y) del destello en pantalla (para las sombras duras) o None."""
        S = destello(t % SEG - FIN) if self.activa else 0.0
        return (S, self.c.sx, self.c.sy) if S > 0.004 else None

    def retumbar(self, t):
        """Lo fuerte del retumbar grave mientras se hincha (0–1; lo pide el sonido al contemplar)."""
        tc = t % SEG
        gg = self.gig(tc)
        if gg <= 0 or tc >= FIN + COLAPSO:
            return 0.0
        return float(gg**1.4 * (0.85 + 0.15 * (self.pulso(t, tc) - 1) / 0.07))
