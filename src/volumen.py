#!/usr/bin/env python3
"""outer-volumen: el volumen de lo que suena en el fondo (ambiente, hoguera, melodía, truenos y campanadas).

  outer-volumen               la barra: arrastrar, rueda o flechas (5 %; con Mayús, 1 %) · m: silenciar · Esc: cerrar
  outer-volumen 40            al 40 %
  outer-volumen +5 | -5       más o menos (útil para un atajo de teclado)
  outer-volumen silencio      apagar o encender el sonido
  outer-volumen estado        cómo está
  outer-volumen --probar N    la barra N segundos, sin coger el teclado (pruebas)

El 50 % es el volumen de siempre (0,12) y el 100 %, 12 dB más. Se guarda en ajustes.json (contemplacion.volumen), como los
interruptores del menú, y la capa lo coge en marcha: config/ajustes.toml no se toca.
"""
import json
import re
import sys
import threading
import time
from pathlib import Path

import menu_datos

TOPE = 0.48  # contemplacion.volumen con la barra al 100 %
SIEMPRE = 0.12  # (generate.CONTEMPLACION: sin importar generate, que es pesado)
CIERRE_S = 120  # sin tocarla, la barra se va sola
COLORES = Path.home() / ".config" / "rofi" / "wallust" / "colors-rofi.rasi"  # los mismos que el menú


def a_volumen(pct):
    """De la barra (0–100) a contemplacion.volumen. Cuadrática: el oído no nota lo mismo un paso abajo que arriba."""
    p = min(100.0, max(0.0, float(pct))) / 100
    return round(TOPE * p * p, 6)


def a_pct(vol):
    return round(100 * (min(TOPE, max(0.0, float(vol))) / TOPE) ** 0.5)


def leer():
    """→ (0–100, si el sonido está encendido): ajustes.toml con ajustes.json por encima."""
    import tomllib
    c = {}
    try:
        c.update(tomllib.loads(menu_datos.rutas.AJUSTES.read_text()).get("contemplacion", {}))
    except (OSError, ValueError):
        pass
    try:
        c.update(json.loads((menu_datos.ESTADO / "ajustes.json").read_text()).get("contemplacion", {}))
    except (OSError, ValueError, AttributeError):
        pass
    try:
        pct = a_pct(c.get("volumen", SIEMPRE))
    except (TypeError, ValueError):
        pct = a_pct(SIEMPRE)
    return pct, bool(c.get("sonido", False))


def poner(pct=None, sonido=None):
    menu_datos.ESTADO.mkdir(parents=True, exist_ok=True)
    if pct is not None:
        menu_datos.ajuste("contemplacion.volumen", str(a_volumen(pct)))
    if sonido is not None:
        menu_datos.ajuste("contemplacion.sonido", "true" if sonido else "false")


def texto():
    pct, sonido = leer()
    return f"{pct} %" + ("" if sonido else " · sonido apagado")


def capa_suena():
    """Si el fondo ya está sonando, el cambio se oye en él: no hace falta la muestra."""
    try:
        e = json.loads((menu_datos.ESTADO / "estado.json").read_text())
        return time.time() - e.get("t", 0) < 120 and bool(e.get("sonido_ambiente"))
    except (OSError, ValueError, AttributeError):
        return False


class Muestra:
    """La hoguera, bajito, mientras se mueve la barra y poco más: para oír lo que se está poniendo. Se carga al primer
    movimiento, en otro hilo (numpy y la grabación), y no suena si ya lo hace el fondo."""

    def __init__(self):
        self.mezcla = self.reloj = None
        self.vol = SIEMPRE
        self.cerrojo = threading.Lock()

    def mover(self, vol):
        self.vol = vol
        if self.reloj is not None:
            self.reloj.cancel()
        self.reloj = threading.Timer(1.8, self.callar)
        self.reloj.daemon = True
        self.reloj.start()
        threading.Thread(target=self._sonar, daemon=True).start()

    def _sonar(self):
        with self.cerrojo:
            if self.mezcla is None:
                if capa_suena():
                    return
                import ambiente
                ambiente.SUBIDA = 0.5
                self.mezcla = ambiente.Ambiente()
                self.mezcla.t_buho = float("inf")
            self.mezcla.pedir({"hoguera": 1.0}, self.vol)

    def callar(self):
        with self.cerrojo:
            if self.mezcla is not None:
                self.mezcla.pedir({}, self.vol)


def colores():
    c = dict(foreground="#CFDCE9", color13="#698AAC", color15="#B2C5D7")
    try:
        c.update((k, v) for k, v in re.findall(r"^\s*(\w+):\s*(#[0-9A-Fa-f]{6});", COLORES.read_text(), re.M) if k in c)
    except OSError:
        pass
    return c


CSS = """
window.volumen {{ background: transparent; }}
.panel {{ background: linear-gradient(to bottom, #11141B, #0B0B0E); color: #E6EBF2; border: 1px solid alpha({color13}, 0.75); border-radius: 18px;
  padding: 18px 22px 16px 18px; font-family: "Adwaita Sans", "JetBrainsMono Nerd Font Propo", sans-serif; font-size: 15px; }}
.panel .cifra {{ font-weight: bold; font-size: 17px; font-feature-settings: "tnum"; }}
.panel .ayuda {{ font-size: 12px; color: #A3AEBD; }}
.panel button {{ background: linear-gradient(to bottom, #232833, #1A1E26); border: 1px solid alpha(white, 0.08); box-shadow: 0 1px 3px alpha(black, 0.45); outline: none;
  color: {color15}; font-size: 24px; min-width: 48px; min-height: 48px; padding: 0; border-radius: 13px; }}
.panel button:hover {{ background: linear-gradient(to bottom, #2D3441, #232833); border-color: alpha({color15}, 0.38); }}
.panel scale {{ padding: 10px 0; }}
.panel scale trough {{ background: #07080A; min-height: 8px; border-radius: 4px; border: none; box-shadow: inset 0 0 0 1px alpha(white, 0.12); }}
.panel scale highlight {{ background: linear-gradient(to right, {color13}, {color15}); min-height: 8px; border-radius: 4px; border: none; }}
.panel scale slider {{ background: linear-gradient(to bottom, #FFFFFF, #D5DCE5); min-width: 20px; min-height: 20px; margin: -7px; border-radius: 10px;
  border: none; box-shadow: 0 1px 4px rgba(0,0,0,0.6); }}
.panel scale marks {{ margin: 0; }}
.panel scale marks indicator {{ background: alpha({foreground}, 0.5); min-height: 5px; min-width: 2px; }}
.panel.callado scale highlight {{ background: alpha({color15}, 0.35); }}
.panel.callado scale slider {{ background: {color13}; }}
"""


def icono(pct, sonido):
    return "\U000F075F" if not sonido or pct == 0 else "\U000F057F" if pct < 34 else "\U000F0580" if pct < 67 else "\U000F057E"


def barra(probar=0):
    import gi
    gi.require_version("Gtk", "4.0")
    gi.require_version("Gdk", "4.0")
    gi.require_version("Gtk4LayerShell", "1.0")
    from gi.repository import Gdk, GLib, Gtk
    from gi.repository import Gtk4LayerShell as LS

    pct, sonido = leer()
    st = dict(sonido=sonido, guardar=0, toque=time.monotonic(), hecho=False)
    muestra = Muestra()

    def activar(app):
        if st["hecho"]:  # (abierta otra vez: ya está en pantalla)
            return
        st["hecho"] = True
        css = Gtk.CssProvider()
        css.load_from_string(CSS.format(**colores()))
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
        win = Gtk.Window(application=app, title="Volumen del fondo")
        win.set_css_classes(["volumen"])
        LS.init_for_window(win)
        LS.set_layer(win, LS.Layer.OVERLAY)
        LS.set_namespace(win, "outer-volumen")
        for b in (LS.Edge.TOP, LS.Edge.BOTTOM, LS.Edge.LEFT, LS.Edge.RIGHT):
            LS.set_anchor(win, b, True)
        LS.set_exclusive_zone(win, -1)
        LS.set_keyboard_mode(win, LS.KeyboardMode.NONE if probar else LS.KeyboardMode.EXCLUSIVE)

        panel = Gtk.Box(spacing=12, halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER, width_request=560)
        panel.add_css_class("panel")
        boton = Gtk.Button(valign=Gtk.Align.CENTER, focusable=False)
        columna = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, hexpand=True)
        fila = Gtk.Box()
        titulo = Gtk.Label(label="Volumen del fondo", xalign=0, hexpand=True)
        cifra = Gtk.Label(xalign=1)
        cifra.add_css_class("cifra")
        fila.append(titulo)
        fila.append(cifra)
        escala = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
        escala.set_draw_value(False)
        escala.add_mark(50, Gtk.PositionType.BOTTOM, None)
        escala.set_value(pct)
        escala.update_property([Gtk.AccessibleProperty.LABEL], ["Volumen del fondo"])
        ayuda = Gtk.Label(xalign=0)
        ayuda.add_css_class("ayuda")
        for w in (fila, escala, ayuda):
            columna.append(w)
        panel.append(boton)
        panel.append(columna)
        win.set_child(panel)

        def pintar():
            v = round(escala.get_value())
            boton.set_label(icono(v, st["sonido"]))
            boton.update_property([Gtk.AccessibleProperty.LABEL], ["Silenciar" if st["sonido"] else "Encender el sonido"])
            cifra.set_label(f"{v} %" if st["sonido"] else "apagado")
            (panel.remove_css_class if st["sonido"] else panel.add_css_class)("callado")
            ayuda.set_label("← → ajustar · m silenciar · Esc cerrar" if st["sonido"] else "m o mover la barra: encender el sonido · Esc cerrar")

        def guardar():
            st["guardar"] = 0
            poner(round(escala.get_value()), st["sonido"])
            return False

        def cambio(*_):
            st["toque"] = time.monotonic()
            v = round(escala.get_value())
            if v > 0:
                st["sonido"] = True
            pintar()
            muestra.mover(a_volumen(v))
            if not st["guardar"]:  # arrastrando, como mucho unas ocho veces por segundo
                st["guardar"] = GLib.timeout_add(120, guardar)

        def silenciar(*_):
            st["toque"] = time.monotonic()
            st["sonido"] = not st["sonido"]
            if st["sonido"] and escala.get_value() < 1:
                escala.set_value(50)  # (encenderlo a cero no se oiría)
            pintar()
            if st["sonido"]:
                muestra.mover(a_volumen(escala.get_value()))
            else:
                muestra.callar()
            guardar()

        def cerrar(*_):
            if st["guardar"]:
                GLib.source_remove(st["guardar"])
                guardar()
            app.quit()

        def tecla(_c, kv, _code, mod):
            k = Gdk.keyval_name(kv) or ""
            paso = 1 if mod & Gdk.ModifierType.SHIFT_MASK else 5
            if k in ("Escape", "Return", "KP_Enter", "q"):
                cerrar()
            elif k in ("Right", "Up", "plus", "KP_Add", "l", "k"):
                escala.set_value(escala.get_value() + paso)
            elif k in ("Left", "Down", "minus", "KP_Subtract", "h", "j"):
                escala.set_value(escala.get_value() - paso)
            elif k == "Home":
                escala.set_value(0)
            elif k == "End":
                escala.set_value(100)
            elif k in ("m", "M", "space"):
                silenciar()
            else:
                return False
            return True

        def rueda(_c, _dx, dy):
            escala.set_value(escala.get_value() - 5 * dy)
            return True

        def pinchar(_g, _n, x, y):
            ok, r = panel.compute_bounds(win)
            if ok and not (r.get_x() <= x <= r.get_x() + r.get_width() and r.get_y() <= y <= r.get_y() + r.get_height()):
                cerrar()

        escala.connect("value-changed", cambio)
        boton.connect("clicked", silenciar)
        for c, senal, f in ((Gtk.EventControllerKey(), "key-pressed", tecla), (Gtk.GestureClick(), "pressed", pinchar),
                            (Gtk.EventControllerScroll(flags=Gtk.EventControllerScrollFlags.VERTICAL), "scroll", rueda)):
            c.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
            c.connect(senal, f)
            win.add_controller(c)

        def vigilar():
            if time.monotonic() - st["toque"] > CIERRE_S:
                cerrar()
            return True
        GLib.timeout_add_seconds(5, vigilar)
        if probar:
            GLib.timeout_add_seconds(probar, cerrar)
        st.update(escala=escala, tecla=tecla, silenciar=silenciar, cerrar=cerrar)  # (para las pruebas)
        pintar()
        win.present()
        if probar:  # (el ratón, para lo de debajo)
            import cairo
            win.get_surface().set_input_region(cairo.Region())
        escala.grab_focus()
        win.set_focus_visible(False)  # (el contorno, solo al moverse con el teclado)

    app = Gtk.Application(application_id="es.parate.volumen")
    app.connect("activate", activar)
    return app, st, muestra


def main(args):
    if not args or args[0] == "--probar":
        app, _, _ = barra(int(args[1]) if args else 0)
        app.run([])
        return 0
    a = args[0]
    pct, sonido = leer()
    if a in ("-h", "--help"):
        print(__doc__.strip())
        return 0
    if a == "silencio":
        poner(sonido=not sonido)
    elif re.fullmatch(r"[+-]\d{1,3}", a):
        nuevo = min(100, max(0, pct + int(a)))
        poner(nuevo, True if nuevo > pct else None)
    elif re.fullmatch(r"\d{1,3}%?", a) and int(a.rstrip("%")) <= 100:
        nuevo = int(a.rstrip("%"))
        poner(nuevo, True if nuevo else None)
    elif a != "estado":
        print("Uso: outer-volumen [0–100 | +N | -N | silencio | estado]", file=sys.stderr)
        return 1
    print(f"volumen del fondo: {texto()}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
