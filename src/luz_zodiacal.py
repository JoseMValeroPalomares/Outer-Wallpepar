"""K6.3f: dos luces tenues de las noches oscuras, en su sitio de verdad para Jaén.

- La luz zodiacal: el polvo del plano del sistema solar, iluminado por el Sol que ya se ha puesto. Un cono de luz
  blanca cálida que sube desde donde está el Sol bajo el horizonte, a lo largo de la eclíptica. Sale sola en su época:
  en primavera, al anochecer por el oeste (la eclíptica sube empinada) y en otoño, antes del alba por el este; en el
  resto del año se queda tumbada y apenas se ve. Solo con noche cerrada (el Sol a más de ~16° bajo el horizonte) y
  sin Luna.
- El brillo del aire (airglow): la alta atmósfera que brilla un poco toda la noche, una banda verdosa muy tenue a
  ~10–15° sobre el horizonte, con ondas que se mueven despacio.

- (K6.3g) El resplandor de Jaén: el usuario vive en la ciudad, así que la luz de las farolas rodea todo el horizonte,
  cálida (sodio y LED mezclados), más a los lados (al este y al oeste, la ciudad y los pueblos de la campiña) que al sur
  (la sierra, Jabalcuz). Con el cielo ya oscuro, con Luna o sin ella. Las nubes bajas lo reflejan: su base, anaranjada
  (nubes_reales.py, con `tinte_nubes`). `[cielo] resplandor` (0–1, por defecto RESPLANDOR; 0 = cielo de campo).

Una imagen a 1/Q de resolución que se rehace cada CADA_S s, detrás de las estrellas (con la Vía Láctea).
`[cielo] luz_zodiacal` y `[cielo] airglow` (0–1, por defecto 1) las atenúan.
"""
import math

import numpy as np

import cielo as cl
import escena
from cielofisico import gmst_grados
from generate import F32, smoothstep, ss

Q = 6
CADA_S = 60.0
OBLICUIDAD = math.radians(23.4393)
ZODIACAL = 0.14  # luminancia en lo más brillante (a ~25° del Sol): como la Vía Láctea en sus mejores trozos
COLOR_ZODIACAL = (1.0, 0.93, 0.80)
RESPLANDOR = 0.6  # (por defecto) cuánto resplandor de ciudad
RESPLANDOR_LUM = 0.13  # su luminancia a ras de horizonte, con resplandor = 1
COLOR_RESPLANDOR = (1.0, 0.74, 0.50)
COLOR_NUBES = (1.0, 0.80, 0.64)  # (en las nubes, más gris: un naranja oscuro y saturado se ve pardo)
AIRGLOW = 0.010
COLOR_AIRGLOW = (0.42, 1.0, 0.55)


def nivel_resplandor():
    import avisos
    try:
        return max(0.0, min(1.0, float(avisos.config().get("cielo", {}).get("resplandor", RESPLANDOR))))
    except (TypeError, ValueError):
        return RESPLANDOR


def tinte_nubes(sol_alt):
    """Lo que el resplandor de la ciudad suma a la cara de abajo de las nubes de noche (rgb)."""
    f = nivel_resplandor() * ss(-2.0, -9.0, sol_alt)
    return np.asarray(COLOR_NUBES, F32) * F32(0.19 * f)


def sol_ecliptica(t):
    """La longitud eclíptica del Sol (grados) a la hora t (fórmula de baja precisión: ~0,01°)."""
    n = t / 86400 - 10957.5  # días desde J2000
    L = 280.460 + 0.9856474 * n
    g_ = math.radians(357.528 + 0.9856003 * n)
    return (L + 1.915 * math.sin(g_) + 0.020 * math.sin(2 * g_)) % 360


class LuzZodiacal:
    def __init__(self, c, lugar, cfg=None):
        self.c, self.cfg = c, cfg or {}
        self.lon = float(lugar["lon"])
        self.lat = math.radians(float(lugar["lat"]))
        self.w, self.h = c.W // Q + 1, c.H // Q + 1
        self.mapas = False  # (solo se hacen de noche, y de día se sueltan: 7 MB)
        self.cache = None

    def _hacer_mapas(self):
        """Cada celda del cielo: su declinación y ángulo horario, y cuánto le toca de cada luz."""
        yy, xx = np.mgrid[0 : self.h, 0 : self.w].astype(F32)
        alt, az = escena.mirada(self.c, xx * Q + Q / 2, yy * Q + Q / 2)
        alt, az = np.asarray(alt, F32), np.asarray(az, F32)
        self.vis = cl.visible_media(self.c, Q) * (alt > -1)
        self.alt, self.az = alt, az
        a, z = np.radians(alt), np.radians(az)
        sd = np.sin(self.lat) * np.sin(a) + math.cos(self.lat) * np.cos(a) * np.cos(z)
        self.dec = np.arcsin(np.clip(sd, -1, 1))
        self.ha = np.arctan2(-np.sin(z) * np.cos(a), math.cos(self.lat) * np.sin(a) - math.sin(self.lat) * np.cos(a) * np.cos(z))
        # lo que el aire apaga y enrojece cerca del horizonte, y la banda del airglow (más ancha a ras: más aire)
        self.horizonte = (smoothstep(0.0, 12.0, alt) * (0.55 + 0.45 * smoothstep(0.0, 30.0, alt))).astype(F32)
        lados = 1 - np.exp(-(((az - 180.0) / 60.0) ** 2))  # 0 al sur (la sierra), 1 al este y al oeste
        self.ciudad = ((np.exp(-np.maximum(alt, 0) / 6.0) + 0.22 * np.exp(-np.maximum(alt, 0) / 28.0))
                       * (0.5 + 0.5 * lados) * smoothstep(-1.0, 1.0, alt)).astype(F32)
        self.banda = (np.exp(-(((alt - 11.0) / 9.0) ** 2)) * smoothstep(-1.0, 3.0, alt)).astype(F32)
        self.mapas = True

    def _nivel(self, clave, defecto=1.0):
        try:
            return max(0.0, min(1.0, float(self.cfg.get(clave, defecto))))
        except (TypeError, ValueError):
            return defecto

    def sprites(self, t, sol_alt, luna):
        """t: la hora del cielo; sol_alt: la altura del Sol (grados); luna: astro.luna(t) o None."""
        oscuro = ss(-13.0, -18.0, sol_alt)
        if luna:
            oscuro *= 1 - 0.9 * float(luna.get("fase", 0.0)) ** 1.2 * ss(-3.0, 15.0, float(luna.get("alt", -90)))
        ciudad = nivel_resplandor() * ss(-2.0, -9.0, sol_alt)
        if oscuro < 0.02 and ciudad < 0.02:
            self.cache = None
            if self.mapas and sol_alt > 0:
                self.vis = self.alt = self.az = self.dec = self.ha = self.horizonte = self.ciudad = self.banda = None
                self.mapas = False
            return []
        if not self.mapas:
            self._hacer_mapas()
        clave = (round(oscuro / 0.04), round(ciudad / 0.03))
        if self.cache is None or abs(t - self.cache[0]) > CADA_S or self.cache[1] != clave:
            self.cache = (t, clave, self._pintar(t, oscuro, ciudad))
        return [cl.Sprite(0, 0, self.cache[2], escala=Q)] if self.cache[2] is not None else []

    def _pintar(self, t, oscuro, ciudad=0.0):
        rgb = np.zeros((self.h, self.w, 3), F32)
        if ciudad > 0.01:
            rgb += (self.ciudad * F32(RESPLANDOR_LUM * ciudad))[..., None] * np.asarray(COLOR_RESPLANDOR, F32)
        f_z = self._nivel("luz_zodiacal") * oscuro
        if f_z > 0.01:
            lst = math.radians((gmst_grados(t) + self.lon) % 360)
            ra = lst - self.ha
            sdl, cdl = np.sin(self.dec), np.cos(self.dec)
            sb = sdl * math.cos(OBLICUIDAD) - cdl * math.sin(OBLICUIDAD) * np.sin(ra)
            beta = np.arcsin(np.clip(sb, -1, 1))
            lam = np.arctan2(np.sin(ra) * math.cos(OBLICUIDAD) + np.tan(np.clip(self.dec, -1.55, 1.55)) * math.sin(OBLICUIDAD), np.cos(ra))
            dl = lam - math.radians(sol_ecliptica(t))
            elong = np.degrees(np.arccos(np.clip(np.cos(beta) * np.cos(dl), -1, 1)))
            bd = np.degrees(beta)
            ancho = 8.0 + 0.2 * elong  # el cono se abre al alejarse del Sol
            cono = np.exp(-0.5 * (bd / ancho) ** 2) * (25.0 / np.maximum(elong, 25.0)) ** 1.1
            cono *= smoothstep(14.0, 24.0, elong)  # (más cerca del Sol, ya bajo el horizonte o perdido en el crepúsculo)
            z = cono * self.horizonte * F32(ZODIACAL * f_z)
            rgb += z[..., None] * np.asarray(COLOR_ZODIACAL, F32)
        f_a = self._nivel("airglow") * oscuro
        if f_a > 0.01:
            fase = t / 2400.0  # las ondas: se mueven despacio (~40 min de un lado al otro de una onda)
            onda = 0.65 + 0.35 * np.sin(np.radians(self.az) * 5 + fase) * np.cos(np.radians(self.az) * 2.3 - 0.6 * fase)
            rgb += (self.banda * onda * F32(AIRGLOW * f_a))[..., None] * np.asarray(COLOR_AIRGLOW, F32)
        if not rgb.any():
            return None
        rgb *= self.vis[..., None]
        return cl.rgba(rgb, np.zeros(rgb.shape[:2], F32))
