"""filtros.py da lo mismo que scipy.ndimage, bit a bit, y no lo carga. python3 pruebas/m_filtros.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import numpy as np
import filtros

r = np.random.default_rng(3)
casos = []
for forma in ((97, 141), (221, 179), (12, 9), (140, 150, 3)):
    a = r.random(forma).astype(np.float32) * (r.random(forma) > 0.6)
    s = (0.7, 0.7, 0) if len(forma) == 3 else 1.9
    casos.append(("gaussian_filter", (a, s), {}))
    if len(forma) == 2:
        casos += [("gaussian_filter", (a, 0.5), {}), ("shift", (a, (1.3, -2.45)), dict(order=1, mode="constant")),
                  ("shift", (a, (-3.0, 0.2)), dict(order=1, mode="constant")), ("label", (a > 0.4,), {})]
nuestros = [getattr(filtros, n)(*a) for n, a, _ in casos]
assert "scipy.ndimage" not in sys.modules, "ha cargado scipy.ndimage"
from scipy import ndimage
mal = 0
for (n, a, kw), v in zip(casos, nuestros):
    w = getattr(ndimage, n)(*a, **kw)
    ok = (np.array_equal(v[0], w[0]) and v[1] == w[1]) if n == "label" else (np.array_equal(v, w) and v.dtype == w.dtype)
    mal += not ok
    if not ok:
        print("DISTINTO", n, a[0].shape, a[1:], np.abs(np.asarray(v[0] if n == "label" else v, float) - (w[0] if n == "label" else w)).max())
print(f"{len(casos) - mal}/{len(casos)} iguales")
sys.exit(bool(mal))
