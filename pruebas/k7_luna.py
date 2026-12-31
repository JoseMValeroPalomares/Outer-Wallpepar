#!/usr/bin/env python3
"""Hoja de fases y controles de K7. Solo DE421 local y caché temporal."""
import datetime as dt
import math
import sys
import tempfile
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
from PIL import Image, ImageDraw, ImageFont

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
import astro
import luna
import rutas

Z = ZoneInfo("Europe/Madrid")
SAL = rutas.SALIDAS / "k7"
# Porcentaje de timeanddate en el tránsito de Jaén, diciembre de 2026.
# https://www.timeanddate.com/moon/spain/jaen?month=12&year=2026
FASES = [
    ("Nueva", 9, "13:29", 0.4), ("Creciente", 11, "15:10", 5.8),
    ("Cuarto creciente", 16, "18:49", 45.1), ("Gibosa creciente", 19, "21:05", 76.4),
    ("Llena", 24, "01:11", 99.9), ("Gibosa menguante", 27, "04:17", 86.5),
    ("Cuarto menguante", 1, "07:15", 50.1), ("Menguante", 6, "10:58", 6.5)
]


def instante(fecha):
    return dt.datetime.fromisoformat(fecha).replace(tzinfo=Z).timestamp()


def texto(d, x, y, s, tam, col="#e5edf8"):
    fuente = ImageFont.truetype("NotoSans-Regular.ttf", tam)
    d.text((x, y), s, font=fuente, fill=col, anchor="mm")


def poner(im, x, y, l, radio=86):
    arr = luna.disco(radio, l)
    assert np.isfinite(arr).all() and (arr >= 0).all() and (arr <= 1).all()
    rgb = arr[:, :, :3] + (1-arr[:, :, 3:])*np.array([9, 15, 27])/255
    disco = Image.fromarray(np.uint8(rgb*255 + 0.5))
    im.paste(disco, (x-disco.width//2, y-disco.height//2))


def fases(a):
    im = Image.new("RGB", (1200, 770), "#090f1b")
    d = ImageDraw.Draw(im)
    texto(d, 600, 32, "Jaén   /   Diciembre de 2026", 30)
    texto(d, 600, 70, "Paso por el meridiano · Hora peninsular · Discos ampliados sobre fondo neutro", 19, "#a9bed5")
    from skyfield.api import load_file, load, wgs84
    from skyfield.trigonometry import position_angle_of
    eph = load_file(str(rutas.EFEMERIDES/"de421.bsp"))
    ts = load.timescale(builtin=True)
    sitio = eph["earth"] + wgs84.latlon(37.7796, -3.7849, 574)
    for j, (nombre, dia, hora, referencia) in enumerate(FASES):
        t = instante(f"2026-12-{dia:02} {hora}")
        l = a.luna(t)
        x, y = 150 + 300*(j%4), 194 + 322*(j//4)
        poner(im, x, y, l)
        f = l["fase"]*100
        print(nombre, dia, hora, round(f, 3), referencia, round(l["limbo"], 2))
        assert abs(f - referencia) < 0.25
        obs = sitio.at(ts.from_datetime(dt.datetime.fromtimestamp(t, Z)))
        moon = obs.observe(eph["moon"])
        limbo = position_angle_of(moon.apparent().altaz(), obs.observe(eph["sun"]).apparent().altaz()).degrees + 90
        assert abs((limbo - l["limbo"] + 180) % 360 - 180) < 0.1
        assert abs(moon.fraction_illuminated(eph["sun"]) - l["fase"]) < 0.0001
        assert l["alt"] > 0
        if j in (1, 2, 3, 5, 6, 7):
            assert l["creciente"] == (j < 4)
            assert (math.cos(math.radians(l["limbo"])) > 0) == (j < 4)
        texto(d, x, y+118, nombre, 22)
        texto(d, x, y+151, f"{dia} dic   ·   {hora}   ·   {f:.1f} %".replace(".", ","), 18, "#acc6ea")
        texto(d, x, y+178, f"timeanddate   {referencia:.1f} %".replace(".", ","), 16, "#92a4bc")
    texto(d, 600, 743, "Las etiquetas indican la fase más próxima. El cuarto exacto puede caer con la Luna bajo el horizonte.", 17, "#a9bed5")
    im.save(SAL / "fases.png")


def eclipse(a):
    eclipses = a.de_tipo("eclipse_luna")
    assert set(e["grado"] for e in eclipses) == {"total", "parcial", "penumbral"}
    assert any(not e["visible"] for e in eclipses)
    assert any(e["grado"] == "parcial" and e["fase_visible"] == "penumbral" for e in eclipses)
    dic = next(e for e in eclipses if dt.datetime.fromtimestamp(e["t"], Z).date() == dt.date(2028, 12, 31))
    assert dic["fase_visible"] == "total"
    t = float(a.d["muestra"])
    e = a.en_curso(t, "eclipse_luna")[0]
    assert e["total"][0] < t < e["total"][1]
    assert 0 < a.luna(t)["brillo"] < 0.02 and a.luna(t)["rojo"] == 1
    assert a.luna(e["ini"]-1)["sombra"] is None and a.luna(e["fin"]+1)["sombra"] is None
    assert a.luna(a.hasta+1000) is None
    im = Image.new("RGB", (1250, 348), "#090f1b")
    d = ImageDraw.Draw(im)
    texto(d, 625, 36, "Eclipse total   /   Jaén   ·   26 de junio de 2029", 27)
    for j, hora in enumerate(("02:30", "03:24", "04:00", "05:22", "06:33")):
        l = a.luna(instante("2029-06-26 " + hora))
        poner(im, 125+250*j, 168, l)
        texto(d, 125+250*j, 285, hora, 21)
        texto(d, 125+250*j, 317, ("Sin sombra", "Penumbra", "Parcial", "Totalidad", "Parcial")[j], 17, "#acc6ea")
        assert l["alt"] > 0
    im.save(SAL / "eclipse.png")


def tamanos(a):
    l = a.luna(instante("2026-12-19 21:05"))
    im = Image.new("RGB", (840, 195), "#090f1b")
    d = ImageDraw.Draw(im)
    texto(d, 420, 26, "Tamaño a 1080p   /   19 dic 2026   ·   21:05", 21)
    for j, f in enumerate((1., 2., 2.5)):
        r = luna.radio(l, dict(TAMANO_LUNA=f))
        poner(im, 140+280*j, 98, l, r)
        texto(d, 140+280*j, 162, f"×{f:g}   ·   {round(2*r)} px".replace(".", ","), 18)
    im.save(SAL / "tamano.png")
    assert luna.radio(dict(l, dist=357000), {}) > luna.radio(l, {}) > luna.radio(dict(l, dist=406000), {})
    assert luna.radio(dict(l, alt=1), {}) > luna.radio(l, {})
    assert luna.color(4, 1)[1] < luna.color(4)[1] < luna.color(60)[1]
    assert luna.textura().shape == (256, 512)


if __name__ == "__main__":
    SAL.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=SAL) as tmp:
        astro.CACHE_NPZ, astro.CACHE_JSON = Path(tmp)/"astro.npz", Path(tmp)/"astro.json"
        astro.calcular(instante("2026-12-01 00:00"), 35)
        a = astro.Astro()
        fases(a)
        eclipse(a)
        tamanos(a)
