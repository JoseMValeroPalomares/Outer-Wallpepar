#!/usr/bin/env python3
"""La escena frente a las referencias de la fase E (docs/estilo.md): cada una en su momento y tiempo con el modo
manual (manual.py, en el estado temporal de XDG_STATE_HOME: nunca el real), lado a lado, recortes al 100 % del
campamento y del suelo, y una tabla de colores por zonas (escena frente a referencia).

  LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so XDG_STATE_HOME=$(mktemp -d -p pruebas/salidas) \\
    nice -n 19 python3 pruebas/comparar_ref.py [--solo dia,dorada,nieve,tormenta] [--sal pruebas/salidas/ref/N]

Salida: <sal>/<caso>.png (escena arriba, referencia abajo), <sal>/<caso>_recortes.png y <sal>/zonas.txt.
"""
import colorsys
import datetime as dt
import json
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo

AQUI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AQUI / "pruebas"))
sys.path.insert(0, str(AQUI / "src"))
args = sys.argv[1:]
SOLO = args[args.index("--solo") + 1].split(",") if "--solo" in args else None
SAL = Path(args[args.index("--sal") + 1]) if "--sal" in args else AQUI / "pruebas/salidas/ref"
sys.argv = [sys.argv[0]]

import numpy as np  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

import cielofisico as cf  # noqa: E402
import generate as g  # noqa: E402
import manual  # noqa: E402
import restos  # noqa: E402
import tiempo  # noqa: E402

REF = AQUI / "pruebas/referencia"
Z = ZoneInfo("Europe/Madrid")
F32 = np.float32

# caso: referencia, fecha, momento con nombre o HH:MM, clima manual (clave, intensidad), nieve caída (cm), rayo
CASOS = {
    "dia": ("referencia_fase_E", "2026-12-12", "13:30", ("pocas", None), 0, False),
    "dorada": ("referencia_fase_E_efectos", "2026-12-12", "dorada", ("medias", None), 0, False),
    "nieve": ("referencia_fase_E_navidad_nieve", "2026-12-24", "atardecer", ("nieve", "normal"), 6, False),
    "tormenta": ("referencia_fase_E_tormenta", "2026-12-12", "22:30", ("tormenta", None), 0, True),
}

# zonas de la referencia (fracciones x0, x1, y0, y1 de la imagen), las mismas de docs/estilo.md
ZONAS_REF = {
    "dia": {"cénit": (0.3, 0.6, 0.02, 0.10), "horizonte": (0.45, 0.6, 0.62, 0.70), "suelo cresta": (0.35, 0.55, 0.76, 0.80),
            "suelo medio": (0.35, 0.55, 0.85, 0.90), "suelo abajo": (0.3, 0.6, 0.95, 0.99)},
    "dorada": {"cénit": (0.3, 0.6, 0.02, 0.10), "horizonte": (0.62, 0.70, 0.55, 0.62), "suelo cresta": (0.4, 0.55, 0.73, 0.77),
               "suelo medio": (0.4, 0.6, 0.84, 0.88), "suelo abajo": (0.3, 0.6, 0.95, 0.99)},
    "nieve": {"cénit": (0.3, 0.6, 0.02, 0.10), "horizonte": (0.65, 0.72, 0.62, 0.68), "suelo cresta": (0.4, 0.55, 0.68, 0.72),
              "suelo medio": (0.4, 0.6, 0.80, 0.85), "suelo abajo": (0.3, 0.6, 0.95, 0.99)},
    "tormenta": {"cénit": (0.05, 0.3, 0.02, 0.10), "horizonte": (0.62, 0.72, 0.20, 0.35), "suelo cresta": (0.4, 0.55, 0.66, 0.70),
                 "suelo medio": (0.4, 0.6, 0.80, 0.85), "suelo abajo": (0.3, 0.6, 0.95, 0.99)},
}


def zonas_escena(c, img):
    """Las mismas zonas en la escena: por encima y por debajo del perfil del terreno, cerca del campamento."""
    H, W = img.shape[:2]
    k = H / 1080
    fx = int(g.HOGUERA_X * W)
    x0, x1 = fx + int(200 * k), fx + int(900 * k)
    p = int(np.median(np.asarray(c.perfil)[x0:x1]))
    return {"cénit": img[int(0.02 * H):int(0.10 * H), int(0.3 * W):int(0.6 * W)],
            "horizonte": img[p - int(60 * k):p - int(20 * k), x0:x1],
            "suelo cresta": img[p + int(6 * k):p + int(26 * k), x0:x1],
            "suelo medio": img[p + int(70 * k):p + int(95 * k), x0:x1],
            "suelo abajo": img[H - int(18 * k):H - 2, x0:x1]}


def describir(z):
    c = np.median(z.reshape(-1, 3), 0)
    h, s, v = colorsys.rgb_to_hsv(*(c / 255))
    return f"#{int(c[0]):02x}{int(c[1]):02x}{int(c[2]):02x} L{float(c @ [0.2126, 0.7152, 0.0722]) / 255:.2f} h{h * 360:3.0f} s{s:.2f}"


def rotulo(im, texto):
    d = ImageDraw.Draw(im)
    try:
        f = ImageFont.truetype("/usr/share/fonts/noto/NotoSans-Regular.ttf", 20)
    except OSError:
        f = ImageFont.load_default()
    d.rectangle((0, 0, d.textlength(texto, font=f) + 14, 30), fill=(0, 0, 0))
    d.text((7, 3), texto, fill=(255, 240, 210), font=f)
    return im


def main():
    cf.EN_HILO = False
    SAL.mkdir(parents=True, exist_ok=True)
    tiempo.ESTADO.mkdir(parents=True, exist_ok=True)
    tiempo.PRUEBA.unlink(missing_ok=True)  # sin pruebas sueltas: manda el modo manual
    lineas = []
    for caso, (ref, fecha, momento, (clima, intens), cm, rayo) in CASOS.items():
        if SOLO and caso not in SOLO:
            continue
        manual.poner_tiempo(clima, intens)
        (tiempo.ESTADO / "clima.json").write_text(json.dumps(dict(nieve_cm=cm, t=0)))
        dia = dt.date.fromisoformat(fecha)
        hh, mm = map(int, momento.split(":")) if ":" in momento else manual.hora_de_momento(momento, dia)
        h = dt.datetime.combine(dia, dt.time(hh, mm), Z).timestamp()
        momento = f"{momento} ({hh:02d}:{mm:02d})" if ":" not in momento else momento
        v, c, real = restos.nueva()
        t = time.time() // g.SEGUNDOS_CICLO * g.SEGUNDOS_CICLO + 700
        for i in range(3):
            restos.foto((v, c, real), t + i * 0.1, h)
            for mu in v.mundos.values():
                if mu.nubes_r.hilo is not None:
                    mu.nubes_r.hilo.join()
                mu.nubes_r.t_fundido = 0.0
        if rayo:
            mu = v.mundos[real]
            mu.clima.rayos.forzar(h - 0.03, 1.0)
            mu.clima.rayos.siguiente = h + 999
        img = (np.clip(restos.foto((v, c, real), t + 0.4, h), 0, 1) * 255 + 0.5).astype(np.uint8)
        Image.fromarray(img).save(SAL / f"{caso}_escena.png")
        refi = Image.open(REF / f"{ref}.png").convert("RGB")
        # lado a lado (arriba la escena, abajo la referencia), a 1920 de ancho
        a = Image.fromarray(img).resize((1920, int(1920 * img.shape[0] / img.shape[1])), Image.LANCZOS)
        b = refi.resize((1920, int(1920 * refi.height / refi.width)), Image.LANCZOS)
        hoja = Image.new("RGB", (1920, a.height + b.height + 6))
        hoja.paste(rotulo(a, f"escena · {caso} · {fecha} {momento} · {clima}"), (0, 0))
        hoja.paste(rotulo(b, f"referencia · {ref}"), (0, a.height + 6))
        hoja.save(SAL / f"{caso}.png")
        # recortes: el campamento y el suelo de delante, a la misma altura en las dos (1100 × 420 a tamaño real)
        H, W = img.shape[:2]
        fx = int(g.HOGUERA_X * W)
        ra = Image.fromarray(img).crop((max(fx - 300, 0), H - 420, max(fx - 300, 0) + 1100, H))
        esc = 1080 / refi.height
        rb = refi.resize((int(refi.width * esc), 1080), Image.LANCZOS)
        cx = int(0.16 * rb.width)
        rb = rb.crop((max(cx - 300, 0), 1080 - 420, max(cx - 300, 0) + 1100, 1080))
        rec = Image.new("RGB", (2206, 420))
        rec.paste(rotulo(ra, "escena (100 %)"), (0, 0))
        rec.paste(rotulo(rb, "referencia (a 1080 de alto)"), (1106, 0))
        rec.save(SAL / f"{caso}_recortes.png")
        # zonas
        ra_ = np.asarray(refi, F32)
        Hr, Wr = ra_.shape[:2]
        ze = zonas_escena(c, img.astype(F32))
        lineas.append(f"## {caso} ({ref})")
        for nombre, (x0, x1, y0, y1) in ZONAS_REF[caso].items():
            zr = ra_[int(y0 * Hr):int(y1 * Hr), int(x0 * Wr):int(x1 * Wr)]
            lineas.append(f"  {nombre:13s} escena {describir(ze[nombre])}   ref {describir(zr)}")
        print(caso, flush=True)
    (SAL / "zonas.txt").write_text("\n".join(lineas) + "\n")
    print("\n".join(lineas))
    manual.quitar()


if __name__ == "__main__":
    main()
