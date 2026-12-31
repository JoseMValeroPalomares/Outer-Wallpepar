#!/usr/bin/env python3
"""Comparativa de los tres apoyos. Primero k8_vista.sh y k8_rutina.py."""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

SAL = Path(__file__).resolve().parent / "salidas/k8/papel"
SITIOS = {"farola": "A   ·   Al pie de la farola", "tronco": "B   ·   Contra el tronco", "roca": "C   ·   Sobre la roca"}
HORAS = {"dia": "Día", "crepusculo": "Crepúsculo", "noche": "Noche", "nieve": "Nieve"}
FONDO = "#10141c"


def texto(im, x, y, s, tam=24):
    fuente = ImageFont.truetype("NotoSans-Regular.ttf", tam)
    ImageDraw.Draw(im).text((x, y), s, font=fuente, anchor="mm", fill="#f3e5cd")


def comparar(hora):
    hoja = Image.new("RGB", (1920, 1150), FONDO)
    texto(hoja, 290, 35, "Un monitor")
    texto(hoja, 990, 35, "Panorámica física")
    texto(hoja, 1660, 35, f"Detalle   /   {HORAS[hora]}")
    for i, (sitio, titulo) in enumerate(SITIOS.items()):
        y = 71+i*357
        for modo, inicio, ancho in (("uno", 20, 540), ("pano", 576, 810)):
            with Image.open(SAL/f"{modo}_{hora}_{sitio}.png") as im:
                alto = round(ancho*im.height/im.width)
                hoja.paste(im.resize((ancho, alto), Image.Resampling.LANCZOS), (inicio, y+(304-alto)//2))
                if modo == "uno":
                    x = (225, 390, 320)[i]
                    cy = (887, 907, 964)[i]
                    crop = im.crop((x-136, cy-86, x+136, cy+86))
                    hoja.paste(crop.resize((480, 304), Image.Resampling.LANCZOS), (1418, y))
        texto(hoja, 1660, y+327, titulo, 21)
    hoja.save(SAL/f"{hora}.jpg", quality=96, subsampling=0)


def detalles():
    hoja = Image.new("RGB", (1488, 1072), FONDO)
    for i, (sitio, titulo) in enumerate(SITIOS.items()):
        x = i*494+10
        texto(hoja, x+240, 33, titulo)
        for j, (hora, nombre) in enumerate(HORAS.items()):
            y = j*246 + 65
            with Image.open(SAL/f"uno_{hora}_{sitio}.png") as im:
                centro = (226, 390, 320)[i]
                cy = (887, 907, 965)[i]
                recorte = im.crop((centro-173, cy-86, centro+173, cy+87))
                hoja.paste(recorte.resize((480, 240), Image.Resampling.LANCZOS), (x, y))
    hoja.save(SAL/"apoyos.jpg", quality=97, subsampling=0)


def galeria():
    html = ['''<!doctype html><html lang="es"><meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>K8 · El calendario del campamento</title>
    <style>body{background:#10141c;color:#ede5d8;font:17px system-ui;margin:3vw}
    img{display:block;width:100%}article{display:grid;grid-template-columns:37fr 63fr;gap:12px}
    h2{margin-top:2em}h3{font-weight:500}a{color:#efc689;margin-right:2em}article a{margin:0}
    @media(max-width:820px){article{display:block}img{margin-bottom:10px}}</style>
    <h1>El calendario del campamento</h1>
    <p>Un monitor a la izquierda y la panorámica a la derecha. Pulsa cualquier imagen para abrir el original.</p>''']
    for hora, nombre in HORAS.items():
        html.append(f'<a href="#{hora}">{nombre}</a>')
    html.append('<a href="semana.png">Pictogramas</a><p><a href="apoyos.jpg"><img src="apoyos.jpg" alt="Detalle de los tres apoyos"></a></p>')
    for hora, nombre in HORAS.items():
        html.append(f'<h2 id="{hora}">{nombre}</h2>')
        for sitio, titulo in SITIOS.items():
            html.append(f"<h3>{titulo}</h3><article>")
            for modo in ("uno", "pano"):
                f = f"{modo}_{hora}_{sitio}.png"
                html.append(f'<a href="{f}"><img loading="lazy" src="{f}" alt="{titulo} · {nombre} · {modo}"></a>')
            html.append("</article>")
    (SAL/"index.html").write_text("".join(html)+"</html>")


if __name__ == "__main__":
    for hora in sys.argv[1:] or HORAS:
        comparar(hora)
    if not sys.argv[1:]:
        detalles()
        galeria()
