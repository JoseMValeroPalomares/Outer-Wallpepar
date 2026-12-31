#!/usr/bin/env python3
"""outer-volumen: la conversión, el comando, la mezcla (al 50 %, idéntica a la de siempre; al cambiar, sin chasquidos) y la
barra de verdad unos segundos en pantalla, movida por código. Estado temporal y sin que se oiga nada.
  LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so python3 pruebas/volumen.py [CARPETA para las capturas]"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent.parent
tmp = tempfile.TemporaryDirectory()
os.environ["XDG_STATE_HOME"] = tmp.name
os.environ["AMBIENTE_MUDO"] = "1"
sys.path.insert(0, str(AQUI / "src"))
import numpy as np  # noqa: E402

import ambiente  # noqa: E402
import avisos  # noqa: E402
import volumen as v  # noqa: E402

fallos = 0


def ver(ok, que):
    global fallos
    fallos += not ok
    print("ok  " if ok else "MAL ", que, flush=True)


ver(v.a_volumen(50) == 0.12 and v.a_pct(0.12) == 50, "50 % = el volumen de siempre (0,12)")
ver(all(v.a_pct(v.a_volumen(p)) == p for p in range(101)), "ida y vuelta de 0 a 100")


def orden(*a):
    r = subprocess.run([str(AQUI / "bin" / "outer-volumen"), *a], capture_output=True, text=True, timeout=20)
    return r.returncode, r.stdout.strip()


F = Path(tmp.name) / "outer-wallpaper" / "ajustes.json"
ver(orden("estado")[0] == 0 and not F.exists(), "«estado» no escribe nada")
F.parent.mkdir(exist_ok=True)
F.write_text('{"mundo": {"luna": true}, "contemplacion": {"sonido": false, "sonido_ambiente": false}}')
orden("70")
d = json.loads(F.read_text())
ver(d["contemplacion"] == {"sonido": True, "sonido_ambiente": False, "volumen": v.a_volumen(70)} and d["mundo"] == {"luna": True},
    "al 70 %: enciende el sonido y no toca los demás ajustes")
ver(orden("-5")[1].endswith("65 %") and orden("+50")[1].endswith("100 %"), "-5 y +50 (sin pasar de 100)")
ver(orden("silencio")[1].endswith("sonido apagado") and orden("silencio")[1].endswith("100 %"), "silencio, y de vuelta")
ver(orden("300")[0] == 1 and orden("ruido")[0] == 1, "lo que no vale, error")
avisos._AJ[2] = None
ver(avisos.config()["contemplacion"]["volumen"] == v.TOPE, "la capa lee el volumen nuevo")


def mezcla(vols):
    a = ambiente.Ambiente(destino=[], semilla=3) if "semilla" in ambiente.Ambiente.__init__.__code__.co_varnames else ambiente.Ambiente(destino=[])
    a.rng = np.random.default_rng(3)
    a.t_buho = 1e12
    out = []
    for i, vol in enumerate(vols):
        a.pedir({"hoguera": 1.0}, vol)
        b = a.bloque(1000.0 + i * ambiente.BLOQUE)
        out.append(np.zeros((int(ambiente.SR * ambiente.BLOQUE), 2), np.float32) if b is None else b)
    return a, np.concatenate(out)


n = 60
_, fijo = mezcla([0.12] * n)
_, sube = mezcla([0.12] * (n // 2) + [0.48] * (n // 2))
q = int(ambiente.SR * ambiente.BLOQUE)
c = n // 2 * q
ver(np.array_equal(fijo[:c], sube[:c]) and np.abs(fijo).max() > 0.01, "sin tocar la barra, la mezcla no cambia")
linea = lambda x: np.arctanh(np.clip(x * 1.1, -0.999, 0.999))  # noqa: E731  (deshacer la compresión)
g = np.sum(linea(sube[c:]) * linea(fijo[c:])) / np.sum(linea(fijo[c:]) ** 2)
ini = np.sum(linea(sube[c:c + 200]) * linea(fijo[c:c + 200])) / np.sum(linea(fijo[c:c + 200]) ** 2)
ver(3.7 < g < 4.05 and ini < 1.2, f"de 0,12 a 0,48: ×{g:.2f}, empezando en ×{ini:.2f} (rampa, sin chasquido)")

# la barra, de verdad
F.write_text('{"contemplacion": {"sonido": true}}')
from gi.repository import GLib  # noqa: E402
app, st, muestra = v.barra(4)
import gi  # noqa: E402
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk  # noqa: E402
sal = Path(sys.argv[1]) if len(sys.argv) > 1 else None
leido = {}


def foto(nombre):
    if sal is None:
        return
    mon = next(m for m in json.loads(subprocess.run(["hyprctl", "monitors", "-j"], capture_output=True, text=True).stdout) if m["focused"])
    w, h = mon["width"] / mon["scale"], mon["height"] / mon["scale"]
    subprocess.run(["grim", "-g", f"{int(mon['x'] + w / 2 - 300)},{int(mon['y'] + h / 2 - 70)} 600x140", str(sal / nombre)])


def paso(k):
    if k == 0:
        foto("barra.png")
        for _ in range(4):
            st["tecla"](None, Gdk.KEY_Right, 0, Gdk.ModifierType(0))
        st["tecla"](None, Gdk.KEY_Left, 0, Gdk.ModifierType.SHIFT_MASK)
    elif k == 1:
        leido["flechas"] = v.leer()
        foto("barra_69.png")
        st["silenciar"]()
    elif k == 2:
        leido["callado"] = v.leer()
        foto("barra_apagado.png")
        st["escala"].set_value(30)
    elif k == 3:
        leido["muestra"] = muestra.mezcla is not None
        st["cerrar"]()
    return False


for k in range(4):
    GLib.timeout_add(700 + 600 * k, paso, k)
app.run([])
ver(leido.get("flechas") == (69, True), f"cuatro → y un Mayús+←: 69 % ({leido.get('flechas')})")
ver(leido.get("callado") == (69, False), "m: silencia y conserva el 69 %")
ver(v.leer() == (30, True), "arrastrar a 30 % lo enciende, y al cerrar queda guardado")
ver(leido.get("muestra"), "la muestra de la hoguera carga")
print(f"\n{fallos} fallos")
sys.stdout.flush()
os._exit(bool(fallos))
