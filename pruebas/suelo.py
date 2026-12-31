#!/usr/bin/env python3
"""La luz de los eventos en el suelo (cielofisico.punto_gpu y plana_gpu): el shader frente a numpy, seco, mojado y nevado.
  LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so XDG_STATE_HOME=<temporal> python3 pruebas/suelo.py"""
import sys
import time
from pathlib import Path

import numpy as np

sys.argv = ["cielo_vivo.py"]
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import cielo_vivo as cv  # noqa: E402
import cielofisico as cf  # noqa: E402
import gpu  # noqa: E402
from toqueteo_util import descargar  # noqa: E402

cf.EN_HILO = False
cv.estado_monitores = lambda: {m: (False, False) for m in ("eDP-1", "HDMI-A-1")}
v = cv.CieloVivo(None)
c, real = v.cielo_de("eDP-1")
mu = cv.mundo.Mundo(c, v.astro, cv.avisos.config().get("mundo", {}), real)
L, i = mu.luz, 0.12
cub = np.tile(np.linspace(0, 1, c.W, dtype=np.float32), (c.H - int(c.y0), 1))
for nieve in (None, (0.5, lambda: cub)):
    c.nieve_suelo = lambda n=nieve: n
    for xq, moj, col in ((None, 0.0, (0.3, 1.0, 0.5)), (900.0, 0.0, (1.0, 0.8, 0.4)), (3800.0, 1.0, (1.0, 0.95, 0.8)), (2500.0, 0.5, (0.5, 0.7, 1.0))):
        a = time.perf_counter()
        rgb = L.luz_punto(xq, moj) * np.asarray(col, np.float32)
        m = float(rgb.max()) or 1.0
        cv.textura(np.concatenate([rgb / m, np.zeros(rgb.shape[:2] + (1,), np.float32)], -1))
        b = time.perf_counter()
        tex, m2 = L.punto_gpu(xq, moj, col, 0, (xq, moj, col, nieve is None))
        e = time.perf_counter()
        d = np.abs(rgb * i - descargar(tex)[..., :3] * m2 * i) * 255
        print(f"evento · nieve {nieve is not None} · x {xq} · mojado {moj}: en pantalla, máx {d.max():.2f} niveles, media {d.mean():.3f} · "
              f"máximo {m:.3f} y {m2:.3f} · numpy {(b - a) * 1000:.0f} ms, shader {(e - b) * 1000:.1f} ms")
for xq, col in ((None, (1.0, 0.5, 0.3)), (1200.0, (1.0, 1.0, 1.0))):
    a = time.perf_counter()
    cv.textura_luz(c.luz_cielo, col, None if xq is None else c.cerca_x(xq))
    b = time.perf_counter()
    rgb = np.asarray(c.luz_cielo, np.float32) * np.asarray(col, np.float32) * (1 if xq is None else c.cerca_x(xq)[None, :, None])
    e = time.perf_counter()
    tex, m2 = L.plana_gpu(xq, col, 1, (xq, col))
    f = time.perf_counter()
    d = np.abs(rgb * i - descargar(tex)[..., :3] * m2 * i) * 255
    print(f"cielo · x {xq}: en pantalla, máx {d.max():.2f} niveles · máximo {rgb.max():.3f} y {m2:.3f} · numpy {(b - a) * 1000:.0f} ms, shader {(f - e) * 1000:.1f} ms")
print("caídas:", gpu._estado["caidas"] or "ninguna")
