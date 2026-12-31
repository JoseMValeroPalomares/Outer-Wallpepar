"""
Los árboles y la hamaca, vivos (bloque 6, paso 8): se mecen con el viento real (tiempo.py: viento y rachas).

generate.py ya no los pinta en los fotogramas de awww: los exporta en cielo.npz (vivo<i>_<capa>, vivos_meta), cada
uno con su silueta tal como se veía, la luz de la hoguera sobre él, cómo responde a la luz del cielo (Luna, relámpagos,
la gigante roja y la supernova) y sus mapas de luz del día. Aquí se componen con la luz de ahora y se dibujan doblados.

Cómo se doblan sin hacer texturas nuevas en cada fotograma: cada vivo se dibuja en unas pocas franjas horizontales y
cada franja con un cizallamiento (la capa lo hace en la GPU: Sprite.bandas = [(y0, y1, dx0, dx1)]). El desplazamiento
queda lineal a trozos y continuo: en un árbol, s·u^1,5 (u: altura sobre su base / su alto; la base no se mueve); en la
hamaca, lo contrario (cuelga: s·(y − atado)/(fondo − atado)). Lo que cuelga de ellos (luces, estrella, telaraña, la
cabeza de quien está en la hamaca) lleva las mismas franjas (desplazar() o bandas()).

El viento: un vaivén propio de cada uno (su frecuencia: el grande, lento; el joven, rápido) que crece con el viento,
una inclinación hacia donde sopla (según la parte del viento que cruza la pantalla) y rachas que empujan de vez en
cuando. Sin viento (< 5 km/h) no se mueve nada y no hay franjas (cero coste). [mundo] arboles_vivos = false: quietos.
"""

import math
import time

import numpy as np

import cielo as cl
import generate as g
from generate import F32, TAU

CAPAS_DIA = ("este", "oeste", "arriba", "ambiente")
MIN_PX = 0.12  # por debajo de esto (en la copa), quietos: sin franjas


class LuzSuelta:
    """Una luz que se suma a un sprite (mapa · color, sin pasar de su silueta). Mientras no cambia, va pintada en él. Si cambia
    en cada fotograma (un rayo, un bólido, los pulsos de la gigante, la hoguera avivada), se aparta: un sprite por canal (R, G, B)
    que se pinta una vez, y en cada fotograma solo cambian sus opacidades (c10). La suma es la misma."""
    SEGUIDO, QUIETA = 2.0, 3.0  # s: dos cambios en menos de esto, la luz varía; sin cambiar durante esto, se vuelve a pintar

    def __init__(self, paso):
        self.paso = paso
        self.q, self.t, self.suelta = (0, 0, 0), -1e12, False

    def mirar(self, t, rgb):
        """¿Va suelta? Deja en self.q la luz redondeada (la clave de lo pintado)."""
        q = tuple(round(float(x) / self.paso) for x in rgb)
        if q != self.q:
            self.suelta = self.suelta or 0 <= t - self.t < self.SEGUIDO
            self.q, self.t = q, t
        elif self.suelta and not 0 <= t - self.t < self.QUIETA:
            self.suelta = False
        return self.suelta

    @staticmethod
    def canales(mapa):
        """[(array, máximo)] de cada canal del mapa (h, w, 3), como luz sumada (alfa 0)."""
        out = []
        for i in range(3):
            m = float(mapa[..., i].max())
            a = np.zeros(mapa.shape[:2] + (4,), F32)
            if m > 0:
                a[..., i] = mapa[..., i] / m
            out.append((cl.en_8bits(a), m))
        return out

    @staticmethod
    def tope(mapa, rgb, alfa):
        """Por canal, el hueco que deja lo pintado: con luz · tope ≤ 1 no se pasa de la silueta (no haría falta recortar)."""
        return (mapa / np.maximum(alfa[..., None] - rgb + F32(1.5 / 255), F32(1e-4))).max(axis=(0, 1))


class Vivos:
    def __init__(self, c):
        self.c = c
        self.luz_cielo, self.luz_aviva = LuzSuelta(0.003), LuzSuelta(0.01)
        self.obj = []
        self.indice, self.t_ant = {}, None
        meta = getattr(c, "vivos_meta", None)
        if meta is None:
            return
        nombres = [str(n) for n in np.asarray(getattr(c, "vivos_nombres", []))]
        rng = np.random.default_rng(g.SEMILLA + 808)
        for i, m in enumerate(np.asarray(meta, F32)):
            x0, y0, x, b, al, f, amp, tipo = (float(v) for v in m)
            capas = {n: getattr(c, f"vivo{i}_{n}", None) for n in ("base", "fuego", "aviva", "cielo") + CAPAS_DIA}
            if any(v is None for v in capas.values()):
                continue
            base = np.asarray(capas["base"], F32)
            self.obj.append(dict(nombre=nombres[i] if i < len(nombres) else f"vivo{i}", x0=x0, y0=y0, x=x, b=b, al=al,
                                 f=f, amp=amp, hamaca=tipo > 0.5, h=base.shape[0], w=base.shape[1], capas=capas,
                                 fase=rng.uniform(0, TAU, 4), s=0.0, cache=None, fuego=None, canales={}))
        self.indice = {o["nombre"]: i for i, o in enumerate(self.obj)}
        self.t_ant = None

    def __bool__(self):
        return bool(self.obj)

    def anadir(self, nombre, x0, y0, x, b, al, f, amp, h, w):
        """Algo más que mece el viento como un árbol, sin sus capas de luz (la hierba de las esquinas: hierba_cerca.py
        pone la suya y pide aquí sus franjas)."""
        rng = np.random.default_rng([g.SEMILLA, 809, *nombre.encode()])
        self.obj.append(dict(nombre=nombre, x0=x0, y0=y0, x=x, b=b, al=al, f=f, amp=amp, hamaca=False, h=h, w=w,
                             capas=None, fase=rng.uniform(0, TAU, 4), s=0.0, cache=None, fuego=None, canales={}))
        self.indice[nombre] = len(self.obj) - 1

    # ─── (L4) la hamaca, con o sin quien está en ella (persona.py) ───
    def poner_vacia(self, d):
        """Las capas de la hamaca sin nadie (hamaca.npz). → ¿se puede usar?"""
        i = self.indice.get("hamaca")
        if i is None or not {"xy", "base", "fuego", "aviva", "cielo", *CAPAS_DIA} <= set(d):
            return False
        o = self.obj[i]
        x0, y0 = (float(v) for v in d["xy"])
        o["vacia"] = dict(x0=x0, y0=y0, h=d["base"].shape[0], w=d["base"].shape[1], capas={n: d[n] for n in ("base", "fuego", "aviva", "cielo") + CAPAS_DIA})
        o["llena"] = {n: o[n] for n in o["vacia"]}
        o["sin_nadie"] = False
        return True

    def vaciar(self, si):
        """Sin nadie (si) o como siempre. Solo rehace la luz al cambiar."""
        i = self.indice.get("hamaca")
        o = self.obj[i] if i is not None else {}
        if o.get("sin_nadie", si) != si:
            o.update(o["vacia" if si else "llena"], cache=None, fuego=None, canales={}, sin_nadie=si)

    # ─── el viento ───
    def actualizar(self, t, tiempo, viento_x, activo=True):
        """s de cada uno: el desplazamiento (px) arriba del todo (árbol) o abajo del todo (hamaca)."""
        k = self.c.k
        v = float(tiempo.get("viento_kmh", 0.0)) if tiempo and activo else 0.0
        r = float(tiempo.get("rachas_kmh", 0.0)) if tiempo and activo else 0.0
        f = min(1.25, max(0.0, (v - 5) / 35)) ** 1.3
        lat = max(-1.0, min(1.0, viento_x / max(0.3, v / 3.6))) if v > 1 else 0.0  # hacia la derecha: el oeste
        racha = min(1.0, max(0.0, (r - v) / 30)) if f > 0 else 0.0
        for o in self.obj:
            if f <= 0:
                o["s"] = 0.0
                continue
            p = o["fase"]
            w = TAU * o["f"]
            vaiven = 0.6 * math.sin(w * t + p[0]) + 0.25 * math.sin(1.73 * w * t + p[1]) + 0.15 * math.sin(0.41 * w * t + p[2])
            empuje = racha * (0.5 + 0.5 * math.sin(TAU * 0.06 * t + p[3])) ** 4  # de vez en cuando, una racha
            if o["hamaca"]:
                A = 2.6 * k * f * o["amp"]
                o["s"] = A * (0.9 * vaiven * (1 + 0.8 * empuje) + 0.5 * lat * (0.4 + empuje))
            else:
                A = 0.035 * o["al"] * f * o["amp"]
                o["s"] = A * (0.45 * lat + 0.55 * vaiven * (1 + 0.6 * empuje) + 0.6 * lat * empuje)

    def moviendo(self):
        return any(abs(o["s"]) >= MIN_PX for o in self.obj)

    # ─── la forma del desplazamiento ───
    def _d(self, o, y):
        if o["hamaca"]:
            u = (y - o["al"]) / max(1.0, o["b"] - o["al"])  # al = atado, b = fondo
            return o["s"] * min(1.15, max(0.0, u))
        u = (o["b"] - y) / max(1.0, o["al"])
        return o["s"] * max(0.0, u) ** 1.5

    def desplazar(self, nombre, y):
        """Cuánto se mueve (px) a la altura y lo que cuelga de ese vivo."""
        i = self.indice.get(nombre)
        return 0.0 if i is None else self._d(self.obj[i], y)

    def bandas(self, nombre, y0=None, y1=None):
        """Las franjas [(ya, yb, dxa, dxb)] para un sprite que va con ese vivo (de y0 a y1; por defecto, el vivo)."""
        i = self.indice.get(nombre)
        if i is None:
            return None
        o = self.obj[i]
        if abs(o["s"]) < MIN_PX:
            return None
        y0 = o["y0"] if y0 is None else y0
        y1 = o["y0"] + o["h"] if y1 is None else y1
        if o["hamaca"]:
            L = o["b"] - o["al"]
            cortes = [o["al"] + f * L for f in (0.0, 0.34, 0.67, 1.0, 1.15)]
        else:
            cortes = [o["b"] - u * o["al"] for u in (0.0, 0.1, 0.25, 0.42, 0.6, 0.8, 1.0, 1.25, 1.6)]
        ys = sorted({math.floor(y0), math.ceil(y1), *[round(y) for y in cortes if y0 < y < y1]})  # enteros: sin costuras
        return [(ya, yb, self._d(o, ya), self._d(o, yb)) for ya, yb in zip(ys, ys[1:]) if yb - ya > 0.5]

    # ─── la luz ───
    def _pintar(self, o, coef_dia, cielo_rgb, aviva_rgb):
        """El vivo con esas luces (None: esa va suelta). Deja en o["tope"] cuánto cabe de las sueltas."""
        cp = o["capas"]
        base = np.asarray(cp["base"], F32)
        rgb = base[..., :3].copy()
        for n in CAPAS_DIA:
            cf = np.asarray(coef_dia.get(n, (0, 0, 0)), F32)
            if float(cf.max()) > 1e-4:
                rgb += np.asarray(cp[n], F32) * cf
        if cielo_rgb is not None and float(np.max(cielo_rgb)) > 1e-4:
            rgb += np.asarray(cp["cielo"], F32) * np.asarray(cielo_rgb, F32)
        if aviva_rgb is not None and float(np.max(aviva_rgb)) > 1e-4:
            rgb += np.asarray(cp["aviva"], F32) * np.asarray(aviva_rgb, F32) * self._caida(o)
        o["tope"] = {n: LuzSuelta.tope(np.asarray(cp[n], F32) * (self._caida(o) if n == "aviva" else 1), rgb, base[..., 3])
                     for n, luz in (("cielo", cielo_rgb), ("aviva", aviva_rgb)) if luz is None}
        return cl.en_8bits(np.concatenate([np.minimum(rgb, base[..., 3:]), base[..., 3:]], -1))

    def _caida(self, o):
        """(J5) La luz de la hoguera avivada cae con la distancia, como en el suelo (cielo.luz_fuego_caida): sin esto, la
        hoguera avivada (o la verde) encendía igual los árboles del otro lado de la loma."""
        c, k = self.c, float(self.c.k)
        d2 = ((o["x0"] + o["w"] / 2 - float(c.fx)) ** 2 + ((o["y0"] + 0.6 * o["h"] - float(c.fy) + 16 * k) * 1.15) ** 2) \
            / (1.5 * g.ALCANCE_LUZ * k) ** 2
        return F32(g.LUZ_HOGUERA / (1 + d2))

    def sprites(self, coef_dia, cielo_rgb, aviva_rgb, fuego_op, t=None):
        """Los vivos con la luz de ahora: coef_dia {este, oeste, arriba, ambiente: rgb} (LuzDia), cielo_rgb (la suma de
        las luces desde el cielo), aviva_rgb (la hoguera avivada) y fuego_op (la luz de la hoguera, que parpadea)."""
        out = []
        q = lambda v, p=0.004: tuple(round(float(x) / p) for x in np.ravel(v))  # noqa: E731
        t = time.time() if t is None else t
        sueltas = {n: rgb for n, luz, rgb in (("cielo", self.luz_cielo, cielo_rgb), ("aviva", self.luz_aviva, aviva_rgb)) if luz.mirar(t, rgb)}
        dia = q([coef_dia.get(n, (0, 0, 0)) for n in CAPAS_DIA])
        entera = (dia, self.luz_cielo.q, self.luz_aviva.q)  # (con todas las luces pintadas)
        clave = (dia, *(None if n in sueltas else luz.q for n, luz in (("cielo", self.luz_cielo), ("aviva", self.luz_aviva))))
        for o in self.obj:
            if o["capas"] is None:
                continue
            if o["cache"] is None or o["cache"][0] not in (clave, entera):
                o["cache"] = (clave, self._pintar(o, coef_dia, *(None if n in sueltas else rgb for n, rgb in (("cielo", cielo_rgb), ("aviva", aviva_rgb)))))
            aparte = sueltas if o["cache"][0] == clave and clave != entera else {}
            if aparte and max(sum(np.asarray(rgb) * o["tope"][n] for n, rgb in aparte.items())) > 1:
                aparte = {}  # (una luz muy fuerte, que se pasaría de la silueta: pintada y recortada, como siempre)
                o["cache"] = (entera, self._pintar(o, coef_dia, cielo_rgb, aviva_rgb))
            s = cl.Sprite(o["x0"], o["y0"], o["cache"][1])
            s.bandas = self.bandas(o["nombre"])
            out.append(s)
            for n, rgb in aparte.items():
                if n not in o["canales"]:
                    o["canales"][n] = LuzSuelta.canales(np.asarray(o["capas"][n], F32) * (self._caida(o) if n == "aviva" else 1))
                out += sueltos(o, o["canales"][n], rgb, s.bandas)
            for n, luz in (("cielo", self.luz_cielo), ("aviva", self.luz_aviva)):
                if n in o["canales"] and not luz.suelta and not 0 <= t - luz.t < 60:
                    del o["canales"][n]  # (ya hace rato que no cambia)
            if fuego_op > 0.005:
                if o["fuego"] is None:
                    f = np.asarray(o["capas"]["fuego"], F32)
                    o["fuego"] = cl.en_8bits(cl.rgba(f, np.zeros(f.shape[:2], F32))) if float(f.max()) > 0.004 else False
                if o["fuego"] is not False:
                    sf = cl.Sprite(o["x0"], o["y0"], o["fuego"], opacidad=min(1.0, fuego_op))
                    sf.bandas = s.bandas
                    out.append(sf)
        return out


def sueltos(o, canales, rgb, bandas):
    """Los sprites de una luz suelta (LuzSuelta.canales) con su fuerza de ahora."""
    out = []
    for (arr, m), v in zip(canales, rgb):
        f = float(v) * m
        if f > 0.001:
            s = cl.Sprite(o["x0"], o["y0"], arr, opacidad=min(1.0, f))
            s.bandas = bandas
            out.append(s)
    return out


def fuego_frames(t, paso, brasas=False):
    """Lo que brilla la hoguera en los fotogramas en este momento (generate.iluminar): intensidad × vida."""
    fase = (t / g.BUCLE_S) % 1
    vida = 0.12 if brasas else g.vida_fuego(paso)
    return g.Escena.intensidad_fuego(fase) * (0.22 + 0.78 * vida)
