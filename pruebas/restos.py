#!/usr/bin/env python3
"""¿Algún evento deja restos? Dos capas en vivo idénticas avanzan por los mismos instantes (siempre hacia delante);
una tiene el evento y la otra no. Cuando el evento acaba, las dos tienen que verse igual. Usa la capa de verdad
(cielo_vivo.CieloVivo y su tic) con las texturas guardadas en memoria y compuestas sobre el fotograma de awww.

  LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so XDG_STATE_HOME=$(mktemp -d) python3 pruebas/restos.py [hora…] [caso…]

(el estado en un directorio temporal: no toca el de verdad). Horas por defecto: 00:00 y 13:00.
"""
import datetime as dt
import os
import sys
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent.parent
solo = [a for a in sys.argv[1:] if ":" not in a]  # (nombres de casos: solo esos, para repartir la prueba en varios procesos)
sys.argv, horas = ["cielo_vivo.py"], [a for a in sys.argv[1:] if ":" in a] or ["00:00", "13:00"]
sys.path.insert(0, str(AQUI / "src"))
import numpy as np  # noqa: E402

import cielo_vivo as cv  # noqa: E402
import cielo as cl  # noqa: E402
import generate as g  # noqa: E402


class Tex:  # en vez de subirla a la GPU, se guardan los píxeles (lo mismo que recibiría GTK)
    def __init__(self, arr):
        self.arr = np.asarray(cl.en_float(arr), np.float32)


class CapaFalsa:
    nodos = []
    versos = []  # (K9) la letra, encima de la escena (cielo_vivo.tic_letra)

    def queue_draw(self):
        pass


cv.textura = Tex
cv.estado_monitores = lambda: {"eDP-1": (False, False)}
cv.ventanas_por_monitor = lambda: {"eDP-1": []}


class SinLetra:
    """Ni la letra de la canción que esté sonando de verdad (la capa de pruebas usa los ajustes que haya)."""
    automatica = False

    def leer(self, *a):
        return None, None

    def __getattr__(self, nombre):  # (parar, cerrar…)
        return lambda *a, **k: None


cv.letras.Lector = SinLetra
# la roca cuántica, siempre a la vista (aquí solo hay una capa: en la panorámica física, lo que cae en el externo
# parecería que no lo ve nadie, y saltaría al azar en una capa y no en la otra)
import guinos  # noqa: E402
guinos.tapado = lambda *a, **k: False
# la luz, en este hilo (como pruebas/foto.py): en otro, cada capa la recibe en un momento distinto y difieren sin evento
import cielofisico  # noqa: E402
cielofisico.EN_HILO = False
cv.modo = lambda: "animado"
# lo que cada capa sortea por su cuenta (quien vive en el campamento, los animales, los guiños), con los mismos dados en las dos
_rng = np.random.default_rng
np.random.default_rng = lambda semilla=None: _rng(5 if semilla is None else semilla)
# el tiempo, fijo: el de verdad llega por la red en otro hilo, a cada capa en un momento, y la escena entera difiere sin evento
import tiempo as tiempo_  # noqa: E402
tiempo_.ESTADO.mkdir(parents=True, exist_ok=True)
tiempo_.PRUEBA.write_text("20 10 10 5 250 temp=8")


def descargar(tex):
    """Una textura de verdad (la de la GPU: shaders) → float32 premultiplicado, como la ve GTK."""
    from gi.repository import Gdk
    d = Gdk.TextureDownloader.new(tex)
    d.set_format(Gdk.MemoryFormat.R8G8B8A8_PREMULTIPLIED)
    datos, paso = d.download_bytes()
    w, h = tex.get_width(), tex.get_height()
    return np.frombuffer(datos.get_data(), np.uint8).reshape(h, paso // 4, 4)[:, :w].astype(np.float32) / 255


def componer(nodos, bg):
    """Como GTK: cada textura, escalada con filtro lineal, encima con su opacidad (premultiplicada)."""
    img = bg.copy()
    H, W = img.shape[:2]
    for nodo in nodos:
        tex, x, y, w, h, op = nodo[:6]
        a = tex.arr if hasattr(tex, "arr") else descargar(tex)
        if len(nodo) > 7 and nodo[7]:  # un mosaico (lluvia, nieve): la tesela repetida por toda la imagen
            a, x, y, w, h = cl.repetir(a, x, y, W, H), 0, 0, W, H
        hh, ww = a.shape[:2]
        if (int(round(w)), int(round(h))) != (ww, hh):
            fy = np.clip((np.arange(int(round(h))) + 0.5) * hh / h - 0.5, 0, hh - 1)
            fx = np.clip((np.arange(int(round(w))) + 0.5) * ww / w - 0.5, 0, ww - 1)
            y0_, x0_ = np.floor(fy).astype(int), np.floor(fx).astype(int)
            y1_, x1_ = np.minimum(y0_ + 1, hh - 1), np.minimum(x0_ + 1, ww - 1)
            wy, wx = (fy - y0_)[:, None, None], (fx - x0_)[None, :, None]
            a = (a[y0_][:, x0_] * (1 - wy) * (1 - wx) + a[y0_][:, x1_] * (1 - wy) * wx
                 + a[y1_][:, x0_] * wy * (1 - wx) + a[y1_][:, x1_] * wy * wx)
        if len(nodo) > 6 and nodo[6]:  # franjas cizalladas (el viento): como GTK, desplazadas en x
            a = cl.cizallar(a, y, nodo[6])
        x0, y0 = int(round(x)), int(round(y))
        hh, ww = a.shape[:2]
        sx0, sy0, dx0, dy0 = max(0, -x0), max(0, -y0), max(0, x0), max(0, y0)
        dx1, dy1 = min(W, x0 + ww), min(H, y0 + hh)
        if dx1 <= dx0 or dy1 <= dy0:
            continue
        sub = a[sy0 : sy0 + dy1 - dy0, sx0 : sx0 + dx1 - dx0]
        img[dy0:dy1, dx0:dx1] = sub[..., :3] * op + (1 - sub[..., 3:4] * op) * img[dy0:dy1, dx0:dx1]
    return np.clip(img, 0, 1)


def soltar(vv):
    """La escena de nueva(), fuera de la memoria y de la GPU: quien monta varias seguidas las acumula si no (cada una, ~300 MB).
    Llamarla sin guardar vv en otro sitio."""
    import gc
    vv[0].soltar_escena(vv[2])
    gc.collect()
    if cv.gpu.puesta() is not None:
        cv.gpu.puesta().limpiar(0.0)


def nueva():
    v = cv.CieloVivo(None)
    c, real = v.cielo_de("eDP-1")
    v.ventanas = {"eDP-1": (None, CapaFalsa(), real)}

    class VentanaFalsa:
        def destroy(self):
            pass

    def capa_lluvia(con):  # la capa de lo que cae (lloviendo o nevando, encima de la del cielo): también falsa
        if con not in v.lluvias:
            v.lluvias[con] = (VentanaFalsa(), CapaFalsa())
        return v.lluvias[con][1]
    v.capa_lluvia = capa_lluvia
    v.programar = lambda s: None  # (sin bucle de GTK, sus citas no llegan nunca y dejarían viva esta capa para siempre)
    for p in v.plan.values():
        p.actualizar = lambda *a, **k: []
    v.constelaciones_solas = lambda *a, **k: None  # (K6.5: las que se dibujan solas, al azar, tampoco)
    v.leer_pruebas_mundo = lambda t: None
    v.leer_prueba_agujero = lambda: None
    v.prueba_agujero, v.prueba_estacion = 1.0, 0  # el agujero con un año; primavera (nada al azar)
    v.gestor.cumple_hoy = lambda t: []
    v.musica = None  # sin la música de verdad: cada capa la oiría en otro momento (brillos de los instrumentos distintos)
    # los datos de Panel Maestro (constelación del conocimiento, piedras de la racha) se leen en otro hilo: aquí, una
    # vez y ya, para que las dos capas los tengan siempre igual (si no, una los tiene antes que la otra)
    import panel
    v.avisos_y_celebraciones = lambda *a, **k: None
    try:
        v.gestor.notas, v.gestor.enlaces = panel.notas() or (None, [])
        v.gestor.dias = panel.dias_repaso()
    except Exception:  # sin panel: sin constelación ni racha (como en la capa de verdad)
        pass
    v.gestor.version_datos += 1

    class SinRacha:  # las piedras de la racha aparecen con su animación cuando llegan los datos: no son de ningún evento
        def sprites(self, t):
            return []

        def actualizar(self, *a, **k):
            pass
    import avisos
    import conocimiento
    v.cono[real] = conocimiento.Conocimiento(c, avisos.config().get("conocimiento", {}))
    v.racha[real] = SinRacha()
    return v, c, real


def foto(vv, t, hora, mirar=True):
    """La capa, avanzada hasta t, y su foto. mirar=False: solo avanza (componerla entera en float son varios segundos)."""
    v, c, real = vv
    v.prueba_hora, v.t_prueba_hora = hora, t
    v.t_plan = 0
    cv.time.time = lambda: t
    v.letra_viva = False  # (sin bucle de GTK, el temporizador de la letra no llega: el tic la pone al día él mismo)
    v.tic()
    if getattr(c, "agujero", None) is not None and c.agujero._real() is None:  # (K6.4: con estrellas reales no lo usa)
        while not c.agujero.fondos:  # el cielo de detrás del agujero se carga aparte: esperarlo
            c.agujero.fondo(t)
            time.sleep(0.1)
        v.tic()
    nubes = getattr(v.mundos.get(real), "nubes_r", None)
    if getattr(nubes, "hilo", None) is not None:  # (su hilo: que las dos capas las tengan a la vez, no cuando le toque a cada una)
        nubes.hilo.join()
    if not mirar:
        return None
    paso = int((t % g.SEGUNDOS_CICLO) // (g.SEGUNDOS_CICLO / g.PASOS))
    encima = v.lluvias["eDP-1"][1].nodos if "eDP-1" in v.lluvias else []  # lo que cae, y lo que va detrás
    capa = v.ventanas["eDP-1"][1]
    return componer(capa.nodos + capa.versos + encima, cl.png_paso(real, paso)[:, : c.W].astype(np.float32) / 255)


def casos(c):
    import avisos as av
    import cuidado
    import guinos
    import nubes as nb
    r = lambda: np.random.default_rng(1)  # noqa: E731
    out = {n: (lambda t0, n=n: [cl.EVENTOS[n](c, r(), t0)]) for n in cl.EVENTOS}
    out.update({
        "examen": lambda t0: [av.Fuegos(c, r(), t0, texto="Examen de Física · en 3 días")],
        "entrega": lambda t0: [av.Dirigible(c, r(), t0, texto="Práctica 7 · mañana")],
        "fugaz_nombre": lambda t0: [av.FugazNombre(c, r(), t0, "Ana")],
        "farolillos": lambda t0: [av.FarolillosEvento(c, r(), t0)],
        "avivar": lambda t0: [av.Avivar(c, r(), t0, minutos=0.5)],
        "buho": lambda t0: [cuidado.buho(c, r(), t0)],
        "aniversario": lambda t0: guinos.aniversario(c, r(), t0),
        "rachas_viento": lambda t0: [nb.Rachas(c, r(), t0, (900.0, 400.0))],
    })
    for n in av.CELEBRACIONES:
        out["cel_" + n] = lambda t0, n=n: av.crear_celebracion(c, r(), t0, n, texto="¡Hecho!")
    return out


def main():
    A, B = nueva(), nueva()
    lista = casos(B[1])
    t = time.time() // g.SEGUNDOS_CICLO * g.SEGUNDOS_CICLO + 600
    malos = []
    for h in horas:
        hh, mm = map(int, h.split(":"))
        hora = dt.datetime.combine(dt.date.today(), dt.time(hh, mm)).timestamp()
        for nombre, crear in lista.items():
            if solo and nombre not in solo:
                continue
            evs = crear(t + 1)
            B[0].plan[B[2]].eventos = list(evs)
            dur = max(e.t0 + e.dur for e in evs) - (t + 1)
            for x in (0.5, 1 + min(dur * 0.5, 30), 1 + dur + 1.5):  # antes, durante y después
                fin = x > 1 + dur  # (lo que se compara: cuando ya ha acabado)
                fa, fb = foto(A, t + x, hora, fin), foto(B, t + x, hora, fin)
            r = float(np.abs(fb - fa).max() * 255)
            if r > 0.5:
                ys, xs = np.nonzero(np.abs(fb - fa).max(axis=2) * 255 > 0.5)
                malos.append(f"{h} · {nombre}: {r:.1f}/255 en x {xs.min()}–{xs.max()}, y {ys.min()}–{ys.max()}")
            print(f"{h} · {nombre:<20} restos al acabar {r:4.1f}/255", flush=True)
            t += dur + 5
            B[0].plan[B[2]].eventos = []
    print("\nCON RESTOS:" if malos else "\nNingún evento deja restos.", *malos, sep="\n")
    return 1 if malos else 0


if __name__ == "__main__":
    sys.exit(main())
