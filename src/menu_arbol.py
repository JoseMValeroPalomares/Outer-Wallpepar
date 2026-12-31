"""(K4) Lo que sale en el menú (bin/outer-menu) y necesita miniatura: los eventos, por grupos, y las fechas. Aquí para que
lo compartan el menú, quien hace las miniaturas (menu_datos.py, menu_escenas.py) y outer-menu --comprobar. Sin numpy: el
menú tiene que abrir al instante.

Los eventos únicos y la celebración legendaria no están aquí a propósito: nunca se listan.
"""
import datetime as dt

import dias

# (clave, título, [(acción, nombre, qué es)]). acción: un evento de outer-evento, ~celebración, +animación de temporada o
# @especial (outer-menu: accion_evento). Si uno nuevo pasa por detrás de las nubes, también en TRAS_LAS_NUBES
EVENTOS = [
    ("cielo", "Cielo de noche", [
        ("fugaz", "Estrella fugaz", "a veces explota, se parte o parpadea"),
        ("bolido", "Bólido", "una fugaz enorme que se fragmenta e ilumina la escena"),
        ("cometa", "Cometa", "cola de polvo y de iones"),
        ("lluvia", "Lluvia de estrellas", "desde su radiante, por oleadas"),
        ("@luna_roja", "Luna roja", "eclipse total · fija la fecha y la hora manuales"),
        ("aurora", "Aurora", "cortinas verdes con rayos, rojo arriba"),
        ("satelite", "Satélite", "un punto que cruza despacio; a veces destella"),
        ("sonda", "Sonda", "sale de un planeta hacia la estrella"),
        ("constelacion", "Una constelación", "de las que se ven ahora, al azar"),
        ("@constelacion", "Elegir constelación…", "de las que se ven ahora")]),
    ("estrella", "Estrella y agujero", [
        ("protuberancia", "Protuberancia", "un bucle de plasma rojo en el borde"),
        ("llamarada", "Llamarada", "dos cintas de luz y una arcada de bucles"),
        ("cme", "Eyección de masa", "una burbuja de plasma; luego, aurora"),
        ("@anyo", "La estrella del año", "explotando: una prueba, no toca la de verdad"),
        ("disrupcion", "Se traga una estrella", "el agujero negro: disrupción por marea, ~1 min")]),
    ("campamento", "El campamento", [
        ("nave", "La nave pequeña", "cruza, aterriza tras una loma o curiosea un planeta"),
        ("pajaros", "Pájaros o búho", "cerca del horizonte"),
        ("zorro", "Un zorro", "se acerca al fuego y se sienta a mirarlo"),
        ("conejos", "Conejos", "junto a la valla"),
        ("erizo", "Un erizo", "olisquea por delante del fuego"),
        ("ciervos", "Ciervos", "en la loma de la derecha"),
        ("guitarra", "Toca la guitarra", "un rato, junto al fuego"),
        ("cocina", "Cocina en la hoguera", "un rato, con la olla"),
        ("lectura", "Lee en la hamaca", "un rato"),
        ("telescopio", "Mira por el telescopio", "un rato"),
        ("@descanso", "Invitación a descansar", "el tronco se ilumina"),
        ("@aniversario", "Aniversario del juego", ""),
        ("@nota", "Una nota nueva", "su destello en la constelación")]),
    ("fiestas", "Estaciones y fiestas", [
        ("+papa_noel", "Papá Noel", "deja un regalo hasta el 6 de enero"),
        ("+melodia", "Luces con melodía", "la guirnalda, al ritmo"),
        ("+muñeco", "Muñeco de nieve", "se queda hasta el 6 de enero"),
        ("+campanadas", "Las campanadas", "y el año nuevo"),
        ("+camellos", "Los Reyes en camello", "y sus regalos"),
        ("+corazon", "San Valentín", "un corazón de luciérnagas"),
        ("+confeti", "Carnaval", "confeti"),
        ("+mariposas", "Mariposas", ""),
        ("+farolillos_san_juan", "Farolillos S. Juan", "suben de la hoguera"),
        ("+tormenta_seca", "Tormenta seca", "a lo lejos"),
        ("+vencejos", "Vencejos", ""),
        ("+remolino", "Remolino de hojas", ""),
        ("+ciguenas", "Cigüeñas", ""),
        ("+luna_cosecha", "Luna de la cosecha", "la Luna, grande y anaranjada al salir"),
        ("+murcielagos", "Murciélagos", ""),
        ("+esqueletos", "Esqueletos que bailan", ""),
        ("+fantasma", "Un fantasma", ""),
        ("+fuego_verde", "La hoguera verde", ""),
        ("+velas", "Velas de cumpleaños", "se apagan, y fuegos con el nombre")]),
    ("dias", "Días señalados", [
        ("+dragon", "Año Nuevo Chino", "un dragón de chispas"),
        ("+arbol_vida", "Día de Darwin", "el árbol de la vida"),
        ("+punto_azul", "El punto azul pálido", "la Tierra en un rayo de luz"),
        ("+fuegos_andalucia", "Día de Andalucía", "fuegos verdes y blancos"),
        ("+pi", "Día de Pi", "3,14159… y el círculo"),
        ("+capsula", "Noche de Yuri", "la cápsula de Gagarin"),
        ("+tierra", "Día de la Tierra", "sale tras la montaña"),
        ("+paginas", "Día del Libro", "las páginas echan a volar"),
        ("+alunizaje", "Llegada a la Luna", "un módulo que baja"),
        ("+fuegos_feria", "San Lucas", "los fuegos de la feria, a lo lejos"),
        ("+velas_flotantes", "Acción de Gracias", "velas que suben desde la mesa")]),
    ("celebraciones", "Celebraciones", [
        ("~tic_fuegos", "Fuegos con un tic", ""),
        ("~tic_luciernagas", "Luciérnagas con un tic", ""),
        ("~rafaga", "Ráfaga de fugaces", ""),
        ("~constelaciones", "Tic de constelaciones", ""),
        ("~pirueta", "Pirueta de la nave", ""),
        ("~brindis", "Brindis en la hamaca", ""),
        ("~aurora_verde", "Destello de aurora", ""),
        ("~cohete_tic", "Cohete con un tic", "")]),
    ("avisos", "Avisos de prueba", [
        ("@examen", "Aviso de examen…", ""),
        ("@entrega", "Aviso de entrega…", ""),
        ("@cumpleaños", "Aviso de cumpleaños…", "")]),
]
MUESTRA = {"cielo": "aurora", "estrella": "llamarada", "campamento": "nave", "fiestas": "+papa_noel", "dias": "+dragon",
           "celebraciones": "~tic_fuegos", "avisos": "@examen", "todos": "bolido"}  # la miniatura de cada grupo
FECHA_EVENTO = {"punto_azul": "punto_azul", "yuri": "capsula", "luna": "alunizaje"}  # días sin nada en el suelo: su evento
TODOS = ("todos", "Todos")
RESUMEN = {"todos": "en una sola lista, para buscar escribiendo", "cielo": "fugaces, cometa, aurora, satélite, constelaciones…",
           "estrella": "llamaradas, eyecciones, la estrella del año, el agujero negro", "campamento": "la nave, pájaros, el descanso, guiños",
           "fiestas": "Navidad, Reyes, Halloween, San Juan, otoño, primavera…", "dias": "el momento de cada uno: el dragón, π, la cápsula…",
           "celebraciones": "las de completar tareas", "avisos": "como los de Panel Maestro"}


def clave(accion):
    """El nombre de archivo de la miniatura de un evento."""
    return "elegir_constelacion" if accion == "@constelacion" else accion.lstrip("~+@")


# Los que pasan detrás de las nubes: con el cielo tapado se lanzan, pero no se ven. El menú avisa y ofrece abrir un claro mientras
# duran. Medido uno a uno con pruebas/se_ve.py (2026-12-13), menos la lluvia de estrellas (son fugaces) y la disrupción (allí no
# salía): van en la misma capa. No están los de temporada ni la estrella del año (van por delante), ni el brindis (el brazo se ve).
TRAS_LAS_NUBES = frozenset((
    "luna_roja", "fugaz", "bolido", "cometa", "lluvia", "aurora", "satelite", "sonda", "constelacion", "elegir_constelacion", "protuberancia",
    "llamarada", "cme", "disrupcion", "nave", "pajaros", "aniversario", "tic_fuegos", "tic_luciernagas", "rafaga", "constelaciones",
    "pirueta", "aurora_verde", "cohete_tic", "examen", "entrega", "cumpleaños"))
RESPLANDOR = frozenset(("bolido", "tic_fuegos", "cohete_tic"))  # de estos, al menos, las nubes encendidas


def lo_tapa(accion, tiempo):
    """Lo que no deja ver ese evento con el tiempo que enseña el fondo (tiempo.visto): «esta tormenta», «esta lluvia»…, o None
    si se ve."""
    if tiempo is None or clave(accion) not in TRAS_LAS_NUBES:
        return None
    bajas, medias = (min(1.0, max(0.0, float(tiempo.get(k, 0.0)))) for k in ("bajas", "medias"))
    cubierto = (1 - (1 - bajas) * (1 - 0.8 * medias)) ** 1.6  # (como nubes_reales.cobertura)
    if cubierto < TAPA:
        return None
    if int(tiempo.get("codigo", 0)) >= 95:
        return "esta tormenta"
    if float(tiempo.get("nieve", 0.0)) > 0:
        return "esta nevada"
    if float(tiempo.get("visib", 30000.0)) < 2000:
        return "esta niebla"
    return "esta lluvia" if float(tiempo.get("lluvia", 0.0)) > 0 else "estas nubes"


TAPA = 0.5  # desde cuánto cielo cubierto se avisa


# La decoración de cada temporada y cada día (Interruptores → Temporada y días señalados): (clave, nombre, qué se ve)
TEMPORADAS = [
    ("navidad", "Navidad", "guirnalda de luces, luces en el árbol grande y su estrella"),
    ("nochevieja", "Nochevieja", "luces doradas y plateadas"), ("reyes", "Reyes", "zapatos junto al fuego"),
    ("primavera", "Primavera", "flores en los árboles de la hamaca"), ("verano", "Verano", "más luciérnagas"),
    ("san_juan", "San Juan", "la hoguera alta toda la noche"), ("otoño", "Otoño", "hojas al pie de los árboles"),
    ("halloween", "Halloween", "calabazas con cara y una telaraña")]
SEÑALADOS = [  # src/dias.py
    ("san_anton", "San Antón", "la hoguera alta y lumbres en las colinas"),
    ("año_chino", "Año Nuevo Chino", "farolillos rojos en la hamaca; un dragón de chispas"),
    ("darwin", "Día de Darwin", "pinzones en la valla; el árbol de la vida"),
    ("punto_azul", "Punto azul pálido", "la Tierra en un rayo de luz"),
    ("andalucia", "Día de Andalucía", "banderines y fuegos verdes y blancos"),
    ("pi", "Día de Pi", "π en el tambor; 3,14159… en chispas"),
    ("yuri", "Noche de Yuri", "una cápsula en órbita"),
    ("tierra", "Día de la Tierra", "un arbolito recién plantado; la Tierra sale"),
    ("libro", "Día del Libro", "un libro y una rosa; las páginas echan a volar"),
    ("luna", "Llegada a la Luna", "el telescopio, a la Luna; un alunizaje"),
    ("san_lucas", "San Lucas", "farolillos de feria y una noria; fuegos la última noche"),
    ("accion_gracias", "Acción de Gracias", "una mesita con una calabaza y velas que suben")]

# En mitad de cada estación, sin ninguna fiesta cerca
ESTACIONES = [("primavera", "Primavera", "05-05"), ("verano", "Verano", "07-30"), ("otoño", "Otoño", "11-05"),
              ("invierno", "Invierno", "01-25")]
FIESTAS = [("san_juan", "San Juan", "06-23"), ("halloween", "Halloween", "10-31"), ("navidad", "Nochebuena", "12-24"),
           ("nochevieja", "Nochevieja", "12-31"), ("reyes", "Noche de Reyes", "01-05")]


def fechas(hoy=None):
    """[(clave, nombre, «MM-DD»)]: las estaciones y, por orden desde hoy, las fiestas y los días señalados (los móviles, en
    su próxima fecha; San Lucas, en su última noche)."""
    hoy = hoy or dt.date.today()
    out = []
    for k, n, f in FIESTAS:
        mm, dd = map(int, f.split("-"))
        d = dt.date(hoy.year, mm, dd)
        out.append((d if d >= hoy else d.replace(year=hoy.year + 1), k, n))
    for k, n, _ in SEÑALADOS:
        for año in (hoy.year, hoy.year + 1):
            r = dias.DIAS[k].cuando(año)
            if r and r[1] >= hoy:
                out.append((r[1] if dias.DIAS[k].momento_el_ultimo else r[0] if r[0] >= hoy else hoy, k, n))
                break
    return ESTACIONES + [(k, n, d.strftime("%m-%d")) for d, k, n in sorted(out)]
