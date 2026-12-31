#!/usr/bin/env python3
"""Una panorámica tal como se ve en la mesa: cada monitor, con su imagen, a su tamaño físico (a la densidad del de
referencia) y donde está según la calibración, con el hueco entre medias.

  python3 pruebas/mesa.py SALIDA.png IMG_eDP-1 IMG_HDMI-A-1 [...]   (en el orden de calibracion.disposicion())

Con la calibración del estado de verdad (con otro XDG_STATE_HOME, la de sin calibrar).
"""
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import calibracion as cb  # noqa: E402

MESA = (88, 78, 68)


def componer(imgs, disp=None):
    disp = disp or cb.disposicion()
    x0, y0, x1, y1 = cb.caja(disp)
    ref = disp[0]["mm_px"]
    out = Image.new("RGB", (round((x1 - x0) / ref), round((y1 - y0) / ref)), MESA)
    for d, im in zip(disp, imgs):
        im = im.convert("RGB").resize((round(d["ancho_mm"] / ref), round(d["alto_mm"] / ref)), Image.LANCZOS)
        out.paste(im, (round((d["x_mm"] - x0) / ref), round((d["y_mm"] - y0) / ref)))
    return out


if __name__ == "__main__":
    componer([Image.open(f) for f in sys.argv[2:]]).save(sys.argv[1])
