"""
Eventos con física real (bloque 3). Sustituyen a los de cielo.py en el registro (cl.EVENTOS) al importarse.

- Cometa: núcleo brillante, coma difusa algo verdosa, cola de iones recta, estrecha, azul y con estrías, y cola de
  polvo ancha, curvada (se queda atrás del movimiento) y blanco amarillenta; las dos en contra del «sol» de la escena
  (la estrella del ciclo). Cruza en varios minutos y se ve claramente sin dominar.
- Lluvia de estrellas: arranca enseguida; meteoros desde un radiante común (cortos cerca de él, largos lejos), brillos
  variados (alguno muy brillante, un bólido), y un ritmo que sube y baja.
- Aurora: cortinas que suben muy alto, con pliegues que se mueven y rayos verticales; verde (oxígeno, 557,7 nm) en
  medio, rojo (oxígeno, 630 nm) arriba y un borde inferior rosa violáceo (nitrógeno). De un arco tranquilo a una
  tormenta con corona (rayos que convergen arriba). Su luz llega al suelo.
- Protuberancia: bucle de plasma rojizo (H-alfa) anclado en dos puntos del borde de la estrella, hecho de hilos que
  siguen el campo magnético, con nudos que bajan por las patas; cambia despacio y a veces erupciona y se suelta.
- Llamarada: abrillantamiento repentino junto a una mancha, en dos cintas, que se apaga en segundos y deja una arcada
  de bucles brillantes sobre la zona.
- Eyección de masa coronal: burbuja tenue de tres partes (frente brillante, cavidad oscura, núcleo brillante) que se
  expande y se aleja durante minutos; después, la aurora (como antes).
"""

import math

import numpy as np

import cielo as cl
import generate as g
import hilos
from generate import F32, TAU, Ruido, smoothstep, ss


# ─────────────────────────── cometa ───────────────────────────


class Cometa(cl.Evento):
    nombre = "cometa"
    fps = 6
    aire = 0.65
    nocturno = 1.0

    def __init__(self, c, rng, t0):
        super().__init__(c, rng, t0)
        k = c.k
        self.dur = rng.uniform(*self.dura)
        self.A = c.punto_de_cielo(rng, y_max=0.42, margen=160)
        ang = rng.uniform(0, TAU)
        recorrido = rng.uniform(180, 380) * k  # despacio: unos cientos de píxeles en varios minutos
        self.B = (self.A[0] + math.cos(ang) * recorrido, self.A[1] + math.sin(ang) * recorrido * 0.6)
        self.brillo = rng.uniform(0.75, 1.0)
        self.L_ion, self.L_pol = rng.uniform(320, 480) * k, rng.uniform(170, 280) * k
        self.curva = rng.uniform(0.55, 0.9)
        self.R = Ruido(int(rng.integers(100, 10000)))
        self.cache = None
        self._aparte = hilos.Aparte("cometa")

    def describir(self):
        return f"cometa ({self.dur / 60:.0f} min)"

    def sprites(self, t):
        e = t - self.t0
        if not 0 <= e <= self.dur:
            return []
        c, k = self.c, self.c.k
        p = e / self.dur
        x, y = self.A[0] + (self.B[0] - self.A[0]) * p, self.A[1] + (self.B[1] - self.A[1]) * p
        f = ss(0, 8, e) * (1 - ss(self.dur - 40, self.dur, e)) * self.brillo
        # se mueve muy despacio: el campo se rehace cada 1,5 s, en otro hilo, y entre medias se desliza; a fuerza 1: lo que
        # brilla (f) va en la opacidad
        hecho = self._aparte.tomar()
        if hecho is not None:
            self.cache = hecho[0]
        if self.cache is None or not 0 <= e - self.cache[0] < 1.5:
            self._aparte.pedir(lambda: (e, x, y, self._campo(t, x, y)))
            hecho = self._aparte.tomar()
            if hecho is not None:
                self.cache = hecho[0]
        if self.cache is None:
            return []
        _, x_c, y_c, spr0 = self.cache
        return [cl.Sprite(s_.x + x - x_c, s_.y + y - y_c, s_.arr, s_.escala, f) for s_ in spr0]

    def _campo(self, t, x, y):
        """Las colas, la coma y el núcleo con la cabeza en (x, y)."""
        c, k = self.c, self.c.k
        ax, ay = x - c.sx, y - c.sy  # en contra del «sol» (la estrella del ciclo)
        n = math.hypot(ax, ay) + 1e-6
        ax, ay = ax / n, ay / n
        vx, vy = self.B[0] - self.A[0], self.B[1] - self.A[1]
        nv = math.hypot(vx, vy) + 1e-6
        vx, vy = vx / nv, vy / nv
        lado = -1 if (vx * -ay + vy * ax) > 0 else 1  # el polvo se queda atrás del movimiento
        q = 2
        caja = max(self.L_ion, self.L_pol) + 30 * k
        x0, y0 = int(x - caja), int(y - caja)
        w = h = int(2 * caja / q) + 1
        yy, xx = np.mgrid[0:h, 0:w].astype(F32)
        X, Y = x0 + xx * q + q / 2 - x, y0 + yy * q + q / 2 - y
        u = X * ax + Y * ay  # a lo largo de la cola (en contra del sol)
        v = -X * ay + Y * ax  # de lado
        tt = (t % 600) * 0.15
        # cola de iones: recta, estrecha, azul, con estrías que se mueven
        w_i = 1.6 * k + 0.035 * np.clip(u, 0, None)
        estrias = 0.65 + 0.35 * np.cos(v / (2.5 * k) + 0.4 * self.R.fbm(u / (60 * k) - tt, v / (8 * k), 2) * 6)
        ion = np.exp(-(v / w_i) ** 2) * np.exp(-np.clip(u, 0, None) / (self.L_ion * 0.45)) * smoothstep(0, 6 * k, u) * estrias
        # cola de polvo: curvada hacia atrás del movimiento, ancha, blanco amarillenta
        vc = v - lado * self.curva * (np.clip(u, 0, None) ** 2) / (self.L_pol * 1.6)
        w_d = 3 * k + 0.2 * np.clip(u, 0, None)
        polvo = np.exp(-(vc / w_d) ** 2) * np.exp(-np.clip(u, 0, None) / (self.L_pol * 0.5)) * smoothstep(-4 * k, 10 * k, u)
        r = np.hypot(X, Y)
        coma = np.exp(-(r / (7 * k)) ** 2) * 0.55 + np.exp(-(r / (20 * k)) ** 2) * 0.12
        rgb = (ion[..., None] * np.array((0.42, 0.62, 1.0), F32) * 0.2 + polvo[..., None] * np.array((1.0, 0.93, 0.78), F32) * 0.18
               + coma[..., None] * np.array((0.8, 1.0, 0.86), F32) * 0.55)
        vis = cl.visible_en(c, np.clip((y0 + yy * q).astype(int), 0, c.H - 1), np.clip((x0 + xx * q).astype(int), 0, c.W - 1))
        rgb = rgb * vis[..., None]
        out = [cl.Sprite(x0, y0, cl.en_8bits(cl.rgba(rgb.astype(F32), np.zeros((h, w), F32))), escala=q)]
        # el núcleo (sin pasar por punto(), cuya memoria es del hilo que dibuja)
        n_ = int(3.5 * 0.9 * k) + 3
        xn, yn = int(x) - n_, int(y) - n_
        nuc = np.zeros((2 * n_ + 1, 2 * n_ + 1, 3), F32)
        g.gauss(nuc, x - xn, y - yn, 0.9 * k, 0.9, (1.0, 1.0, 0.97))
        ys, xs = np.mgrid[yn : yn + 2 * n_ + 1, xn : xn + 2 * n_ + 1]
        nuc *= (cl.visible_en(c, np.clip(ys, 0, c.H - 1), np.clip(xs, 0, c.W - 1)) * ((ys >= 0) & (ys < c.H) & (xs >= 0) & (xs < c.W)))[..., None]
        return out + [cl.Sprite(xn, yn, cl.rgba(nuc.astype(F32), np.zeros(nuc.shape[:2], F32)))]


# ─────────────────────────── lluvia de estrellas ───────────────────────────


class Lluvia(cl.Evento):
    nombre = "lluvia"
    fps = 30
    aire = 0.65
    nocturno = 1.0

    def __init__(self, c, rng, t0):
        super().__init__(c, rng, t0)
        k = c.k
        self.dur = rng.uniform(*self.dura)
        self.radiante = c.punto_de_cielo(rng, y_max=0.35, margen=200)
        self.real = cl.lluvia_real(t0)
        if self.real:
            self.radiante = (c.en_x(self.real["radiante"][0]) + rng.normal(0, 30) * k,
                             c.en_y(self.real["radiante"][1]) + rng.normal(0, 20) * k)
        # ritmo: sube y baja (dos o tres oleadas) y empieza ya
        fases = rng.uniform(0, TAU, 3)
        periodos = rng.uniform(25, 70, 3)
        t_ = 0.2
        self.fugaces = []
        while t_ < self.dur - 2:
            ritmo = 0.25 + 0.75 * np.clip(0.5 + 0.5 * np.mean([math.sin(TAU * t_ / pe + fa) for pe, fa in zip(periodos, fases)]) * 1.4, 0, 1)
            tasa = 1.3 * ritmo * (1 - ss(self.dur - 25, self.dur, t_))  # meteoros por segundo
            ang = rng.uniform(0, TAU)
            r0 = rng.uniform(15, 330) * k
            P = (self.radiante[0] + math.cos(ang) * r0, self.radiante[1] + math.sin(ang) * r0)
            if 0 < P[0] < c.W and 0 < P[1] < float(c.perfil.min()) - 100 * c.k:  # por encima de las lomas (fase D)
                brillo = float(np.clip(rng.lognormal(-1.2, 0.55), 0.12, 1.0))  # muchos débiles, pocos brillantes
                bolido = rng.random() < 0.015
                fz = cl.Fugaz(c, rng, t0 + t_, punto_=P, angulo=ang, lenta=bolido or rng.random() < 0.15,
                              corta=not bolido, brillo=1.0 if bolido else brillo)
                fz.largo *= 0.35 + 0.65 * min(1.0, r0 / (220 * k))  # perspectiva: cortos cerca del radiante
                if bolido:
                    fz.largo *= 1.8
                    fz.ancho *= 1.6
                    fz.modo = "explota"
                    fz.dur = fz.vuelo + fz.persiste * 3 + 0.7
                self.fugaces.append(fz)
            t_ += rng.exponential(1 / max(0.05, tasa))

    def describir(self):
        return f"lluvia de estrellas ({len(self.fugaces)})" + (f": {self.real['nombre']}" if self.real else "")

    def sprites(self, t):
        out = []
        for f in self.fugaces:
            if f.t0 <= t <= f.fin():
                out += f.sprites(t)
        return out


# ─────────────────────────── aurora ───────────────────────────


HH0, HH1, N_CORTINA = -0.02, 1.02, 16384  # la altura dentro de una cortina (0: el borde de abajo; 1: arriba), en pasos
_CORTINA = [None]


def _cortina():
    """El color de una cortina según la altura (N_CORTINA pasos): el verde del oxígeno, el rojo de arriba y el borde rosa."""
    if _CORTINA[0] is None:
        hh = np.linspace(HH0, HH1, N_CORTINA, dtype=F32)
        dentro = smoothstep(-0.015, 0.02, hh) * (1 - smoothstep(0.55, 1.0, hh))
        verde = np.exp(-((hh - 0.12) / 0.16) ** 2) + 0.25 * np.exp(-hh / 0.35)
        rojo = smoothstep(0.3, 0.6, hh) * (1 - smoothstep(0.75, 1.0, hh))
        pie = np.exp(-((hh + 0.005) / 0.025) ** 2)  # el borde de abajo: nitrógeno, rosa violáceo
        col = (verde[:, None] * np.array((0.2, 1.0, 0.45), F32) * 0.22 + rojo[:, None] * np.array((1.0, 0.18, 0.25), F32) * 0.09
               + pie[:, None] * np.array((0.95, 0.35, 0.75), F32) * 0.18) * dentro[:, None]
        col[0] = col[-1] = 0  # (lo de fuera cae en los extremos)
        _CORTINA[0] = col.astype(F32)
    return _CORTINA[0]


class Aurora(cl.Evento):
    nombre = "aurora"
    fps = 6
    nocturno = 1.0

    def __init__(self, c, rng, t0):
        super().__init__(c, rng, t0)
        k = c.k
        self.dur = rng.uniform(*self.dura)
        self.rng = rng
        self.q = 4
        q = self.q
        self.ys0 = 0
        self.hq, self.wq = c.H // q, c.W // q
        self.xs = (np.arange(self.wq, dtype=F32) + 0.5) * q
        self.ys = (np.arange(self.hq, dtype=F32) + 0.5) * q
        self.horiz = np.asarray(c.perfil, F32)[np.clip(self.xs.astype(int), 0, c.W - 1)]
        self.vis = cl.visible_en(c, *np.ix_(np.clip(self.ys.astype(int), 0, c.H - 1), np.clip(self.xs.astype(int), 0, c.W - 1)))
        # tormenta (rayos, corona, deprisa) o arco tranquilo, y cuántas cortinas
        self.tormenta = rng.random() < 0.45
        n = int(rng.integers(2, 4)) if self.tormenta else 1
        self.cortinas = []
        for i in range(n):
            self.cortinas.append(dict(
                base=rng.uniform(40, 160) * k + i * 70 * k,  # altura del borde de abajo sobre el horizonte
                alto=rng.uniform(260, 520) * k * (1.3 if self.tormenta else 0.8),  # hasta dónde suben
                f_pl=[rng.uniform(0.6, 1.8) / (300 * k) for _ in range(3)], a_pl=[rng.uniform(15, 55) * k for _ in range(3)],
                v_pl=[rng.uniform(-0.25, 0.25) * (3 if self.tormenta else 1) for _ in range(3)],
                fa=rng.uniform(0, TAU, 3), x0=rng.uniform(-0.1, 0.4), x1=rng.uniform(0.6, 1.1), peso=rng.uniform(0.6, 1.0)))
        # rayos: una textura en x que se desliza (barata: sin ruido 2D por fotograma)
        self.rayos = np.clip(0.55 + 0.6 * Ruido(int(rng.integers(100, 10000))).fbm(
            np.arange(4096, dtype=F32) / 9.0, np.zeros(4096, F32), 3, px=455), 0, 1.3).astype(F32)
        self.pulsos = [(rng.uniform(0, self.dur), rng.uniform(15, 45), rng.uniform(0.3, 0.8)) for _ in range(int(rng.integers(2, 5)))]
        self.cx = rng.uniform(0.35, 0.65) * c.W  # dónde convergen los rayos de la corona

    def describir(self):
        return f"aurora ({'tormenta' if self.tormenta else 'arco tranquilo'}, {self.dur / 60:.0f} min)"

    def nivel(self, e):
        base = ss(0, 5, e) * (1 - ss(self.dur - 50, self.dur, e))
        sub = sum(a * math.exp(-((e - t0) / d) ** 2) for t0, d, a in self.pulsos)  # subtormentas
        return base * (0.55 + 0.45 * min(1.0, sub + (0.5 if self.tormenta else 0.2)))

    def sprites(self, t):
        e = t - self.t0
        if not 0 <= e <= self.dur:
            return []
        c, k = self.c, self.c.k
        f = self.nivel(e)
        if f <= 0:
            return []
        xs, ys = self.xs, self.ys
        vel = 6.0 if self.tormenta else 2.0
        # cada cortina, solo en las columnas donde está y entre su borde de abajo y lo alto de sus rayos (d5)
        trozos = []
        for cz in self.cortinas:
            zona = self._zona(cz)
            i0, i1 = cz["cols"]
            if i0 >= i1:
                continue
            X = xs[i0:i1]
            pl = sum(a * np.sin(X * fr + v * e + fa) for fr, a, v, fa in zip(cz["f_pl"], cz["a_pl"], cz["v_pl"], cz["fa"]))
            borde = self.horiz[i0:i1] - cz["base"] - pl  # el borde de abajo, con sus pliegues
            j0, j1 = np.searchsorted(ys, [float(borde.min()) - cz["alto"], float(borde.max()) + 0.015 * cz["alto"]])
            if j0 >= j1:
                continue
            idx = ((X / 2.2 + e * vel * (1 + 0.3 * cz["peso"])) % 4096).astype(int) % 4096  # (otra vez: en float32 el resto puede redondear a 4096)
            peso = zona * self.rayos[idx] * F32(cz["peso"])  # rayos verticales
            hh = (borde[None, :] - ys[j0:j1, None]) / F32(cz["alto"])  # 0 en el borde, 1 arriba del todo
            trozos.append((j0, j1, i0, i1, hh, peso))
        if self.tormenta and e > 20:  # corona: rayos que convergen hacia arriba, en lo alto del cielo
            ang, alto, (j0c, j1c, i0c, i1c) = self._corona()
        else:
            alto = None
        if not trozos and alto is None:
            return []
        cajas = [t_[:4] for t_ in trozos] + ([(j0c, j1c, i0c, i1c)] if alto is not None else [])
        ja, ia = min(b_[0] for b_ in cajas) // 4 * 4, min(b_[2] for b_ in cajas) // 4 * 4  # (múltiplo de 4: el mismo tramado)
        jb, ib = max(b_[1] for b_ in cajas), max(b_[3] for b_ in cajas)
        out = np.zeros((jb - ja, ib - ia, 4), F32)
        rgb = out[..., :3]
        for j0, j1, i0, i1, hh, peso in trozos:
            col = _cortina()[np.clip((hh - F32(HH0)) * F32(N_CORTINA / (HH1 - HH0)), 0, N_CORTINA - 1).astype(np.int32)]
            rgb[j0 - ja : j1 - ja, i0 - ia : i1 - ia] += col * peso[None, :, None]
        if alto is not None:
            ray = self.rayos[((ang + e * 30) % 4096).astype(int) % 4096]
            rgb[j0c - ja : j1c - ja, i0c - ia : i1c - ia] += (ray * alto)[..., None] * np.array((0.3, 1.0, 0.55), F32) * F32(0.07 * ss(20, 60, e))
        if "_ext" not in self.__dict__:  # (J3) junto al horizonte, más aire delante: más tenue y menos azul
            self._ext = np.exp(-np.clip(self.horiz[None, :] - ys[:, None], 0, None) / F32(75 * k))
        x_, vis = self._ext[ja:jb, ia:ib], self.vis[ja:jb, ia:ib] * F32(f)
        for i, q_ in enumerate((0.35, 0.5, 0.65)):
            rgb[..., i] *= (1 - x_ * F32(q_)) * vis
        return [cl.Sprite(ia * self.q, self.ys0 + ja * self.q, out, escala=self.q)]

    def _zona(self, cz):
        """Dónde está la cortina a lo ancho (0…1 por columna, no cambia), y qué columnas son."""
        if "zona" not in cz:
            c, X = self.c, self.xs
            z = smoothstep(c.en_x(cz["x0"]), c.en_x(cz["x0"]) + 0.12 * c.Wr, X) * (1 - smoothstep(c.en_x(cz["x1"]) - 0.12 * c.Wr, c.en_x(cz["x1"]), X))
            hay = np.nonzero(z > 0)[0]
            cz["cols"] = (int(hay[0]), int(hay[-1]) + 1) if len(hay) else (0, 0)
            cz["zona"] = z[slice(*cz["cols"])].astype(F32)
        return cz["zona"]

    def _corona(self):
        """(el ángulo de cada rayo, su fuerza, (filas y columnas)): no cambian de un fotograma a otro."""
        if "_cor" not in self.__dict__:
            c = self.c
            X, Y = self.xs[None, :], self.ys[:, None]
            dx, dy = X - self.cx, Y - c.en_y(-0.25)
            alto = (smoothstep(c.en_y(0.42), c.en_y(0.08), Y) * np.exp(-(dx / (0.35 * c.Wr)) ** 2)).astype(F32)
            js, is_ = np.nonzero(alto.max(1) > 1e-3)[0], np.nonzero(alto.max(0) > 1e-3)[0]
            j0, j1, i0, i1 = (int(js[0]), int(js[-1]) + 1, int(is_[0]), int(is_[-1]) + 1) if len(js) and len(is_) else (0, 0, 0, 0)
            ang = (np.arctan2(dx, np.broadcast_to(dy, alto.shape)) * 900)[j0:j1, i0:i1]
            self._cor = (ang, alto[j0:j1, i0:i1], (j0, j1, i0, i1))
        return self._cor

    def luces(self, t):
        f = self.nivel(t - self.t0)
        return [("cielo", (0.3, 1.0, 0.5), 0.07 * f * (1.4 if self.tormenta else 1.0))] if f > 0.01 else []


# ─────────────────────────── en la estrella ───────────────────────────


class Protuberancia(cl.Llamarada):
    """Bucle de plasma en H-alfa anclado en el borde: hilos que siguen el campo, nudos que bajan; a veces erupciona."""
    fps = 8

    def __init__(self, c, rng, t0):
        super().__init__(c, rng, t0, "protuberancia")
        self.nombre = "protuberancia"
        self.ancho = rng.uniform(0.14, 0.3)  # separación angular de las patas (radianes del borde)
        self.alto = rng.uniform(0.35, 0.8)  # altura del bucle (en radios)
        self.hilos = [(rng.uniform(-0.05, 0.05), rng.uniform(-0.08, 0.08), rng.uniform(0.5, 1.0)) for _ in range(6)]
        self.nudos = [(rng.uniform(0, 1), rng.uniform(0.05, 0.15)) for _ in range(5)]
        self.alcance = self.alto * (2.6 if self.erupcion else 1.0) + 0.3

    def en_estrella(self, t, rho, th, dentro, R, col):
        e = (t - self.t0) / self.dur
        if not 0 <= e <= 1:
            return 0.0
        # coordenadas locales: u a lo largo del borde (centrado entre las patas), w hacia fuera
        dth = (th - self.th + math.pi) % TAU - math.pi
        u = dth / self.ancho  # −1 … 1 entre las patas
        w = rho - 1.0
        crece = ss(0, 0.3, e)
        alto = self.alto * crece * (1 + 0.08 * math.sin(e * 9))
        sube = 0.0
        if self.erupcion:  # se hincha, se suelta y se aleja
            sube = 2.2 * ss(0.45, 1.0, e) ** 1.5
            alto = self.alto * (crece + 0.8 * ss(0.4, 0.7, e))
        v = np.zeros_like(rho, dtype=F32)
        for du, dh, peso in self.hilos:  # cada hilo, una línea de campo (media elipse)
            a, b = 1.0 + du, max(0.05, alto * (1 + dh))
            d = np.sqrt((u / a) ** 2 + ((w - sube) / b) ** 2) - 1
            if self.erupcion and e > 0.55:  # suelta: las patas ya no tocan el borde
                d = np.where(w - sube < b * 0.25 * ss(0.55, 0.8, e), 9.0, d)
            v += peso * np.exp(-(d / 0.13) ** 2) * (w > -0.02)
        # plasma, no un aro: el ruido, solo donde hay bucle (es lo caro: ~4× menos que en toda la caja)
        tex = np.ones_like(v)
        m = v > 1e-3
        if m.any():
            tex[m] = 0.55 + 0.9 * np.clip(0.5 + 0.6 * self.R.fbm(u[m] * 3 + (t - self.t0) * 0.05, w[m] * 9, 3), 0, 1)
        v = v * tex * (1 + 0.8 * np.exp(-np.clip(w, 0, None) / 0.12))  # las patas, más brillantes
        fase = (t - self.t0) * 0.04
        for s0, tam in self.nudos:  # nudos que resbalan por las patas (drenaje)
            s = (s0 + fase) % 1.0
            ang = math.pi * s
            nu, nw = math.cos(ang), math.sin(ang) * alto + sube
            v += 0.8 * np.exp(-(((u - nu) / tam) ** 2 + ((w - nw) / (tam * alto + 0.02)) ** 2))
        v = v * self.nivel(t) * (1 - 0.75 * dentro)
        return np.array((1.0, 0.2, 0.22), F32) * (v * 0.42)[..., None] + np.array((1.0, 0.6, 0.5), F32) * (np.clip(v - 1.2, 0, None) * 0.25)[..., None]


class Llamarada(cl.Llamarada):
    """Junto a una mancha: dos cintas que se encienden de golpe y se apagan en segundos; después, una arcada de bucles
    brillantes sobre la zona."""
    fps = 12

    def __init__(self, c, rng, t0):
        super().__init__(c, rng, t0, "llamarada")
        self.nombre = "llamarada"
        self.dur = rng.uniform(30, 50)
        self.flash = rng.uniform(6, 12)  # lo que dura el destello
        tc = t0 % g.SEGUNDOS_CICLO
        rot = TAU * ((t0 / g.ROTACION_ESTRELLA_S) % 1)
        visibles = []
        manchas = c.manchas(t0, tc) if hasattr(c, "manchas") else []  # (K6.1 quitó la lista: la estrella de la capa
        # pinta sus manchas con ruido; sin lista, donde caiga, como la llamarada de base)
        for lon_s, lat_s, tam, f in manchas:  # una mancha de la cara visible
            xd = math.cos(lat_s) * math.sin(lon_s - rot)
            if 0.15 < math.cos(lon_s - rot) < 0.6:  # una mancha cerca del borde
                visibles.append((xd, -math.sin(lat_s)))
        if visibles:
            xd, yd = visibles[int(rng.integers(len(visibles)))]
            self.th = math.atan2(yd, xd)
        self.rho = rng.uniform(0.84, 0.93)  # cerca del borde: el disco es más oscuro y los bucles salen por fuera
        rng.uniform(0, math.pi)  # (sin uso ya: se saca para no cambiar los números al azar que siguen)
        self.pico = rng.uniform(0.6, 1.0)

    def nivel(self, t):
        e = t - self.t0
        return ss(0, 0.8, e) * math.exp(-max(0, e - 0.8) / (self.flash * 0.45))

    def halo(self, t):
        return 0.5 * self.nivel(t) * self.pico

    def en_estrella(self, t, rho, th, dentro, R, col):
        e = t - self.t0
        if not 0 <= e <= self.dur:
            return 0.0
        fx, fy = self.rho * math.cos(self.th), self.rho * math.sin(self.th)
        X, Y = rho * np.cos(th) - fx, rho * np.sin(th) - fy
        self.giro = self.th + math.pi / 2  # las cintas, a lo largo del borde
        cu, su = math.cos(self.giro), math.sin(self.giro)
        a, b = X * cu + Y * su, -X * su + Y * cu  # a lo largo de las cintas / entre ellas
        sep = 0.035 + 0.03 * ss(0, 15, e)  # las cintas se separan
        cintas = (np.exp(-((b - sep) / 0.012) ** 2) + np.exp(-((b + sep) / 0.012) ** 2)) * np.exp(-(a / 0.09) ** 2)
        n = self.nivel(t) * self.pico
        v = n * (2.2 * cintas + 0.9 * np.exp(-(X**2 + Y**2) / (2 * 0.05**2))) * dentro
        v = v + n * 0.7 * np.exp(-(X**2 + Y**2) / (2 * 0.13**2)) * (1 - 0.6 * dentro)  # el destello se derrama fuera
        # arcada de bucles después del destello (pequeños arcos brillantes entre las cintas)
        bucles = ss(3, 9, e) * (1 - ss(self.dur - 12, self.dur, e))
        arco = 0.0
        if bucles > 0.01:  # arcada: bucles pequeños que salen por encima del borde, uno al lado del otro
            dth = (th - self.th + math.pi) % TAU - math.pi
            arco = 0.0
            for i in range(-3, 4):
                c0 = i * 0.045
                uu = (dth - c0) / 0.028
                ww = (rho - 1.0) / (0.08 + 0.07 * ss(3, 20, e))
                d = np.sqrt(uu**2 + np.clip(ww, 0, None) ** 2) - 1
                arco = arco + np.exp(-(d / 0.18) ** 2) * (rho > 0.985) * np.exp(-(i / 3.5) ** 2)
            arco = arco * bucles * 1.1
        rgb = np.array((1.0, 0.95, 0.8), F32) * v[..., None]
        if bucles > 0.01:
            rgb = rgb + np.array((1.0, 0.78, 0.55), F32) * np.asarray(arco)[..., None]
        return rgb


class CME(cl.CME):
    """Burbuja de tres partes que se expande y se aleja durante minutos: frente brillante, cavidad oscura, núcleo."""
    fps = 6
    nocturno = 0.6

    def __init__(self, c, rng, t0):
        super().__init__(c, rng, t0)
        self.dur = max(self.dur, rng.uniform(180, 300))
        self.llamarada = Llamarada(c, rng, t0)  # la llamarada de la que sale, en el borde por donde se va
        self.llamarada.th, self.llamarada.rho = self.th, 0.9

    def sprites(self, t):
        e = t - self.t0
        if not 0 <= e <= self.dur:
            return []
        c, k = self.c, self.c.k
        tc = t % g.SEGUNDOS_CICLO
        R = c.radio(tc)
        p = 1 - math.exp(-e / (self.dur * 0.45))
        dist = R * (1.2 + 7.0 * p)
        radio = R * 0.35 + dist * self.abre * 0.5
        cx, cy = c.sx + math.cos(self.th) * dist, c.sy + math.sin(self.th) * dist
        q = 2
        caja = radio * 1.6 + 8
        x0, y0 = int(cx - caja), int(cy - caja)
        n = int(2 * caja / q) + 1
        yy, xx = np.mgrid[0:n, 0:n].astype(F32)
        X, Y = x0 + xx * q + q / 2, y0 + yy * q + q / 2
        r = np.hypot(X - cx, Y - cy) / radio
        hacia = ((X - c.sx) * math.cos(self.th) + (Y - c.sy) * math.sin(self.th)) > R * 1.05
        vis = cl.visible_en(c, np.clip(Y.astype(int), 0, c.H - 1), np.clip(X.astype(int), 0, c.W - 1))
        frente = np.exp(-(((r - 1) / 0.1) ** 2))  # el frente, brillante
        cavidad = smoothstep(0.95, 0.55, r)  # dentro: oscuro (casi nada de plasma)
        # el núcleo: el material de la protuberancia que salió, más atrás (hacia la estrella)
        ncx, ncy = cx - math.cos(self.th) * radio * 0.35, cy - math.sin(self.th) * radio * 0.35
        nucleo = np.exp(-((X - ncx) ** 2 + (Y - ncy) ** 2) / (2 * (radio * 0.16) ** 2))
        tex = np.ones_like(r)  # la textura (ruido, lo caro), solo donde hay plasma a la vista (d6)
        m = ((frente > 1e-3) | (nucleo > 1e-3)) & hacia & (vis > 0)
        if m.any():
            tex[m] = 0.6 + 0.8 * np.clip(0.5 + 0.5 * self.R.fbm(X[m] / (16 * k), Y[m] / (16 * k), 3), 0, 1)
        frente, nucleo = frente * tex, nucleo * tex
        halo = smoothstep(1.6, 1.0, r) * 0.12  # la corona alrededor, para que la cavidad se note oscura
        v = (frente * 0.9 + nucleo * 0.75 + halo * (1 - cavidad)) * hacia
        f = ss(0, 8, e) * (1 - ss(self.dur * 0.6, self.dur, e)) * 0.16
        v = v * f * vis
        rgb = v[..., None] * np.array((1.0, 0.85, 0.88), F32) + (nucleo * f * vis * 0.5)[..., None] * np.array((1.0, 0.3, 0.35), F32)
        return [cl.Sprite(x0, y0, cl.rgba(rgb.astype(F32), np.zeros((n, n), F32)), escala=q)]


# lo que es del cielo nocturno: de día, atenuado por la luz del cielo (el bólido, muy brillante, a medias)
cl.Fugaz.nocturno = 1.0
cl.Satelite.nocturno = 1.0
cl.Sonda.nocturno = 1.0
cl.Bolido.nocturno = 0.45
cl.EVENTOS.update({"cometa": Cometa, "lluvia": Lluvia, "aurora": Aurora, "cme": CME,
                   "protuberancia": lambda c, r, t0: Protuberancia(c, r, t0), "llamarada": lambda c, r, t0: Llamarada(c, r, t0)})
