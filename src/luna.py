"""Superficie lunar e iluminación en el plano tangente de Jaén. Sin red."""
from functools import lru_cache
import math

import numpy as np
from PIL import Image

from generate import F32, smoothstep, ss

TAMANO_LUNA = 2.0  # multiplicador del radio de [mundo], 48 px de diámetro a 1080p


@lru_cache(maxsize=1)
def textura():
    """Albedo equirectangular procedural de 512 × 256. Longitud cero en el centro, norte arriba."""
    rng = np.random.default_rng(710)
    y, x = np.mgrid[:256, :512].astype(F32)
    lon, lat = (x - 255.5) * 360 / 512, (127.5 - y) * 180 / 256
    ruido = np.zeros_like(x)
    for n in (16, 32, 64, 128, 256):
        muestras = rng.standard_normal((n, 2*n), dtype=F32)
        ruido += np.asarray(Image.fromarray(muestras).resize((512, 256), Image.Resampling.BICUBIC)) * 0.045
    mares = np.zeros_like(x)
    # Posiciones aproximadas de Imbrium, Procellarum, Serenitatis, Tranquillitatis,
    # Crisium, Fecunditatis, Nectaris, Nubium, Humorum y Frigoris.
    for a, b, w, h in ((-16, 33, 22, 19), (-46, 16, 20, 27), (18, 28, 12, 12),
                       (31, 8, 17, 13), (59, 17, 11, 9), (50, -6, 12, 11), (35, -15, 7, 7),
                       (-17, -20, 14, 11), (-39, -24, 9, 8), (0, 57, 48, 5), (-11, 8, 15, 7)):
        borde = np.hypot((lon-a)/w, (lat-b)/h) + ruido * 1.5
        mares = np.maximum(mares, smoothstep(1.16, 0.76, borde))
    mapa = 0.97 + ruido - 0.32 * mares
    # Relieve aparente. Anillos claros y fondos oscuros, con radios de Tycho y Copérnico.
    for _ in range(1600):
        i, j = rng.integers(6, 250), rng.integers(134, 378)
        r = 0.45 + rng.random() ** 3 * 3.2
        d = np.hypot(x[:11, :11]-5, y[:11, :11]-5) / r
        mapa[i-5:i+6, j-5:j+6] += (0.18 * np.exp(-((d-1)*4)**2) - 0.15 * np.exp(-2*d*d)) * (1-0.8*mares[i, j])
    for a, b in ((-11, -43), (-20, 10)):
        d, ang = np.hypot(lon-a, lat-b), np.arctan2(lat-b, lon-a)
        mapa += (0.3 * np.cos(7*ang + np.sin(5*ang))**18 + 0.4 * np.exp(-d*d/6)) * np.exp(-d/16)
    return np.clip(mapa, 0.36, 1.18)


def color(altura, polvo=0.):
    bajo = 1 - ss(0, 21, altura)
    rojo = (1 - ss(0, 10, altura)) + 0.52 * polvo * bajo
    return (0.94 + 0.06*bajo, max(0.26, 0.96 - 0.16*bajo - 0.33*rojo),
            max(0.1, 1.0 - 0.46*bajo - 0.36*rojo))


def radio(l, cfg, k=1., cosecha=0.):
    factor = cfg.get("TAMANO_LUNA", TAMANO_LUNA)
    if not isinstance(factor, (float, int)) or not math.isfinite(factor) or not 0 < factor <= 5:
        factor = TAMANO_LUNA
    bajo = 1 - ss(0, 16, l["alt"])
    return cfg.get("radio_luna", 12.) * k * factor * 384400 / l["dist"] * (1 + 0.12*bajo + 0.23*cosecha)


def disco(R, l, dia=0., polvo=0.):
    """Esfera ortográfica. Ejes x a la derecha, y arriba, z hacia el ojo. RGBA premultiplicado."""
    S = 3
    n = math.ceil(2*R) + 4
    v = ((np.arange(n*S, dtype=F32)+0.5)/S - n/2) / R
    x, y = v[None, :], -v[:, None]
    r = np.hypot(x, y)
    z = np.sqrt(np.maximum(0, 1-r*r))
    polo = math.radians(l["polo"])
    co, si = math.cos(polo), math.sin(polo)
    u = np.arctan2(x*co - y*si, z) / math.tau + 0.5
    v = 0.5 - np.arcsin(np.clip(x*si + y*co, -1, 1)) / math.pi
    mapa = textura()
    albedo = mapa[np.minimum((v*256).astype(int), 255), (u*512).astype(int)] * (0.65 + 0.35*z)
    ang = math.radians(l["limbo"])
    k = 2*l["fase"] - 1
    mu = math.sqrt(max(0, 1-k*k)) * (x*math.cos(ang) + y*math.sin(ang)) + z*k
    luz = smoothstep(-0.02, 0.04, mu)
    # Reflexión lunar intermedia entre difusa y retrodispersión.
    intensidad = (0.26 + 0.74*np.maximum(mu, 0)**0.36) * 1.10
    sol = intensidad[..., None] * np.array(color(l["alt"], polvo), F32)
    if l["sombra"]:
        dx, dy, umbra, penumbra = l["sombra"]
        d = np.hypot(x-dx, y-dy)
        sombra = smoothstep(umbra+0.12, umbra-0.12, d)
        pen = smoothstep(penumbra, umbra, d)
        cobre = (0.51 + 0.42*(d/umbra)**2 + 0.32*r**4)[..., None] * np.array((0.93, 0.29, 0.115), F32)
        sol = sol * ((1-sombra)*(1-0.48*pen))[..., None] + cobre*sombra[..., None]
    ceniza = (0.025 + 0.14*(1-ss(0.02, 0.36, l["fase"]))) * (1-dia)
    rgb = sol * luz[..., None] + ((1-luz)*ceniza)[..., None] * np.array((0.64, 0.76, 1.), F32)
    cobertura = smoothstep(1+0.45/R, 1-0.45/R, r)
    # En el crepúsculo el aire iluminado vela el lado oscuro antes de apagar el creciente.
    alfa = cobertura * (luz*(1-0.53*dia) + (1-luz)*(1-dia)**2)
    rgb *= (albedo * cobertura * (1-0.53*dia))[..., None]
    out = np.empty((*r.shape, 4), F32)
    out[..., :3], out[..., 3] = np.minimum(rgb, alfa[..., None]), alfa
    return out.reshape(n, S, n, S, 4).mean(axis=(1, 3))
