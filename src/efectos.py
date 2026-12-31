"""
Efectos de luz (fase E, paso E12) y la calidad gráfica que los elige.

  resplandor  el halo dorado y ancho alrededor del Sol bajo (la hora dorada de la referencia), en el cielo
  halos       el brillo que «se derrama» alrededor de las luces fuertes (bloom): la hoguera, el farol, la guirnalda y
              la Luna
  contraluz   con el Sol bajo detrás, el filo dorado de las copas de los árboles (y más filo en la hierba de las esquinas)
  destello    con el Sol bajo y a la vista, unos rayos suaves que salen del disco y el destello de la lente (reflejos
              tenues en la línea del Sol al centro de la pantalla)

Niveles (menú → Calidad gráfica, `[grafica] calidad` en ajustes.json; OUTER_CALIDAD=baja|media|alta|ultra para pruebas):
  baja   nada de esto (como hasta la fase E)
  media  resplandor y halos
  alta   y contraluz (por defecto)
  ultra  y destello
Cada efecto se puede apagar aparte (`[grafica] <efecto> = false`). Con batería, un nivel menos (`bajar_con_bateria`).

Todo son sprites que se suman a lo de debajo (alfa 0) y se rehacen solo cuando cambia lo que los mueve (el Sol se
mueve ~2 px por minuto): los grandes, a 1/8 de resolución (la capa los escala, como las nubes). Coste medido: ver
PROGRESS.md (E12).
"""

import math
import os

import numpy as np

import cielo as cl
from generate import F32, smoothstep, ss

NIVELES = ("baja", "media", "alta", "ultra")
EFECTOS = {"resplandor": 1, "halos": 1, "contraluz": 2, "destello": 3}  # efecto: nivel desde el que se ve
POR_DEFECTO = "alta"
NOMBRES = {"resplandor": ("Resplandor del Sol bajo", "el halo dorado de la hora dorada"),
           "halos": ("Halos de las luces", "hoguera, farol, guirnalda y Luna"),
           "contraluz": ("Contraluz", "el filo dorado de las copas con el Sol detrás"),
           "destello": ("Destello del Sol", "rayos y reflejos de lente con el Sol bajo")}
DORADO = np.array((1.0, 0.72, 0.38), F32)

_BAT = [None]  # ¿va con batería? Lo deja la capa, que lee /sys en otro hilo (b1: el controlador ACPI tarda a veces >100 ms)


def poner_bateria(b):
    """b: (porcentaje, enchufado) o None (mundo.bateria), leído por la capa cada 20 s."""
    _BAT[0] = b is not None and not b[1]


def _con_bateria():
    """True si va con batería (lo último que leyó la capa; si nadie lo ha leído aún —una prueba suelta—, se lee aquí una vez)."""
    if _BAT[0] is None:
        import mundo
        poner_bateria(mundo.bateria())
    return _BAT[0]


def nivel(cfg_g=None):
    """El nivel en uso (0…3): el elegido, uno menos con batería."""
    if cfg_g is None:
        import avisos
        cfg_g = avisos.config().get("grafica", {})
    elegido = os.environ.get("OUTER_CALIDAD") or str(cfg_g.get("calidad", POR_DEFECTO))
    n = NIVELES.index(elegido) if elegido in NIVELES else NIVELES.index(POR_DEFECTO)
    if "OUTER_CALIDAD" not in os.environ and cfg_g.get("bajar_con_bateria", True) and _con_bateria():
        n = max(0, n - 1)
    return n


def activos(cfg_g=None):
    """Los efectos encendidos ahora: por el nivel y por su interruptor."""
    if cfg_g is None:
        import avisos
        cfg_g = avisos.config().get("grafica", {})
    n = nivel(cfg_g)
    return {e for e, desde in EFECTOS.items() if n >= desde and cfg_g.get(e, True)}


def _gauss(x0, n, esc, centro, sigma):
    return np.exp(-(((np.arange(n, dtype=F32) + 0.5) * esc + x0 - centro) ** 2) / (2 * sigma**2))


class Efectos:
    ESC = 8  # los grandes, a 1/8

    def __init__(self, c):
        self.c = c
        k, E = c.k, self.ESC
        H, W = c.H, c.W
        v = np.asarray(c.visible_fondo).reshape(H, W, -1)[..., 0]  # (sin copia: el de la escena, en float16)
        hp, wp = -(-H // E) * E, -(-W // E) * E
        self.vis_b = cl.a_celdas(v, E, hp // E, wp // E, relleno=1.0)  # el cielo a la vista, a 1/8
        self.v_full = v
        self.cache = {}
        self.k = k

    # ─── útiles ───
    def _brillo(self, nombre, x, y, sigma, amp, color, tapar=True, esc=None):
        """Un brillo gaussiano grande a baja resolución (sprite escalado): el mismo array (la misma textura) mientras no
        se mueva ni cambie de color; la fuerza, con la opacidad."""
        c, E = self.c, esc or self.ESC
        if amp <= 1e-4:
            return None
        clave = (round(x / E), round(y / E), round(sigma, 0), tuple(round(float(v), 2) for v in color), tapar, E)
        hit = self.cache.get(nombre)
        if hit is not None and hit[0] == clave:
            return None if hit[1] is None else cl.Sprite(hit[1].x, hit[1].y, hit[1].arr, E, min(1.0, float(amp)))
        r = 3.2 * sigma
        x0, x1 = max(0, int((x - r) // E) * E), min(c.W, int(x + r))
        y0, y1 = max(0, int((y - r) // E) * E), min(c.H, int(y + r))
        if x0 >= x1 or y0 >= y1:
            self.cache[nombre] = (clave, None)
            return None
        nx, ny = -(-(x1 - x0) // E), -(-(y1 - y0) // E)
        v = np.outer(_gauss(y0, ny, E, y, sigma), _gauss(x0, nx, E, x, sigma))
        if tapar:
            if E == self.ESC:
                vb = self.vis_b[y0 // E : y0 // E + ny, x0 // E : x0 // E + nx]
            else:
                vb = self.v_full[y0 : y0 + ny * E : E, x0 : x0 + nx * E : E]
            vv = np.ones((ny, nx), F32)
            vv[: vb.shape[0], : vb.shape[1]] = vb
            v = v * vv
        spr = cl.Sprite(x0, y0, cl.en_8bits(cl.rgba(v[..., None] * np.asarray(color, F32), np.zeros_like(v))), escala=E)
        self.cache[nombre] = (clave, spr)
        return cl.Sprite(x0, y0, spr.arr, E, min(1.0, float(amp)))

    def sol_visible(self, x, y):
        """Cuánto se ve del Sol (0…1): el cielo a la vista alrededor de su centro."""
        c, k = self.c, self.k
        xi, yi = int(x), int(y)
        r = int(6 * k)
        ya, yb, xa, xb = max(0, yi - r), min(c.H, yi + r + 1), max(0, xi - r), min(c.W, xi + r + 1)
        if ya >= yb or xa >= xb:
            return 0.0
        return float(self.v_full[ya:yb, xa:xb].mean())

    # ─── el Sol: resplandor (en el cielo) y destello (delante de todo) ───
    def sol(self, h_s, az_s, col_sol, cubierto, eclipse, cuales):
        """(velo, delante): lo del Sol para el cielo y lo que va delante."""
        import cielofisico as cf
        import mundo
        if h_s < -6 or not ({"resplandor", "destello"} & cuales):
            return [], []
        c, k = self.c, self.k
        x, y_b = mundo.a_pantalla(c, h_s + cf.ALT_PUESTA, az_s)
        y = y_b + 16 * k
        bajo = (1 - ss(1, 14, h_s)) * ss(-6, -0.5, h_s)  # sigue un poco tras ponerse: el cielo aún brilla
        nube = (1 - 0.8 * cubierto) * (1 - eclipse)
        col = np.asarray(col_sol, F32)
        col = col / max(1e-3, float(col.max()))
        velo, delante = [], []
        if "resplandor" in cuales and bajo * nube > 0.01:
            dor = col * 0.5 + DORADO * 0.5
            a = bajo * nube
            velo = cl.limpiar([self._brillo("res_ancho", x, y, 480 * k, 0.2 * a, dor),
                               self._brillo("res_medio", x, y, 160 * k, 0.24 * a, dor * np.array((1, 0.92, 0.8), F32))])
        if "destello" in cuales and -0.5 < h_s < 14:
            vis = self.sol_visible(x, y)
            f = vis * (1 - ss(6, 14, h_s)) * nube * (1 - cubierto)
            if f > 0.03:
                delante = self._destello(x, y, f, col)
        return velo, delante

    def _rayos(self):
        """Los rayos que salen del disco: una textura fija (se colorea y se apaga con la opacidad)."""
        if "rayos" in self.cache:
            return self.cache["rayos"]
        k, E = self.k, 2
        R = int(320 * k)
        n = 2 * R // E
        yy, xx = (np.mgrid[0:n, 0:n].astype(F32) + 0.5) * E - R
        r = np.hypot(xx, yy) + 1e-3
        th = np.arctan2(yy, xx)
        rng = np.random.default_rng(2211 + 12)
        rayos = np.zeros_like(r)
        for _ in range(14):
            a0, ancho, largo = rng.uniform(0, math.tau), rng.uniform(0.012, 0.035), rng.uniform(0.45, 1.0)
            d = np.angle(np.exp(1j * (th - a0)))
            rayos += np.exp(-(d / ancho) ** 2) * np.exp(-r / (largo * R * 0.42))
        rayos += 0.6 * np.exp(-(np.abs(np.sin(th)) / 0.006) ** 2) * np.exp(-r / (0.55 * R))  # la raya horizontal
        rayos *= smoothstep(10 * k, 40 * k, r)  # (el disco ya brilla)
        rayos *= np.where(yy > 0, 0.25, 1.0).astype(F32)  # hacia abajo, sobre la tierra, apenas
        self.cache["rayos"] = (rayos.astype(F32), R, E)
        return self.cache["rayos"]

    def _destello(self, x, y, f, col):
        c, k = self.c, self.k
        out = []
        rayos, R, E = self._rayos()
        clave = tuple(np.round(col, 2))
        if self.cache.get("rayos_col", (None,))[0] != clave:
            v = rayos * F32(0.5)
            self.cache["rayos_col"] = (clave, cl.en_8bits(cl.rgba(v[..., None] * (col * 0.6 + DORADO * 0.4), np.zeros_like(v))))
        out.append(cl.Sprite(x - R, y - R, self.cache["rayos_col"][1], E, min(1.0, 0.32 * f)))
        # los reflejos de la lente: discos tenues en la recta del Sol al centro de la pantalla (y más allá)
        cx, cy = c.en_x(0.5), c.en_y(0.5)
        for i, (t_, rad, amp, tinte) in enumerate(((0.45, 22, 0.035, (1.0, 0.8, 0.5)), (0.8, 46, 0.022, (0.6, 0.9, 0.7)),
                                                   (1.25, 14, 0.05, (0.7, 0.75, 1.0)), (1.6, 80, 0.016, (1.0, 0.6, 0.45)))):
            gx, gy = x + (cx - x) * t_ * 2, y + (cy - y) * t_ * 2
            s = self._fantasma(i, rad * k, tinte)
            if s is not None:
                arr, n = s
                out.append(cl.Sprite(gx - n / 2, gy - n / 2, arr, 1, min(1.0, amp * f / 0.05)))
        return out

    def _fantasma(self, i, rad, tinte):
        clave = ("fantasma", i)
        if clave not in self.cache:
            n = int(2 * rad + 8)
            yy, xx = np.mgrid[0:n, 0:n].astype(F32) + 0.5 - n / 2
            r = np.hypot(xx, yy)
            v = smoothstep(rad + 1.5, rad - 1.5, r) * (0.55 + 0.45 * (r / rad) ** 3) * 0.05  # disco con el borde más claro
            v = v.astype(F32)
            self.cache[clave] = (cl.en_8bits(cl.rgba(v[..., None] * np.asarray(tinte, F32), np.zeros_like(v))), n)
        return self.cache[clave]

    # ─── halos de las luces (bloom) ───
    def halos(self, fuego, luces_escena, luna, noche):
        """fuego: 0…1 (la hoguera, ya con su parpadeo y el día); luces_escena: mundo.luces_escena(); luna: (x, y, R,
        brillo) o None; noche: 0…1."""
        c, k = self.c, self.k
        out = []
        if fuego > 0.01:
            fx, fy = float(c.fx), float(c.fy) - 14 * k
            out.append(self._brillo("hoguera", fx, fy, 75 * k, 0.16 * round(fuego, 2), (1.0, 0.52, 0.22), tapar=False, esc=4))
            out.append(self._brillo("hoguera_c", fx, fy, 24 * k, 0.2 * round(fuego, 2), (1.0, 0.66, 0.34), tapar=False, esc=2))
        if luces_escena is not None:
            _, bomb, farol, f = luces_escena
            f = round(float(f), 2)
            if farol is not None and f > 0.01:
                out.append(self._brillo("farol", farol[0], farol[1], 28 * k, 0.16 * f, (1.0, 0.7, 0.38), tapar=False, esc=2))
            if bomb and f > 0.01:
                out.append(self._guirnalda(bomb, f))
        if luna is not None and noche > 0.05:
            x, y, R, b = luna
            out.append(self._brillo("luna", x, y, 7 * R, 0.035 * round(b * noche, 2), (0.85, 0.88, 1.0), tapar=True))
        return cl.limpiar(out)

    # ─── el brillo de los eventos (J2) ───
    def bloom(self, brillos):
        """Lo que deslumbra de los eventos (cielo.Evento.brillos) se derrama alrededor, por delante de todo: un brillo
        ancho, de su color, si su foco está a la vista (detrás de la loma o la montaña, no). Una sola textura pequeña
        por color: se coloca, se escala y se apaga con el sprite (barato aunque se mueva)."""
        out = []
        for x, y, s, a, col in brillos:
            a *= self._foco(x, y) if a > 0.003 else 0.0
            if a <= 0.003:
                continue
            clave = ("bloom", tuple(round(float(v) * 10) / 10 for v in col))
            arr = self.cache.pop(clave, None)
            if arr is None:
                r = np.hypot(*np.mgrid[-31.5:32, -31.5:32].astype(F32)) / F32(10)  # (en σ; el sprite, 6,4 σ)
                v = 0.6 * np.exp(-r * r / 2) + 0.4 * np.exp(-r / 0.9)  # centro vivo y faldas largas
                v = (v * (1 - smoothstep(2.2, 3.15, r))).astype(F32)
                arr = cl.en_8bits(cl.rgba(v[..., None] * np.asarray(clave[1], F32), np.zeros_like(v)))
                viejas = [c_ for c_ in self.cache if isinstance(c_, tuple) and c_[0] == "bloom"]
                if len(viejas) >= 24:
                    self.cache.pop(viejas[0])
            self.cache[clave] = arr
            out.append(cl.Sprite(x - 3.2 * s, y - 3.2 * s, arr, 6.4 * s / 64, min(1.0, float(a))))
        return out

    def _foco(self, x, y):
        """¿Se ve el foco de un brillo? (0…1; fuera de la pantalla, por el borde más cercano)."""
        c, r = self.c, max(2, int(4 * self.k))
        xi, yi = int(min(max(x, r), c.W - r - 1)), int(min(max(y, r), c.H - r - 1))
        if abs(xi - x) > 120 * self.k or yi - y > 120 * self.k or y >= c.H:
            return 0.0
        return float(np.asarray(self.v_full[yi - r : yi + r + 1, xi - r : xi + r + 1], F32).mean())

    def filo_destello(self, vivos, brillos):
        """(J2) Un destello bajo, detrás de los árboles y de la valla: el borde encendido un instante, hacia su lado.
        brillos: los que ya pasan por las nubes. Las máscaras, una vez por árbol y dirección (de 8; dos, mezcladas)."""
        c, k, out = self.c, self.k, []
        for x, y, s, a, col in brillos:
            if a < 0.05 or s < 40 * k or not 0 <= x < c.W:
                continue
            alto = float(c.perfil[int(x)]) - y  # cuánto por encima del horizonte
            bajo = math.exp(-((max(0.0, alto) / (230 * k)) ** 2)) * self._foco(x, y)
            if bajo < 0.05:
                continue
            spr = self._filo_fijo(x, col)
            if spr is not None:
                spr.opacidad = min(1.0, 2.4 * a * bajo)
                out.append(spr)
            for o in vivos.obj if vivos else ():
                if o["capas"] is None or o["hamaca"]:
                    continue
                xt, yt = o["x0"] + o["w"] / 2, o["y0"] + o["h"] / 2
                i = 1.7 * a * math.exp(-((xt - x) ** 2 + (yt - y) ** 2) / (330 * k) ** 2)
                if i < 0.03:
                    continue
                d = math.atan2(y - yt, x - xt) / (math.tau / 8)
                b0 = math.floor(d)
                for b, p in ((b0, 1 - (d - b0)), (b0 + 1, d - b0)):
                    if p * i < 0.02:
                        continue
                    m = self._filo(o, (b * 2) % 16)
                    clave = ("filo_d", o["nombre"], b % 8, tuple(round(float(v), 1) for v in col))
                    if clave not in self.cache:
                        v = m.astype(F32)
                        self.cache[clave] = cl.en_8bits(cl.rgba(v[..., None] * np.asarray(clave[3], F32), np.zeros_like(v)))
                    sp = cl.Sprite(o["x0"], o["y0"], self.cache[clave], opacidad=min(1.0, p * i))
                    sp.bandas = vivos.bandas(o["nombre"])
                    out.append(sp)
        self._podar()
        return out

    def _podar(self):
        viejas = [c_ for c_ in self.cache if isinstance(c_, tuple) and c_[0] in ("filo_d", "filo_f")]
        for c_ in viejas[:-16]:  # (los últimos 16 dibujos: los que usa un destello)
            del self.cache[c_]

    def _filo_fijo(self, x, col):
        """El filo de lo quieto (la valla, la cresta de la montaña, lo del campamento) alrededor de la columna x."""
        c, k = self.c, self.k
        ancho = int(330 * k)
        xq = int(round(x / (40 * k)) * 40 * k)  # (en pasos: no una textura nueva por fotograma)
        clave = ("filo_f", xq, tuple(round(float(v), 1) for v in col))
        spr = self.cache.pop(clave, None)
        if spr is None:
            xa, xb = max(0, xq - ancho), min(c.W, xq + ancho)
            if xb - xa < 8:
                return None
            suelo = np.asarray(c.cupula[xa:xb], F32)
            ya, yb = max(0, int(suelo.min() - 150 * k)), min(c.H, int(suelo.max() + 6 * k))
            v = np.asarray(self.v_full[ya:yb, xa:xb], F32)
            cerca = np.zeros_like(v)
            for d, p in ((1, 0.5), (2, 0.3), (3, 0.2)):  # cuánto cielo tiene pegado (arriba y a los lados)
                n = max(1, int(round(d * k)))
                for eje, paso in ((0, n), (1, n), (1, -n)):
                    cerca += F32(p / 3) * np.clip(np.roll(v, paso, eje) - v, 0, 1)
            cerca[:3], cerca[:, :3], cerca[:, -3:] = 0, 0, 0
            xs, ys = np.arange(xa, xb, dtype=F32), np.arange(ya, yb, dtype=F32)[:, None]
            m = cerca * np.exp(-(((xs - xq) / (0.45 * ancho)) ** 2))[None, :]
            m *= np.clip((suelo[None, :] + 4 * k - ys) / (4 * k), 0, 1)  # (por debajo de la cresta, no)
            spr = cl.Sprite(xa, ya, cl.en_8bits(cl.rgba(m[..., None] * np.asarray(clave[2], F32), np.zeros_like(m))))
        self.cache[clave] = spr
        return cl.Sprite(spr.x, spr.y, spr.arr)

    def _guirnalda(self, bomb, f):
        c, k, E = self.c, self.k, 2
        clave = (len(bomb), round(bomb[0][0], 1), f)
        hit = self.cache.get("guirnalda")
        if hit is not None and hit[0] == clave:
            return hit[1]
        xs, ys = np.array([b[0] for b in bomb], F32), np.array([b[1] for b in bomb], F32)
        s = 9 * k
        x0, x1 = max(0, int(xs.min() - 3 * s) // E * E), min(c.W, int(xs.max() + 3 * s))
        y0, y1 = max(0, int(ys.min() - 3 * s) // E * E), min(c.H, int(ys.max() + 3 * s))
        nx, ny = -(-(x1 - x0) // E), -(-(y1 - y0) // E)
        v = np.zeros((ny, nx), F32)
        gx = (np.arange(nx, dtype=F32) + 0.5) * E + x0
        gy = (np.arange(ny, dtype=F32) + 0.5) * E + y0
        for bx, by in zip(xs, ys):  # (una vez: solo al encenderse o apagarse)
            ia, ib = np.searchsorted(gx, bx - 3 * s), np.searchsorted(gx, bx + 3 * s)
            ja, jb = np.searchsorted(gy, by - 3 * s), np.searchsorted(gy, by + 3 * s)
            v[ja:jb, ia:ib] += np.outer(np.exp(-((gy[ja:jb] - by) ** 2) / (2 * s * s)), np.exp(-((gx[ia:ib] - bx) ** 2) / (2 * s * s)))
        v = np.minimum(v, 2.5) * F32(0.06 * f)
        spr = cl.Sprite(x0, y0, cl.en_8bits(cl.rgba(v[..., None] * np.array((1.0, 0.78, 0.45), F32), np.zeros_like(v))), escala=E)
        self.cache["guirnalda"] = (clave, spr)
        return spr

    # ─── contraluz de los árboles ───
    def contraluz(self, vivos, sol, cubierto):
        """El filo dorado de las copas con el Sol bajo detrás. sol: LuzDia.sol (h, az, color·fuerza, lado)."""
        import cielofisico as cf
        import mundo
        if not vivos or sol is None:
            return []
        h_s, az_s, col, _ = sol
        bajo = (1 - ss(3, 16, h_s)) * ss(-1.5, 0.5, h_s) * (1 - 0.85 * cubierto)
        if bajo < 0.02:
            return []
        c, k = self.c, self.k
        xs, ys = mundo.a_pantalla(c, h_s + cf.ALT_PUESTA, az_s)
        vis = 0.25 + 0.75 * self.sol_visible(xs, ys + 16 * k)  # tras la montaña: el cielo de alrededor aún brilla
        col = np.asarray(col, F32)
        fuerza = min(1.0, 2.5 * float(col.max()))
        col = (col / max(1e-3, float(col.max())) * 0.3 + DORADO * 0.7) * F32(fuerza)
        out = []
        for o in vivos.obj:
            if o["capas"] is None or o["hamaca"]:
                continue
            xt, yt = o["x0"] + o["w"] / 2, o["y0"] + o["h"] / 2
            frente = math.exp(-(((xt - xs) / (0.24 * c.Wr)) ** 2))
            i = bajo * vis * frente
            if i < 0.02:
                continue
            ang = math.atan2(ys - yt, xs - xt)
            b = int(round(ang / (math.tau / 16))) % 16
            m = self._filo(o, b)
            clave = (b, tuple(round(float(v) * i / 0.01) for v in col))
            if o.get("filo") is None or o["filo"][0] != clave:
                v = m.astype(F32)
                o["filo"] = (clave, cl.en_8bits(cl.rgba(v[..., None] * (col * F32(2.0 * i)), np.zeros_like(v))))
            s = cl.Sprite(o["x0"], o["y0"], o["filo"][1])
            s.bandas = vivos.bandas(o["nombre"])
            out.append(s)
        return out

    def _filo(self, o, b):
        """La máscara del filo de un vivo con la luz desde la dirección b (de 16): lo que tiene cielo hacia el Sol, y lo
        fino de la copa (las hojas sueltas dejan pasar la luz)."""
        import filtros
        clave = ("filo", o["nombre"], b)
        if clave in self.cache:
            return self.cache[clave]
        k = self.k
        a = np.asarray(o["capas"]["base"], F32)[..., 3]
        ang = b * math.tau / 16
        dx, dy = math.cos(ang), math.sin(ang)
        borde = np.zeros_like(a)
        for d, p in ((1.2, 0.5), (2.5, 0.35), (4.0, 0.15)):  # el filo: lo que tiene cielo hacia el Sol, fino
            borde += p * np.clip(a - filtros.shift(a, (-dy * d * k, -dx * d * k)), 0, 1)
        fino = a * (1 - filtros.gaussian_filter(a, 2 * k)) ** 2
        m = np.clip(1.6 * borde + 0.12 * fino, 0, 1) * a
        m = filtros.gaussian_filter(m, 0.5 * k).astype(np.float16)
        self.cache[clave] = m
        return m
