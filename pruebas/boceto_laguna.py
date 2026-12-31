#!/usr/bin/env python3
"""(L3) Boceto de la laguna del valle, pintado sobre fotos de pruebas/foto.py (escena entera): nada de esto lo usa el fondo.

  python3 pruebas/boceto_laguna.py FOTO.png SALIDA.png pequena|grande [--noche]   (con pruebas/salidas/laguna/geo.npz)
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

F = np.float32
foto, salida, cual = sys.argv[1:4]
noche = "--noche" in sys.argv
im = np.asarray(Image.open(foto).convert("RGB"), F) / 255
geo = np.load(Path(__file__).parent / "salidas/laguna/geo.npz")
H, W = im.shape[:2]
X0, Y0, Y1 = 3560, 1340, 1610  # la zona del valle
cup, col = geo["cupula"], geo["col"]
xs = np.arange(W, dtype=F)
yy, xx = np.mgrid[Y0:Y1, X0:W].astype(F)
rng = np.random.default_rng(7)


def ruido(x, sem, esc):
    r = np.random.default_rng(sem).normal(size=4000)
    return np.interp(np.asarray(x) / esc % 3990, np.arange(4000), ndimage.gaussian_filter1d(r, 0.8) * 1.6)


def ruido2(u, v, sem):
    t = ndimage.gaussian_filter(np.random.default_rng(sem).normal(size=(512, 512)), 0.9, mode="wrap") * 3
    return ndimage.map_coordinates(t, [v % 512, u % 512], order=1, mode="wrap").astype(F)


def tapa(y_linea):  # 1 por debajo de esa línea
    return np.clip(yy - y_linea[X0:][None] + 0.5, 0, 1)


zona = im[Y0:Y1, X0:]
valla = cup[X0:][None] - 46  # la valla, la guirnalda y la hierba asoman hasta aquí
# 1. El color liso de cada colina (por tramos) y, con él, lo que hay delante: lo que oscurece y lo que brilla
liso = np.zeros_like(zona)
lim = [col[0], np.maximum(col[1], col[0]), np.maximum(col[2], col[1]), np.full(W, 1e4)]
color = []
for i in range(3):
    m = (yy > lim[i][X0:][None] + 5) & (yy < lim[i + 1][X0:][None] - 24) & (yy < valla)
    c = np.median(zona[m], axis=0) if m.sum() > 300 else color[-1]
    color.append(c)
    liso[yy > lim[i][X0:][None]] = c
razon = (zona / np.maximum(liso, 1e-3)).min(axis=2)
en_valla = np.clip((yy - valla) / 6, 0, 1)
hierba = ((xx > 4640) & (razon < 0.62)).astype(F)
hierba = ndimage.gaussian_filter(hierba, 0.7)
paso = 1 - np.maximum(en_valla, hierba) * (1 - np.clip(razon / 0.82, 0, 1))  # cuánto deja ver lo de delante
brillo = np.maximum(zona - liso * 1.06, 0) * en_valla[..., None]
suelo = tapa(cup)[..., None]

# 2. El agua: refleja la propia foto por encima de la orilla
orilla = (1385 + 2.2 * ruido(xs, 3, 60) + 1.2 * ruido(xs, 4, 17)).astype(F)
cerca = (col[1] + 14 if cual == "pequena" else col[2] + 34).astype(F)
cerca = cerca + 1.5 * ruido(xs, 9, 25)
o = orilla[X0:][None]
p = np.clip((yy - o) / 190, 0, 1)  # 0 en la orilla lejana, 1 lo más cerca
esc = 0.035 + p
estira = 1.0 if cual == "pequena" else 1.35
ondas = ruido2(xx / (26 * esc + 5), 9 * np.log(esc) * 5, 5)
finas = ruido2(xx / (9 * esc + 3), 9 * np.log(esc) * 11, 6)
refl = np.zeros_like(zona)
peso = 0
for k in range(12):
    q = k / 11
    ys = o - (yy - o) * estira - 2 - (q ** 1.6) * (4 + 95 * p) - (ondas * 13 + finas * 6) * p
    x_ = xx + (ondas * 4 + finas * 3) * (0.25 + p * 2)
    w = 1 - 0.75 * q
    ys = np.clip(np.minimum(ys, o - 1), 0, H - 1)
    for ch in range(3):
        refl[..., ch] += w * ndimage.map_coordinates(im[..., ch], [ys, np.clip(x_, 0, W - 1)], order=1)
    peso += w
refl /= peso
cielo = np.median(im[300:900:7, 3300:W:9].reshape(-1, 3), axis=0)
hondo = cielo * np.array([0.30, 0.42, 0.46], F) + np.array([0.0, 0.003, 0.006], F)
R = (0.93 - 0.30 * p - 0.05 * np.clip(ondas, 0, 2) * np.sqrt(p))[..., None]
agua = refl * R + hondo * (1 - R)
rachas = np.clip(ruido2(xx / 210, (yy - o) / 9, 12) - 0.35, 0, 1) * np.clip((yy - o) / 12, 0, 1)
agua = agua * (1 - 0.35 * rachas[..., None]) + cielo * 0.35 * rachas[..., None]  # el viento, que riza el agua a trechos

# 3. El camino de luz del Sol o de la Luna, si está sobre el valle
lum = im[700:1350, 3750:W].mean(axis=2)
g = ndimage.gaussian_filter(lum, 9)
iy, ix = np.unravel_index(np.argmax(g), g.shape)
if g[iy, ix] > 0.55 and g[iy, ix] - np.median(g) > 0.28 and "--astro" in sys.argv:
    ax = int(sys.argv[sys.argv.index("--astro") + 1]) if sys.argv[-1].isdigit() else 3750 + ix
    tinte = im[700 + iy, 3750 + ix]
    ancho = 7 + 62 * p
    chispa = np.clip((ondas * 0.55 + finas * 0.6 + 0.6), 0.05, 1.5)
    luz = np.exp(-(((xx - ax) / ancho) ** 2)) * (0.45 + 0.55 * chispa) * (0.95 - 0.35 * p)
    agua = agua + (np.maximum(tinte, 0.35) - agua * 0.6) * np.clip(luz, 0, 1)[..., None]
    print("astro en", ax, 700 + iy)

# 4. Los cortijos: casitas blancas en la orilla y al pie de la montaña; de noche, con luz y su reflejo
casas = [(4030, 0, 1.0), (4052, 1, 0.8), (4395, 0, 1.1), (4760, 0, 1.0), (4781, 1, 0.75), (4935, 0, 0.9), (4218, 0, 0.8)]
tierra = zona.copy()
luces = np.zeros_like(zona)
for x, _, e in casas:
    y = float(orilla[x]) - 5 - (x * 7 % 5)
    an, al = 7.5 * e, 6.0 * e
    pared = np.clip(an - abs(xx - x) + 0.5, 0, 1) * np.clip(y - yy + 0.5, 0, 1) * np.clip(yy - (y - al) + 0.5, 0, 1)
    tejado = np.clip((an + 1.5) * 1.0 - abs(xx - x) - np.maximum(y - al - yy, 0) * 1.6 + 0.5, 0, 1) * np.clip(yy - (y - al - 4 * e) + 0.5, 0, 1) * np.clip(y - al - yy + 0.5, 0, 1)
    blanco = color[0] * (1.5 if not noche else 1.25) + 0.02
    tierra = tierra * (1 - pared[..., None]) + np.clip(blanco, 0, 0.97) * pared[..., None]
    tierra = tierra * (1 - tejado[..., None]) + color[0] * np.array([0.95, 0.66, 0.55], F) * tejado[..., None]
    if noche:
        for dx in ((-2.5 * e,) if x % 2 else (3.0 * e,)):
            c = np.array([1.0, 0.72, 0.36], F)
            d2 = ((xx - x - dx) ** 2 + (yy - y + 3 * e) ** 2)
            luces += (1.0 * np.exp(-d2 / 2.6) + 0.10 * np.exp(-d2 / 90))[..., None] * c
            baja = yy - orilla[x]
            tira = np.exp(-(((xx - x - dx + ondas * 3 * esc * 2) / (1.6 + 4 * p)) ** 2)) * np.exp(-baja / 34) * (baja > 1)
            agua = agua + (0.42 * tira * np.clip(0.55 + 0.7 * finas, 0, 1.3))[..., None] * c
tierra = tierra + luces

# 5. Se monta: lo lejano, el agua, la orilla de este lado, y delante la valla, la guirnalda y la loma
es_agua = tapa(orilla) * np.clip((xx - 3600) / 40, 0, 1)
esta = tapa(cerca)
fondo = tierra * (1 - es_agua[..., None]) + agua * es_agua[..., None]
ribera = np.exp(-((yy - o) / 1.6) ** 2) * es_agua  # la línea húmeda
fondo = fondo * (1 - 0.35 * ribera[..., None])
cc = color[1] if cual == "pequena" else color[2]
tex = 1 + 0.05 * ruido2(xx / 7, yy / 3, 20)
c_cerca = cc * tex[..., None]
if cual == "pequena":  # la colina de delante de todo sigue donde estaba
    c_cerca = c_cerca * (1 - tapa(col[2])[..., None]) + color[2] * tex[..., None] * tapa(col[2])[..., None]
fondo = fondo * (1 - esta[..., None]) + c_cerca * esta[..., None]
sombra = np.exp(-((yy - cerca[X0:][None] + 1) / 2.2) ** 2)
fondo = fondo * (1 - 0.22 * sombra[..., None])
for x in range(3900, W - 4, 1):  # juncos y olivos de esta orilla
    if cerca[x] > cup[x] - 14:
        continue
    if rng.random() < 0.13:
        al = rng.uniform(4, 13)
        m = np.clip(0.9 - abs(xx - x - (cerca[x] - yy) * 0.12), 0, 1) * (yy < cerca[x] + 2) * (yy > cerca[x] - al)
        fondo *= 1 - 0.45 * m[..., None]
    if rng.random() < 0.02:
        r = rng.uniform(5, 9)
        m = np.clip(r + 0.5 - np.hypot(xx - x, (yy - cerca[x] + r * 0.4) * 1.2), 0, 1)
        fondo = fondo * (1 - m[..., None]) + cc * 0.74 * m[..., None]
fuera = tapa(col[0]) == 0  # por encima de las colinas no se toca nada
nuevo = fondo * paso[..., None] + brillo
# donde no hay agua ni orilla nueva, la foto tal cual
toca = np.clip(np.maximum(es_agua, 0) + (np.abs(tierra - zona).sum(axis=2) > 1e-4), 0, 1)[..., None]
nuevo = np.where(fuera[..., None] & (toca < 0.5), zona, nuevo)
nuevo = zona * (1 - toca) + nuevo * toca
out = im.copy()
out[Y0:Y1, X0:] = nuevo * (1 - suelo) + zona * suelo
a = Image.fromarray((np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8))
a = a.resize((1920, 1080), Image.LANCZOS, box=(2031.63, 0.14, 2031.63 + 1920 * 1.5814, 0.14 + 1080 * 1.5814))
a.save(salida)
