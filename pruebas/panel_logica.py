#!/usr/bin/env python3
"""Lo que el fondo lee de Panel Maestro, con una base de mentira en una carpeta temporal.

    python3 pruebas/panel_logica.py          la lógica (nunca abre la base real)
    python3 pruebas/panel_logica.py --real   además, que cada lectura funcione con la base real (solo lectura)"""
import datetime as dt
import os
import sqlite3
import sys
import tempfile
from pathlib import Path

TMP = tempfile.TemporaryDirectory()
os.environ["XDG_STATE_HOME"] = TMP.name
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import panel  # noqa: E402

HOY = dt.date(2027, 3, 1)
TIPOS = {"examen": dict(palabras=["examen", "parcial"], antelacion_dias=7), "entrega": dict(palabras=["entrega", "práctica"], antelacion_dias=3),
         "proyecto": dict(antelacion_dias=3), "tarea": dict(antelacion_dias=1)}


def base(ruta):
    con = sqlite3.connect(ruta)
    con.executescript("""
        CREATE TABLE asignaturas (id INTEGER PRIMARY KEY, nombre TEXT, codigo TEXT, alias TEXT, archivada INTEGER DEFAULT 0);
        CREATE TABLE events (id INTEGER PRIMARY KEY, title TEXT, start TEXT, kind TEXT, asignatura_id INTEGER, repeat TEXT);
        CREATE TABLE inbox (id INTEGER PRIMARY KEY, content TEXT, item_type TEXT DEFAULT 'tarea', status TEXT DEFAULT 'pending',
                            due_date TEXT, due_time TEXT, uni_tipo TEXT, asignatura_id INTEGER, archivada REAL);
        CREATE TABLE proyectos (id INTEGER PRIMARY KEY, nombre TEXT, estado TEXT, fecha_fin TEXT);
        CREATE TABLE item_log (id INTEGER PRIMARY KEY, item_id INTEGER, action TEXT, text TEXT, type TEXT, at REAL);
        INSERT INTO asignaturas (id, nombre, codigo, alias) VALUES (1, 'Informática gráfica', 'GI', '["IG"]'),
            (2, 'Bases de datos', 'BD', '["GABD"]'), (3, 'Fundamentos de programación', 'FP', '[]'), (4, 'Gestión de proyectos', 'GP', '["GCPI"]');
        INSERT INTO events (id, title, start, kind, asignatura_id, repeat) VALUES
            (1, 'GABD · Examen de prácticas', '2027-03-03', 'examen', 2, NULL), (2, 'Examen final', '2027-03-04T09:00', 'examen', 1, NULL),
            (3, 'Entrega Practica 7 GCPI', '2027-03-02T21:30', 'entrega', NULL, NULL), (4, 'Clase', '2027-03-02', 'clase', 2, '{}'),
            (5, 'Examen del carné', '2027-03-05', 'examen', NULL, NULL), (6, 'Examen lejano', '2027-04-05', 'examen', 2, NULL);
        INSERT INTO inbox (id, content, due_date, uni_tipo, asignatura_id, status) VALUES
            (1, 'Punteros y memoria', '2027-03-02', 'entrega', 3, 'pending'), (2, 'IG · Práctica 3', '2027-03-02', 'entrega', 1, 'pending'),
            (3, 'Práctica hecha', '2027-03-02', 'entrega', 1, 'processed');
        INSERT INTO proyectos VALUES (1, 'Uno', 'en-curso', '2027-03-02'), (2, 'Dos', 'terminado', '2027-03-02'),
            (3, 'Tres', 'pausado', '2027-03-02'), (4, 'Cuatro', 'idea', '2027-03-02');
        INSERT INTO item_log VALUES (1, 3, 'done', 'Práctica hecha', 'tarea', 1), (2, 2, 'done', 'IG · Práctica 3', 'tarea', 2),
            (3, 9, 'done', 'GABD · Práctica 7', 'tarea', 3), (4, 8, 'reopen', 'Otra', 'tarea', 4), (5, 7, 'check', 'Rutina', 'rutina', 5);
    """)
    con.commit()
    con.close()


ruta = Path(TMP.name) / "brain.db"
base(ruta)
vistos = {a["clave"]: a["titulo"] for a in panel.pendientes(TIPOS, hoy=HOY, ruta=ruta)}
esperado = {"ev1": "Examen de prácticas de BD", "ev2": "Examen final de GI", "ev3": "Entrega Practica 7 GP", "ev5": "Examen del carné",
            "it1": "Punteros y memoria de FP", "it2": "Práctica 3 de GI", "pr1": "Fin de Uno"}
assert vistos == esperado, vistos
hechas, ultimo = panel.completadas(0, ruta=ruta)
assert ultimo == 5 and [(h["item_id"], h["asignatura"]) for h in hechas] == [(3, "GI"), (2, "GI"), (9, "BD")], hechas
assert panel._ultimo_error is None, panel._ultimo_error
# Una tabla que falta siempre (rend_dias) se apunta una vez, aunque lo demás se lea bien; y el arreglo, también una vez.
for _ in range(3):
    panel.pendientes(TIPOS, hoy=HOY, ruta=ruta)
    assert panel.registro_escrito(HOY, ruta=ruta) is None and "rend_dias" in panel._ultimo_error
assert panel.LOG.read_text().count("\n") == 1, panel.LOG.read_text()
con = sqlite3.connect(ruta)
con.executescript("CREATE TABLE rend_dias (fecha TEXT); INSERT INTO rend_dias VALUES ('2027-03-01');")
con.close()
assert panel.registro_escrito(HOY, ruta=ruta) is True and panel.registro_escrito(HOY - dt.timedelta(days=1), ruta=ruta) is False
panel.pendientes(TIPOS, hoy=HOY, ruta=ruta)
assert panel._ultimo_error is None and panel.LOG.read_text().count("vuelve a leerse bien") == 1
# Si lo que fallaba ya no se lee (su interruptor, apagado), no se queda como error para siempre.
assert panel.dias_repaso(ruta=ruta) is None and panel._ultimo_error
panel._errores["dias_repaso"][0] -= panel.OLVIDO_S + 1
panel.pendientes(TIPOS, hoy=HOY, ruta=ruta)
assert panel._ultimo_error is None and not panel._errores
print("OK · siglas del panel, asignatura sin nombrar, solo proyectos en curso y tareas hechas")

if "--real" in sys.argv:
    amplio = {k: dict(v, antelacion_dias=120) for k, v in TIPOS.items()}
    for a in sorted(panel.pendientes(amplio), key=lambda a: a["dias"]):
        print(f"  {a['fecha']} {a['tipo']}: {a['titulo']}")
    u = panel.ultimo_id()
    lecturas = dict(ultimo_id=u, completadas=panel.completadas(max(0, (u or 0) - 20))[1], registro=panel.registro_escrito(dt.date.today()),
                    notas=panel.notas(), repaso=panel.dias_repaso())
    assert all(v is not None for v in lecturas.values()) and panel._ultimo_error is None, panel._ultimo_error
    print(f"OK · base real: {len(lecturas['notas'][0])} notas, {len(lecturas['notas'][1])} enlaces, {len(lecturas['repaso'])} días de repaso")
