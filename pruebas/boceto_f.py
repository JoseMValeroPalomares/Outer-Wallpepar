#!/usr/bin/env python3
"""Bocetos de la fase F: la panorámica tal como se ve en la mesa (cada monitor a su tamaño físico, con el hueco de la
calibración), antes y con el lienzo físico. Esquema del paisaje (cielo por altura, montaña, colinas, cúpula, hoguera),
la trayectoria del Sol en Jaén (solsticios y equinoccio, cada 30 min, con salida y puesta) y un halo de 22° alrededor
de un Sol de invierno: redondo si el cielo no va estirado.

  python3 pruebas/boceto_f.py [SALIDA_DIR]    (por defecto pruebas/salidas/fase_f/)
"""
import datetime as dt
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))
import calibracion as cb  # noqa: E402
import escena  # noqa: E402
import generate as g  # noqa: E402

SAL = Path(sys.argv[1]) if len(sys.argv) > 1 else RAIZ / "pruebas" / "salidas" / "fase_f"
SAL.mkdir(parents=True, exist_ok=True)
LAT, LON = 37.7796, -3.7849  # Jaén
MESA = (88, 78, 68)
F32 = np.float32


def sol(t_utc):
    """(altura, acimut) aproximados del Sol (fórmulas de la NOAA; para un boceto sobra)."""
    d = (t_utc - dt.datetime(2000, 1, 1, 12, tzinfo=dt.timezone.utc)).total_seconds() / 86400
    g_ = math.radians((357.529 + 0.98560028 * d) % 360)
    q = (280.459 + 0.98564736 * d) % 360
    lam = math.radians(q + 1.915 * math.sin(g_) + 0.020 * math.sin(2 * g_))
    eps = math.radians(23.439 - 0.00000036 * d)
    ra = math.atan2(math.cos(eps) * math.sin(lam), math.cos(lam))
    dec = math.asin(math.sin(eps) * math.sin(lam))
    gmst = (18.697374558 + 24.06570982441908 * d) % 24
    ha = math.radians(gmst * 15 + LON) - ra
    la = math.radians(LAT)
    alt = math.asin(math.sin(la) * math.sin(dec) + math.cos(la) * math.cos(dec) * math.cos(ha))
    az = math.atan2(-math.sin(ha), math.tan(dec) * math.cos(la) - math.sin(la) * math.cos(ha))
    return math.degrees(alt), math.degrees(az) % 360


def esquema(lz, c):
    """El paisaje en colores planos (H × W × 3, 0–1)."""
    X, Y = lz.xx[0], lz.yy[:, 0]
    alt, az = escena.mirada(c, lz.xx, lz.yy)
    u = np.clip(alt / 60, 0, 1)[..., None]
    cielo = np.array((0.80, 0.85, 0.90), F32) * (1 - u) + np.array((0.33, 0.52, 0.80), F32) * u
    img = cielo.copy()
    a, hz = lz.lejos_a[..., None], lz.lejos_h[..., None]
    lejos = np.array((0.36, 0.38, 0.46), F32) * (1 - hz) + np.array((0.74, 0.79, 0.86), F32) * hz
    lejos = lejos * (1 - 0.35 * lz.lejos_roca[..., None]) + np.array((0.55, 0.52, 0.5), F32) * 0.35 * lz.lejos_roca[..., None]
    img = img * (1 - a) + lejos * a
    t = lz.terreno_cupula[..., None]
    prof = np.clip((lz.yy - lz.cupula[None, :]) / (lz.H - lz.cupula.min()), 0, 1)[..., None]
    suelo = np.array((0.48, 0.52, 0.30), F32) * (1 - prof) + np.array((0.17, 0.22, 0.12), F32) * prof
    img = img * (1 - t) + suelo * t
    return np.clip(img, 0, 1)


def dibujar_sol(dr, c, k=1.0):
    """Trayectorias del Sol (solsticios y equinoccio) y un halo de 22°."""
    colores = {"21 dic": (255, 170, 60), "20 mar": (255, 235, 120), "21 jun": (255, 110, 90)}
    for nombre, fecha in (("21 dic", dt.date(2026, 12, 21)), ("20 mar", dt.date(2027, 3, 20)), ("21 jun", dt.date(2027, 6, 21))):
        pts = []
        for m in range(0, 24 * 60, 10):
            t = dt.datetime.combine(fecha, dt.time(0), dt.timezone.utc) + dt.timedelta(minutes=m)
            al, az = sol(t)
            if al > -1:
                pts.append(escena.a_pantalla(c, max(al, 0), az))
            if m % 30 == 0 and al > 0:
                x, y = escena.a_pantalla(c, al, az)
                dr.ellipse((x - 5 * k, y - 5 * k, x + 5 * k, y + 5 * k), fill=colores[nombre])
        if pts:
            dr.line(pts, fill=colores[nombre], width=int(3 * k))
            for x, y in (pts[0], pts[-1]):
                dr.ellipse((x - 11 * k, y - 11 * k, x + 11 * k, y + 11 * k), outline=colores[nombre], width=int(3 * k))
    # halo de 22° alrededor del Sol a 25° de altura y acimut 200°
    a0, z0 = math.radians(25), math.radians(200)
    pts = []
    for i in range(181):
        b = math.radians(i * 2)
        r = math.radians(22)
        al = math.asin(math.sin(a0) * math.cos(r) + math.cos(a0) * math.sin(r) * math.cos(b))
        dz = math.atan2(math.sin(b) * math.sin(r) * math.cos(a0), math.cos(r) - math.sin(a0) * math.sin(al))
        pts.append(escena.a_pantalla(c, math.degrees(al), math.degrees(z0 + dz)))
    dr.line(pts, fill=(255, 255, 255), width=int(3 * k))
    x, y = escena.a_pantalla(c, 25, 200)
    dr.ellipse((x - 14 * k, y - 14 * k, x + 14 * k, y + 14 * k), fill=(255, 250, 220))


def campamento(dr, lz, k=1.0):
    x = lz.m.fx(g.HOGUERA_X)
    y = lz.suelo_y(x)
    dr.polygon([(x - 14 * k, y), (x + 14 * k, y), (x, y - 34 * k)], fill=(255, 120, 40))


class C:  # lo que escena.a_pantalla necesita de una escena
    def __init__(self, lz, proy):
        self.W, self.H, self.perfil, self.proy = lz.W, lz.H, lz.perfil, proy


def en_la_mesa(img, mons, mesa_mm, ref_mm_px):
    """Cada monitor, recortado del lienzo con su escala, puesto a su tamaño físico (a la densidad del de referencia)."""
    out = Image.new("RGB", mesa_mm, MESA)
    for n, (x, y, e, w, h) in mons.items():
        caja = (round(x), round(y), round(x + w * e), round(y + h * e))
        pant = img.crop(caja).resize((w, h), Image.LANCZOS)  # lo que se ve de verdad en ese monitor (su resolución)
        out.paste(pant.resize((round(w * e), round(h * e)), Image.LANCZOS), (round(x), round(y)))
    return out


def rotular(img, texto):
    dr = ImageDraw.Draw(img)
    try:
        f = ImageFont.truetype("/usr/share/fonts/noto/NotoSans-Regular.ttf", 44)
    except OSError:
        f = ImageFont.load_default()
    dr.rectangle((20, 20, 40 + dr.textlength(texto, font=f), 90), fill=(0, 0, 0))
    dr.text((30, 26), texto, fill=(255, 255, 255), font=f)
    return img


def main():
    disp = cb.disposicion()
    m = escena.marco_fisico(disp)
    mesa = (m.W, m.H)
    # después: el lienzo físico
    lz = g.Lienzo(m.W, m.H, m)
    c = C(lz, m.proy())
    img = Image.fromarray((esquema(lz, c) * 255).astype(np.uint8))
    dr = ImageDraw.Draw(img)
    dibujar_sol(dr, c)
    campamento(dr, lz)
    img.save(SAL / "lienzo_fisico.png")
    despues = rotular(en_la_mesa(img, m.monitores, mesa, None), "después: lienzo físico (como en la mesa)")
    # antes: el lienzo de 3840 × 1080 partido en dos, cada mitad a 1920 × 1080 en su monitor
    W0 = sum(d["px"][0] for d in disp)
    lz0 = g.Lienzo(W0, disp[0]["px"][1])
    m0 = escena.Marco(W0, disp[0]["px"][1])
    c0 = C(lz0, m0.proy())
    img0 = Image.fromarray((esquema(lz0, c0) * 255).astype(np.uint8))
    dr0 = ImageDraw.Draw(img0)
    dibujar_sol(dr0, c0)
    campamento(dr0, lz0)
    antes = Image.new("RGB", mesa, MESA)
    xs = 0
    for n, (x, y, e, w, h) in m.monitores.items():
        trozo = img0.crop((xs, 0, xs + w, h))
        antes.paste(trozo.resize((round(w * e), round(h * e)), Image.LANCZOS), (round(x), round(y)))
        xs += w
    rotular(antes, "antes: 3840 × 1080 partido en dos (como en la mesa)")
    # y con los fotogramas de verdad de hoy (paso 20)
    real = Image.new("RGB", mesa, MESA)
    for n, (x, y, e, w, h) in m.monitores.items():
        f = RAIZ / "cache" / "frames" / "pano" / n / "paso_20.png"
        if not f.exists():
            f = next((RAIZ / "cache" / "frames" / "pano" / n).glob("paso_20*"), None)
        if f is not None:
            real.paste(Image.open(f).convert("RGB").resize((round(w * e), round(h * e)), Image.LANCZOS), (round(x), round(y)))
    rotular(real, "hoy, los fotogramas de verdad (como en la mesa)")
    hoja = Image.new("RGB", (mesa[0], mesa[1] * 3 + 40), (30, 30, 30))
    for i, im in enumerate((real, antes, despues)):
        hoja.paste(im, (0, i * (mesa[1] + 20)))
    hoja.save(SAL / "hoja_boceto_f.png")
    hoja.resize((hoja.width // 3, hoja.height // 3), Image.LANCZOS).save(SAL / "hoja_boceto_f_peq.png")
    print(SAL / "hoja_boceto_f.png", mesa)


if __name__ == "__main__":
    main()
