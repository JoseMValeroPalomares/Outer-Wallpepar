#!/usr/bin/env python3
"""outer-calibrar: dónde está cada monitor en la mesa, para que la panorámica sea un solo paisaje (fase F).

Una capa encima de todo en cada monitor con una plantilla dibujada en milímetros del mundo (calibracion.py): líneas
cada 2 cm, la del horizonte, un círculo y dos diagonales que cruzan el marco, y una barra de 10 cm. Las teclas mueven la
plantilla en el monitor de la derecha hasta que se vea continua desde donde te sientas:

  ← → ↑ ↓   moverla (1 mm; con Mayús, 0,2 mm)        + −   más grande o más pequeña (1 %; con Mayús, 0,2 %)
  Tab       el siguiente monitor (si hay más de dos)  r     volver a lo de sin calibrar
  Intro     guardar                                   Esc   salir sin guardar (también sola a los 10 min)

  outer-calibrar              el asistente
  outer-calibrar --estado     lo guardado (o lo de sin calibrar)
  outer-calibrar --miniatura RUTA.jpg   la miniatura del menú
  outer-calibrar --probar N   abrirlo N segundos sin coger el teclado (pruebas)
"""

import math
import sys

import calibracion as cb

HORIZONTE_Y = 0.817  # (generate.HORIZONTE_Y: sin importar generate, que es pesado; se comprueba en --estado)
LIMITE_S = 600
PROBAR = int(sys.argv[sys.argv.index("--probar") + 1]) if "--probar" in sys.argv else 0


def horizonte_mm(disp):
    """La y del horizonte en el mundo: la de hoy en el monitor de referencia."""
    return disp[0]["alto_mm"] * HORIZONTE_Y


def aviso_horizonte(disp):
    """Dónde cae el horizonte en cada monitor (fracción de su alto) y si cae en mal sitio."""
    yh = horizonte_mm(disp)
    out = []
    for d in disp[1:]:
        f = (yh - d["y_mm"]) / d["alto_mm"]
        out.append((d["nombre"], f, not 0.55 <= f <= 0.92))
    return out


def dibujar(cr, disp, i, activo, px_w, px_h, guardado=None):
    """La plantilla vista desde el monitor i (cairo, en píxeles de ese monitor)."""
    d = disp[i]
    s = 1.0 / d["mm_px"]  # px por mm del mundo
    cr.set_source_rgb(0.06, 0.07, 0.09)
    cr.paint()
    cr.save()
    cr.scale(s, s)
    cr.translate(-d["x_mm"], -d["y_mm"])
    x0, y0, x1, y1 = cb.caja(disp)
    x0, y0, x1, y1 = x0 - 200, y0 - 200, x1 + 200, y1 + 200
    lw = 1.0 / s  # 1 px
    # cuadrícula cada 2 cm (más marcada cada 10 cm)
    yy = math.floor(y0 / 20) * 20
    while yy < y1:
        cr.set_source_rgba(0.55, 0.62, 0.75, 0.55 if yy % 100 == 0 else 0.22)
        cr.set_line_width(lw * (2 if yy % 100 == 0 else 1))
        cr.move_to(x0, yy)
        cr.line_to(x1, yy)
        cr.stroke()
        yy += 20
    # el horizonte
    yh = horizonte_mm(disp)
    cr.set_source_rgb(1.0, 0.62, 0.25)
    cr.set_line_width(lw * 4)
    cr.move_to(x0, yh)
    cr.line_to(x1, yh)
    cr.stroke()
    # círculo y diagonales centrados en el hueco entre el de referencia y el siguiente
    if len(disp) > 1:
        cx = (disp[0]["x_mm"] + disp[0]["ancho_mm"] + disp[1]["x_mm"]) / 2
    else:
        cx = disp[0]["ancho_mm"] / 2
    cy = yh - 70
    cr.set_source_rgb(0.95, 0.95, 0.95)
    cr.set_line_width(lw * 3)
    cr.arc(cx, cy, 60, 0, 2 * math.pi)
    cr.stroke()
    cr.set_line_width(lw * 2)
    for ang in (25, -25):
        t = math.tan(math.radians(ang))
        cr.move_to(x0, cy + (x0 - cx) * t)
        cr.line_to(x1, cy + (x1 - cx) * t)
        cr.stroke()
    cr.set_source_rgb(0.4, 0.85, 1.0)  # una cruz en el centro del círculo
    cr.set_line_width(lw * 2)
    for dx, dy in ((8, 0), (0, 8)):
        cr.move_to(cx - dx, cy - dy)
        cr.line_to(cx + dx, cy + dy)
        cr.stroke()
    # barra de 10 cm (para comprobar con una regla que el tamaño de la EDID es el de verdad)
    bx, by = d["x_mm"] + 15, d["y_mm"] + d["alto_mm"] - 25
    cr.set_source_rgb(0.95, 0.85, 0.3)
    cr.rectangle(bx, by, 100 / d["aumento"], 3 / d["aumento"])
    cr.fill()
    cr.restore()
    # el texto, en píxeles (5 mm de alto en cualquier monitor)
    import gi
    gi.require_version("Pango", "1.0")
    gi.require_version("PangoCairo", "1.0")
    from gi.repository import Pango, PangoCairo
    lay = PangoCairo.create_layout(cr)
    fs = 4.2 / d["mm_px"] * (1 / d["aumento"] if i else 1)
    lay.set_font_description(Pango.FontDescription.from_string(f"Sans {max(9, int(fs * 0.75))}px"))
    if i == 0:
        a = disp[activo]
        lineas = [f"<b>Calibrar la panorámica</b> · moviendo <b>{a['nombre']}</b>",
                  f"hueco {a['hueco_mm']:.1f} mm · altura {a['y_mm']:+.1f} mm · tamaño ×{a['aumento']:.3f}",
                  "flechas: mover · + −: tamaño · Mayús: fino · Tab: otro monitor · r: sin calibrar",
                  "<b>Intro</b>: guardar · <b>Esc</b>: salir sin guardar",
                  "Mira desde donde te sientas: que las líneas, el círculo y las diagonales sigan rectos al cruzar el marco."]
        for nombre, f, mal in aviso_horizonte(disp):
            lineas.append(f"el horizonte (naranja) cae al {f * 100:.0f} % de la altura de {nombre}"
                          + (" — <b>mal sitio</b>: se podrá alinear por el horizonte (F2)" if mal else ""))
        if guardado:
            lineas.append(f"<b>{guardado}</b>")
        lay.set_markup("\n".join(lineas), -1)
        cr.set_source_rgba(0, 0, 0, 0.6)
        tw, th = lay.get_pixel_size()
        cr.rectangle(30, 30, tw + 40, th + 30)
        cr.fill()
        cr.move_to(50, 45)
        cr.set_source_rgb(0.95, 0.95, 0.95)
        PangoCairo.show_layout(cr, lay)
    else:  # en los demás, solo un recordatorio (el texto largo, en el de referencia)
        lay.set_markup(f"Calibrando · {'<b>este</b>' if i == activo else 'otro'} monitor · flechas, + −, "
                       "Intro guarda, Esc sale" + (f" · <b>{guardado}</b>" if guardado else ""), -1)
        tw, th = lay.get_pixel_size()
        cr.set_source_rgba(0, 0, 0, 0.6)
        cr.rectangle(px_w - tw - 70, 30, tw + 40, th + 30)
        cr.fill()
        cr.move_to(px_w - tw - 50, 45)
        cr.set_source_rgb(0.95, 0.95, 0.95)
        PangoCairo.show_layout(cr, lay)
    lay.set_markup("la barra amarilla mide 10 cm", -1)
    cr.move_to((d["x_mm"] + 15 - d["x_mm"]) / d["mm_px"], (d["alto_mm"] - 25 - 2 - fs * d["mm_px"] * 1.4) / d["mm_px"])
    cr.set_source_rgb(0.95, 0.85, 0.3)
    PangoCairo.show_layout(cr, lay)


def estado():
    disp = cb.disposicion()
    try:
        import generate
        if abs(generate.HORIZONTE_Y - HORIZONTE_Y) > 1e-6:
            print(f"OJO: generate.HORIZONTE_Y = {generate.HORIZONTE_Y}, aquí {HORIZONTE_Y}")
    except Exception:  # noqa: BLE001
        pass
    print("calibrada" + (f" ({cb.leer().get('fecha', '')})" if cb.calibrada() else ": no (valores de sin calibrar)"))
    for d in disp:
        print(f"  {d['nombre']}: {d['mm'][0]:.0f} × {d['mm'][1]:.0f} mm, {1 / d['mm_px'] * d['aumento']:.2f} px/mm · "
              f"en el mundo x {d['x_mm']:.1f}, y {d['y_mm']:+.1f} mm · hueco {d['hueco_mm']:.1f} mm · ×{d['aumento']:.3f}")
    for nombre, f, mal in aviso_horizonte(disp):
        print(f"  horizonte al {f * 100:.0f} % de {nombre}" + (" (mal sitio)" if mal else ""))


def miniatura(ruta):
    import cairo
    disp = cb.disposicion()
    n = 336
    sup = cairo.ImageSurface(cairo.FORMAT_RGB24, n, n)
    cr = cairo.Context(sup)
    cr.set_source_rgb(0.06, 0.07, 0.09)
    cr.paint()
    x0, y0, x1, y1 = cb.caja(disp)
    e = (n - 40) / (x1 - x0)
    oy = (n * 0.72 - (y1 - y0) * e) / 2  # (debajo va el nombre, como en las demás casillas)
    for i, d in enumerate(disp):
        px, py = 20 + (d["x_mm"] - x0) * e, oy + (d["y_mm"] - y0) * e
        w, h = d["ancho_mm"] * e, d["alto_mm"] * e
        cr.set_source_rgb(0.14, 0.16, 0.2)
        cr.rectangle(px, py, w, h)
        cr.fill()
        cr.set_source_rgb(0.5, 0.55, 0.65)
        cr.set_line_width(1.5)
        cr.rectangle(px, py, w, h)
        cr.stroke()
    yh = oy + (horizonte_mm(disp) - y0) * e
    cr.set_source_rgb(1.0, 0.62, 0.25)
    cr.set_line_width(2)
    for d in disp:
        cr.move_to(20 + (d["x_mm"] - x0) * e, yh)
        cr.line_to(20 + (d["x_mm"] + d["ancho_mm"] - x0) * e, yh)
        cr.stroke()
    cx = 20 + (disp[0]["ancho_mm"] + (disp[1]["hueco_mm"] / 2 if len(disp) > 1 else 0) - x0) * e
    cr.set_source_rgb(0.95, 0.95, 0.95)
    cr.arc(cx, yh - 70 * e, 60 * e, 0, 2 * math.pi)
    cr.stroke()
    from PIL import Image
    img = Image.frombuffer("RGBA", (n, n), bytes(sup.get_data()), "raw", "BGRA", 0, 1).convert("RGB")
    import menu_datos
    menu_datos._etiqueta(img, "Calibrar…", menu_datos._fuente(n // 11)).save(ruta, quality=90)


def asistente():
    import gi
    gi.require_version("Gtk", "4.0")
    gi.require_version("Gdk", "4.0")
    gi.require_version("Gtk4LayerShell", "1.0")
    from gi.repository import Gdk, GLib, Gtk
    from gi.repository import Gtk4LayerShell as LS

    mons = cb.monitores()
    if len(mons) < 2:
        print("Hace falta más de un monitor conectado para calibrar la panorámica.", file=sys.stderr)
        return 1
    cal = cb.leer()
    for m in mons[1:]:  # partir de lo guardado o de lo de sin calibrar
        h, y, a = cb.ajustes_de(cal, m["nombre"], mons[0]["mm"], m["mm"])
        cal["monitores"].setdefault(m["nombre"], {}).update(hueco_mm=h, y_mm=y, aumento=a)
    st = dict(activo=1, disp=cb.disposicion(mons, cal), guardado=None, salida=1)
    areas = []

    def recalcular():
        st["disp"] = cb.disposicion(mons, cal)
        for a_ in areas:
            a_.queue_draw()

    def tecla(_c, kv, _code, mod):
        nombre = mons[st["activo"]]["nombre"]
        a = cal["monitores"][nombre]
        fino = bool(mod & Gdk.ModifierType.SHIFT_MASK)
        paso = 0.2 if fino else 1.0
        k = Gdk.keyval_name(kv) or ""
        if k == "Escape":
            app.quit()
        elif k in ("Return", "KP_Enter"):
            cb.guardar(cal)
            st["guardado"], st["salida"] = "Guardado. Se verá en el fondo al regenerar la panorámica.", 0
            recalcular()
            GLib.timeout_add(1500, app.quit)
        elif k == "Left":  # la plantilla del monitor, hacia la izquierda: el mundo empieza más a la derecha
            a["hueco_mm"] += paso
        elif k == "Right":
            a["hueco_mm"] -= paso
        elif k == "Up":
            a["y_mm"] += paso
        elif k == "Down":
            a["y_mm"] -= paso
        elif k in ("plus", "KP_Add", "equal", "minus", "KP_Subtract"):
            f = (1.002 if fino else 1.01) ** (1 if k in ("plus", "KP_Add", "equal") else -1)
            d = st["disp"][st["activo"]]  # crecer alrededor del centro de la pantalla
            cx, cy = d["x_mm"] + d["ancho_mm"] / 2, d["y_mm"] + d["alto_mm"] / 2
            a["aumento"] = min(2.0, max(0.5, a["aumento"] * f))
            ancho, alto = d["mm"][0] / a["aumento"], d["mm"][1] / a["aumento"]
            a["hueco_mm"] += (cx - ancho / 2) - d["x_mm"]
            a["y_mm"] = cy - alto / 2
        elif k in ("Tab", "ISO_Left_Tab"):
            st["activo"] = 1 + st["activo"] % (len(mons) - 1)
        elif k in ("r", "R"):
            for m in mons[1:]:
                cal["monitores"][m["nombre"]] = {}
                h, y, au = cb.ajustes_de({}, m["nombre"], mons[0]["mm"], m["mm"])
                cal["monitores"][m["nombre"]].update(hueco_mm=h, y_mm=y, aumento=au)
        else:
            return False
        recalcular()
        return True

    def activar(app_):
        pantallas = Gdk.Display.get_default().get_monitors()
        por_nombre = {pantallas.get_item(j).get_connector(): pantallas.get_item(j) for j in range(pantallas.get_n_items())}
        for i, m in enumerate(mons):
            gm = por_nombre.get(m["nombre"])
            if gm is None:
                continue
            win = Gtk.Window(application=app_)
            LS.init_for_window(win)
            LS.set_layer(win, LS.Layer.OVERLAY)
            LS.set_namespace(win, "outer-calibrar")
            for b in (LS.Edge.TOP, LS.Edge.BOTTOM, LS.Edge.LEFT, LS.Edge.RIGHT):
                LS.set_anchor(win, b, True)
            LS.set_exclusive_zone(win, -1)
            LS.set_monitor(win, gm)
            teclado = i == 0 and not PROBAR
            LS.set_keyboard_mode(win, LS.KeyboardMode.EXCLUSIVE if teclado else LS.KeyboardMode.NONE)
            area = Gtk.DrawingArea()
            area.set_draw_func(lambda _a, cr, w, h, i=i: dibujar(cr, st["disp"], i, st["activo"], w, h, st["guardado"]))
            win.set_child(area)
            areas.append(area)
            if i == 0:
                c = Gtk.EventControllerKey()
                c.connect("key-pressed", tecla)
                win.add_controller(c)
            win.present()
        GLib.timeout_add_seconds(PROBAR or LIMITE_S, lambda: app_.quit() or False)

    app = Gtk.Application(application_id="es.parate.calibrar")
    app.connect("activate", activar)
    app.run([])
    if st["salida"]:
        print("Sin guardar.")
    else:
        estado()
    return st["salida"]


if __name__ == "__main__":
    if "--estado" in sys.argv:
        estado()
    elif "--miniatura" in sys.argv:
        miniatura(sys.argv[sys.argv.index("--miniatura") + 1])
    elif "-h" in sys.argv or "--help" in sys.argv:
        print(__doc__)
    else:
        sys.exit(asistente())
