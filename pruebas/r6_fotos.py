#!/usr/bin/env python3
"""Fase R, R6: ¿se ve igual que antes? Las mismas fotos (foto.py) con dos árboles del código, y sus diferencias.
  python3 pruebas/r6_fotos.py ÁRBOL_DE_ANTES [caso…]        (el árbol: git worktree con cache/ y recursos/ enlazados)
Hay cosas al azar (la roca cuántica, un brillo): por eso cada caso se hace dos veces con el árbol de antes, y solo cuenta
lo que cambia más entre antes y ahora que entre las dos de antes. Deja una hoja con los casos que difieren."""
import json
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

AQUI = Path(__file__).resolve().parent.parent
SAL = AQUI / "pruebas" / "salidas" / "r6"
CASOS = {
    "despejado": ["--fecha", "2027-01-20", "--hora", "07:40", "13:00", "18:20", "23:30", "--tiempo", "0 0 0 5 270"],
    "nubes": ["--fecha", "2027-04-20", "--hora", "08:10", "12:00", "20:40", "22:00", "--tiempo", "40 30 30 15 270"],
    "lluvia": ["--fecha", "2027-03-03", "--hora", "11:00", "22:00", "--tiempo", "95 70 20 25 250 lluvia=4 precipitacion=4 visib=4000 codigo=63"],
    "nieve": ["--fecha", "2027-02-03", "--hora", "12:00", "21:00", "--tiempo", "95 70 20 12 250 nieve=2 temp=-2 visib=3000 codigo=73"],
    "niebla": ["--fecha", "2027-01-12", "--hora", "09:00", "20:00", "--tiempo", "90 50 20 3 270 visib=250 codigo=45"],
    "navidad": ["--fecha", "2026-12-24", "--hora", "12:00", "21:00", "--tiempo", "10 10 10 8 270"],
    "otoño": ["--fecha", "2027-10-20", "--hora", "17:30", "21:00", "--tiempo", "20 10 10 10 270"],
    "primavera": ["--fecha", "2027-05-12", "--hora", "10:00", "21:20", "--tiempo", "10 10 10 10 270"],
    "supernova": ["--fecha", "2027-01-20", "--hora", "23:00", "--paso-ciclo", "1298", "--tiempo", "0 0 0 5 270"],
    "nebulosa": ["--fecha", "2027-01-20", "--hora", "23:00", "14:00", "--paso-ciclo", "60", "--tiempo", "0 0 0 5 270"],
    "gigante": ["--fecha", "2027-01-20", "--hora", "23:00", "--paso-ciclo", "1250", "--tiempo", "0 0 0 5 270"],
    "contemplar": ["--fecha", "2027-01-20", "--hora", "22:30", "--contemplar", "--tiempo", "0 0 0 5 270"],
    "eventos": ["--fecha", "2027-08-12", "--hora", "23:30", "--evento", "cometa", "aurora", "--tiempo", "0 0 0 5 270"],
}


def hacer(arbol, nombre, caso, etiqueta):
    base = Path(arbol) / "pruebas" / "salidas"
    base.mkdir(parents=True, exist_ok=True)
    out = SAL / f"{nombre}_{etiqueta}.png"
    with tempfile.TemporaryDirectory(dir=base) as estado:
        r = subprocess.run([sys.executable, "pruebas/foto.py", str(out), *caso], cwd=arbol, stdin=subprocess.DEVNULL, capture_output=True,
                           text=True, env={**os.environ, "LD_PRELOAD": "/usr/lib/libgtk4-layer-shell.so", "XDG_STATE_HOME": estado})
    malo = [l_ for l_ in (r.stdout + r.stderr).splitlines() if "Error" in l_ or "vuelve a numpy" in l_]
    if r.returncode or malo:
        print(f"  MAL   {nombre} ({etiqueta}): {' · '.join(malo[-2:]) or r.stderr[-300:]}", flush=True)
    return sorted(SAL.glob(f"{nombre}_{etiqueta}*.png"))


def difieren(a, b):
    return np.abs(np.asarray(Image.open(a).convert("RGB"), np.int16) - np.asarray(Image.open(b).convert("RGB"), np.int16)).max(2)


def visto(forma):
    """Lo que ve algún monitor en la panorámica física (en el hueco ya no se pintan las nubes: R8). En «uno», todo."""
    d = Path(os.environ.get("OUTER_FRAMES", AQUI / "cache" / "frames")) / "pano" / "disposicion.json"
    disp = json.loads(d.read_text()) if d.exists() else {}
    if not disp.get("rect") or forma != (disp["alto"], disp["ancho"]):
        return np.ones(forma, bool)
    ve = np.zeros(forma, bool)
    for rx, ry, z, w, h in disp["rect"].values():
        ve[int(ry) : int(round(ry + h * z)), int(rx) : int(round(rx + w * z))] = True
    return ve


def main(antes, casos):
    SAL.mkdir(parents=True, exist_ok=True)
    for f in SAL.glob("*.png"):
        f.unlink()
    mal = []
    for nombre in casos or CASOS:
        with ThreadPoolExecutor(3) as ej:
            a, b, n = ej.map(lambda x: hacer(x[0], nombre, CASOS[nombre], x[1]), ((antes, "antes"), (antes, "otra"), (AQUI, "ahora")))
        if not len(a) == len(b) == len(n) > 0:
            print(f"  MAL   {nombre}: faltan fotos")
            mal.append(nombre)
            continue
        for x, y, z in zip(a, b, n):
            azar, dif = difieren(x, y), difieren(x, z)
            zona = np.asarray(Image.fromarray(((azar > 2) * 255).astype(np.uint8)).resize((azar.shape[1] // 16, azar.shape[0] // 16), Image.BOX)) > 0
            fuera = np.kron(zona, np.ones((16, 16), bool))
            m = dif.copy()
            m[: fuera.shape[0], : fuera.shape[1]][fuera] = 0  # (donde el azar ya cambia, no se cuenta)
            m[~visto(m.shape)] = 0
            n_dif = int((m > 2).sum())
            caso = x.stem.replace("_antes", "")
            ys, xs = np.nonzero(m > 2)
            donde = f" · en x {xs.min()}–{xs.max()}, y {ys.min()}–{ys.max()}" if n_dif else ""
            print(f"  {'bien' if n_dif < 400 else 'mira'}  {caso:<18} media {dif.mean():.3f} (al azar {azar.mean():.3f}) · máx {m.max()} · {n_dif} px de más de 2 niveles{donde}", flush=True)
            if n_dif >= 400:
                mal.append(caso)
                im = [Image.open(p).convert("RGB") for p in (x, z)] + [Image.fromarray(np.clip(m * 20, 0, 255).astype(np.uint8)).convert("RGB")]
                w = 1300
                im = [i.resize((w, i.height * w // i.width)) for i in im]
                hoja = Image.new("RGB", (w, sum(i.height for i in im)))
                y0 = 0
                for i in im:
                    hoja.paste(i, (0, y0))
                    y0 += i.height
                hoja.save(SAL / f"dif_{caso}.png")
    print("PARA MIRAR:", ", ".join(mal) or "nada")
    return len(mal)


if __name__ == "__main__":
    sys.exit(bool(main(Path(sys.argv[1]).resolve(), sys.argv[2:])))
