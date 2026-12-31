"""
Lectura de Panel Maestro, SOLO LECTURA: nunca escribe, mueve ni bloquea nada suyo.

La base se abre con «mode=ro» y «PRAGMA query_only»; en modo WAL un lector no bloquea a quien escribe. Si el panel
no está, cambia de formato o falla algo, devuelve listas vacías y lo apunta en panel.log: el fondo nunca falla por esto.
"""

import datetime as dt
import functools
import json
import re
import os
import sqlite3
import threading
import time
import unicodedata
from pathlib import Path

ESTADO = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local" / "state")) / "outer-wallpaper"
LOG = ESTADO / "panel.log"
_hilo = threading.local()  # leyendo: la función en marcha (con_reintento); primero: si es su primer intento
PANEL_ENV = Path.home() / ".local" / "share" / "panel-maestro" / "panel.env"
_ultimo_error = None  # (None: se lee bien; la capa lo pone en estado.json)
_errores = {}  # {qué se leía: [cuándo falló, los ya apuntados desde la última vez que se leyó bien]}
OLVIDO_S = 600  # una lectura que falló y ya no se hace (su interruptor, apagado) deja de contar


def log(msg):
    """Al log, cada error una vez hasta que se arregle (con la base cerrada cada lectura da varios) y sin crecer sin límite."""
    global _ultimo_error
    _ultimo_error = msg
    de_esta = _errores.setdefault(getattr(_hilo, "leyendo", None), [0.0, set()])
    de_esta[0] = time.monotonic()
    if msg in de_esta[1]:
        return
    de_esta[1].add(msg)
    try:
        ESTADO.mkdir(parents=True, exist_ok=True)
        if LOG.exists() and LOG.stat().st_size > 256_000:
            LOG.replace(LOG.with_suffix(".log.1"))
        with open(LOG, "a") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}\n")
    except OSError:
        pass


def ok():
    """Esto se ha leído bien. Lo de las demás lecturas sigue apuntado: si una tabla falla siempre, no se anuncia un arreglo
    (y otra vez el error) en cada lectura."""
    global _ultimo_error
    if _ultimo_error is None:
        return
    ahora = time.monotonic()
    for que in [q for q, (cuando, _) in _errores.items() if q in (None, getattr(_hilo, "leyendo", None)) or ahora - cuando > OLVIDO_S]:
        del _errores[que]  # (None: los de fuera de una lectura)
    if not _errores:
        log("Panel Maestro vuelve a leerse bien")
        _errores.clear()
        _ultimo_error = None


def motivo(e):
    """Distingue un cambio de formato (falta una tabla o columna) de un fallo pasajero (bloqueo, E/S)."""
    m = str(e).lower()
    return "Panel Maestro ha cambiado de formato" if ("no such" in m or "syntax" in m) else "Panel Maestro no se ha podido leer ahora"


class _OtraVez(Exception):
    pass


def fallo(e, msg):
    """Un error de SQLite al leer. Si es pasajero (E/S, bloqueo: el panel escribiendo justo entonces) y es el primer
    intento, se reintenta una vez a los 0,3 s (con_reintento) sin apuntar nada; si no, se apunta en panel.log."""
    if getattr(_hilo, "primero", False) and motivo(e).endswith("ahora"):
        raise _OtraVez from e
    log(msg)


def con_reintento(f):
    @functools.wraps(f)
    def envoltura(*a, **k):
        _hilo.primero, _hilo.leyendo = True, f.__name__
        try:
            try:
                return f(*a, **k)
            except _OtraVez:
                pass
            finally:
                _hilo.primero = False
            time.sleep(0.3)  # (siempre en un hilo aparte o en el menú: no frena el dibujo)
            return f(*a, **k)
        finally:
            _hilo.leyendo = None
    return envoltura


def ruta_bd():
    """Dónde está brain.db: PANEL_BRAIN_DB (entorno o panel.env) o la ruta por defecto del panel."""
    r = os.environ.get("PANEL_BRAIN_DB")
    if not r:
        try:
            for linea in PANEL_ENV.read_text().splitlines():
                if linea.strip().startswith("PANEL_BRAIN_DB="):
                    r = linea.split("=", 1)[1].strip().strip("'\"")
        except OSError:
            pass
    return Path(r) if r else Path.home() / "Projects" / "panel-maestro" / "data" / "brain.db"


def conectar(ruta=None):
    ruta = Path(ruta or ruta_bd())
    if not ruta.exists():
        raise FileNotFoundError(f"no encuentro la base de Panel Maestro en {ruta}")
    con = sqlite3.connect(f"file:{ruta}?mode=ro", uri=True, timeout=1.0)
    con.execute("PRAGMA query_only=ON")
    con.row_factory = sqlite3.Row
    return con


def sin_tildes(s):
    return "".join(c for c in unicodedata.normalize("NFD", s or "") if unicodedata.category(c) != "Mn").lower()


class Asignaturas:
    """Cada asignatura, por la sigla que enseña el panel (contextos.Nombrador), aunque el título se guardara con un alias
    («GABD · Examen» → «BD · Examen»)."""

    def __init__(self, con):
        self.siglas = {}  # id → sigla
        self._nombres = {}  # id → sus nombres, sin tildes
        self._de = {}  # nombre sin tildes → sigla (None = lo usan dos: no se toca)
        for r in con.execute("SELECT id, nombre, codigo, alias, archivada FROM asignaturas"):
            try:
                alias = json.loads(r["alias"] or "[]")
            except ValueError:
                alias = []
            sigla = r["codigo"] or r["nombre"]
            self.siglas[r["id"]] = sigla
            self._nombres[r["id"]] = {sin_tildes(x).strip() for x in [sigla, r["nombre"], *alias] if x}
            if r["codigo"] and not r["archivada"]:
                for n in self._nombres[r["id"]]:
                    self._de[n] = sigla if self._de.get(n, sigla) == sigla else None

    def sigla(self, texto):
        t = (texto or "").strip()
        return self._de.get(sin_tildes(t)) or t

    def titulo(self, texto, id_=None):
        """El título con la sigla del panel; si no nombra su asignatura (id_), se le pone delante."""
        t = (texto or "").strip()
        m = re.match(r"([^·:]{2,80}?)(\s+pr[aá]cticas)?(\s*[·:]\s*)(?=\S)", t)
        s = self._de.get(sin_tildes(m[1]).strip()) if m else None
        if s:
            return f"{s}{m[2] or ''}{m[3]}{t[m.end():]}"
        plano = sin_tildes(t)
        if id_ in self.siglas and not any(re.search(rf"(?<!\w){re.escape(n)}(?!\w)", plano) for n in self._nombres[id_]):
            return f"{self.siglas[id_]} · {t}"
        return re.sub(r"(?<!\w)[A-ZÑ]{3,}(?!\w)", lambda x: self._de.get(sin_tildes(x[0])) or x[0], t)


def titulo_bonito(texto):
    """«GABD · Práctica 7» → «Práctica 7 de GABD»: lo importante delante."""
    texto = (texto or "").strip()
    if " · " in texto:
        pre, resto = texto.split(" · ", 1)
        if len(pre) <= 18 and resto:
            return f"{resto} de {pre}"
    return texto


def _fecha(s):
    """«AAAA-MM-DD» o «AAAA-MM-DDTHH:MM» → (date, «HH:MM» o None)."""
    s = (s or "").strip()
    try:
        d = dt.date.fromisoformat(s[:10])
    except ValueError:
        return None, None
    hora = s[11:16] if len(s) >= 16 and s[10] in "T " else None
    return d, hora


def _tipo_por_palabras(texto, tipos):
    # la palabra clave tiene que abrir el título (tras «SIGLA · »): «Parcial 3 de teoría» es un examen, pero
    # «Confirmar fecha del parcial» es una tarea. Palabras enteras: «prácticas» no es «práctica».
    t = texto.split(" · ", 1)[1] if " · " in texto and len(texto.split(" · ", 1)[0]) <= 18 else texto
    palabras = re.findall(r"\w+", sin_tildes(t))
    primera = palabras[0] if palabras else ""
    for nombre, cfg in tipos.items():
        if any(sin_tildes(p) == primera for p in cfg.get("palabras", [])):
            return nombre
    return None


@con_reintento
def pendientes(tipos, hoy=None, ruta=None):
    """Lo que se acerca, según los tipos de ajustes.toml: [{clave, tipo, titulo, fecha, hora, dias}]."""
    hoy = hoy or dt.date.today()
    hasta = hoy + dt.timedelta(days=max([c.get("antelacion_dias", 0) for c in tipos.values()] + [0]))
    out = []
    try:
        con = conectar(ruta)
    except (OSError, sqlite3.Error) as e:
        log(f"sin avisos: {e}")
        return []
    try:
        asig = Asignaturas(con)
        desde, fin = hoy.isoformat(), (hasta + dt.timedelta(days=1)).isoformat()
        for r in con.execute("SELECT id, title, start, kind, asignatura_id FROM events "
                             "WHERE start >= ? AND start < ? AND (repeat IS NULL OR repeat = '')", (desde, fin)):
            tipo = r["kind"] if r["kind"] in tipos else None
            if tipo == "evento":
                tipo = _tipo_por_palabras(r["title"], {k: v for k, v in tipos.items() if k != "evento"}) or "evento"
            if tipo:
                d, h = _fecha(r["start"])
                out.append(dict(clave=f"ev{r['id']}", tipo=tipo, titulo=titulo_bonito(asig.titulo(r["title"], r["asignatura_id"])), fecha=d, hora=h))
        for r in con.execute("SELECT id, content, due_date, due_time, uni_tipo, asignatura_id FROM inbox "
                             "WHERE status = 'pending' AND due_date >= ? AND due_date < ? AND item_type = 'tarea' "
                             "AND (archivada IS NULL OR archivada = 0)", (desde, fin)):
            tipo = r["uni_tipo"] if r["uni_tipo"] in tipos else None
            if not tipo:
                tipo = _tipo_por_palabras(r["content"], tipos) or ("tarea" if "tarea" in tipos else None)
            if tipo:
                d, _ = _fecha(r["due_date"])
                out.append(dict(clave=f"it{r['id']}", tipo=tipo, titulo=titulo_bonito(asig.titulo(r["content"], r["asignatura_id"])),
                                fecha=d, hora=(r["due_time"] or None)))
        if "proyecto" in tipos:
            for r in con.execute("SELECT id, nombre, fecha_fin FROM proyectos WHERE fecha_fin >= ? AND fecha_fin < ? "
                                 "AND estado = 'en-curso'", (desde, fin)):  # (como «Lo que vence» del panel)
                d, _ = _fecha(r["fecha_fin"])
                out.append(dict(clave=f"pr{r['id']}", tipo="proyecto", titulo=f"Fin de {r['nombre']}", fecha=d, hora=None))
        ok()
    except sqlite3.Error as e:
        fallo(e, f"{motivo(e)} ({e}); sigo sin avisos hasta la próxima lectura")
        return []
    finally:
        con.close()
    for a in out:
        a["dias"] = (a["fecha"] - hoy).days if a["fecha"] else 99
    return [a for a in out if a["fecha"] and 0 <= a["dias"] <= tipos.get(a["tipo"], {}).get("antelacion_dias", 0)]


@con_reintento
def ultimo_id(ruta=None):
    try:
        con = conectar(ruta)
        try:
            ultimo = con.execute("SELECT COALESCE(MAX(id), 0) FROM item_log").fetchone()[0]
            ok()
            return ultimo
        finally:
            con.close()
    except OSError as e:
        log(f"sin celebraciones: {e}")
        return None
    except sqlite3.Error as e:
        fallo(e, f"sin celebraciones: {e}")
        return None


@con_reintento
def completadas(desde_id, ruta=None):
    """Tareas marcadas como hechas después de desde_id (item_log). → (lista, último id visto)."""
    try:
        con = conectar(ruta)
    except (OSError, sqlite3.Error) as e:
        log(f"sin celebraciones: {e}")
        return [], desde_id
    try:
        asig = Asignaturas(con)
        filas = con.execute("SELECT l.id, l.item_id, l.action, l.text, l.type, l.at, i.uni_tipo, i.asignatura_id, i.status "
                            "FROM item_log l LEFT JOIN inbox i ON i.id = l.item_id WHERE l.id > ? ORDER BY l.id",
                            (desde_id,)).fetchall()
        ok()
    except sqlite3.Error as e:
        fallo(e, f"{motivo(e)} ({e}); sigo sin celebraciones hasta la próxima lectura")
        return [], desde_id
    finally:
        con.close()
    out, ultimo = [], desde_id
    for r in filas:
        ultimo = max(ultimo, r["id"])
        if r["action"] != "done" or (r["type"] or "tarea") not in ("tarea", "idea"):
            continue
        texto = r["text"] or ""
        corto = asig.siglas.get(r["asignatura_id"]) or (asig.sigla(texto.split(" · ", 1)[0]) if " · " in texto else None)
        out.append(dict(item_id=r["item_id"], texto=r["text"] or "", tipo=r["uni_tipo"], asignatura=corto, at=r["at"]))
    return out, ultimo


@con_reintento
def registro_escrito(fecha, ruta=None):
    """¿Está el registro de rendimiento de esa fecha (rend_dias)? None si no se puede saber (y entonces, sin recordatorio)."""
    try:
        con = conectar(ruta)
    except (OSError, sqlite3.Error) as e:
        log(f"sin recordatorio del registro: {e}")
        return None
    try:
        escrito = con.execute("SELECT 1 FROM rend_dias WHERE fecha = ?", (fecha.isoformat(),)).fetchone() is not None
        ok()
        return escrito
    except sqlite3.Error as e:
        fallo(e, f"no puedo leer el registro de rendimiento ({e}); sin recordatorio")
        return None
    finally:
        con.close()


_NOTAS = [None, [], []]  # firma, notas, enlaces


@con_reintento
def notas(ruta=None):
    """Notas (id, título, categoría) y enlaces entre ellas: [[…]] del texto y aristas del grafo. Solo relee el
    texto si cambió algo (número de notas o última modificación). → (notas, enlaces) o None si no se puede."""
    try:
        con = conectar(ruta)
    except (OSError, sqlite3.Error) as e:
        log(f"sin constelación: {e}")
        return None
    try:
        firma = tuple(con.execute("SELECT COUNT(*), MAX(last_modified) FROM notes").fetchone())
        firma += tuple(con.execute("SELECT COUNT(*), MAX(id) FROM graph_edges").fetchone())
        if firma != _NOTAS[0]:
            filas = con.execute("SELECT id, title, category, content, encrypted FROM notes").fetchall()
            ids = {r["id"] for r in filas}
            por_titulo = {(r["title"] or "").strip().lower(): r["id"] for r in filas}
            enl = set()
            for r in filas:
                if r["encrypted"]:
                    continue  # de las cifradas, ni sus enlaces
                for m in re.findall(r"\[\[([^\]|#]+)", r["content"] or ""):
                    m = m.strip()
                    dst = m if m in ids else por_titulo.get(m.lower())
                    if dst and dst != r["id"]:
                        enl.add(tuple(sorted((r["id"], dst))))
            for a, b in con.execute("SELECT source, target FROM graph_edges"):
                if a in ids and b in ids and a != b:
                    enl.add(tuple(sorted((a, b))))
            _NOTAS[:] = [firma, [dict(id=r["id"], categoria=r["category"]) for r in filas], sorted(enl)]
        ok()
        return _NOTAS[1], _NOTAS[2]
    except sqlite3.Error as e:
        fallo(e, f"{motivo(e)} ({e}); sin constelación hasta la próxima lectura")
        return None
    finally:
        con.close()


@con_reintento
def dias_repaso(ruta=None):
    """Días en que se repasaron flashcards (study_days). None si no se puede saber."""
    try:
        con = conectar(ruta)
    except (OSError, sqlite3.Error) as e:
        log(f"sin racha: {e}")
        return None
    try:
        dias = [r[0] for r in con.execute("SELECT day FROM study_days ORDER BY day")]
        ok()
        return dias
    except sqlite3.Error as e:
        fallo(e, f"{motivo(e)} ({e}); sin racha hasta la próxima lectura")
        return None
    finally:
        con.close()
