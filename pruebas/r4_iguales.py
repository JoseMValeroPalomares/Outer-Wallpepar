#!/usr/bin/env python3
"""Fase R, R4: lo que se calcula con menos memoria da exactamente lo mismo. Dos pasos: en cada árbol (el de antes y el de
ahora) guarda los resultados, su pico de memoria y su tiempo; luego se comparan.
  … python3 pruebas/r4_iguales.py guardar SALIDA.pkl      (en cada árbol)
  python3 pruebas/r4_iguales.py comparar ANTES.pkl AHORA.pkl"""
import pickle
import sys
import time
import tracemalloc
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))


def comparar(a, b):
    a, b = (pickle.loads(Path(p).read_bytes()) for p in (a, b))
    mal = 0
    for n in a:
        if n not in b or isinstance(a[n][0], str) or isinstance(b[n][0], str):
            print(f"  MAL   {n}: {a[n][0] if isinstance(a[n][0], str) else ''} {b.get(n, ['no está'])[0] if n not in b or isinstance(b[n][0], str) else ''}")
            mal += 1
            continue
        (x, mx, tx), (y, my, ty) = a[n], b[n]
        dif = max((float(np.abs(np.asarray(p, float) - np.asarray(q, float)).max()) if np.size(p) else 0.0) if np.shape(p) == np.shape(q)
                  else 9e9 for p, q in zip(x, y)) if len(x) == len(y) else 9e9
        bien = dif == 0 if n.startswith("textura") else dif < (1.5e-4 if n == "sonido" else 2e-6)  # (16 bits: 3e-5)
        mal += not bien
        print(f"  {'bien' if bien else 'MAL '}  {n:<26} diferencia {dif:.1e} · pico {mx:6.0f} → {my:4.0f} MB · {tx:5.0f} → {ty:4.0f} ms")
    print("FALLOS:", mal)
    return mal


def guardar(sal):
    import cielo_vivo as cv
    textura = cv.textura  # (la de verdad: restos la cambia por una de mentira)
    import restos  # (pantalla, GTK y el entorno de pruebas)
    cv.textura = textura
    import ambiente  # noqa: F401
    import cielo as cl
    import cielofisico as cf
    import clima
    import dias_deco
    import efectos
    import fisica
    import generate as g
    import gpu
    import guinos
    import luz_zodiacal
    import mundo
    import nubes_reales
    import temporada
    import temporada_eventos as te
    cf.EN_HILO = False
    gpu.activa = lambda n: False  # (lo que calcula numpy)
    c = restos.nueva()[1]
    c.sol_alt = -20.0
    lugar = dict(lat=37.77, lon=-3.79)
    rng = lambda: np.random.default_rng(5)  # noqa: E731
    out = {}

    def prueba(nombre, hacer):
        hacer_ = hacer
        tracemalloc.start()
        t0 = time.perf_counter()
        try:
            r = hacer_()
            dt = (time.perf_counter() - t0) * 1000
            pico = tracemalloc.get_traced_memory()[1] / 1e6
            out[nombre] = ([np.asarray(x) for x in r], pico, dt)
        except Exception as e:  # noqa: BLE001
            out[nombre] = (f"{type(e).__name__}: {e}", 0, 0)
        tracemalloc.stop()

    def bytes_tex(t):
        d = cv.Gdk.TextureDownloader.new(t)
        d.set_format(cv.Gdk.MemoryFormat.R8G8B8A8_PREMULTIPLIED)
        datos, paso = d.download_bytes()
        return np.frombuffer(datos.get_data(), np.uint8).reshape(t.get_height(), paso)

    img = rng().random((857, 2534, 4)).astype(np.float16) * 1.1 - 0.05
    tex = {}
    prueba("hacer textura", lambda: [tex.setdefault("a", cv.textura(img)) is None])
    out["textura (bytes)"] = ([bytes_tex(tex["a"])], 0, 0)

    def luz_cielo():
        col = (0.83, 0.41, 0.97)
        if hasattr(cv, "textura_luz"):
            t, m = cv.textura_luz(c.luz_cielo, col, c.cerca_x(2000.0))
        else:
            rgb = c.luz_cielo.astype(np.float32) * np.asarray(col, np.float32)
            rgb *= c.cerca_x(2000.0)[None, :, None]
            m = float(rgb.max()) or 1.0
            t = cv.textura(np.concatenate([rgb / m, np.zeros(rgb.shape[:2] + (1,), np.float32)], -1))
        tex["b"] = t
        return [m]
    c.luz_cielo  # (ya leída: que no cuente)
    prueba("luz del cielo", luz_cielo)
    out["textura de la luz (bytes)"] = ([bytes_tex(tex["b"])], 0, 0)
    prueba("charcos", lambda: [cf.mapa_charcos(c)])
    prueba("fondo del clima", lambda: [clima.fondo_clima(c)])
    prueba("fogonazo", lambda: [clima.Rayos(c)._fogonazo()])
    prueba("rejilla a 1/4", lambda: mundo.rejilla(c, 4))
    prueba("vía láctea", lambda: [cf.ViaLactea(c, lugar, True).vis])
    prueba("luz zodiacal", lambda: [luz_zodiacal.LuzZodiacal(c, lugar).vis])
    prueba("efectos", lambda: [efectos.Efectos(c).vis_b])
    prueba("auroras", lambda: [fisica.Aurora(c, rng(), 0.0).vis])
    prueba("montaña", lambda: dias_deco.montaña(c))
    prueba("nubes", lambda: [nubes_reales.NubesReales(c, {}).vis])
    prueba("onda del aniversario", lambda: [s.arr for s in guinos.Onda(c, rng(), 0.0).sprites(5.0)])
    prueba("tormenta seca", lambda: [te.TormentaSeca(c, rng(), 0.0).arr])
    prueba("decoración", lambda: [np.array([x[:2] for x in temporada.Temporada(c).luces_ramas])])
    prueba("base de la luz breve", lambda: [v for k_, v in cf.LuzDia(c, {})._base_punto(2).items() if k_ in ("luz", "ch", "hierba")])

    def cielo_numpy():
        f = cf.CieloFisico(c, {})
        return [s.arr for s in f.sprites(8.0, 140.0)] + [f.color_zenit, f.color_horizonte]
    prueba("cielo con numpy", cielo_numpy)

    def cielo_gpu():
        f = cf.CieloFisico(c, {})
        f._rejilla_gpu((0,), 8.0, 140.0, 0.0, 1.0, 1.0, 1.0, 0.3)
        return [f.rgb, f.color_zenit, f.color_horizonte]
    prueba("rejilla de la GPU", cielo_gpu)

    # lo que ahora va en 8 bits y a trozos: puesto en la escena, tal como llega a la textura
    trama = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], np.float32) / 16

    def en_escena(sprites):
        sal = np.zeros((c.H // sprites[0].escala + 2, c.W // sprites[0].escala + 2, 4), np.uint8) if sprites else np.zeros((1, 1, 4), np.uint8)
        for s in sprites:
            a = s.arr
            h, w = a.shape[:2]
            if a.dtype != np.uint8:
                d = np.tile((trama - 0.5) / 255, (h // 4 + 1, w // 4 + 1))[:h, :w, None].astype(np.float32)
                a = np.clip((a + d) * 255 + 0.5, 0, 255).astype(np.uint8)
            y, x = int(s.y) // s.escala, int(s.x) // s.escala
            y0, x0 = max(0, y), max(0, x)
            tr = a[y0 - y : sal.shape[0] - y, x0 - x : sal.shape[1] - x]
            z = sal[y0 : y0 + tr.shape[0], x0 : x0 + tr.shape[1]]
            np.maximum(z, tr, out=z)
        return sal
    import flora
    fl = flora.Flora(c, {})
    for doy, luz in ((40, (0.5, 0.45, 0.4)), (110, (0.31, 0.3, 0.33)), (135, (0.83, 0.8, 0.7)), (300, (0.1, 0.12, 0.2))):
        prueba(f"flora, día {doy}", lambda d=doy, l_=luz: [len(fl.__dict__.setdefault("_sal", []) or []) * 0, *[0 for _ in [fl.__dict__.update(_sal=fl.sprites(0, l_, doy=d))]]])
        out[f"textura de la flora {doy}"] = ([en_escena(fl._sal)], 0, 0)
        print(f"flora {doy}: {len(fl._sal)} sprites, {sum(s.arr.nbytes for s in fl._sal) / 1e6:.1f} MB")
    for cual, fecha in (("otoño", 300), ("navidad", 355)):
        tp = temporada.Temporada(c)
        res = []
        for luz in (0.31, 0.9):
            r = (tp._franja if hasattr(tp, "_franja") else tp._fijo)(
                *(("hojarasca", tp._hojarasca, (0, tp.fy - 40 * c.k, c.W, 120 * c.k), 0.12 + 0.5 * luz) if cual == "otoño"
                  else ("lazos", tp._lazos, (0, tp.fy - 120 * c.k, c.W, 140 * c.k), 0.35 + 0.6 * luz)))
            r = r if isinstance(r, list) else [r]
            res.append(en_escena(r))
        print(f"{cual}: {len(r)} sprites, {sum(s.arr.nbytes for s in r) / 1e6:.1f} MB")
        out[f"textura de {cual}"] = (res, 0, 0)
    oc = cf.OcultosDia(c)
    f = cf.CieloFisico(c, {})
    for h in (-9.0, -5.0, 12.0):
        f.sprites(h, 140.0)
        sp = oc.sprites(f)
        out[f"textura de lo oculto {h:.0f}°"] = ([en_escena([s]) for s in sp] + [np.array([s.opacidad for s in sp])], 0, 0)
    V = c.vida
    tex = V.textura_nebulosa(7)
    s = V._textura_en(("neb", 7), tex, c.sx, c.sy, 300.0 * c.k, 0.5)
    out["textura de una nebulosa"] = ([en_escena([s])], 0, 0)
    import cielo
    out["borde iluminado"] = ([cielo.luz_borde(c, c.fx, c.fy, (1.0, 0.7, 0.4), 0.6).arr], 0, 0)
    out["copos de numpy"] = ([x[0] for x in clima.Copos(c).capas], 0, 0)
    out["visible"] = ([c.visible, c.visible_fondo], 0, 0)
    a = ambiente.Ambiente(destino=[])
    a.rng, a.t_buho = rng(), 1e12
    bl = []
    for i in range(80):
        a.pedir({"lluvia_suave": 1.0, "viento": 0.6} if i < 50 else {}, 0.12)
        if i == 10:
            a.soltar("trueno", 0.9, sordo=0.4)
        b = a.bloque(1.9e9 + i * ambiente.BLOQUE)
        bl.append(np.zeros((1, 2)) if b is None else b)
    out["sonido"] = ([np.concatenate(bl)], 0, 0)
    print(f"grabaciones en memoria: {sum(v[0].nbytes for b in a.bucles.values() for v in b['voces']) / 1e6:.0f} MB")
    assert g and cl
    Path(sal).write_bytes(pickle.dumps(out))


if __name__ == "__main__":
    orden, resto = sys.argv[1], sys.argv[2:]
    sys.argv = sys.argv[:1]
    sys.exit(bool(comparar(*resto)) if orden == "comparar" else guardar(*resto))
