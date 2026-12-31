#!/usr/bin/env python3
"""La letra en movimiento a 30 fps sobre el cielo nocturno quieto: el barrido, la columna que se desliza, un silencio con sus
tres puntos y un verso de dos filas. Primero ejecutar k9_vista.sh uno noche. Coloca a subpíxel, como GTK."""
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import cairo
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"src"))
import cielo
import letras
import rutas
import versos

SAL = rutas.SALIDAS / "k9"
FPS = 30
# Gustavo Adolfo Bécquer, Rima LIII (dominio público)
LETRA = letras.Letra("""[00:03.40]<00:03.40>Vol<00:03.77>ve<00:04.18>rán <00:04.95>las <00:05.35>oscuras <00:06.17>golon<00:06.68>drinas<00:07.26>
[00:07.40]en tu balcón sus nidos a colgar,
[00:10.40]
[00:14.20]pero aquellas que el vuelo refrenaban tu hermosura y mi dicha a contemplar,
[00:19.00]aquellas que aprendieron nuestros nombres…
[00:22.00]esas… ¡no volverán!
[00:24.50]""")


def pintar(fondo, sprites):
    """Los sprites sobre el fondo con cairo: posición, escala y opacidad sin redondeos."""
    h, w = fondo.shape[:2]
    lienzo = np.zeros((h, w, 4), np.uint8)
    lienzo[..., :3] = (np.clip(fondo, 0, 1)*255+.5).astype(np.uint8)[..., ::-1]
    surf = cairo.ImageSurface.create_for_data(lienzo, cairo.FORMAT_RGB24, w, h)
    ctx = cairo.Context(surf)
    for s in sprites:
        a = s.arr if s.arr.dtype == np.uint8 else cielo.en_8bits(s.arr)
        bgra = np.ascontiguousarray(a[..., [2, 1, 0, 3]])
        ctx.save()
        ctx.translate(s.x, s.y)
        ctx.scale(s.escala, s.escala)
        ctx.set_source_surface(cairo.ImageSurface.create_for_data(bgra, cairo.FORMAT_ARGB32, a.shape[1], a.shape[0]))
        ctx.paint_with_alpha(s.opacidad)
        ctx.restore()
    surf.flush()
    return lienzo[..., 2::-1]


def main():
    fondo = np.load(SAL/"fondo_versos.npy")
    v = versos.Versos(SimpleNamespace(W=1920, H=1080, k=1.), rutas.FRAMES/"uno/eDP-1")
    pista = letras.Pista("Rima LIII", "Gustavo Adolfo Bécquer", "Rimas", 27)
    alto, ancho = fondo.shape[:2]
    muestra = {round(s*FPS) for s in (2., 5.7, 7.35, 7.5, 9., 12.4, 16.6, 22.9)}
    recortes = []
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pixel_format", "rgb24", "-s", f"{ancho}x{alto}",
           "-framerate", str(FPS), "-i", "-", "-an", "-c:v", "libx264", "-threads", "4", "-crf", "15",
           "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(SAL/"canto.mp4")]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as video:
        for i in range(26*FPS):
            t = i/FPS
            rgb = pintar(fondo, v.sprites(t, letras.Lectura(pista, t, True, t), LETRA, "alto", False))
            video.stdin.write(rgb.tobytes())
            if i in muestra:
                recortes.append(rgb[60:360, 100:1000].copy())
        video.stdin.close()
        if video.wait():
            raise SystemExit("No se pudo codificar el vídeo")
    Image.fromarray(np.vstack([np.hstack(recortes[i:i+2]) for i in range(0, len(recortes), 2)])).save(SAL/"barrido.png")


if __name__ == "__main__":
    main()
