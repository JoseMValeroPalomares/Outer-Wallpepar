"""
Agujero negro lejano (Fase 8, bloque 2).

Al principio casi imperceptible; crece muy despacio con el tiempo real (meses, años) y nunca encoge (estado en
irreversible.json, como la estrella del año). Lente gravitacional de verdad sobre el cielo que tiene detrás: para
cada píxel se calcula de dónde viene la luz (lente puntual: β = θ − θE²·θ/|θ|²) y se redibuja ese trozo del fondo
deformado; así salen solos el anillo de Einstein, los arcos y las imágenes dobles de las estrellas. Disco de acreción
tenue, inclinado y más brillante por el lado que se acerca (su cara de atrás se ve curvada por encima de la sombra).

Evento raro: atrapa una estrella cercana y la desgarra en un hilo de luz que gira en espiral hacia él.

K6.4: con las estrellas reales (fotogramas sin estrellas), está en un sitio fijo del cielo (`ra`, `dec`; por defecto
en el Sextante, un hueco sin estrellas brillantes que pasa por el sur las noches de primavera) y gira con él; la lente
curva la luz de las estrellas reales que tiene detrás (estrellas_reales.py deja de pintarlas sin curvar). Con
fotogramas de antes, como antes: fijo en la pantalla, curvando el cielo de awww.

Ajustes en ajustes.toml, [agujero_negro]. Pruebas: generate.py --agujero [AÑOS|disrupcion],
outer-evento --agujero-edad AÑOS|real, outer-evento disrupcion.
"""

import math
import time

import numpy as np

import cielo as cl
from generate import F32, TAU, smoothstep, ss

AÑO = 365.25 * 86400
RA, DEC = 158.03, -5.5  # (K6.4) en el Sextante: 7,8° hasta la estrella más cercana de magnitud 5


def radio_einstein(años, cfg):
    """θE en px (a 1080 de alto): empieza casi en nada, a un año se nota y se acerca despacio a su máximo."""
    r0, r1, rmax = cfg.get("radio_inicial", 2.5), cfg.get("radio_al_año", 12.0), cfg.get("radio_maximo", 26.0)
    tau = -1 / math.log(1 - (r1 - r0) / (rmax - r0))  # que al año valga r1
    return r0 + (rmax - r0) * (1 - math.exp(-max(0.0, años) / tau))


class Agujero:
    def __init__(self, c, cfg, estado=None, guardar=None, carpeta_frames=None):
        self.c, self.cfg = c, cfg
        self.estado, self.guardar = (estado if estado is not None else {}), guardar
        k = c.k
        px, py = cfg.get("posicion", [0.245, 0.085])
        self.x, self.y = c.en_x(px), c.en_y(py)
        self.R = int(cfg.get("recorte", 100) * k)  # medio lado máximo del recorte (cabe el máximo con su lente)
        self.carpeta = carpeta_frames
        self.fondos = {}  # paso → el cielo de detrás tal como lo enseña awww en ese paso (uint8; se cargan cuando tocan)
        self.cargando = set()
        if "agujero_desde" not in self.estado:  # el día en que apareció: desde ahí crece
            self.estado["agujero_desde"] = time.time()
            if self.guardar:
                self.guardar()
        self.prueba_años = None  # outer-evento --agujero-edad (no toca el estado real)
        self.cache = None
        self.extra = 0.0  # brillo de más en el disco (mientras se traga una estrella)
        self.ra, self.dec = float(cfg.get("ra", RA)), float(cfg.get("dec", DEC))
        self.cerca = None  # (K6.4) los índices de las estrellas reales que pueden quedar detrás

    def _cargar(self, paso):
        """Recorta el cielo de detrás de ese paso (su fotograma fijo), aparte y sin prisa: uno cada 30 s."""
        x0, y0 = int(self.x) - self.R, int(self.y) - self.R
        n = 2 * self.R
        try:
            img = cl.png_paso(self.carpeta, paso)[max(0, y0) : y0 + n, max(0, x0) : x0 + n]
            out = np.zeros((n, n, 3), np.uint8)
            out[max(0, -y0) : max(0, -y0) + img.shape[0], max(0, -x0) : max(0, -x0) + img.shape[1]] = img
            self.fondos[paso] = out
        except OSError:
            pass
        self.cargando.discard(paso)

    def _pedir(self, paso):
        if self.carpeta is not None and paso not in self.fondos and paso not in self.cargando:
            import threading
            self.cargando.add(paso)
            threading.Thread(target=self._cargar, args=(paso,), daemon=True).start()

    def fondo(self, t):
        """El recorte del paso que enseña awww ahora (o el más cercano ya cargado)."""
        import generate as g_
        paso = int((t % g_.SEGUNDOS_CICLO) // (g_.SEGUNDOS_CICLO / g_.PASOS))
        self._pedir(paso)
        self._pedir((paso + 1) % g_.PASOS)  # el siguiente, por adelantado
        if paso in self.fondos:
            return paso, self.fondos[paso]
        if self.fondos:
            k_ = min(self.fondos, key=lambda q: abs(q - paso))
            return k_, self.fondos[k_]
        return None, None

    def años(self, t):
        if self.prueba_años is not None:
            return self.prueba_años
        a = (t - self.estado.get("agujero_desde", t)) / AÑO
        maximo = self.estado.get("agujero_max_años", 0.0)
        if a > maximo + 1 / 365:  # nunca encoge: aunque el reloj vuelva atrás, se queda con lo que llegó a ser
            self.estado["agujero_max_años"] = a
            if self.guardar:
                self.guardar()
        return max(a, maximo)

    def radio(self, t):
        return radio_einstein(self.años(t), self.cfg) * self.c.k

    def _dibujar(self, tE, extra, fondo):
        """Solo donde la lente deforma de verdad (≈3 radios de Einstein): fuera, nada tapa el cielo de awww."""
        k = self.c.k
        R = int(min(self.R, max(12 * k, 3.2 * tE + 8 * k)))
        n = 2 * R
        c0 = self.R - R  # este recorte, dentro del cargado
        yy, xx = np.mgrid[0:n, 0:n].astype(F32)
        X, Y = xx + 0.5 - (self.x - (int(self.x) - R)), yy + 0.5 - (self.y - (int(self.y) - R))
        r2 = np.maximum(X * X + Y * Y, 1e-3)
        r = np.sqrt(r2)
        borde = 1 - smoothstep(R * 0.45, R * 0.8, r)  # la desviación se apaga antes del borde: sin costuras
        f = (tE * tE / r2) * borde
        bx, by = X - X * f, Y - Y * f  # β: de dónde viene la luz
        u = np.clip(bx + (self.x - (int(self.x) - R)) - 0.5, 0, n - 1.001)
        v = np.clip(by + (self.y - (int(self.y) - R)) - 0.5, 0, n - 1.001)
        i0, j0 = u.astype(int), v.astype(int)
        fu, fv = (u - i0)[..., None], (v - j0)[..., None]
        F = fondo[c0 : c0 + n, c0 : c0 + n].astype(F32) / 255
        cielo = (F[j0, i0] * (1 - fu) * (1 - fv) + F[j0, i0 + 1] * fu * (1 - fv) + F[j0 + 1, i0] * (1 - fu) * fv
                 + F[j0 + 1, i0 + 1] * fu * fv)
        # la lente amplifica (conserva el brillo superficial: nada que hacer) y la sombra no deja pasar nada
        rgb, _ = self._disco(X, Y, r, r2, tE, extra, cielo, opaco=True)
        alfa = 1 - smoothstep(R * 0.8, R * 0.99, r)  # el recorte se funde con el fondo (donde ya no desvía nada)
        return cl.rgba((rgb * alfa[..., None]).astype(F32), alfa.astype(F32))

    def _disco(self, X, Y, r, r2, tE, extra, cielo, opaco=False):
        """(rgb, alfa de la sombra): el cielo curvado, el disco de acreción, el anillo de fotones y la sombra."""
        k = self.c.k
        sombra = 0.52 * tE
        # disco de acreción, visto casi de canto; evaluado en β para la cara de atrás (la lente la curva por encima)
        inc = math.radians(self.cfg.get("inclinacion", 78))
        def disco(px, py):
            dy = py / max(math.cos(inc), 0.05)
            rd = np.sqrt(px * px + dy * dy)
            fi = np.arctan2(dy, px)
            perfil = smoothstep(sombra * 1.2, sombra * 1.5, rd) * (1 - smoothstep(sombra * 2.0, sombra * 3.1, rd))
            doppler = 1 + 0.75 * np.cos(fi)  # el lado que se acerca, más brillante (por la izquierda: px < 0 → cos(π)…)
            return perfil * doppler * (sombra * 1.4 / np.maximum(rd, sombra)) ** 1.5
        brillo = self.cfg.get("brillo_disco", 0.16) * (1 + extra) * ss(1.5 * k, 6 * k, tE)
        col = np.array(self.cfg.get("color_disco", (1.0, 0.72, 0.45)), F32)
        # la cara de atrás: tan cerca del agujero, su imagen abraza la sombra por arriba (lente más corta que la del cielo)
        fd = (0.95 * sombra) ** 2 / r2
        dx_, dy_ = X - X * fd, Y - Y * fd
        atras = disco(-dx_, dy_) * smoothstep(0.6 * k, -0.6 * k, dy_)
        delante = disco(-X, Y) * smoothstep(-0.6 * k, 0.6 * k, Y)  # la de delante, directa, por encima de la sombra
        rgb = cielo * (r >= sombra)[..., None] * smoothstep(sombra, sombra + 0.8 * k, r)[..., None]
        anillo = np.exp(-((r - sombra * 1.04) ** 2) / (2 * (0.45 * k) ** 2)) * 0.13 * ss(2 * k, 8 * k, tE)  # anillo de fotones
        rgb = rgb + (atras + delante)[..., None] * col * F32(brillo) + anillo[..., None] * np.array((1.0, 0.85, 0.7), F32)
        delante_tapa = np.clip(delante * 3, 0, 1)  # el disco de delante tapa la sombra
        rgb = np.where((r < sombra)[..., None], (delante * brillo)[..., None] * col * delante_tapa[..., None], rgb)
        return rgb, smoothstep(sombra + 0.8 * k, sombra, r)

    def _real(self):
        return getattr(self.c, "estrellas_obj", None)

    def _dibujar_real(self, tE, extra, E, t_c):
        """(K6.4) La lente sobre las estrellas reales: las de detrás, salpicadas en un recorte y redibujadas desde donde
        viene su luz; el disco y el anillo, como antes. Solo la sombra tapa (lo demás se suma al cielo)."""
        import celeste
        k = self.c.k
        R = int(min(self.R, max(12 * k, 3.2 * tE + 8 * k)))
        n = 2 * R
        if self.cerca is None:  # (una vez: las que están a menos de lo que puede medir el recorte, con holgura)
            _, gx, _, _ = __import__("escena").proyeccion(self.c)
            radio = self.R * gx * 1.6 + 1.0
            self.cerca = np.nonzero(celeste.separacion(self.ra, self.dec, E.ra, E.dec) < radio)[0]
        ox, oy = int(self.x) - R, int(self.y) - R
        fondo = np.zeros((n + 2, n + 2, 3), F32)
        if len(self.cerca):
            alt, _, x, y = E._posiciones(t_c, self.cerca)
            dentro = np.hypot(x - self.x, y - self.y) < 0.95 * R
            if dentro.any():
                i = self.cerca[dentro]
                b, roj = E._brillo(E.mag[i], alt[dentro], getattr(E, "lim_ahora", 6.0))
                import generate as g_
                import filtros
                g_.salpicar(fondo, x[dentro] - ox, y[dentro] - oy, E.col[i] * roj * b[:, None])
                fondo = filtros.gaussian_filter(fondo, (0.7 * k, 0.7 * k, 0)) * F32(4.5)
        E.excluir = (self.x, self.y, 0.95 * R)
        yy, xx = np.mgrid[0:n, 0:n].astype(F32)
        X, Y = xx + 0.5 - (self.x - ox), yy + 0.5 - (self.y - oy)
        r2 = np.maximum(X * X + Y * Y, 1e-3)
        r = np.sqrt(r2)
        borde = 1 - smoothstep(R * 0.45, R * 0.8, r)
        f = (tE * tE / r2) * borde
        u = np.clip(X - X * f + (self.x - ox) - 0.5, 0, n - 0.001)
        v = np.clip(Y - Y * f + (self.y - oy) - 0.5, 0, n - 0.001)
        i0, j0 = u.astype(int), v.astype(int)
        fu, fv = (u - i0)[..., None], (v - j0)[..., None]
        F = fondo
        cielo = (F[j0, i0] * (1 - fu) * (1 - fv) + F[j0, i0 + 1] * fu * (1 - fv) + F[j0 + 1, i0] * (1 - fu) * fv
                 + F[j0 + 1, i0 + 1] * fu * fv)
        cielo *= (r < 0.95 * R)[..., None]  # (fuera, las pinta estrellas_reales)
        rgb, alfa = self._disco(X, Y, r, r2, tE, extra, cielo)
        return cl.rgba(rgb.astype(F32), alfa.astype(F32)), R

    def sprites(self, t):
        tE = self.radio(t)
        if tE < 0.5:
            return []
        E = self._real()
        if E is not None:  # (K6.4) en su sitio del cielo real
            import celeste
            t_c = celeste.t_cielo(self.c, t)
            x, y, alt = celeste.pantalla(self.c, self.ra, self.dec, t_c)
            self.x, self.y = x, y
            from escena import en_monitor
            # (y en un monitor: en la panorámica puede pasar por el hueco o por encima del portátil)
            self.se_ve = celeste.visible(self.c, x, y, alt - 8.0) and bool(en_monitor(self.c, x, y, 25 * self.c.k))
            if not celeste.visible(self.c, x, y, alt - 2.0, margen=self.R):
                E.excluir = None
                return []
            if t - getattr(self, "t_extra", -1e9) > 1.0:
                self.extra = 0.0
            clave = (round(tE, 1), round(self.extra, 1), round(x * 2), round(y * 2),
                     round(getattr(E, "lim_ahora", 6.0), 1), getattr(E, "campo_t", None))
            if self.cache is None or self.cache[0] != clave:
                self.cache = (clave, self._dibujar_real(tE, self.extra, E, t_c))
            arr, R = self.cache[1]
            return [cl.Sprite(int(self.x) - R, int(self.y) - R, arr)]
        if t - getattr(self, "t_extra", -1e9) > 1.0:  # nadie lo aviva (el evento acabó, o lo quitaron antes): se apaga
            self.extra = 0.0
        paso, fondo = self.fondo(t)
        if fondo is None:
            return []  # aún cargando el cielo de detrás: mejor nada que un parche que no coincide
        # se rehace si cambia el tamaño, el brillo del disco o el paso del ciclo (el cielo de awww de detrás)
        clave = (round(tE, 1), round(self.extra, 1), paso)
        if self.cache is None or self.cache[0] != clave:
            self.cache = (clave, self._dibujar(tE, self.extra, fondo))
        arr = self.cache[1]
        r = arr.shape[0] // 2
        return [cl.Sprite(int(self.x) - r, int(self.y) - r, arr)]


class Disrupcion(cl.Evento):
    """Una estrella se acerca demasiado: el agujero la estira en un hilo de luz que gira en espiral hacia él y el
    disco se aviva un rato."""
    nombre = "disrupcion"
    fps = 15

    def __init__(self, c, rng, t0):
        super().__init__(c, rng, t0)
        self.ag = getattr(c, "agujero", None)
        self.ang0 = rng.uniform(0, TAU)
        self.sentido = 1 if rng.random() < 0.5 else -1
        self.dur = 58.0 if self.ag is not None and getattr(self.ag, "se_ve", True) else 0.0  # sin agujero (apagado)
        # o bajo el horizonte (K6.4: gira con el cielo), no pasa nada

    def sprites(self, t):
        ag = self.ag
        e = t - self.t0
        if ag is None or not 0 <= e <= self.dur:
            return []
        c, k = self.c, self.c.k
        tE = max(ag.radio(t), 4 * k)
        r0 = tE * 3.2 + 14 * k
        out = []
        # 0–10 s: la estrella se acerca; 10–40 s: se desgarra en un hilo que se enrolla; luego el disco se aviva
        acerca = ss(0, 10, e)
        if e < 12:
            r = r0 * (1.35 - 0.35 * acerca)
            a = self.ang0 + self.sentido * 0.15 * e
            x, y = ag.x + r * math.cos(a), ag.y + r * math.sin(a) * 0.8
            out += cl.limpiar([cl.punto(c, x, y, 0.9 * k, 0.55 * (1 - ss(10, 12, e)), (1.0, 0.95, 0.85), tapar=False)])
        if e > 9:
            q = min(1.0, (e - 9) / 30)  # cuánto hilo hay ya
            apaga = 1 - ss(38, 50, e)
            n = 400
            s = np.linspace(0, q, n)
            vueltas = 1.6
            rr = r0 * (1 - s) ** 0.8 + tE * 0.7 * s
            aa = self.ang0 + self.sentido * (0.15 * 10 + TAU * vueltas * s)
            xs = (ag.x + rr * np.cos(aa)).astype(F32)
            ys = (ag.y + rr * np.sin(aa) * 0.8).astype(F32)
            b = (0.25 + 0.55 * s) * apaga * (0.6 + 0.4 * np.sin(s * 40 - e * 3))  # más brillante al caer
            col = np.stack([np.ones(n), 0.75 + 0.2 * (1 - s), 0.55 + 0.35 * (1 - s)], 1).astype(F32)
            import avisos
            out += avisos.chispas(xs, ys, b.astype(F32), col, q=2)
        ag.extra = 1.6 * ss(30, 40, e) * (1 - ss(45, self.dur, e))
        ag.t_extra = t
        return out

    def luces(self, t):
        return []


cl.EVENTOS["disrupcion"] = Disrupcion


class AgujeroEvento(cl.Evento):
    """Para las pruebas: el agujero con una edad fija (y, si se pide, tragándose una estrella)."""
    nombre = "agujero"
    fps = 15

    def __init__(self, c, rng, t0, años, cfg, carpeta, disrupcion=False):
        super().__init__(c, rng, t0)
        c.agujero = self.ag = Agujero(c, cfg, {}, None, carpeta)
        self.ag.prueba_años = años
        self.sub = Disrupcion(c, rng, t0 + 0.5) if disrupcion else None
        self.dur = 60.0 if disrupcion else 4.0

    def sprites(self, t):
        if not 0 <= t - self.t0 <= self.dur:
            return []
        return self.ag.sprites(t) + (self.sub.sprites(t) if self.sub else [])
