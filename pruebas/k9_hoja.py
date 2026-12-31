#!/usr/bin/env python3
"""Comparar tres alturas con el mismo par de versos, incluida la panorámica física."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

SAL = Path(__file__).resolve().parent / "salidas/k9"
SITIOS = {"alto": "A · Arriba", "medio": "B · A media altura", "bajo": "C · Sobre el árbol"}
HORAS = {"dia": "Día", "crepusculo": "Crepúsculo", "noche": "Noche"}
FONDO = "#10141c"


def titulo(im, x, y, s, tam=24):
    fuente = ImageFont.truetype("NotoSans-Regular.ttf", tam)
    ImageDraw.Draw(im).text((x, y), s, font=fuente, anchor="mm", fill="#f3e5cd")


def main():
    html = ['''<!doctype html><html lang="es"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>K9 · Versos en el cielo</title>
    <style>body{background:#10141c;color:#ede5d8;font:17px system-ui;margin:3vw}
    img{display:block;width:100%}article{display:grid;grid-template-columns:37fr 63fr;gap:12px}
    h2{margin-top:2em}h3{font-weight:500}a{color:#efc689;margin-right:2em}article a{margin:0}
    @media(max-width:820px){article{display:block}img{margin-bottom:10px}}</style>
    <h1>Versos en el cielo</h1>
    <p>Simulación local con la Rima LIII de Bécquer. Un monitor a la izquierda y la panorámica a la derecha.
    Pulsa una imagen para verla a tamaño completo.</p>''']
    for hora, rotulo in HORAS.items():
        html.append(f'<a href="#{hora}">{rotulo}</a>')
    html.append('<a href="elegida.jpg">A · JetBrains Mono Bold</a>')
    if (SAL/"canto.mp4").exists():
        html.append('<p><video controls muted loop preload="metadata" style="max-width:100%" '
                    'src="canto.mp4" aria-label="Barrido de luz de los versos"></video></p>')
    elegida = Image.new("RGB", (1840, 1318), FONDO)
    titulo(elegida, 365, 37, "A   ·   Un monitor")
    titulo(elegida, 1280, 37, "Panorámica física")
    grid = Image.new("RGB", (1650, 1050), FONDO)
    for i, rotulo in enumerate(SITIOS.values()):
        titulo(grid, 275+550*i, 34, rotulo)
    for j, (hora, rotulo) in enumerate(HORAS.items()):
        html.append(f'<h2 id="{hora}">{rotulo}</h2>')
        hoja = Image.new("RGB", (2040, 1300), FONDO)
        titulo(hoja, 336, 35, f"Un monitor · {rotulo}")
        titulo(hoja, 1355, 35, "Panorámica física")
        for i, (sitio, nombre) in enumerate(SITIOS.items()):
            html.append(f'<h3>{nombre}</h3><article>')
            y = 60+413*i
            for modo, inicio, ancho in (("uno", 12, 664), ("pano", 692, 1330)):
                f = f"{modo}_{hora}_{sitio}.png"
                html.append(f'<a href="{f}"><img loading="lazy" src="{f}" alt="{nombre} · {rotulo} · {modo}"></a>')
                with Image.open(SAL/f) as im:
                    if sitio == "alto":
                        a = 704 if modo == "uno" else 1072
                        mini = im.resize((a, round(im.height*a/im.width)), Image.Resampling.LANCZOS)
                        elegida.paste(mini, (14 if modo == "uno" else 748, 70+j*416+(396-mini.height)//2))
                    if modo == "uno":
                        grid.paste(im.resize((540, 304), Image.Resampling.LANCZOS), (5+550*i, 64+j*328))
                    thumb = im.resize((ancho, round(im.height*ancho/im.width)), Image.Resampling.LANCZOS)
                    if modo == "pano":
                        thumb.thumbnail((1330, 392), Image.Resampling.LANCZOS)
                    hoja.paste(thumb, (inicio+(ancho-thumb.width)//2, y))
            html.append("</article>")
            titulo(hoja, 344, y+390, nombre, 21)
        hoja.save(SAL/f"{hora}.jpg", quality=96, subsampling=0)
    grid.save(SAL/"ubicaciones.jpg", quality=96, subsampling=0)
    elegida.save(SAL/"elegida.jpg", quality=97, subsampling=0)
    (SAL/"index.html").write_text("".join(html)+"</html>")


if __name__ == "__main__":
    main()
