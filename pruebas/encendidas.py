#!/usr/bin/env python3
"""Las nubes encendidas por los destellos (mundo.nubes_encendidas): el shader frente a numpy, con varios focos y cielos.
  LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so XDG_STATE_HOME=<temporal> python3 pruebas/encendidas.py"""
import sys
import time
from pathlib import Path

import numpy as np

sys.argv = ["cielo_vivo.py"]
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import cielo as cl  # noqa: E402
import cielo_vivo as cv  # noqa: E402
from nubes_reales import Campos  # noqa: E402
import gpu  # noqa: E402

cv.estado_monitores = lambda: {m: (False, False) for m in ("eDP-1", "HDMI-A-1")}
v = cv.CieloVivo(None)
c, real = v.cielo_de("eDP-1")
mu = cv.mundo.Mundo(c, v.astro, cv.avisos.config().get("mundo", {}), real)
nr, gpu._estado["fallo"] = mu.nubes_r, None
mu.f_dia = 0.0
for cob in ({"bajas": 0.5, "medias": 0.3, "altas": 0.2}, {"bajas": 1.0, "medias": 0.8, "altas": 0.6}, {"bajas": 0.4}):
    campos = nr._campos(0.0, 0.0, cob, 0.0)
    nr.campos = Campos(0.0, 0.0, cob, {k: (x[0], None, None) for k, x in campos.items()}, {}, None, "gpu", nr.cine)
    for corrido, focos in ((0.0, [(900, 400)]), (37.3, [(2500, 300), (4200, 700)]), (-250.0, [(300 * i, 60 * i) for i in range(14)])):
        nr.Xoff = corrido
        luces = [("cielo", (1.0, 0.8 - 0.03 * i, 0.4 + 0.04 * i), 0.12, x, y) for i, (x, y) in enumerate(focos)]
        ims, ts = [], []
        for con in (False, True):
            gpu._estado["caidas"] = set() if con else {"encendidas"}
            for _ in range(5):
                mu._tapa_q = None
                a = time.perf_counter()
                s = mu.nubes_encendidas(1.0, luces)
                if not con:
                    cv.textura(s[0].arr)
                ms = (time.perf_counter() - a) * 1000
            ts.append(ms)
            ims.append(cl.en_8bits(s[0].arr) if not con else np.rint(s[0].arr * 255).astype(np.uint8))
        d = np.abs(ims[0].astype(int) - ims[1].astype(int))
        print(f"{cob} · {len(focos)} focos · corrido {corrido}: máx {d.max()} niveles · con más de 1: {(d.max(-1) > 1).mean() * 100:.3f} % · "
              f"pintado hasta {ims[0].max()} y {ims[1].max()} · numpy {ts[0]:.0f} ms, shader {ts[1]:.1f} ms · caídas {gpu._estado['caidas']}")
