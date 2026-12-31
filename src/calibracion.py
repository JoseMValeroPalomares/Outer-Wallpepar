"""La disposición física de los monitores (fase F): dónde está cada pantalla en la mesa, en milímetros.

El «mundo» de la panorámica se mide en milímetros, con el origen en la esquina de arriba a la izquierda del monitor de
referencia (el de más a la izquierda en Hyprland) y la y hacia abajo. Cada monitor es una ventana a ese mundo:

  x_mm, y_mm   dónde empieza (esquina de arriba a la izquierda), en mm del mundo
  ancho_mm,    lo que abarca del mundo (su tamaño físico, de la EDID, dividido por su aumento)
  alto_mm
  mm_px        mm del mundo por píxel de la pantalla

La calibración (outer-calibrar) guarda en el estado, por monitor que no sea el de referencia: el hueco con el anterior
(marcos y separación, en mm), su altura respecto al de referencia (y de su borde de arriba, en mm; negativo: más arriba)
y su aumento (si está más lejos de los ojos se ve más pequeño de lo que mide: >1 lo compensa). Sin calibrar: el hueco
de dos marcos, centrados en vertical y sin aumento.
"""

import json
import subprocess
import time
from pathlib import Path

from rutas import ESTADO

RUTA = ESTADO / "calibracion.json"
HUECO = 20.0  # mm entre las dos imágenes sin calibrar (los dos marcos y algo de separación)


def edid_mm(nombre):
    """(ancho, alto) en mm de la EDID (el primer descriptor de modo: al milímetro), o None."""
    for f in Path("/sys/class/drm").glob(f"card*-{nombre}/edid"):
        try:
            e = f.read_bytes()
        except OSError:
            continue
        if len(e) >= 72:
            d = e[54:72]
            w, h = d[12] | ((d[14] >> 4) << 8), d[13] | ((d[14] & 15) << 8)
            if w > 50 and h > 50:
                return float(w), float(h)
            if e[21] and e[22]:  # (si no, el tamaño en cm)
                return e[21] * 10.0, e[22] * 10.0
    return None


def monitores():
    """Los monitores de Hyprland, de izquierda a derecha: [{nombre, px: (w, h), mm: (w, h)}]."""
    r = subprocess.run(["hyprctl", "-j", "monitors"], capture_output=True, text=True, timeout=5)
    out = []
    for m in sorted(json.loads(r.stdout), key=lambda m: (m["x"], m["y"])):
        if m.get("disabled"):
            continue
        w, h = m["width"], m["height"]
        if m.get("transform", 0) % 2:
            w, h = h, w
        mm = edid_mm(m["name"]) or (float(m["physicalWidth"]), float(m["physicalHeight"]))
        if mm[0] < 50 or mm[1] < 50:  # (sin tamaño: el de un 15,6″ a su resolución)
            mm = (w / 5.58, h / 5.58)
        out.append(dict(nombre=m["name"], px=(w, h), mm=mm))
    return out


def leer():
    try:
        d = json.loads(RUTA.read_text())
        return d if isinstance(d.get("monitores"), dict) else {"monitores": {}}
    except (OSError, ValueError):
        return {"monitores": {}}


def guardar(cal):
    cal = dict(cal, fecha=time.strftime("%Y-%m-%d %H:%M"))
    RUTA.parent.mkdir(parents=True, exist_ok=True)
    tmp = RUTA.with_suffix(".tmp")
    tmp.write_text(json.dumps(cal, indent=1, ensure_ascii=False))
    tmp.replace(RUTA)


def ajustes_de(cal, nombre, ref_mm, mm):
    """(hueco, y, aumento) de un monitor: los calibrados o los de sin calibrar."""
    a = cal.get("monitores", {}).get(nombre, {})
    aumento = float(a.get("aumento", 1.0))
    y = a.get("y_mm")
    if y is None:
        y = (ref_mm[1] - mm[1] / aumento) / 2  # centrados en vertical
    return float(a.get("hueco_mm", HUECO)), float(y), aumento


def disposicion(mons=None, cal=None):
    """[{nombre, px, mm, x_mm, y_mm, ancho_mm, alto_mm, mm_px, hueco_mm, aumento}] de izquierda a derecha."""
    mons = monitores() if mons is None else mons
    cal = leer() if cal is None else cal
    out, x = [], 0.0
    for i, m in enumerate(mons):
        if i == 0:
            hueco, y, aumento = 0.0, 0.0, 1.0
        else:
            hueco, y, aumento = ajustes_de(cal, m["nombre"], mons[0]["mm"], m["mm"])
        x += hueco
        ancho = m["mm"][0] / aumento
        mm_px = ancho / m["px"][0]  # píxeles cuadrados (el alto de la EDID va redondeado: 303 por 306 mm)
        out.append(dict(m, x_mm=x, y_mm=y, ancho_mm=ancho, alto_mm=mm_px * m["px"][1], mm_px=mm_px, hueco_mm=hueco,
                        aumento=aumento))
        x += ancho
    return out


def caja(disp):
    """(x0, y0, x1, y1) en mm del mundo: lo que cubren todos los monitores juntos."""
    return (min(d["x_mm"] for d in disp), min(d["y_mm"] for d in disp),
            max(d["x_mm"] + d["ancho_mm"] for d in disp), max(d["y_mm"] + d["alto_mm"] for d in disp))


def calibrada():
    return RUTA.exists()
