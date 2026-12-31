#!/usr/bin/env python3
"""R5: textura() de verdad (las demás pruebas la cambian por una de mentira) con todo lo que puede llegarle: float, 8 bits,
trozos de otros arrays. Lo que se lee de vuelta es lo que se dio.
  LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so XDG_STATE_HOME=$(mktemp -d) python3 pruebas/r5_texturas.py"""
import sys
from pathlib import Path

import numpy as np

sys.argv = sys.argv[:1]
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import cielo as cl  # noqa: E402
import cielo_vivo as cv  # noqa: E402

cv.Gtk.init()
mal = 0


def leer(t):
    d = cv.Gdk.TextureDownloader.new(t)
    d.set_format(cv.Gdk.MemoryFormat.R8G8B8A8_PREMULTIPLIED)
    datos, paso = d.download_bytes()
    return np.frombuffer(datos.get_data(), np.uint8).reshape(t.get_height(), paso // 4, 4)[:, : t.get_width()]


f = np.random.default_rng(1).random((37, 53, 4)).astype(np.float32)
f[..., :3] *= f[..., 3:]
u = cl.en_8bits(f)
for nombre, a, espera in (("float32", f, u), ("float16", f.astype(np.float16), None), ("8 bits", u, u), ("un trozo de 8 bits", u[4:20, 8:40], u[4:20, 8:40]),
                          ("8 bits, a saltos", u[::2, ::2], u[::2, ::2])):
    try:
        b = leer(cv.textura(a))
        bien = b.shape == a.shape and (espera is None or np.array_equal(b, espera))
    except Exception as e:  # noqa: BLE001
        bien, nombre = False, f"{nombre}: {type(e).__name__}: {e}"
    mal += not bien
    print("  bien " if bien else "  MAL  ", nombre)
import time  # noqa: E402
g = np.zeros((1300, 5068, 4), np.uint8)  # (las estrellas débiles de la panorámica: cada 10 s)
t0 = time.perf_counter()
cv.textura(g)
ms = (time.perf_counter() - t0) * 1000
mal += ms > 120
print("  bien " if ms <= 120 else "  MAL  ", f"una de 26 MB en {ms:.0f} ms")
print("FALLOS:", mal)
sys.exit(bool(mal))
