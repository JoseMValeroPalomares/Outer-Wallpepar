#!/usr/bin/env python3
"""Fase R, R5: lo que ahora cuesta menos se ve igual. Cada caso pinta una pieza suelta con un árbol del código, compuesta
como GTK sobre un cielo casi negro, y apunta lo que tarda en el hilo del dibujo. Se guarda con cada árbol y se comparan.
  … OUTER_FRAMES=<con estrellas reales> python3 pruebas/r5_iguales.py guardar ÁRBOL SALIDA.pkl [caso…]
  python3 pruebas/r5_iguales.py comparar ANTES.pkl AHORA.pkl"""
import pickle
import sys
import time
from pathlib import Path

import numpy as np


def comparar(a, b):
    a, b = (pickle.loads(Path(p).read_bytes()) for p in (a, b))
    mal = 0
    for n in [n for n in a if n in b]:
        if isinstance(a[n], str) or isinstance(b[n], str):
            print(f"  MAL   {n}: antes {a[n] if isinstance(a[n], str) else 'bien'} · ahora {b[n] if isinstance(b[n], str) else 'bien'}")
            mal += 1
            continue
        (x, tx), (y, ty) = a[n], b[n]
        d = [np.abs(p.astype(int) - q.astype(int)).max(-1) if p.shape == q.shape else np.full((1, 1), 999) for p, q in zip(x, y)]
        maxi, mas1 = max(int(v.max()) for v in d), sum(int((v > 2).sum()) for v in d)
        pintado = max(int(v.max()) for v in x)
        bien = len(x) == len(y) and (maxi <= 4 or maxi <= 8 and mas1 < 250) and pintado > 12  # (8 bits varias veces, el borde de un trazo)
        mal += not bien
        print(f"  {'bien' if bien else 'MAL '}  {n:<28} máx {maxi} niveles · {mas1} px de más de 2 (de {sum(v.size for v in d) / 1e6:.0f} M; "
              f"lo pintado llega a {pintado}) · {np.mean(tx):6.1f} → {np.mean(ty):6.1f} ms (el peor, {max(tx):.0f} → {max(ty):.0f})")
    print("FALLOS:", mal)
    return mal


def guardar(arbol, sal, casos):
    for d in ("pruebas", "src"):
        sys.path.insert(0, str(Path(arbol).resolve() / d))
    import restos
    import cielo as cl
    import cielo_vivo as cv
    import generate as g
    cv.textura = restos.Tex
    v, c, real = restos.nueva()
    T0 = 1.8e9 // g.SEGUNDOS_CICLO * g.SEGUNDOS_CICLO
    NOCHE = 1801000800.0  # (2027-01-27 a las 00:00 en Jaén, en UTC 23:00 del 26)
    fondo = np.full((c.H, c.W, 3), 0.03, np.float32)
    rng = lambda n=5: np.random.default_rng(n)  # noqa: E731
    out = {}

    def foto(sprites):
        nodos = []
        for s in sprites:
            if s is None:
                continue
            a = s.arr if s.arr.dtype == np.uint8 else cl.en_8bits(s.arr)
            h, w = a.shape[:2]
            nodos.append((restos.Tex(a), s.x, s.y, w * s.escala, h * s.escala, s.opacidad, getattr(s, "bandas", None)))
        return np.round(restos.componer(nodos, fondo) * 255).astype(np.uint8)

    def caso(nombre, pasos):
        """pasos: generador de listas de sprites; se cronometra cada una."""
        if casos and not any(x in nombre for x in casos):
            return
        try:
            ims, ts = [], []
            it = iter(pasos())
            while True:
                t0 = time.perf_counter()
                try:
                    sp = next(it)
                except StopIteration:
                    break
                ts.append((time.perf_counter() - t0) * 1000)
                ims.append(foto(sp))
            out[nombre] = (ims, ts)
            print(f"{nombre}: {len(ims)} fotos, {np.mean(ts):.1f} ms", flush=True)
        except Exception as e:  # noqa: BLE001
            import traceback
            traceback.print_exc()
            out[nombre] = f"{type(e).__name__}: {e}"

    import r5_casos
    r5_casos.todos(caso, c, rng, T0, NOCHE, v)
    r5_casos.ultimos(caso, c, rng, T0, NOCHE, v)
    Path(sal).write_bytes(pickle.dumps(out))


if __name__ == "__main__":
    orden, resto = sys.argv[1], sys.argv[2:]
    sys.argv = sys.argv[:1]
    sys.path.append(str(Path(__file__).resolve().parent))
    sys.exit(bool(comparar(*resto)) if orden == "comparar" else guardar(resto[0], resto[1], resto[2:]))
