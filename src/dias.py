"""
Los días señalados del fondo (fase G): qué días son cada año (los móviles también), cómo se llaman en «Próximas fechas»
y qué momento tienen. Lo de todo el día (la decoración) lo pinta dias_deco.py y el momento, una vez al pararse a mirar,
dias_eventos.py; los planifican temporada.activas y temporada_eventos.EventosTemporada.

Cada uno se apaga como las demás temporadas: en el menú (Interruptores → Temporada y días señalados, que guarda temporada_deco en ajustes.json) o con
«activa = false» en su sección [temporada.NOMBRE] de ajustes.toml (no hace falta que exista). Probar uno sin esperar:
outer-evento --temporada pi (la decoración) y outer-evento --temporada-evento pi (el momento).
"""
import datetime as dt
from dataclasses import dataclass
from typing import Callable

# El Año Nuevo Chino: el primer día del primer mes de su calendario (hora de China), hasta 2050. Comprobado con las
# lunas nuevas de Skyfield (pruebas/g1_fechas.py).
AÑO_CHINO = {2026: (2, 17), 2027: (2, 6), 2028: (1, 26), 2029: (2, 13), 2030: (2, 3), 2031: (1, 23), 2032: (2, 11),
             2033: (1, 31), 2034: (2, 19), 2035: (2, 8), 2036: (1, 28), 2037: (2, 15), 2038: (2, 4), 2039: (1, 24),
             2040: (2, 12), 2041: (2, 1), 2042: (1, 22), 2043: (2, 10), 2044: (1, 30), 2045: (2, 17), 2046: (2, 6),
             2047: (1, 26), 2048: (2, 14), 2049: (2, 2), 2050: (1, 23)}


def _fijo(mes, dia, hasta=None):
    """El mismo día todos los años (o del mes-día a hasta=(mes, día), incluido)."""
    def f(año):
        return dt.date(año, mes, dia), dt.date(año, *(hasta or (mes, dia)))
    return f


def _accion_gracias(año):
    """El cuarto jueves de noviembre."""
    uno = dt.date(año, 11, 1)
    d = uno + dt.timedelta(days=(3 - uno.weekday()) % 7 + 21)
    return d, d


def _chino(año):
    if año not in AÑO_CHINO:
        return None  # (fuera de la tabla: ese año no sale, en vez de salir mal)
    d = dt.date(año, *AÑO_CHINO[año])
    return d, d


@dataclass(frozen=True)
class Dia:
    titulo: str
    que: str  # lo que se ve, para «Próximas fechas»
    cuando: Callable  # año → (primer día, último día) o None
    momento: str | None = None  # el evento que pasa una vez al pararse a mirar (dias_eventos.CLASES)
    luz: str | None = "noche"  # con qué luz: «noche» (el Sol por debajo de −4°) o None (a cualquier hora)
    horas: tuple | None = None  # (desde, hasta) en horas; hasta > 24: la madrugada siguiente
    momento_el_ultimo: bool = False  # el momento, solo el último día


DIAS = {
    "san_anton": Dia("Lumbres de San Antón", "la hoguera arde alta y en las colinas se encienden otras lumbres",
                     _fijo(1, 16), horas=(18.0, 26.5)),
    "año_chino": Dia("Año Nuevo Chino", "farolillos rojos en los árboles y, al pararte a mirar, un dragón de chispas",
                     _chino, "dragon"),
    "darwin": Dia("Día de Darwin", "cuatro pinzones en la valla y, al pararte a mirar, el árbol de la vida",
                  _fijo(2, 12), "arbol_vida"),
    "punto_azul": Dia("Un punto azul pálido", "al pararte a mirar, la Tierra de un píxel en un rayo de luz (1990)",
                      _fijo(2, 14), "punto_azul"),
    "andalucia": Dia("Día de Andalucía", "banderines verdes y blancos en la valla y fuegos al pararte a mirar",
                     _fijo(2, 28), "fuegos_andalucia"),
    "pi": Dia("Día de Pi", "la hoguera, medida en radianes, y al pararte a mirar unos fuegos escriben 3,14159…",
              _fijo(3, 14), "pi"),
    "yuri": Dia("Noche de Yuri", "al pararte a mirar, la cápsula de Gagarin cruza el cielo: «¡Poyéjali!» (1961)",
                _fijo(4, 12), "capsula"),
    "tierra": Dia("Día de la Tierra", "un arbolito recién plantado y, al pararte a mirar, sale la Tierra tras la montaña",
                  _fijo(4, 22), "tierra", None),
    "libro": Dia("Día del Libro", "un libro y una rosa junto al fuego; al pararte a mirar, las páginas echan a volar",
                 _fijo(4, 23), "paginas", None),
    "luna": Dia("La llegada a la Luna", "el telescopio mira a la Luna y, al pararte a mirar, baja un módulo (1969)",
                _fijo(7, 20), "alunizaje"),
    "san_lucas": Dia("Feria de San Lucas", "farolillos de feria y una noria a lo lejos; la última noche, fuegos",
                     _fijo(10, 11, (10, 18)), "fuegos_feria", momento_el_ultimo=True),
    "accion_gracias": Dia("Acción de Gracias", "una mesita con una calabaza y una vela; al pararte a mirar, velas que suben",
                          _accion_gracias, "velas_flotantes"),
}


def activos(local, cfg=None):
    """Los que tocan en ese momento (datetime local). cfg: [temporada.*], para los apagados."""
    cfg = cfg or {}
    out = set()
    for nombre, d in DIAS.items():
        if not cfg.get(nombre, {}).get("activa", True):
            continue
        h0, h1 = d.horas or (0.0, 24.0)
        for atras in (0, 1) if h1 > 24 else (0,):  # (de madrugada, el de ayer)
            dia = local.date() - dt.timedelta(days=atras)
            r = d.cuando(dia.year)
            h = local.hour + local.minute / 60 + 24 * atras
            if r and r[0] <= dia <= r[1] and h0 <= h < h1:
                out.add(nombre)
    return out


def momento_de(nombre, hoy):
    """El evento que toca hoy al pararse a mirar (None si no tiene, o si es solo el último día y no es hoy)."""
    d = DIAS[nombre]
    if d.momento_el_ultimo:
        r = d.cuando(hoy.year)
        if not r or hoy != r[1]:
            return None
    return d.momento


def agenda(hoy, cfg=None):
    """[(primer día, último o None, título, qué se ve)]: la próxima vez de cada uno."""
    cfg = cfg or {}
    out = []
    for nombre, d in DIAS.items():
        if not cfg.get(nombre, {}).get("activa", True):
            continue
        for año in (hoy.year, hoy.year + 1):
            r = d.cuando(año)
            if r and r[1] >= hoy:
                out.append((r[0], r[1] if r[1] != r[0] else None, d.titulo, d.que))
                break
    return out
