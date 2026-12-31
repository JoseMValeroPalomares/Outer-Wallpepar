#!/usr/bin/env python3
"""¿Se ve cada evento del menú con este tiempo? El mismo evento, en su mejor momento (menu_escenas.CASOS), con la escena de
ese tiempo y sin él: cuántos niveles cambia lo que más cambia y en cuántos píxeles se nota. De aquí sale
menu_arbol.SE_VE (el aviso del menú).
  LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so XDG_STATE_HOME=<temporal> python3 pruebas/se_ve.py SALIDA.json "95 85 40 35 250 lluvia=9" [HH:MM] [a,b,c] [--fotos]"""
import datetime as dt
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
sal, tiempo = Path(sys.argv[1]), sys.argv[2]
hora = dt.time(*map(int, sys.argv[3].split(":"))) if len(sys.argv) > 3 and sys.argv[3] != "-" else None
solo = sys.argv[4].split(",") if len(sys.argv) > 4 else None
FOTOS = "--fotos" in sys.argv
tmp = tempfile.mkdtemp()
sys.argv = ["menu_escenas.py", tmp, "--eventos"]
import numpy as np  # noqa: E402
import menu_arbol as arbol  # noqa: E402
import menu_escenas as me  # noqa: E402

me.SOLO = solo or [arbol.clave(a) for _g, _t, li in arbol.EVENTOS for a, *_ in li]
ruta = me.tiempo_.PRUEBA


class Fijo:
    """prueba_tiempo con el tiempo de esta prueba, pida lo que pida menu_escenas."""
    def write_text(self, _t): return ruta.write_text(tiempo)  # noqa: E301, E704
    def __getattr__(self, n): return getattr(ruta, n)  # noqa: E301, E704
    def __fspath__(self): return str(ruta)  # noqa: E301, E704


me.tiempo_.PRUEBA = Fijo()
for q in me.CASOS.values():
    q.pop("marco", None)
    q.pop("estrella", None)
    if hora:
        q.pop("hora", None)
if hora:
    me.NOCHE = hora
R = {}
ahora = [None, None, None]


def mirar(im, img, base, ancho=420):
    d = np.abs(img - base).max(axis=2) * 255
    ahora[1:] = [img, base]
    ahora[0] = (float(np.sort(d.ravel())[-40:].mean()), int((d > 8).sum()))
    return me.marco_px(im, (0, 0, 1))


def guardar(im, nombre):
    R[nombre[3:]] = ahora[0]
    print(f"{nombre[3:]:22} cambia {ahora[0][0]:5.0f} niveles · {ahora[0][1]:7d} px", flush=True)
    sal.write_text(json.dumps(R, ensure_ascii=False, indent=1))
    if FOTOS:  # (con el evento | sin él)
        me.Image.fromarray((np.concatenate(ahora[1:], 1) * 255 + 0.5).astype(np.uint8)).save(sal.with_name(f"{sal.stem}_{nombre[3:]}.png"))


me.donde_pasa, me.guardar = mirar, guardar
me.tiempo_.ESTADO.mkdir(parents=True, exist_ok=True)
me.main_eventos()
