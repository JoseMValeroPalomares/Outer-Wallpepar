#!/usr/bin/env python3
"""K1.3: hoja de contacto de los eventos que se mueven, cada uno yendo hacia los dos lados. Para cada evento busca una
semilla que vaya a la izquierda y otra a la derecha (por el centro de masas de sus sprites a lo largo de su vida), y lo
pinta en tres instantes (el primero más tenue) sobre la escena, con una flecha roja de su movimiento real: así se ve si
el dibujo mira hacia donde va.

  LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so XDG_STATE_HOME=$(mktemp -d -p pruebas/salidas) \\
      python3 pruebas/hoja_direccion.py SALIDA.png [evento …]
"""
import datetime as dt
import math
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo

AQUI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AQUI / "pruebas"))
sys.path.insert(0, str(AQUI / "src"))
salida = Path(sys.argv[1])
solo = sys.argv[2:]
sys.argv = [sys.argv[0]]
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

import avisos as av  # noqa: E402
import cielo as cl  # noqa: E402
import cuidado  # noqa: E402
import generate as g  # noqa: E402
import restos  # noqa: E402
import temporada_eventos as te  # noqa: E402
import tiempo  # noqa: E402

Z = ZoneInfo("Europe/Madrid")
CELDA = (560, 260)


def fabricas(c, mu):
    f = {}
    for n in ("pajaros", "satelite", "bolido", "fugaz", "cometa", "sonda"):
        f[n] = lambda rng, t0, n=n: [cl.EVENTOS[n](c, rng, t0)]
    for m in ("cruza", "curiosea", "despega", "aterriza"):
        f["nave_" + m] = lambda rng, t0, m=m: [cl.Nave(c, rng, t0, modo=m)]
    for n in ("murcielagos", "esqueletos", "fantasma", "remolino", "ciguenas", "vencejos", "mariposas", "papa_noel",
              "camellos"):
        f[n] = lambda rng, t0, n=n: [te.CLASES[n](c, rng, t0, mu)]
    f["dirigible"] = lambda rng, t0: [av.Dirigible(c, rng, t0, texto="Práctica 7 · mañana")]
    f["fugaz_nombre"] = lambda rng, t0: [av.FugazNombre(c, rng, t0, "Ana")]
    f["pirueta"] = lambda rng, t0: list(av.crear_celebracion(c, rng, t0, "pirueta", texto="¡Hecho!"))
    f["buho"] = lambda rng, t0: [cuidado.buho(c, rng, t0)]
    return f


def sprites_de(evs, t):
    out = []
    for ev in evs:
        try:
            out += [s for s in ev.sprites(t) if isinstance(s, cl.Sprite) and not isinstance(s, cl.Mosaico)]
        except Exception as e:  # noqa: BLE001
            print(f"  {type(ev).__name__}: {type(e).__name__}: {e}")
    return out


def centro(spr, W, H):
    """Centro de masas (de la opacidad) de los sprites pequeños (sin las luces que cubren media pantalla)."""
    sx = sy = sw = 0.0
    caja = None
    for s in spr:
        if s.arr.ndim != 3 or s.arr.shape[2] != 4:
            continue
        a = np.maximum(s.arr[..., 3], s.arr[..., :3].max(-1))  # (las luces aditivas: alfa 0 y el brillo en el color)
        h, w = a.shape
        if w * s.escala * h * s.escala > 0.25 * W * H:
            continue
        m = float(a.sum()) * float(s.opacidad)
        if m <= 0.5:
            continue
        ys, xs = np.nonzero(a > 0.05)
        if not len(xs):
            continue
        sx += (s.x + (xs.mean() + 0.5) * s.escala) * m
        sy += (s.y + (ys.mean() + 0.5) * s.escala) * m
        sw += m
        b = (s.x + xs.min() * s.escala, s.y + ys.min() * s.escala, s.x + (xs.max() + 1) * s.escala,
             s.y + (ys.max() + 1) * s.escala)
        caja = b if caja is None else (min(caja[0], b[0]), min(caja[1], b[1]), max(caja[2], b[2]), max(caja[3], b[3]))
    return (sx / sw, sy / sw, caja) if sw > 0 else None


def recorrido(evs, t0, W, H, n=24):
    dur = max(getattr(e, "dur", 30.0) for e in evs)
    pts = []
    for f in np.linspace(0.03, 0.97, n):
        p = centro(sprites_de(evs, t0 + f * dur), W, H)
        if p is not None:
            pts.append((f, p))
    return dur, pts


def main():
    tiempo.ESTADO.mkdir(parents=True, exist_ok=True)
    (tiempo.ESTADO / "ajustes.json").write_text('{"tiempo": {"activo": true}, "temporada": {"eventos": {"activos": false}}}')
    tiempo.PRUEBA.write_text("10 5 5 8 250")
    vv = restos.nueva()
    v, c, real = vv
    h = dt.datetime(2026, 12, 10, 18, 5, tzinfo=Z).timestamp()  # crepúsculo: se ven las siluetas y las luces
    t = time.time() // g.SEGUNDOS_CICLO * g.SEGUNDOS_CICLO + 700
    base = None
    for i in range(3):
        base = restos.foto(vv, t + 0.1 * i, h)
        for m in v.mundos.values():
            if m.nubes_r.hilo is not None:
                m.nubes_r.hilo.join()
    mu = v.mundos[real]
    H, W = base.shape[:2]
    fab = fabricas(c, mu)
    filas = []
    for nombre, hacer in fab.items():
        if solo and nombre not in solo:
            continue
        lados = {}
        for semilla in range(60):
            cl.time.time = lambda: t  # (algunos miran la hora al crearse)
            evs = hacer(np.random.default_rng(semilla), t)
            dur, pts = recorrido(evs, t, W, H)
            if len(pts) < 3:
                continue
            dx = pts[-1][1][0] - pts[0][1][0]
            lado = "derecha" if dx > 20 else "izquierda" if dx < -20 else None
            if lado and lado not in lados:
                lados[lado] = (semilla, evs, dur, pts)
            if len(lados) == 2:
                break
        celdas = []
        for lado in ("izquierda", "derecha"):
            if lado not in lados:
                celdas.append((lado, None))
                continue
            semilla, evs, dur, pts = lados[lado]
            elegidos = [pts[int(round(q * (len(pts) - 1)))] for q in (0.25, 0.5, 0.75)]
            trozos = []
            for k_, (f, p) in enumerate(elegidos):
                spr = sprites_de(evs, t + f * dur)
                img = cl.componer(base.copy(), spr)
                cx, cy, caja = p
                lado_c = max(110, 1.5 * max(caja[2] - caja[0], caja[3] - caja[1])) if caja else 160
                lado_c = min(lado_c, 700)
                lado_c = min(lado_c, W, H)
                x0 = int(np.clip(cx - lado_c / 2, 0, W - lado_c))  # (dentro de la imagen aunque esté en un borde)
                y0 = int(np.clip(cy - lado_c / 2, 0, H - lado_c))
                x1, y1 = int(x0 + lado_c), int(y0 + lado_c)
                im = Image.fromarray((np.clip(img[y0:y1, x0:x1, :3], 0, 1) * 255).astype(np.uint8))
                j = pts.index((f, p))  # la dirección de aquí: del punto de antes al de después
                pa, pb = pts[max(0, j - 1)][1], pts[min(len(pts) - 1, j + 1)][1]
                ang = math.atan2(pb[1] - pa[1], pb[0] - pa[0])
                tam = (CELDA[0] // 3 - 6, CELDA[1] - 4)
                esc = min(tam[0] / im.width, tam[1] / im.height)
                im = im.resize((max(1, int(im.width * esc)), max(1, int(im.height * esc))), Image.LANCZOS)
                d = ImageDraw.Draw(im)
                ox, oy, r = 22, im.height - 22, 16
                bx, by = ox + r * math.cos(ang), oy + r * math.sin(ang)
                d.line((ox - r * math.cos(ang), oy - r * math.sin(ang), bx, by), fill=(235, 50, 50), width=3)
                for s_ in (-1, 1):
                    d.line((bx, by, bx - 9 * math.cos(ang + s_ * 0.5), by - 9 * math.sin(ang + s_ * 0.5)), fill=(235, 50, 50), width=3)
                trozos.append(im)
            rec = Image.new("RGB", CELDA, (40, 40, 46))
            x = 0
            for im in trozos:
                rec.paste(im, (x, (CELDA[1] - im.height) // 2))
                x += CELDA[0] // 3
            celdas.append((lado, rec, semilla))
        filas.append((nombre, celdas))
        print(nombre, ", ".join(f"{cel[0]}: {'—' if cel[1] is None else 'semilla ' + str(cel[2])}" for cel in celdas), flush=True)
    hoja = Image.new("RGB", (160 + 2 * (CELDA[0] + 10), len(filas) * (CELDA[1] + 10) + 30), (24, 24, 28))
    d = ImageDraw.Draw(hoja)
    d.text((170, 8), "hacia la izquierda", fill=(220, 220, 220))
    d.text((170 + CELDA[0] + 10, 8), "hacia la derecha", fill=(220, 220, 220))
    for i, (nombre, celdas) in enumerate(filas):
        y = 30 + i * (CELDA[1] + 10)
        d.text((8, y + CELDA[1] // 2), nombre, fill=(240, 240, 240))
        for j, cel in enumerate(celdas):
            x = 160 + j * (CELDA[0] + 10)
            if cel[1] is None:
                d.text((x + 20, y + CELDA[1] // 2), "(no va hacia este lado)", fill=(150, 150, 150))
            else:
                hoja.paste(cel[1], (x, y))
    salida.parent.mkdir(parents=True, exist_ok=True)
    hoja.save(salida)
    print(salida)


if __name__ == "__main__":
    main()
