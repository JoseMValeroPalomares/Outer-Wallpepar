#!/usr/bin/env python3
"""R8: mapa_luces calculado solo donde llega la luz, frente a la escena entera (git show REV:src/cielofisico.py).
  python3 pruebas/r8_luces.py [REV=HEAD]"""
import subprocess
import sys
import time
import types
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AQUI / "src"))
import cielofisico as cf  # noqa: E402

src = subprocess.run(["git", "show", f"{(sys.argv + ['HEAD'])[1]}:src/cielofisico.py"], cwd=AQUI, capture_output=True, text=True, check=True).stdout
antes = types.ModuleType("antes")
antes.__file__ = cf.__file__
exec(compile(src, "antes", "exec"), antes.__dict__)
c = types.SimpleNamespace(k=1.5826, y0=1090, W=5068, H=1709)
hb, wb = 619, 5068
r = np.random.default_rng(3)
xs = np.linspace(780, 5060, 330)
bomb = [(float(x), 1240 + 0.06 * max(0, x - 3000) + float(r.normal(0, 4))) for x in xs]
fallos = 0
for nombre, b, f in (("guirnalda y farol", bomb, (545.0, 1262.0)), ("solo farol, en el borde", [], (6.0, 1580.0)), ("nada", [], None)):
    t0 = time.perf_counter()
    x = antes.mapa_luces(c, hb, wb, b, f)
    t1 = time.perf_counter()
    y = cf.mapa_luces(c, hb, wb, b, f)
    t2 = time.perf_counter()
    d = np.abs(x.astype(np.float32) - y.astype(np.float32)).max()
    ok = d < 1 / 512
    fallos += not ok
    print(f"{'bien' if ok else 'MAL '} {nombre}: máx {x.max():.3f}, diferencia máx {d:.6f} (un nivel: 0.0039) · {1000 * (t1 - t0):.0f} → {1000 * (t2 - t1):.0f} ms")
print(fallos, "fallos")
sys.exit(fallos > 0)
