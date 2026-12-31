"""
(L5) El prado vivo: las sombras de las nubes que cruzan la loma y la montaña, y la hierba que se tumba a rachas con el viento real.

Una capa a 1/2 sobre la luz del suelo (shaders/prado.frag), que usa los mapas que LuzDia ya tiene en la gráfica; no está en los
fotogramas. Sin GPU no hay: la loma, como siempre. [mundo] sombras_nubes y hierba_viento (menú, Ajustes).

- Sombras: tantas como nubes bajas y medias haya; ninguna sin Sol, con el cielo despejado o con el cielo cubierto del todo.
- Hierba: desde ~6 km/h; con nieve en el suelo, quieta.
"""
import math

import cielofisico as cf
import gpu
import hilos
from generate import ss

FPS = 12


class Prado:
    def __init__(self, c):
        self.c = c
        self.t_ant = None
        self.som, self.ond, self.temblor = [0.0, 0.0], 0.0, 0.0  # lo que han andado las sombras y las rachas (px), y el temblor (rad)
        self.viento = 0.0  # m/s hacia la derecha, suavizado (sin saltos al cambiar el dato)
        self.viento_y = 0.0
        self.fuerza = 0.0
        self.mueve = False
        self.matas = None
        self._dibujo = hilos.Aparte("prado silvestre")
        self._senda = hilos.Aparte("sendero")
        self.sendero = None
        self.primer_plano = 0.

    def camino(self, mu):
        if not mu.lumbre or not mu.cfg.get("sendero", True):
            self.sendero = None
            self._senda.tomar()
            return []
        if self.sendero is None:
            if not self._senda.ocupado():
                import sendero
                vano = sendero.tramo(self.c)
                if vano is None:
                    return []
                self._senda.pedir(lambda: sendero.Sendero(self.c, vano))
            listo = self._senda.tomar()
            if not listo:
                return []
            self.sendero = listo[0]
        return self.sendero.sprites(mu)

    def silvestre(self, mu):
        """Lumbre. Después de la laguna y antes de los árboles, el humo y las figuras."""
        self.primer_plano = 0.
        if not mu.cfg.get("prado_silvestre", True) or mu.sa <= -5:
            self.matas = None
            self._dibujo.tomar()
            return []
        visible = ss(-5, 1, mu.sa) * (1 - ss(.01, .38, mu.clima.manto.nivel()))
        if visible < .005:
            return []
        if self.matas is None:
            import silvestre
            self._dibujo.pedir(lambda: silvestre.Pradera(self.c))
            listo = self._dibujo.tomar()
            if not listo:
                return []
            self.matas = listo[0]
        cerca = mu.cfg.get("hierba_cerca", True)
        self.primer_plano = visible if cerca else 0.
        viento = self.fuerza if self.mueve and mu.cfg.get("hierba_viento", True) else 0.
        anual = all(mu.cfg.get(k, True) for k in ("estaciones", "flora", "prado_estacional"))
        dia = mu.doy(mu.t_astro) if anual else None
        return self.matas.sprites(visible, getattr(mu.luz, "sol", None), viento,
                                  self.temblor, self.viento, cerca, dia)

    def sombra(self, h_s, bajas, medias, cubierto, eclipse=0.0):
        """(cuánta nube, cuánto oscurece)."""
        cv = min(1.0, max(0.0, 1 - (1 - bajas) * (1 - 0.7 * medias)))
        return cv, 0.56 * float(ss(1.0, 11.0, h_s)) * float(ss(0.04, 0.22, cv)) * (1 - float(ss(0.72, 0.95, max(cv, cubierto)))) * (1 - eclipse)

    def sprites(self, t, mu, tiempo, sombras=True, hierba=True, quieto=False):
        self.mueve = False
        luz, c = mu.luz, self.c
        u = getattr(luz, "u_suelo", None)
        if tiempo is None or u is None or not gpu.activa("luz") or not gpu.activa("prado"):
            return []
        k = float(c.k)
        v = float(tiempo.get("viento_kmh", 0.0)) / 3.6
        rachas = max(v, 0.75 * float(tiempo.get("rachas_kmh", 0.0)) / 3.6)
        d = math.radians(float(tiempo.get("viento_dir", 0.0)) + 180)
        vx, vy = -v * math.sin(d), v * math.cos(d)
        dt = 0.0 if self.t_ant is None or quieto else min(1.0, max(0.0, t - self.t_ant))
        mezcla = 1.0 if self.t_ant is None else dt / 8
        self.viento += (vx - self.viento) * mezcla
        self.viento_y += (vy - self.viento_y) * mezcla
        meta = float(ss(1.6, 12.0, rachas)) ** 0.7
        self.fuerza = meta if self.t_ant is None else self.fuerza + (meta - self.fuerza) * min(1.0, dt / 8)
        self.t_ant = t
        lado = 1.0 if self.viento >= 0 else -1.0
        # El mismo ritmo que NubesReales, con el viento suavizado en ambos ejes.
        self.som[0] += self.viento * .30 * k * dt
        self.som[1] += self.viento_y * .12 * k * dt
        # Las rachas, casi al paso de las nubes: a 18 + 13·v (137 px/s con tormenta) parecían sombras de nubes a toda velocidad.
        # El viento fuerte se nota en cuánto se tumba la hierba y en su temblor, no en que las manchas corran
        self.ond += lado * (3 + 1.2 * abs(v)) * k * dt
        self.temblor = (self.temblor + (2.2 + 0.25 * rachas) * dt) % (2 * math.pi)
        cv, osc = self.sombra(mu.sa, float(tiempo.get("bajas", 0.0)), float(tiempo.get("medias", 0.0)), mu.cielo.cubierto, mu.ecl) if sombras else (0.0, 0.0)
        osc *= 1 - 0.8 * float((mu.clima.estado or {}).get("polvo", 0.0))
        mece = self.fuerza * (1 - min(1.0, mu.clima.manto.nivel() * 2)) if hierba else 0.0
        if osc < 0.003 and mece < 0.01:
            return []
        try:
            spr = self._pintar(luz, u, (cv, osc, self.som[0], self.som[1]), (mece, self.ond, lado, self.temblor))
        except Exception as e:  # noqa: BLE001 (sin ella, la loma de siempre)
            gpu.caer("prado", e)
            return []
        self.mueve = spr is not None and not quieto
        return [spr] if spr is not None else []

    def _pintar(self, luz, u, sombra, onda):
        G, c = gpu.obtener(), self.c
        tx = [G.fijas.get(("dia_" + n, id(c))) for n in ("suelo", "relieve", "lejos", "ambiente")]
        if any(x is None for x in tx):  # (LuzDia aún no ha pintado)
            return None
        lz = G.lienzo(("prado", id(self)), luz.wb // 2, luz.hb // 2)

        def poner(p):
            for i, (n, x) in enumerate(zip(("suelo", "relieve", "lejos", "ambiente"), tx)):
                p.tex(n, i, x)
            for n in ("hierba", "dirc", "sueloc", "noche", "forma", "dorado", "caida"):
                p.u(n, *map(float, u[n]))
            p.u("alb_lum", float(cf.ALB_LUM))
            p.u("k", float(c.k))
            p.u("esc", 2.0)
            p.u("tam", float(luz.wb), float(luz.hb))
            p.u("sombra", *map(float, sombra))
            p.u("onda", *map(float, onda))

        spr = gpu.SpriteGL(0, c.y0, lz, lz.pintar(G.programa("prado"), poner, None))
        spr.escala = 2
        return spr
