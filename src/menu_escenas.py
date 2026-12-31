#!/usr/bin/env python3
"""Escenas para las miniaturas del menú: lo que se ve de verdad (fotograma de awww + capa en vivo, compuestos como
GTK), con la capa de pruebas (pruebas/restos.py), sin tocar el estado real ni pedir nada a la red.

  LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so XDG_STATE_HOME=<carpeta temporal> python3 menu_escenas.py SALIDA

Deja en SALIDA, para cada disposición que exista (uno, pano): <disp>_<momento>.png (reducidas a la mitad), con
momento = crepusculo (el Sol a −7°, la noche empezando), dia (13:00) y noche (01:00). La de mañana: la caché
astronómica empieza ayer y la decoración de temporada es la de estos días. menu_datos.py la lanza cuando cambia el
código o los fotogramas (y como mucho una vez por semana).

Con --manual, en cambio, las de Escena → Hora y Clima (manual.py): <disp>_hora_<momento>.png (cada momento con el tiempo
de siempre) y <disp>_clima_<clima>.png (cada clima a la hora en que mejor se ve), mañana.

Con --eventos (K4.3 y K4.4), un recorte ya encuadrado, del monitor suelto, por cada evento del menú (menu_arbol.EVENTOS) en su
mejor momento: ev_<clave>.png; y por cada fecha (menu_arbol.fechas): fecha_<clave>.png. --solo=a,b: solo esas claves.
"""
import datetime as dt
import sys
import tempfile
import time
from pathlib import Path
from zoneinfo import ZoneInfo

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import rutas  # noqa: E402

sys.path.insert(0, str(rutas.PRUEBAS))
MANUAL = "--manual" in sys.argv
SOLO = next((a[7:].split(",") for a in sys.argv if a.startswith("--solo=")), None)
EVENTOS = "--eventos" in sys.argv
salida = Path([a for a in sys.argv[1:] if not a.startswith("--")][0])
sys.argv = [sys.argv[0]]
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

import restos  # noqa: E402  (la capa de verdad con texturas en memoria, y la composición)
import cielo_vivo as cv  # noqa: E402
import generate as g  # noqa: E402
import tiempo as tiempo_  # noqa: E402
import manual  # noqa: E402

Z = ZoneInfo("Europe/Madrid")
TIEMPO = "12 6 0 4 250"  # unas pocas nubes sueltas y casi sin viento: el fondo de siempre, no un día raro


def hora_crepusculo(fecha):
    """La hora de esa tarde en que el Sol baja de −7° (el cielo aún con color abajo y ya con estrellas)."""
    d = np.load(rutas.ASTRO_NPZ)
    t0, paso = float(d["t0"]), float(d["paso"])
    base = dt.datetime.combine(fecha, dt.time(14), Z).timestamp()
    i0 = int((base - t0) / paso)
    alt = d["sol_alt"][i0 : i0 + int(10 * 3600 / paso)]
    j = int(np.argmax(alt < -7)) if (alt < -7).any() else int(4.5 * 3600 / paso)
    return dt.datetime.fromtimestamp(t0 + (i0 + j) * paso, Z).time().replace(second=0, microsecond=0)


def esperar_nubes(v):
    for mu in v.mundos.values():
        h = getattr(mu.nubes_r, "hilo", None)
        if h is not None:
            h.join()
        mu.nubes_r.t_fundido = 0.0


def preparar(v, t, hora, clima):
    """El tiempo de la escena (clima: None = el de siempre) y lo que no sale de una foto sola: la nieve ya en el suelo y,
    en la tormenta, un rayo en el momento de la foto."""
    tiempo_.PRUEBA.write_text(manual.linea_tiempo({"clima": clima, "intensidad": "normal"}) if clima else TIEMPO)
    if hasattr(v, "tiempo"):
        v.tiempo.t_prueba = -1e18  # que lo relea ya
    for mu in v.mundos.values():
        mu.clima.acum, mu.clima.t_acum = (4.0 if clima == "nieve" else 0.0), None
        mu.clima.rayos.actual, mu.clima.rayos.siguiente = None, hora + 999
    return v


def rayo(v, hora, disp):
    """Un rayo donde lo recorta la casilla (junto al campamento, menu_datos._cuadrado), siempre el mismo."""
    x0, x1 = (0.10, 0.40) if disp == "uno" else (0.14, 0.32)
    for mu in v.mundos.values():
        r = mu.clima.rayos
        for semilla in range(200):
            r.rng = np.random.default_rng([semilla, 95])
            sp, _ = r._rayo()
            if x0 <= (sp.x + sp.arr.shape[1] / 2 - r.c.mx0) / r.c.Wr <= x1:  # (en fracciones del encuadre de antes)
                break
        r.rng = np.random.default_rng([semilla, 95])  # (el mismo rayo otra vez)
        r.forzar(hora - 0.03, 1.0, pulsos=((0.0, 1.0),))
        r.siguiente = hora + 999


def escenas(disp, momentos, fecha):
    """Una capa nueva que ve frames/<disp> como si fuera la de eDP-1 (en la panorámica, la escena ancha entera).
    momentos: [(nombre, hora)] o, con clima, [(nombre, hora, clima)]."""
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "eDP-1").symlink_to(rutas.FRAMES / disp / "eDP-1")
        cv.FRAMES = Path(d)
        vv = restos.nueva()
        v = vv[0]
        marco = getattr(vv[1], "marco", None) if (rutas.FRAMES / disp / "disposicion.json").exists() else None
        t = time.time() // g.SEGUNDOS_CICLO * g.SEGUNDOS_CICLO + 700  # la estrella a media vida, como en las fotos
        for nombre, h, *clima in momentos:
            hora = dt.datetime.combine(fecha, h, Z).timestamp()
            clima = clima[0] if clima else None
            if MANUAL:
                preparar(v, t, hora, clima)
            for i in range(3):  # que se asienten las cachés (y las nubes, que se hacen en otro hilo)
                restos.foto(vv, t + i * 0.1, hora)
                esperar_nubes(v)
            if clima == "tormenta":
                rayo(v, hora, disp)
            img = restos.foto(vv, t + 0.4, hora)
            im = Image.fromarray((img * 255 + 0.5).astype(np.uint8))
            if marco is not None:  # la panorámica física: el encuadre de antes (las casillas recortan en fracciones de él)
                x, y, w, h = marco
                im = im.crop((round(x), round(y), round(x + w), round(y + h)))
            im = im.resize((im.width // 2, im.height // 2), Image.LANCZOS)
            tmp = salida / f".{disp}_{nombre}.png"
            im.save(tmp)
            tmp.replace(salida / f"{disp}_{nombre}.png")
            print(salida / f"{disp}_{nombre}.png", flush=True)
            t += 2 * g.SEGUNDOS_CICLO  # el mismo momento del ciclo


def hora_de(momento, fecha):
    return dt.time(*manual.hora_de_momento(momento, fecha))


def main_manual(fecha):
    lista = [(f"hora_{k}", hora_de(k, fecha)) for k, *_ in manual.MOMENTOS]
    lista += [(f"clima_{k}", hora_de(manual.HORA_MUESTRA.get(k, "manana"), fecha), k) for k, *_ in manual.CLIMAS]
    escenas("uno", lista, fecha)
    if (rutas.FRAMES / "pano" / "disposicion.json").exists():
        escenas("pano", lista, fecha)


# ─────────────────────────── eventos y fechas (K4) ───────────────────────────

PROPORCION = 1 / 0.72  # la parte de la casilla que no tapa la etiqueta (menu_datos._etiqueta)
NOCHE = dt.time(22, 30)
CAMPAMENTO = (0.02, 0.36, 0.46)  # (x0, y0, x1) en fracciones: hoguera, hamaca y su cielo
# clave: hora, f (fracción de su duración) o s (segundos desde que empieza), fecha («MM-DD», o la clave de una fecha del
# menú), marco (x0, y0, x1 en fracciones del monitor; sin él, donde pasa), ancho (el mínimo del recorte, px), busca (varias f:
# se queda con la que más se ve), suma (varias s, en una sola foto, como una exposición larga), estrella (junto a la estrella
# del ciclo, ya grande)
MITADES = (0.2, 0.35, 0.5, 0.65)
CASOS = {
    "fugaz": dict(s=lambda e: e.vuelo * 0.6), "bolido": dict(s=lambda e: e.vuelo * 0.5, marco=None, ancho=700),
    "cme": dict(f=0.25, estrella=420), "protuberancia": dict(f=0.55, estrella=200), "llamarada": dict(f=0.07, estrella=200),
    "cometa": dict(busca=MITADES), "sonda": dict(f=0.5, ancho=120), "nota": dict(ancho=200), "descanso": dict(marco=(0.14, 0.72, 0.30)),
    "brindis": dict(f=0.5, marco=(0.25, 0.68, 0.36)), "tic_luciernagas": dict(f=0.5, marco=(0.24, 0.46, 0.42)), "luna_cosecha": dict(marco=(0.0, 0.56, 0.28)),
    "aurora": dict(f=0.45, marco=(0.0, 0.0, 1.0)), "lluvia": dict(suma=lambda e: [f.t0 + f.vuelo * 0.6 - e.t0 for f in e.fugaces][:14], ancho=500), "constelacion": dict(f=0.6), "elegir_constelacion": dict(f=0.6),
    "satelite": dict(s=lambda e: e.t_dest, ancho=240), "pajaros": dict(hora=dt.time(9)),
    "zorro": dict(f=0.45, marco=(0.03, 0.70, 0.22)), "erizo": dict(fecha="primavera", f=0.42, marco=(0.10, 0.76, 0.24)),
    "conejos": dict(hora=dt.time(17, 50), f=0.4, marco=(0.66, 0.78, 0.86)), "ciervos": dict(hora=dt.time(17, 50), f=0.42, ancho=360),
    "guitarra": dict(hora=dt.time(20), f=0.5, marco=(0.08, 0.68, 0.24)), "cocina": dict(hora=dt.time(21, 30), f=0.5, marco=(0.11, 0.68, 0.27)),
    "lectura": dict(hora=dt.time(17), f=0.5, marco=(0.22, 0.66, 0.38)), "telescopio": dict(hora=dt.time(23, 30), f=0.5, marco=(0.28, 0.68, 0.42)),
    "papa_noel": dict(fecha="navidad", hora=dt.time(22), f=0.45), "melodia": dict(fecha="navidad", hora=dt.time(20), f=0.3, marco=CAMPAMENTO),
    "muñeco": dict(fecha="navidad", hora=dt.time(13), f=0.8), "campanadas": dict(fecha="nochevieja", hora=dt.time(23, 59), busca=(0.45, 0.55, 0.65, 0.75)),
    "camellos": dict(fecha="reyes", hora=dt.time(18, 10), f=0.3), "corazon": dict(fecha="punto_azul", hora=dt.time(21), f=0.45),
    "confeti": dict(fecha="02-09", hora=dt.time(17), f=0.12, marco=(0.06, 0.62, 0.36)), "mariposas": dict(fecha="primavera", hora=dt.time(12), f=0.5, ancho=300),
    "farolillos_san_juan": dict(fecha="san_juan", hora=dt.time(23), f=0.35), "tormenta_seca": dict(fecha="verano", hora=dt.time(23, 30), s=lambda e: e.rayos[0] + 0.03),
    "vencejos": dict(fecha="verano", hora=dt.time(20, 30), f=0.45), "remolino": dict(fecha="otoño", hora=dt.time(12), f=0.5),
    "ciguenas": dict(fecha="otoño", hora=dt.time(11), f=0.45), "murcielagos": dict(fecha="halloween", hora=dt.time(18, 40), busca=MITADES),
    "esqueletos": dict(fecha="halloween", hora=dt.time(21, 30), f=0.4), "fantasma": dict(fecha="halloween", hora=dt.time(22), f=0.5),
    "fuego_verde": dict(fecha="halloween", f=0.4, marco=(0.02, 0.62, 0.34)), "velas": dict(fecha="primavera", f=0.3),
    "dragon": dict(fecha="año_chino", f=0.5), "arbol_vida": dict(fecha="darwin", f=0.55), "punto_azul": dict(fecha="punto_azul", f=0.5, marco=(0.46, 0.14, 0.68)),
    "fuegos_andalucia": dict(fecha="andalucia", f=0.85), "pi": dict(fecha="pi", f=0.5), "capsula": dict(fecha="yuri", f=0.6),
    "tierra": dict(fecha="tierra", f=0.3, marco=(0.72, 0.46, 1.0)), "paginas": dict(fecha="libro", f=0.35, marco=(0.14, 0.58, 0.48)),
    "alunizaje": dict(fecha="luna", hora=dt.time(23, 55), f=0.3, marco=(0.16, 0.56, 0.34)), "fuegos_feria": dict(fecha="san_lucas", f=0.85, marco=(0.70, 0.62, 1.0)),
    "velas_flotantes": dict(fecha="accion_gracias", f=0.4, marco=(0.14, 0.52, 0.42)),
}
FECHAS = {  # clave: hora y marco (las de menu_arbol.FECHA_EVENTO usan la de su evento)
    "primavera": (dt.time(12), (0.14, 0.56, 0.42)), "verano": (dt.time(21, 25), CAMPAMENTO), "otoño": (dt.time(17, 45), (0.14, 0.56, 0.42)), "invierno": (dt.time(9), CAMPAMENTO),
    "san_juan": (dt.time(22, 30), (0.05, 0.64, 0.29)), "halloween": (dt.time(19), (0.06, 0.72, 0.27)), "navidad": (dt.time(18, 40), CAMPAMENTO),
    "nochevieja": (dt.time(23), CAMPAMENTO), "reyes": (dt.time(20), (0.06, 0.68, 0.30)), "san_anton": (dt.time(20), (0.62, 0.52, 1.0)),
    "año_chino": (dt.time(19), (0.18, 0.50, 0.42)), "darwin": (dt.time(12, 30), (0.38, 0.70, 0.56)),
    "andalucia": (dt.time(12, 30), (0.45, 0.66, 0.72)), "pi": (dt.time(12, 30), (0.08, 0.74, 0.27)),
    "tierra": (dt.time(12, 30), (0.38, 0.70, 0.56)), "libro": (dt.time(18), (0.14, 0.79, 0.29)),
    "san_lucas": (dt.time(19, 30), (0.70, 0.66, 0.96)), "accion_gracias": (dt.time(16), (0.20, 0.78, 0.35))}


def marco_px(im, m):
    """(x0, y0, x1) en fracciones → la caja, con la proporción de la casilla y sin salirse."""
    W, H = im.size
    w = (m[2] - m[0]) * W
    h = w / PROPORCION
    if h > H:
        h, w = H, H * PROPORCION
    x0 = min(max(0, m[0] * W + ((m[2] - m[0]) * W - w) / 2), W - w)
    y0 = min(max(0, m[1] * H), H - h)
    return tuple(round(v) for v in (x0, y0, x0 + w, y0 + h))


def donde_pasa(im, img, base, ancho=420):
    """La caja de lo que más cambia con el evento (no la luz suave que deja en el suelo)."""
    W, H = im.size
    d = np.abs(img - base).max(axis=2)
    if not (d > 0.03).any():
        return marco_px(im, (0, 0, 1))
    ys, xs = np.nonzero(d >= max(0.03, float(np.quantile(d[d > 0.03], 0.8))))
    (x0, x1), (y0, y1) = np.quantile(xs, (0.02, 0.98)), np.quantile(ys, (0.02, 0.98))
    w = min(max(ancho, (x1 - x0) * 1.3, (y1 - y0) * 1.3 * PROPORCION), W, H * PROPORCION)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    return marco_px(im, ((cx - w / 2) / W, (cy - w / PROPORCION / 2) / H, (cx + w / 2) / W))


def guardar(im, nombre):
    """Reducida y, si es de noche, algo más clara: en una casilla tan pequeña lo tenue no se vería."""
    a = np.asarray(im, np.float32) / 255
    if a.mean() < 0.25:
        im = Image.fromarray((np.clip(a, 0, 1) ** 0.72 * 255 + 0.5).astype(np.uint8))
    tmp = salida / f".{nombre}.png"
    im.resize((672, round(672 / PROPORCION)), Image.LANCZOS).save(tmp)
    tmp.replace(salida / f"{nombre}.png")
    print(salida / f"{nombre}.png", flush=True)


def main_eventos():
    import gc
    import cielo as cl
    import menu_arbol as arbol
    hoy = dt.date.today()
    (tiempo_.ESTADO / "ajustes.json").write_text('{"tiempo": {"activo": true}, "temporada_eventos": {"activos": false}}')
    cv.FRAMES = Path(tempfile.mkdtemp(prefix="outer-mini-"))
    (cv.FRAMES / "eDP-1").symlink_to(rutas.FRAMES / "uno" / "eDP-1")
    ciclo = time.time() // g.SEGUNDOS_CICLO * g.SEGUNDOS_CICLO
    T = ciclo + 700
    dias_ = {k: f for k, _n, f in arbol.fechas(hoy)}
    escena = [None, None, None]  # (clave, capa, la foto sin nada)

    def proxima(f):
        mm, dd = map(int, dias_.get(f, f).split("-"))
        d = dt.date(hoy.year, mm, dd)
        return d if d > hoy else d.replace(year=hoy.year + 1)

    def asentar(vv, h):
        vv[0].vivas(vv[2])  # (las constelaciones que se dibujan, ya con su cielo)
        for i in range(3):
            restos.foto(vv, T + 0.1 * i, h)
            esperar_nubes(vv[0])
        return restos.foto(vv, T + 0.5, h)

    def soltar():
        """La escena de antes, fuera también de la GPU (2026-12-13: se quedaban todas, hasta el tope de 2 GB, y a partir de ahí
        la memoria iba y venía de la swap: 41 min una sola miniatura)."""
        vv, escena[1], escena[2] = escena[1], None, None
        if vv is not None:
            vv[0].soltar_escena(vv[2])
            vv = None
        gc.collect()
        if cv.gpu.puesta() is not None:
            cv.gpu.puesta().limpiar(0.0)

    def preparada(fecha, hora):
        h = dt.datetime.combine(fecha, hora, Z).timestamp()
        if escena[0] != (h, T):
            # de noche, despejado: una nube delante taparía lo que se quiere enseñar
            tiempo_.PRUEBA.write_text(TIEMPO if 8 <= hora.hour < 18 else "0 0 0 4 250")
            soltar()
            vv = restos.nueva()
            vv[0].prueba_estacion = None  # la de esa fecha
            restos.foto(vv, T - 1, h)
            for mu in vv[0].mundos.values():
                mu.clima.acum = mu.clima.mojado_real = 0.0
            escena[:] = [(h, T), vv, asentar(vv, h)]
        return h, escena[1], escena[2]

    def sin_luna():
        """La primera noche, desde mañana, sin Luna a las 22:30."""
        _, vv, _ = preparada(hoy + dt.timedelta(days=1), NOCHE)
        astro = vv[0].mundos[vv[2]].astro
        for i in range(1, 31):
            d = hoy + dt.timedelta(days=i)
            luna = astro.luna(dt.datetime.combine(d, NOCHE, Z).timestamp())
            if not luna or luna["alt"] < -3:
                return d
        return hoy + dt.timedelta(days=1)

    def luna_llena_saliendo():
        _, vv, _ = preparada(hoy + dt.timedelta(days=1), NOCHE)
        astro = vv[0].mundos[vv[2]].astro
        t0 = dt.datetime.combine(proxima("09-08"), dt.time(12), Z).timestamp()  # (en su época: en invierno sale fuera de la escena)
        for i in range(0, 45 * 144):
            t = t0 + 600 * i
            luna, sol = astro.luna(t), astro.sol(t)[0]
            if luna and sol is not None and luna.get("fase", 0) > 0.97 and 6 < luna["alt"] < 10 and 86 < luna["az"] < 180 and sol < -8:
                q = dt.datetime.fromtimestamp(t, Z)
                return q.date(), q.time()
        return None

    def quiere(nombre):
        return SOLO is None or nombre in SOLO

    noche = sin_luna()
    for _g, _t, lista in arbol.EVENTOS:
        for accion, _n, _d in lista:
            k = arbol.clave(accion)
            if not quiere(k):
                continue
            q = CASOS.get(k, {})
            T = ciclo + (1150 if "estrella" in q else 700)
            try:
                fecha, hora = proxima(q["fecha"]) if "fecha" in q else noche, q.get("hora", NOCHE)
                if k == "luna_cosecha":
                    fecha, hora = luna_llena_saliendo()
                if k == "luna_roja":
                    fecha_eclipse = manual.fecha_luna_roja()
                    if not fecha_eclipse:
                        continue
                    fecha, hora = fecha_eclipse.date(), fecha_eclipse.time()
                h, vv, base = preparada(fecha, hora)
                v, c, real = vv
                mu = v.mundos[real]

                def momento(e, f=None, s=None):
                    if e.dur <= 0:  # (p. ej. las constelaciones, con fotogramas sin estrellas reales)
                        raise ValueError("no hay nada que ver")
                    return s if s is not None else q["s"](e) if "s" in q else e.dur * (f or q.get("f", 0.5))

                def lanzar(f=None, s=None):
                    """El evento, empezado hace lo justo para que ahora sea su mejor momento. → la foto"""
                    if accion.startswith("+"):
                        cumple = ()  # (sin nombre, las velas escriben «¡Feliz cumpleaños!»)
                        et = mu.eventos_t
                        et.dejar = lambda que: None
                        et.eventos, et.rng = [], np.random.default_rng(1)
                        cuanto = momento(et.empezar(k, T, fecha, cumple), f)
                        et.eventos, et.rng = [], np.random.default_rng(1)  # (otra vez igual)
                        ev = et.empezar(k, T + 0.5 - cuanto, fecha, cumple)
                        for i in range(int(cuanto / 0.1)):  # (las estelas, como en vivo)
                            ev.sprites(T + 0.5 - cuanto + 0.1 * i)
                        return asentar(vv, h)
                    otro = {"cumpleaños": "fugaz_nombre", "elegir_constelacion": "constelacion"}
                    crear = restos.casos(c)["cel_" + k if accion.startswith("~") else otro.get(k, k)]
                    if k == "satelite":  # uno de los que destellan
                        sem = next(i for i in range(200) if cl.Satelite(c, np.random.default_rng(i), T).modo == "destello")
                        crear = lambda t0: [cl.Satelite(c, np.random.default_rng(sem), t0)]  # noqa: E731
                    e = crear(T)[0]
                    evs = list(crear(T + 0.5 - momento(e, f, s) - (e.t0 - T)))
                    for x in evs:
                        x.nocturno, x.forzado = 0.0, True
                    v.plan[real].eventos = evs
                    return asentar(vv, h)
                img = None
                if k == "luna_cosecha":
                    mu.luna.cosecha_forzada = h + 999
                elif k == "luna_roja":
                    img = base
                elif k == "anyo":
                    (tiempo_.ESTADO / "prueba_anyo").write_text(f"explota {T - 11}")
                    v.leer_prueba_anyo()
                elif k == "descanso":
                    (tiempo_.ESTADO / "prueba_uso").write_text("95")
                    v.prueba_uso = 95.0
                    for i in range(40):  # (se enciende poco a poco)
                        restos.foto(vv, T - 20 + i * 0.5, h)
                elif k == "nota":
                    if not v.cono[real].pos:
                        continue
                    v.cono[real].destello(T - 0.4, list(v.cono[real].pos)[0])
                elif "suma" in q:
                    img = np.max([lanzar(s=s) for s in q["suma"](restos.casos(c)[k](T)[0])], axis=0)
                elif "busca" in q:
                    pruebas = [lanzar(f) for f in q["busca"]]
                    m = slice(h_ := base.shape[0] // 20, -h_), slice(w_ := base.shape[1] // 12, -w_)  # (no al borde)
                    img = max(pruebas, key=lambda a: float((np.abs(a - base)[m] ** 2).sum()))
                else:
                    img = lanzar()
                if img is None:
                    img = asentar(vv, h)
                im = Image.fromarray((img * 255 + 0.5).astype(np.uint8))
                if k == "luna_roja":
                    x, y, r, _ = mu.luna.ultima
                    w = 12 * r
                    caja = (x - w/2, y - w/2/PROPORCION, x + w/2, y + w/2/PROPORCION)
                elif "estrella" in q:
                    w, (W, H) = q["estrella"], im.size
                    caja = marco_px(im, ((c.sx - w / 2) / W, (c.sy - w / PROPORCION / 2) / H, (c.sx + w / 2) / W))
                else:
                    caja = marco_px(im, q["marco"]) if q.get("marco") else donde_pasa(im, img, base, q.get("ancho", 420))
                guardar(im.crop(caja), f"ev_{k}")
            except Exception as e:  # noqa: BLE001 (una que falle no deja sin las demás)
                print(f"miniatura {k}: {type(e).__name__}: {e}", file=sys.stderr, flush=True)
            finally:  # la escena, como estaba; si el evento dejó algo puesto, otra nueva
                if escena[1] is not None:
                    v_, _c, r_ = escena[1]
                    v_.plan[r_].eventos, v_.mundos[r_].eventos_t.eventos = [], []
                    for n in ("prueba_anyo", "prueba_uso"):
                        (tiempo_.ESTADO / n).unlink(missing_ok=True)
                    if k in ("luna_cosecha", "anyo", "descanso", "nota"):
                        escena[0] = None
                v = c = mu = vv = base = img = v_ = _c = None  # noqa: F841 (o la escena seguiría viva mientras se monta la siguiente)
    T = ciclo + 700
    for k, caso in FECHAS.items():
        if not quiere("fecha_" + k):
            continue
        try:
            img = preparada(proxima(k), caso[0])[2]
            im = Image.fromarray((img * 255 + 0.5).astype(np.uint8))
            guardar(im.crop(marco_px(im, caso[1])), f"fecha_{k}")
        except Exception as e:  # noqa: BLE001
            print(f"miniatura fecha {k}: {type(e).__name__}: {e}", file=sys.stderr, flush=True)
    (cv.FRAMES / "eDP-1").unlink()
    cv.FRAMES.rmdir()


def main():
    salida.mkdir(parents=True, exist_ok=True)
    tiempo_.ESTADO.mkdir(parents=True, exist_ok=True)
    tiempo_.PRUEBA.write_text(TIEMPO)  # con tiempo de prueba no se pide nada a Open-Meteo
    fecha = dt.date.today() + dt.timedelta(days=1)
    if MANUAL:
        return main_manual(fecha)
    if EVENTOS:
        return main_eventos()
    crep = hora_crepusculo(fecha)
    escenas("uno", [("crepusculo", crep), ("dia", dt.time(13)), ("noche", dt.time(1))], fecha)
    if (rutas.FRAMES / "pano" / "disposicion.json").exists():
        escenas("pano", [("crepusculo", crep)], fecha)


if __name__ == "__main__":
    main()
