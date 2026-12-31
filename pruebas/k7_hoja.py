#!/usr/bin/env python3
"""Resumen y recortes de las capturas de k7_vista.sh, con enlaces a los originales."""
from types import SimpleNamespace

import numpy as np
from PIL import Image, ImageDraw

from k7_luna import SAL, instante, texto
import astro
import escena
import rutas

CASOS = [
    ("dia", "Día", "2027-05-28 09:30"),
    ("crepusculo", "Crepúsculo", "2027-12-03 18:20"),
    ("noche", "Noche", "2027-03-22 23:00"),
    ("orto", "Salida de la Luna", "2027-03-23 21:40"),
    ("roja", "Eclipse total", "2029-06-26 05:22"),
]


def main():
    a = astro.Astro()
    resumen = Image.new("RGB", (1760, 5*392+68), "#090f1b")
    d = ImageDraw.Draw(resumen)
    texto(d, 325, 32, "Un monitor", 25)
    texto(d, 1115, 32, "Panorámica física", 25)
    texto(d, 1650, 32, "Detalle ×2", 22)
    html = ['''<!doctype html><html lang="es"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>K7 · La Luna en Jaén</title>
    <style>body{background:#090f1b;color:#e5edf8;font:17px system-ui;margin:4%;max-width:1800px}
    article{display:grid;grid-template-columns:37fr 63fr;gap:12px}img{width:100%;display:block}
    h2{margin-top:2em;font-size:1.2em}a{color:#acc6ea}p{color:#b2c7df}
    @media(max-width:780px){article{display:block}img{margin-bottom:10px}}</style>
    <h1>La Luna en Jaén</h1><p>Un monitor y panorámica física con la separación de la mesa.
    Pulsa una captura para verla a tamaño completo. Las horas son de Jaén.</p>''']
    with np.load(rutas.FRAMES/"uno/eDP-1/cielo.npz") as datos:
        c = SimpleNamespace(proy=datos["proy"], perfil=datos["perfil"], W=1920, H=1080)
    for j, (nombre, etiqueta, fecha) in enumerate(CASOS):
        l = a.luna(instante(fecha))
        y = 68 + j*392
        titulo = f'{etiqueta}   ·   {fecha[8:10]}/{fecha[5:7]}/{fecha[:4]}   ·   {fecha[11:]}'
        texto(d, 319, y+20, titulo, 20, "#acc6ea")
        html.append(f"<h2>{titulo}</h2><article>")
        for modo, ancho, inicio in (("uno", 586, 26), ("pano", 880, 630)):
            fichero = f"{modo}_{nombre}.png"
            html.append(f'<a href="{fichero}"><img src="{fichero}" alt="{etiqueta} · {modo}"></a>')
            im = Image.open(SAL/fichero)
            im.load()
            alto = round(ancho*im.height/im.width)
            resumen.paste(im.resize((ancho, alto), Image.Resampling.LANCZOS), (inicio, y+45+(330-alto)//2))
            if modo == "uno":
                x, cy = map(round, escena.a_pantalla(c, l["alt"], l["az"]))
                detalle = im.crop((x-52, cy-52, x+52, cy+52))
                resumen.paste(detalle.resize((208, 208), Image.Resampling.LANCZOS), (1546, y+106))
        html.append("</article>")
    for f, titulo in (("fases", "Ocho fases"), ("eclipse", "El paso de la sombra"), ("tamano", "Diámetro a 1080p")):
        html.append(f'<h2>{titulo}</h2><a href="{f}.png"><img style="max-width:{Image.open(SAL/(f+".png")).width}px" src="{f}.png" alt="{titulo}"></a>')
    (SAL/"index.html").write_text("".join(html) + "</html>")
    resumen.save(SAL/"capturas.jpg", quality=96, subsampling=0)


if __name__ == "__main__":
    main()
