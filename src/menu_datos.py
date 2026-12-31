#!/usr/bin/env python3
"""
Datos del menú de rofi (outer-menu), precalculados para que el menú abra al instante:
  ~/.local/state/outer-wallpaper/menu/agenda.json   próximas fechas: fechas.toml, Panel Maestro, lluvias de estrellas,
                                                    eventos astronómicos reales, la estrella del año, aniversarios
  ~/.local/state/outer-wallpaper/menu/*.jpg         miniaturas de cada versión (disposición, tiempo, modo), hechas
                                                    con la escena compuesta de verdad (menu/escenas/, menu_escenas.py;
                                                    solo se rehace si cambia el código o los fotogramas)
  ~/.local/state/outer-wallpaper/menu/manual/       las de Escena (hora, fecha y clima); eventos/, las de los eventos (K4)
Se rehace sola (outer-menu la lanza aparte, con prioridad mínima) cuando algo de lo que usa es más nuevo.

  menu_datos.py --cache          rehace todo
  menu_datos.py --ajuste C V     guarda un interruptor en ajustes.json (C = «seccion.clave», V = true|false|texto)
"""

import datetime as dt
import json
import os
import sys
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import rutas  # noqa: E402
ESTADO = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local" / "state")) / "outer-wallpaper"
MENU = ESTADO / "menu"
MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
LADO = 336  # como las miniaturas del selector de fondos


def fecha(d1, d2=None):
    if d2 and d2 != d1:
        if d1.month == d2.month:
            return f"{d1.day}–{d2.day} {MESES[d1.month - 1]}"
        return f"{d1.day} {MESES[d1.month - 1]} – {d2.day} {MESES[d2.month - 1]}"
    return f"{d1.day} {MESES[d1.month - 1]}"


def proxima(hoy, mm, dd):
    import cielo
    return cielo.proxima_fecha(mm, dd, hoy)


def agenda(dias=400):
    sys.path.insert(0, str(AQUI))
    hoy = dt.date.today()
    hasta = hoy + dt.timedelta(days=dias)
    out = []

    def añadir(d1, titulo, que, d2=None, hora=None, tipo=""):
        if d1 and hoy <= (d2 or d1) and d1 <= hasta:
            out.append(dict(orden=d1.isoformat() + (hora or ""), cuando=fecha(d1, d2) + (f" {hora}" if hora else ""),
                            titulo=titulo, que=que, tipo=tipo))
    import cielo
    for f in cielo.fechas_anuales():  # fechas.toml
        mm, dd = map(int, f["dia"].split("-"))
        d = proxima(hoy, mm, dd)
        que = {"cumpleaños": "farolillos junto al fuego todo el día y aurora al contemplar; días antes, una fugaz con el nombre",
               "aniversario": "aurora y, al pararte a mirar, una onda dorada y una nave que despega hacia las estrellas"
               }.get(f["tipo"], "aurora segura al pararte a mirar")
        añadir(d, f["nombre"], que, tipo=f["tipo"])
    try:  # Panel Maestro (solo lectura)
        import avisos
        import panel
        tipos = {k: dict(v, antelacion_dias=120) for k, v in avisos.config().get("tipos", {}).items()
                 if (v.get("animacion") or v.get("antes")) and k != "cumpleaños"}
        anims = {"fuegos": "cohetes que escriben el aviso con chispas", "dirigible": "un dirigible con la pancarta"}
        for a in panel.pendientes(tipos, hoy=hoy):
            ant = avisos.config()["tipos"][a["tipo"]].get("antelacion_dias", 0)
            que = f"{anims.get(avisos.config()['tipos'][a['tipo']].get('animacion'), 'un aviso')}, desde {ant} días antes"
            añadir(a["fecha"], a["titulo"], que, hora=a.get("hora"), tipo=a["tipo"])
    except Exception as e:  # el menú nunca falla por el panel
        out.append(dict(orden="0", cuando="—", titulo="Panel Maestro", que=f"no se ha podido leer ({e})", tipo="error"))
    try:  # la decoración de temporada (ajustes.toml)
        import temporada
        for d1, d2, titulo, que in temporada.agenda(hoy):
            añadir(max(d1, hoy) if d2 else d1, titulo, que, d2, tipo="temporada")
    except Exception as e:  # el menú nunca falla por esto
        out.append(dict(orden="0", cuando="—", titulo="ajustes.toml [temporada]", que=f"no se ha podido leer ({e})", tipo="error"))
    import generate as g
    for ll in g.LLUVIAS_REALES:  # lluvias de estrellas reales
        m1, d1 = map(int, ll["desde"].split("-"))
        m2, d2 = map(int, ll["hasta"].split("-"))
        a = proxima(hoy - dt.timedelta(days=3), m1, d1)
        b = a.replace(month=m2, day=d2) if a else None
        if b and b < a:
            b = b.replace(year=b.year + 1)
        añadir(a, ll.get("nombre", "Lluvia de estrellas"), "lluvia de estrellas frecuente desde su radiante", b, tipo="lluvia")
    try:  # el cielo real (astro.json)
        j = json.loads(rutas.ASTRO_JSON.read_text())
        for e in j["eventos"]:
            d = dt.date.fromtimestamp(e["t"])
            hora = time.strftime("%H:%M", time.localtime(e["t"])) if e["tipo"].startswith("eclipse") else None
            if e["tipo"] == "eclipse_luna" and d >= hoy:
                # Los eclipses tienen un horizonte propio de cinco años.
                maximo = dt.datetime.fromtimestamp(e["t"] + 30)
                d, hora = maximo.date(), maximo.strftime("%H:%M")
                out.append(dict(orden=d.isoformat() + hora, cuando=f"{fecha(d)} {d.year} {hora}",
                                titulo=e["titulo"], que=e["que"], tipo=e["tipo"]))
                continue
            if e["tipo"] == "luna_nueva":
                continue  # demasiadas: solo las llenas
            añadir(d, e["titulo"], e["que"], hora=hora, tipo=e["tipo"])
    except (OSError, ValueError, KeyError):
        pass
    try:  # la estrella del año: su aniversario
        irr = json.loads((ESTADO / "irreversible.json").read_text())
        ini = dt.date.fromtimestamp(irr["instalado"])
        import cielo
        a = cielo.proxima_fecha(ini.month, ini.day, max(hoy, dt.date(ini.year + 1, 1, 1)))
        añadir(a, "Aniversario de la estrella del año", "al pararte a mirar, la estrella que envejecía todo el año explota",
               tipo="anyo")
    except (OSError, ValueError, KeyError):
        pass
    out.sort(key=lambda e: e["orden"])
    return out


# ─────────────────────────── miniaturas ───────────────────────────


def _fuente(tam):
    from PIL import ImageFont
    import subprocess
    try:
        ruta = subprocess.run(["fc-match", "-f", "%{file}", "JetBrains Mono:bold"], capture_output=True, text=True).stdout
        return ImageFont.truetype(ruta, tam)
    except (OSError, ValueError):
        return ImageFont.load_default()


ESCENAS = MENU / "escenas"
ESCENAS_MANUAL = ESCENAS / "manual"
MINI_MANUAL = MENU / "manual"  # las casillas de Escena: hora, fecha y clima (outer-menu las busca aquí)
ESCENAS_EVENTOS = ESCENAS / "eventos"
MINI_EVENTOS = MENU / "eventos"


def _cuadrado(im, x0f=0.02, wf=0.44):
    """El campamento (hoguera, hamaca, telescopio y el árbol de al lado) con su cielo, arriba de la casilla (lo de
    abajo lo tapa la etiqueta). En proporción a la escena: vale igual para la de 960 que para un fotograma. En la
    panorámica (escena de doble ancho), x0f=0.12 y wf=0.22: el mismo encuadre."""
    from PIL import Image
    alto = int(LADO * 0.72)
    w = im.width * wf
    x0, h = im.width * x0f, w * alto / LADO
    sub = im.crop((int(x0), int(im.height - h), int(x0 + w), im.height)).resize((LADO, alto), Image.LANCZOS)
    out = Image.new("RGB", (LADO, LADO), (8, 9, 12))
    out.paste(sub, (0, 0))
    return out


def _lienzo():
    from PIL import Image
    return Image.new("RGB", (LADO, LADO), (18, 20, 26))


def _etiqueta(im, texto, fuente):
    from PIL import ImageDraw
    dr = ImageDraw.Draw(im, "RGBA")
    dr.rectangle((0, int(LADO * 0.72), LADO, LADO), fill=(0, 0, 0, 150))
    w = dr.textlength(texto, font=fuente)
    if w > LADO - 20 and hasattr(fuente, "font_variant"):  # un nombre largo, con la letra justa para que quepa
        fuente = fuente.font_variant(size=int(fuente.size * (LADO - 20) / w))
        w = dr.textlength(texto, font=fuente)
    dr.text((LADO / 2, LADO * 0.86), texto, font=fuente, fill=(242, 244, 247), anchor="mm")
    return im


# Desde cuándo valen las escenas hechas: si un cambio del código se nota a la vista (un evento que se ve distinto, otra luz),
# pon aquí la fecha y la hora de ese cambio y se rehacen. Antes bastaba con tocar cualquier .py: media hora larga de un núcleo cada vez,
# aunque la imagen fuera la misma (2026-12-13).
ASPECTO = "2026-12-12 15:00"


def _marca_aspecto():
    return time.mktime(time.strptime(ASPECTO, "%Y-%m-%d %H:%M"))


def _marca_escenas():
    """Desde cuándo valen las escenas: el último cambio a la vista (ASPECTO), los ajustes y los fotogramas (el más nuevo)."""
    fuentes = [rutas.AJUSTES]
    for disp in ("uno", "pano"):
        fuentes += [rutas.FRAMES / disp / "eDP-1" / "paso_20.png", rutas.FRAMES / disp / "eDP-1" / "cielo.npz",
                    rutas.FRAMES / disp / "cielo.npz"]
    return max([_marca_aspecto()] + [f.stat().st_mtime for f in fuentes if f.exists()])


def escenas():
    """Rehace las escenas compuestas (menu_escenas.py, ~25 s con prioridad mínima) si cambió algo de lo que las
    pinta o tienen más de una semana (la decoración de temporada). Si falla, las miniaturas usan los fotogramas."""
    import subprocess
    import tempfile
    marca = _marca_escenas()
    try:
        m = json.loads((ESCENAS / "marca.json").read_text())
        if m.get("t", 0) >= marca and time.time() - m.get("t", 0) < 7 * 86400 and (ESCENAS / "uno_crepusculo.png").exists():
            return
    except (OSError, ValueError):
        pass
    with tempfile.TemporaryDirectory(prefix="outer-menu-") as estado:  # otro estado: no toca el de verdad
        env = dict(os.environ, XDG_STATE_HOME=estado, LD_PRELOAD="/usr/lib/libgtk4-layer-shell.so")
        import tope
        r = subprocess.run(tope.orden(["nice", "-n", "19", "ionice", "-c", "3", sys.executable, str(AQUI / "menu_escenas.py"),
                                       str(ESCENAS)], "miniaturas"), env=env, capture_output=True, text=True, timeout=5400)
    if r.returncode != 0:
        print(f"escenas: {r.stderr[-800:]}", file=sys.stderr)
        return
    import cielo
    cielo.guardar_estado(ESCENAS / "marca.json", {"marca": marca, "t": time.time()})


def escenas_manual():
    """Las escenas de Escena → Hora y Clima (menu_escenas.py --manual: 23 por disposición, unos minutos con prioridad
    mínima), con la misma marca que las demás: se rehacen solas cuando cambian a la vista (ASPECTO) o los fotogramas."""
    import subprocess
    import tempfile
    marca = _marca_escenas()
    try:
        m = json.loads((ESCENAS_MANUAL / "marca.json").read_text())
        if m.get("t", 0) >= marca and time.time() - m.get("t", 0) < 7 * 86400 and (ESCENAS_MANUAL / "uno_clima_lluvia.png").exists():
            return False
    except (OSError, ValueError):
        pass
    with tempfile.TemporaryDirectory(prefix="outer-menu-") as estado:  # otro estado: no toca el de verdad
        env = dict(os.environ, XDG_STATE_HOME=estado, LD_PRELOAD="/usr/lib/libgtk4-layer-shell.so")
        import tope
        r = subprocess.run(tope.orden(["nice", "-n", "19", "ionice", "-c", "3", sys.executable, str(AQUI / "menu_escenas.py"),
                                       "--manual", str(ESCENAS_MANUAL)], "miniaturas"), env=env, capture_output=True, text=True,
                           timeout=14400)
    if r.returncode != 0:
        print(f"escenas manuales: {r.stderr[-800:]}", file=sys.stderr)
        return False
    import cielo
    cielo.guardar_estado(ESCENAS_MANUAL / "marca.json", {"marca": marca, "t": time.time()})
    return True


def miniaturas_manual():
    """Una casilla por momento y por clima, para cada disposición con escenas (y «Otra hora…»), con su copia ✓."""
    from PIL import Image, ImageDraw
    import manual
    MINI_MANUAL.mkdir(parents=True, exist_ok=True)
    fuente = _fuente(LADO // 11)
    hechas = []
    for disp, encuadre in (("uno", (0.02, 0.44)), ("pano", (0.12, 0.22))):
        for tipo, lista in (("hora", manual.MOMENTOS), ("clima", manual.CLIMAS)):
            for k, nombre, *_ in lista:
                f = ESCENAS_MANUAL / f"{disp}_{tipo}_{k}.png"
                if not f.exists():
                    continue
                im = _etiqueta(_cuadrado(Image.open(f).convert("RGB"), *encuadre), nombre, fuente)
                destino = MINI_MANUAL / f"{disp}_{tipo}_{k}.jpg"
                im.save(destino, quality=88)
                hechas.append(destino)
    im = _lienzo()  # «Otra hora…»: un reloj
    dr = ImageDraw.Draw(im)
    c, r = (LADO / 2, LADO * 0.36), LADO * 0.2
    dr.ellipse((c[0] - r, c[1] - r, c[0] + r, c[1] + r), outline=(200, 204, 214), width=8)
    dr.line((c, (c[0], c[1] - r * 0.7)), fill=(200, 204, 214), width=8)
    dr.line((c, (c[0] + r * 0.5, c[1] + r * 0.15)), fill=(200, 204, 214), width=8)
    destino = MINI_MANUAL / "uno_hora_otra.jpg"
    _etiqueta(im, "Otra hora…", fuente).save(destino, quality=88)
    hechas.append(destino)
    dia = ESCENAS / "uno_dia.png"
    for clave, texto in (("hora_real", "La hora real"), ("clima_real", "El de Jaén"), ("fecha_hoy", "Hoy")):
        if dia.exists():
            im = _cuadrado(Image.open(dia).convert("RGB"))
            if clave == "hora_real" and (ESCENAS / "uno_crepusculo.png").exists():
                im = Image.composite(im, _cuadrado(Image.open(ESCENAS / "uno_crepusculo.png").convert("RGB")), _diagonal())
            destino = MINI_MANUAL / f"uno_{clave}.jpg"
            _etiqueta(im, texto, fuente).save(destino, quality=88)
            hechas.append(destino)
    for f in hechas:
        _insignia(f)


def _diagonal():
    """Mitad y mitad, con el corte en diagonal y suave: de día y anocheciendo."""
    from PIL import Image, ImageDraw, ImageFilter
    m = Image.new("L", (LADO, LADO))
    ImageDraw.Draw(m).polygon(((0, 0), (LADO * 0.62, 0), (LADO * 0.38, LADO), (0, LADO)), fill=255)
    return m.filter(ImageFilter.GaussianBlur(10))


def _claves_eventos():
    """Cada recorte que hace menu_escenas.py --eventos: {nombre del archivo: su clave para --solo}."""
    import menu_arbol as arbol
    out = {f"ev_{arbol.clave(a)}": arbol.clave(a) for _k, _n, li in arbol.EVENTOS for a, *_ in li}
    out.update({f"fecha_{k}": f"fecha_{k}" for k, *_ in arbol.fechas() if k not in arbol.FECHA_EVENTO})
    return out


def escenas_eventos():
    """Los recortes de los eventos y las fechas (K4; ~80, unos 15 min con prioridad mínima). Solo los que falten o sean más
    viejos que el último cambio a la vista (ASPECTO): si se corta a medias, la próxima vez sigue por donde iba. Los
    que no salen (p. ej. la nota, sin Panel Maestro) se apuntan para no repetirlos hasta que cambie algo."""
    import subprocess
    import tempfile
    marca = _marca_aspecto()
    try:
        m = json.loads((ESCENAS_EVENTOS / "marca.json").read_text())
        fallos = m["fallos"] if m["marca"] == marca else []
    except (OSError, ValueError, KeyError):
        fallos = []

    def faltan():
        return {n: k for n, k in _claves_eventos().items() if n not in fallos and not (
            (f := ESCENAS_EVENTOS / f"{n}.png").exists() and f.stat().st_mtime >= marca)}
    lista = faltan()
    if not lista:
        return False
    with tempfile.TemporaryDirectory(prefix="outer-menu-") as estado:  # otro estado: no toca el de verdad
        env = dict(os.environ, XDG_STATE_HOME=estado, LD_PRELOAD="/usr/lib/libgtk4-layer-shell.so")
        import tope
        r = subprocess.run(tope.orden(["nice", "-n", "19", "ionice", "-c", "3", sys.executable, str(AQUI / "menu_escenas.py"),
                                       "--eventos", "--solo=" + ",".join(lista.values()), str(ESCENAS_EVENTOS)], "miniaturas"),
                           env=env, capture_output=True, text=True, timeout=28800)
    if r.returncode != 0:
        print(f"escenas de eventos: {r.stderr[-800:]}", file=sys.stderr)
    else:
        import cielo
        cielo.guardar_estado(ESCENAS_EVENTOS / "marca.json", {"marca": marca, "fallos": fallos + list(faltan())})
    return True


def miniaturas_eventos():
    """Una casilla por evento, por grupo y por fecha. La que no tenga recorte, solo con su nombre (así la cuadrícula del
    menú está completa)."""
    from PIL import Image, ImageDraw
    import menu_arbol as arbol
    MINI_EVENTOS.mkdir(parents=True, exist_ok=True)
    MINI_MANUAL.mkdir(parents=True, exist_ok=True)
    fuente = _fuente(LADO // 11)

    def casilla(recorte, texto, destino):
        im = _lienzo()
        if (f := ESCENAS_EVENTOS / f"{recorte}.png").exists():
            im.paste(Image.open(f).convert("RGB").resize((LADO, int(LADO * 0.72)), Image.LANCZOS), (0, 0))
        elif recorte.endswith("constelacion"):  # (con fotogramas sin estrellas reales no se dibuja ninguna: el Carro)
            dr = ImageDraw.Draw(im)
            pts = [(LADO * x, LADO * y) for x, y in ((0.14, 0.2), (0.3, 0.19), (0.42, 0.27), (0.55, 0.34), (0.59, 0.51), (0.82, 0.5), (0.85, 0.32))]
            dr.line(pts + [pts[3]], fill=(96, 112, 150), width=3)
            for x, y in pts:
                dr.ellipse((x - 5, y - 5, x + 5, y + 5), fill=(225, 232, 250))
        _etiqueta(im, texto, fuente).save(destino, quality=88)
    grupos = dict([arbol.TODOS] + [(k, n) for k, n, _ in arbol.EVENTOS])
    for _k, _n, li in arbol.EVENTOS:
        for a, nombre, _d in li:
            casilla(f"ev_{arbol.clave(a)}", nombre, MINI_EVENTOS / f"{arbol.clave(a)}.jpg")
    for g, a in arbol.MUESTRA.items():
        casilla(f"ev_{arbol.clave(a)}", grupos[g], MINI_EVENTOS / f"grupo_{g}.jpg")
    for k, nombre, _f in arbol.fechas():
        ev = arbol.FECHA_EVENTO.get(k)
        destino = MINI_MANUAL / f"uno_fecha_{k}.jpg"
        casilla(f"ev_{ev}" if ev else f"fecha_{k}", nombre, destino)
        _insignia(destino)
    im = _lienzo()  # «Otra fecha…»: un calendario
    dr = ImageDraw.Draw(im)
    gris, (x0, y0, x1, y1) = (200, 204, 214), (LADO * 0.3, LADO * 0.18, LADO * 0.7, LADO * 0.56)
    dr.rounded_rectangle((x0, y0, x1, y1), 14, outline=gris, width=8)
    dr.rectangle((x0, y0 + 26, x1, y0 + 34), fill=gris)
    for x in (0.4, 0.6):
        dr.line((LADO * x, y0 - 16, LADO * x, y0 + 12), fill=gris, width=8)
    for i in range(6):
        x, y = x0 + 34 + (i % 3) * 33, y0 + 58 + (i // 3) * 30
        dr.ellipse((x - 6, y - 6, x + 6, y + 6), fill=gris)
    _etiqueta(im, "Otra fecha…", fuente).save(MINI_MANUAL / "uno_fecha_otra.jpg", quality=88)
    _insignia(MINI_MANUAL / "uno_fecha_otra.jpg")


def _insignia(f):
    """Copia de la miniatura f con una insignia ✓ en la esquina (f_on.jpg): así se ve lo que está puesto, sin bordes."""
    from PIL import Image, ImageDraw
    im = Image.open(f).convert("RGB")
    dr = ImageDraw.Draw(im, "RGBA")
    r, cx, cy = 26, LADO - 38, 38
    dr.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(60, 190, 110, 235), outline=(255, 255, 255, 220), width=3)
    dr.line(((cx - 12, cy + 1), (cx - 3, cy + 10), (cx + 13, cy - 9)), fill=(255, 255, 255), width=6, joint="curve")
    im.save(f.with_name(f.stem + "_on.jpg"), quality=88)


def miniaturas():
    from PIL import Image, ImageDraw, ImageEnhance
    MENU.mkdir(parents=True, exist_ok=True)

    def escena(disp, momento):
        f = ESCENAS / f"{disp}_{momento}.png"
        return Image.open(f).convert("RGB") if f.exists() else None

    uno = escena("uno", "crepusculo")
    if uno is None:  # sin escenas compuestas: los fotogramas de awww, aclarados (es lo único que hay)
        uno = ImageEnhance.Brightness(Image.open(rutas.FRAMES / "uno" / "eDP-1" / "paso_20.png").convert("RGB")).enhance(2.2)
    dia, noche = escena("uno", "dia") or uno, escena("uno", "noche") or uno
    pano = escena("pano", "crepusculo")
    if pano is None and (rutas.FRAMES / "pano" / "disposicion.json").exists():
        d = json.loads((rutas.FRAMES / "pano" / "disposicion.json").read_text())
        pano = Image.new("RGB", (d["ancho"], d["alto"]))
        for mon, x in d["monitores"].items():
            pano.paste(Image.open(rutas.FRAMES / "pano" / mon / "paso_20.png").convert("RGB"), (x, 0))
        pano = ImageEnhance.Brightness(pano).enhance(2.2)
    fuente = _fuente(LADO // 11)

    cuadrado, lienzo = _cuadrado, _lienzo

    def etiqueta(im, texto):
        return _etiqueta(im, texto, fuente)

    def pantallas(izq, der, etiqueta_txt, nombre):
        im = lienzo()
        w, h = 156, 88
        for i, sub in enumerate((izq, der)):
            x = 10 + i * (w + 4)
            if sub is None:
                ImageDraw.Draw(im).rectangle((x, 70, x + w, 70 + h), fill=(38, 40, 48))
                ImageDraw.Draw(im).text((x + 30, 70 + h / 2 - 10), "otro fondo", font=_fuente(16), fill=(150, 150, 160))
            else:
                im.paste(sub.resize((w, h), Image.LANCZOS), (x, 70))
            ImageDraw.Draw(im).rectangle((x, 70 + h + 4, x + w, 70 + h + 8), fill=(60, 62, 72))  # el pie del monitor
        etiqueta(im, etiqueta_txt).save(MENU / f"{nombre}.jpg", quality=88)

    pantallas(uno, uno, "Igual en los dos", "disp_uno")
    if pano:
        pantallas(pano.crop((0, 0, pano.width // 2, pano.height)), pano.crop((pano.width // 2, 0, pano.width, pano.height)),
                  "Panorámica", "disp_pano")
    pantallas(uno, None, "Solo en eDP-1", "disp_solo_eDP-1")
    pantallas(None, uno, "Solo en HDMI-A-1", "disp_solo_HDMI-A-1")
    recorte = cuadrado(uno)
    etiqueta(cuadrado(noche), "Siempre de noche").save(MENU / "tiempo_noche.jpg", quality=88)
    etiqueta(Image.composite(cuadrado(dia), recorte, _diagonal()), "Día y noche real").save(MENU / "tiempo_real.jpg", quality=88)
    for nombre, txt, cambio in (("modo_normal", "Normal", None), ("modo_discreto", "Discreto", "discreto"),
                                ("modo_estatico", "Estático", "estatico"), ("ver_contemplativa", "Contemplativa", "cont"),
                                ("ver_normal", "Siempre igual", None)):
        im = recorte.copy()
        dr = ImageDraw.Draw(im, "RGBA")
        if cambio == "discreto":
            dr.text((40, 48), "Examen · ··· ···", font=_fuente(22), fill=(255, 215, 140, 120))
            dr.line((36, 60, 300, 60), fill=(255, 255, 255, 160), width=3)
        elif nombre == "modo_normal":
            dr.text((40, 48), "Examen · en 3 días", font=_fuente(22), fill=(255, 215, 140, 220))
        elif cambio == "estatico":
            im = ImageEnhance.Color(im).enhance(0.4)
            dr = ImageDraw.Draw(im, "RGBA")
            dr.rectangle((140, 40, 156, 90), fill=(255, 255, 255, 200))
            dr.rectangle((176, 40, 192, 90), fill=(255, 255, 255, 200))
        elif cambio == "cont":
            dr.ellipse((150, 44, 186, 80), outline=(255, 230, 170, 200), width=3)
        etiqueta(im, txt).save(MENU / f"{nombre}.jpg", quality=88)
    im = lienzo()  # la casilla para volver (completa la cuadrícula: 3 filas de 4)
    dr = ImageDraw.Draw(im)
    dr.line((210, 120, 130, 120), fill=(200, 204, 214), width=10)
    dr.polygon(((110, 120), (150, 92), (150, 148)), fill=(200, 204, 214))
    etiqueta(im, "Volver").save(MENU / "volver.jpg", quality=88)


def insignias():
    """Una copia de cada miniatura con una insignia ✓ en la esquina: así se ve lo que está puesto (sin bordes)."""
    for f in MENU.glob("*.jpg"):
        if f.stem.endswith("_on") or f.stem == "volver":
            continue
        _insignia(f)


def con_bateria():
    """Hay cargador y ninguno conectado (como en la capa, sin cargar GTK)."""
    hay = False
    for f in Path("/sys/class/power_supply").glob("*"):
        try:
            if (f / "type").read_text().strip() == "Mains":
                hay = True
                if (f / "online").read_text().strip() == "1":
                    return False
        except OSError:
            pass
    return hay


def cache():
    import fcntl
    MENU.mkdir(parents=True, exist_ok=True)
    tmp = MENU / f"agenda.{os.getpid()}.tmp"  # primero la agenda (al momento, aunque otro esté con las miniaturas)
    tmp.write_text(json.dumps(agenda(), ensure_ascii=False))
    tmp.replace(MENU / "agenda.json")
    cerrojo = open(MENU / ".cache.lock", "w")
    try:  # el menú abierto dos veces seguidas lanza dos: el segundo no hace nada
        fcntl.flock(cerrojo, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return
    try:
        escenas()
    except Exception as e:  # sin escenas, miniaturas con los fotogramas
        print(f"escenas: {e}", file=sys.stderr)
    try:
        miniaturas()
        insignias()
    except Exception as e:  # sin miniaturas, el menú sigue (con texto)
        print(f"miniaturas: {e}", file=sys.stderr)
    try:  # las de Escena y luego las de los eventos, al final: son las que más tardan (y el menú no las espera)
        if escenas_manual() or not all((MINI_MANUAL / f"uno_{n}_on.jpg").exists() for n in ("clima_lluvia", "hora_real", "fecha_hoy")):
            miniaturas_manual()
    except Exception as e:
        print(f"miniaturas de hora y clima: {e}", file=sys.stderr)
    try:
        # (R5: las de los eventos tardan ~15 min: con batería esperan a la próxima vez que se abra el menú enchufado)
        if (not con_bateria() and escenas_eventos()) or not (MINI_MANUAL / "uno_fecha_otra_on.jpg").exists():
            miniaturas_eventos()
    except Exception as e:
        print(f"miniaturas de eventos: {e}", file=sys.stderr)


def ajuste(clave, valor):
    r = ESTADO / "ajustes.json"
    try:
        d = json.loads(r.read_text())
    except (OSError, ValueError):
        d = {}
    v = {"true": True, "false": False}.get(valor, valor)
    if isinstance(v, str):  # los números, como números (p. ej. tiempo.nieve_bajo)
        try:
            v = int(v) if v.lstrip("-").isdigit() else float(v.replace(",", "."))
        except ValueError:
            pass
    sec, k = clave.split(".", 1)
    d.setdefault(sec, {})[k] = v
    tmp = r.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1))
    tmp.replace(r)


if __name__ == "__main__":
    if "--cache" in sys.argv:
        a = time.time()
        cache()
        print(f"datos del menú en {time.time() - a:.1f} s → {MENU}")
    elif "--ajuste" in sys.argv:
        i = sys.argv.index("--ajuste")
        ajuste(sys.argv[i + 1], sys.argv[i + 2])
    else:
        print(__doc__)
