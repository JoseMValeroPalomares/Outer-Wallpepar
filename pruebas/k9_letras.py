#!/usr/bin/env python3
"""K9. MPRIS, sincronía, privacidad y tipografía, sin reproductor real ni red."""
import os
import json
import sys
import tempfile
import threading
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import call, patch
from urllib.parse import parse_qs, urlsplit

import numpy as np

tmp = tempfile.TemporaryDirectory()
os.environ["XDG_STATE_HOME"] = tmp.name
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"src"))
import letras as l
import tono
import versos
import rutas


def guardadas(a, letra, ampliada, real):
    """K9 bis, paso 1: las letras en disco."""
    import os
    import time
    g = l.Guardadas()
    assert g.carpeta == rutas.ESTADO/"letras" and g.leer(a.pista) is None and g.cuantas() == 0
    for original in (letra, ampliada, real):
        assert g.guardar(a.pista, original)
        vuelta = g.leer(a.pista)
        assert (vuelta.tiempos, vuelta.versos, vuelta.notas) == (original.tiempos, original.versos, original.notas)
        assert vuelta.canto(0, 5) == original.canto(0, 5)
    assert g.carpeta.stat().st_mode & 0o777 == 0o700 and g.ruta(a.pista).stat().st_mode & 0o777 == 0o600
    texto = g.ruta(a.pista).read_text()
    assert g.ruta(a.pista).name == l.huella(a.pista)+".json" and "Bécquer" not in texto and "Rima" not in texto
    assert "syncedLyrics" not in texto and "lyricsfile" not in texto  # lo interpretado, no la respuesta
    assert not g.guardar(a.pista, None) and not g.guardar(a.pista, l.Letra(""))
    # «sin letra»: 30 días
    otra = l.Simulado.pista
    assert g.guardar(otra, l.SIN) and g.leer(otra) is l.SIN
    with patch.object(l.Guardadas, "_ahora", return_value=time.clock_gettime(time.CLOCK_REALTIME)+31*86400):
        assert g.leer(otra) is None and not g.ruta(otra).exists()
    # rotos: se ignoran y se borran
    for roto in ("{", "[]", '{"v":2}', '{"v":1,"tiempos":[1],"versos":["a","b"],"notas":[[],[]]}',
                 '{"v":1,"tiempos":[1],"versos":["a"],"notas":[[[9,1]]]}', '{"v":1,"tiempos":[NaN],"versos":["a"],"notas":[[]]}',
                 '{"v":1,"tiempos":[1],"versos":[""],"notas":[[]]}', '{"v":1,"sin":true,"guardada":"ayer"}'):
        g.ruta(otra).write_text(roto)
        assert g.leer(otra) is None and not g.ruta(otra).exists(), roto
    # tope: se van las menos usadas (mtime, renovado al leer)
    g.vaciar()
    with patch.object(l.Guardadas, "TOPE", 5):
        pistas = [l.Pista(f"t{i}", "a", "b", 100+i) for i in range(5)]
        for i, p in enumerate(pistas):
            g.guardar(p, letra)
            os.utime(g.ruta(p), (1000+i, 1000+i))
        g.leer(pistas[0])  # usada: se queda
        g.guardar(l.Pista("nueva", "a", "b", 1), letra)
        assert g.leer(pistas[0]), "usada"
        assert not g.ruta(pistas[1]).exists(), "vieja"
        assert g.cuantas() == 5, g.cuantas()
    with patch.object(l.Guardadas, "BYTES", 2*g.ruta(pistas[0]).stat().st_size):
        g.guardar(pistas[1], letra)
        assert g.cuantas() == 2 and g.ruta(pistas[1]).exists()
    assert not list(g.carpeta.glob("*.tmp")) and not list(g.carpeta.glob(".*.tmp"))
    (g.carpeta/".x.1.tmp").write_text("a medias")
    assert g.vaciar() == 3 and not any(g.carpeta.iterdir())
    print("Letras en disco: ida y vuelta, 0700/0600, sin título en claro, «sin letra» 30 días, rotas, tope y vaciar")


def automatica(a, letra):
    """K9 bis, paso 2: la consulta sola, con un reloj simulado y sin red (sincronizada, simulada)."""
    from dataclasses import replace
    from unittest.mock import MagicMock
    reloj = [1000.]
    sonando = [a]  # lo que dice Spotify: (lectura) o None

    def lectura(titulo, playing=True):
        return l.Lectura(l.Pista(titulo, "Bécquer", "Rimas", 200), 10., playing, reloj[0])

    descargar = MagicMock(return_value=letra)
    g = l.Guardadas()
    g.vaciar()
    discreto = rutas.ESTADO/"discreto"
    discreto.unlink(missing_ok=True)

    def vueltas(lector, n, dt=.85):
        for _ in range(n):
            reloj[0] += dt
            lector.paso()
            hilo = lector.pendiente
            if hilo is not None:
                hilo.join(2)
        return descargar.call_count

    def lector_nuevo(auto=True, sesion=True):
        if sesion:  # otra sesión (otro proceso de la capa)
            l._preguntadas.clear()
            l._reintentos.clear()
        return l.Lector(automatica=auto, hilo=False)

    with patch.object(l, "RELOJ", lambda: reloj[0]), patch.object(l, "spotify", lambda: sonando[0] and replace(sonando[0], instante=reloj[0])), \
            patch.object(l, "sincronizada", descargar):
        sonando[0] = lectura("uno")
        assert vueltas(lector_nuevo(auto=False), 20) == 0  # interruptor apagado: nada
        lec = lector_nuevo()
        assert vueltas(lec, 4) == 0  # la vista y 2,55 s sonando
        assert vueltas(lec, 1) == 1  # 3,4 s: una
        descargar.assert_called_once_with(sonando[0].pista)
        assert vueltas(lec, 20) == 1  # y solo una
        assert lec.leer(reloj[0])[1] is letra and lec.cache.origen(sonando[0].pista) == "red"
        assert isinstance(g.leer(sonando[0].pista), l.Letra)
        # saltar deprisa: ninguna; en pausa no cuenta
        for t in ("dos", "tres", "cuatro"):
            sonando[0] = lectura(t)
            assert vueltas(lec, 2, 1.) == 1
        sonando[0] = lectura("cinco", False)
        assert vueltas(lec, 20) == 1
        # modo discreto: nada (y no gasta su turno)
        sonando[0] = lectura("seis")
        discreto.touch()
        assert vueltas(lec, 10) == 1
        discreto.unlink()
        assert vueltas(lec, 1) == 2
        # bloqueo, pantalla compartida o letras apagadas: la capa detiene el lector y ya no pregunta
        sonando[0] = lectura("siete")
        lec.detener()
        assert lec.paso() is None and vueltas(lec, 10) == 2
        # la segunda vez, del disco (otra sesión): sin petición
        sonando[0] = lectura("uno")
        lec = lector_nuevo()
        assert vueltas(lec, 10) == 2 and lec.leer(reloj[0])[1].versos == letra.versos
        assert lec.cache.origen(sonando[0].pista) == "disco"
        # sin letra: otra vez sin el álbum y, si tampoco, se guarda y no se repite
        descargar.return_value = l.SIN
        sonando[0] = lectura("ocho")
        assert vueltas(lec, 6) == 4 and g.leer(sonando[0].pista) is l.SIN
        assert descargar.call_args_list[-2:] == [call(sonando[0].pista), call(sonando[0].pista, con_album=False)]
        assert vueltas(lector_nuevo(), 10) == 4 and lec.leer(reloj[0])[1] is None
        # un fallo de red no se guarda: un solo reintento en la sesión, a los 8 s
        descargar.return_value = None
        sonando[0] = lectura("nueve")
        lec = lector_nuevo()
        assert vueltas(lec, 6) == 5 and not g.ruta(sonando[0].pista).exists()
        assert vueltas(lec, 5) == 5 and vueltas(lec, 8) == 6 and vueltas(lec, 40) == 6
        assert vueltas(lector_nuevo(sesion=False), 40) == 6
        # tres como mucho: falla, el reintento dice que no la tiene y sin el álbum sí aparece
        sonando[0] = lectura("nueve bis")
        lec = lector_nuevo()
        descargar.side_effect = [None, l.SIN, letra]
        assert vueltas(lec, 40) == 9 and lec.leer(reloj[0])[1] is letra
        # si falla la de sin álbum, ni se apunta «sin letra» ni se insiste
        sonando[0] = lectura("nueve ter")
        descargar.side_effect = [l.SIN, None]
        assert vueltas(lec, 40) == 11 and not g.ruta(sonando[0].pista).exists()
        descargar.side_effect, descargar.return_value = None, None
        descargar.reset_mock()
        for _ in range(5):  # (la cuenta sigue desde cinco)
            descargar(None)
        # Retry-After: espera sin gastar el turno
        sonando[0] = lectura("diez")
        lec = lector_nuevo()
        with patch.object(l, "_esperar_hasta", reloj[0]+20):
            assert vueltas(lec, 20) == 5
            assert vueltas(lec, 6) == 6
        # el OK del menú sigue valiendo con el interruptor apagado
        descargar.return_value = letra
        sonando[0] = lectura("once")
        lec = lector_nuevo(auto=False)
        with patch.object(l, "consumir_permiso", return_value=True):
            assert vueltas(lec, 1) == 7
        assert vueltas(lec, 1) == 7 and lec.leer(reloj[0])[1] is letra
        # …y vale por una sola petición: ni sin el álbum ni reintento
        for t, r in (("once b", l.SIN), ("once c", None)):
            descargar.return_value = r
            sonando[0] = lectura(t)
            antes = descargar.call_count
            with patch.object(l, "consumir_permiso", side_effect=[True]+[False]*30):
                assert vueltas(lec, 30) == antes+1
        descargar.reset_mock()
        for _ in range(7):
            descargar(None)
        # el fondo se pausa mientras contesta LRCLIB: la letra no se pierde ni se pide otra vez; la recoge el lector nuevo
        sonando[0] = lectura("doce")
        sale, llega = threading.Event(), threading.Event()

        def lenta(pista):
            sale.set()
            llega.wait(5)
            return letra
        descargar.side_effect = lenta
        lec = lector_nuevo()
        for _ in range(6):
            reloj[0] += .85
            lec.paso()
        hilo = lec.pendiente
        assert sale.wait(2) and hilo is not None
        lec.detener()
        lec = lector_nuevo(sesion=False)
        for _ in range(8):  # la canción sigue y la respuesta aún no está
            reloj[0] += .85
            lec.paso()
        assert lec.leer(reloj[0])[1] is None and descargar.call_count == 8
        llega.set()
        hilo.join(2)
        assert vueltas(lec, 1) == 8 and lec.leer(reloj[0])[1].versos == letra.versos
        # y parada antes de salir la petición: no gasta el turno
        l._preguntadas.add(l.huella(lectura("trece").pista))
        lec.detener()
        lec.consultar(lectura("trece").pista)
        assert l.huella(lectura("trece").pista) not in l._preguntadas and descargar.call_count == 8
    g.vaciar()
    l._preguntadas.clear()
    l.ESTADO_MENU.unlink(missing_ok=True)
    print("Consulta sola: apagada nada, una a los 3 s sonando, ni al saltar ni en pausa, ni en discreto ni parada,"
          " del disco la segunda vez, «sin letra» y fallos sin repetir, Retry-After, el OK manual y la pausa a media respuesta")


def main():
    m = {"xesam:url": "spotify:track:"+"a"*22, "xesam:title": "Rima LIII", "xesam:artist": ["Bécquer"],
         "xesam:album": "Rimas", "mpris:length": 21000000}
    d = {"PlaybackStatus": "Playing", "Position": 4100000, "Metadata": m}
    a = l.interpretar(l.SERVICIO, d, 100.)
    assert a.pista.campos() == dict(track_name="Rima LIII", artist_name="Bécquer", album_name="Rimas", duration=21)
    assert a.posicion(101.) == 5.1
    assert l.interpretar(l.SERVICIO, dict(d, PlaybackStatus="Paused"), 100).posicion(101) == 4.1
    for nombre in ("vlc", "firefox", "spotifyd", "playerctld"):
        assert not l.interpretar("org.mpris.MediaPlayer2."+nombre, d, 0)
    for uri in ("spotify:local:algo", "spotify:episode:", "spotify:ad:", "file:///a", "https://open.spotify.com/episode/"):
        assert not l.interpretar(l.SERVICIO, dict(d, Metadata={**m, "xesam:url": uri+"a"*22}), 0)
    assert not l.interpretar(l.SERVICIO, dict(d, PlaybackStatus="Stopped"), 0)
    assert not l.interpretar(l.SERVICIO, dict(d, Position=None), 0)
    assert not l.interpretar(l.SERVICIO, dict(d, Metadata={}), 0)
    print("MPRIS y filtros correctos")
    letra = l.Letra("[00:02.30][00:06.010]luz\n[00:04]mar\n[00:05.5]\n[00:08.00]")
    assert letra.par(1) == ("", "") and letra.par(2.3) == ("luz", "mar")
    assert letra.par(5.5) == ("", "") and letra.par(6.01) == ("luz", "")
    assert l.Letra("Sin sincronización").par(100) == ("", "")
    ampliada = l.Letra("[00:02.30]<00:02.40>Ár<00:02.68>bol <00:03.80>azul<00:04.30>")
    assert ampliada.par(3) == ("Árbol azul", "")
    marcas = ampliada.canto(0, 5)
    assert marcas[0] == 2.4 and marcas[2] == 2.68 and marcas[6] == 3.8 and marcas[-1] == 4.3
    yaml = """version: '1.0'
lines:
  - text: 'Río azul'
    start_ms: 1100
    end_ms: 5000
    words:
      - {text: 'Río ', start_ms: 1100, end_ms: 1700}
      - {text: 'azul', start_ms: 3100, end_ms: 4700}
"""
    real = l.interpretar_respuesta(dict(hasWordSync=True, lyricsfile=yaml, syncedLyrics="[00:01]otro"))
    assert real.par(1.11) == ("Río azul", "") and real.par(5.) == ("", "")
    assert np.allclose(np.array(real.canto(0, 5))[[0, 3, 4, -1]], [1.1, 1.7, 3.1, 4.7])
    assert l.interpretar_respuesta(dict(hasWordSync=True, lyricsfile="{}", syncedLyrics="[00:01]cielo")).par(2)[0] == "cielo"
    print("Lyricsfile, LRC por sílaba, tiempos por palabra y fin del verso correctos")
    cache = l.Cache()
    cache.guardar(10, a.pista, letra)
    cache.guardar(10, l.Simulado.pista, letra)
    cache.conservar(11, a.pista, l.Simulado.pista)
    assert len(cache.items) == 2
    cache.conservar(12, a.pista)
    assert list(cache.items) == [a.pista]
    cache.conservar(10+7*86400, a.pista)
    assert not cache.items
    print("Marcas simultáneas, silencios y caducidad correctos")
    rutas.ESTADO.mkdir(exist_ok=True, parents=True)
    with patch.object(l, "estado_menu", return_value=(a.pista, False)):
        assert not l.consumir_permiso(a.pista)
        l.autorizar(a.pista)
        assert not l.consumir_permiso(l.Simulado.pista) and not l.consumir_permiso(a.pista)
        l.autorizar(a.pista)
        assert l.consumir_permiso(a.pista) and not l.consumir_permiso(a.pista)
    with patch.object(l.http.client, "HTTPSConnection") as conexion:
        con = conexion.return_value
        res = con.getresponse.return_value
        res.status = 200
        res.read.return_value = json.dumps({"syncedLyrics": "[00:00.0]luz"})
        assert l.sincronizada(a.pista).par(0) == ("luz", "")
        conexion.assert_called_once_with("lrclib.net", timeout=l.PLAZO_RED)
        metodo, url = con.request.call_args.args
        assert metodo == "GET" and urlsplit(url).path == "/api/get"
        assert parse_qs(urlsplit(url).query) == {k: [str(v)] for k, v in a.pista.campos().items()}
        assert set(con.request.call_args.kwargs["headers"]) == {"User-Agent", "Accept"}
        l.sincronizada(a.pista, con_album=False)
        assert set(parse_qs(urlsplit(con.request.call_args.args[1]).query)) == {"track_name", "artist_name", "duration"}
        for datos in ({"plainLyrics": "luz"}, {"syncedLyrics": "luz"}, {"instrumental": True}):
            res.read.return_value = json.dumps(datos)
            assert l.sincronizada(a.pista) is l.SIN
        res.read.return_value = "[1]"
        assert l.sincronizada(a.pista) is None
        res.read.return_value = "{roto"
        assert l.sincronizada(a.pista) is None
        res.status = 404
        assert l.sincronizada(a.pista) is l.SIN
        res.status = 500
        assert l.sincronizada(a.pista) is None
        con.request.side_effect = TimeoutError
        assert l.sincronizada(a.pista) is None
        con.request.side_effect = None
        res.status, res.getheader.return_value = 429, "20"
        with patch.object(l, "_esperar_hasta", 0):
            assert l.sincronizada(a.pista) is None
            con.request.reset_mock()
            assert l.sincronizada(a.pista) is None
            con.request.assert_not_called()
    print("Consentimiento de un uso, cuatro parámetros y respuestas simuladas sin red correctos")
    guardadas(a, letra, ampliada, real)
    automatica(a, letra)
    with patch.object(l, "spotify", return_value=a), patch.object(l, "RELOJ", return_value=100.), \
            patch.object(l, "sincronizada", return_value=letra) as descargar:
        lector = l.Lector()
        import time
        for _ in range(50):
            if l.ESTADO_MENU.exists():
                break
            time.sleep(.02)
        assert l.estado_menu() == (a.pista, False)
        descargar.assert_not_called()
        l.autorizar(a.pista)
        for _ in range(120):
            if l.estado_menu()[1]:
                break
            time.sleep(.02)
        descargar.assert_called_once_with(a.pista)
        assert lector.leer(100) == (a, letra) and l.estado_menu() == (a.pista, "red")
        assert "Bécquer" not in l.ESTADO_MENU.read_text() and l.ESTADO_MENU.stat().st_mode & 0o777 == 0o600
        (rutas.ESTADO/"discreto").touch()
        assert l.estado_menu() == (None, False)
        lector.detener()
        lector.hilo.join(2)
        assert not l.ESTADO_MENU.exists()
    print("Estado oculto en modo discreto y sin metadatos legibles en disco")
    c = SimpleNamespace(W=1920, H=1080, k=1.)
    sim = l.Simulado()
    for modo in ("uno/eDP-1", "uno/HDMI-A-1", "pano"):
        vis = versos.Versos(c, rutas.FRAMES/modo)

        def ver(t, mensaje=False):
            return vis.sprites(t, *sim.leer(t), "medio", mensaje)

        def total(t, **k):  # cuánto se ve, en suma
            return sum(q.opacidad for q in ver(t, **k))

        def seguido(desde, hasta):  # como en vivo, a 30 fps
            for i in range(int((hasta-desde)*30)+1):
                ver(desde+i/30)

        sim.saltar(0, 0)
        assert not ver(0)
        seguido(0, 1)
        assert vis.foco == 0 and vis.opacidad == 1. and ver(1) and len(vis.piezas) == 4
        verso = vis.piezas[0]
        assert [t.ini for t in verso.trozos] == sorted(t.ini for t in verso.trozos) and len(verso.trozos) == 4
        medio = [q.arr for q in ver(1.)]
        assert all(q.dtype == np.uint8 for q in medio)  # (en 8 bits, como su textura)
        quietas = {id(q.arr) for q in ver(1.03)} & {id(q) for q in medio}
        assert len(medio)-1 <= len(quietas) < len(medio)+1  # solo se rehace la palabra que suena
        t = verso.trozos[0]
        assert verso.cantando(t, 0.).max() < verso.cantando(t, 1.).max() and np.array_equal(verso.cantando(t, 1.), t.arr)
        assert t.relieve(t.ini-1) == 0 and t.relieve(t.fin-.01) > .9 and t.relieve(t.fin+1) == 0
        seguido(1, 1.5)
        for i in range(30):
            ver(1.5+i/30, True)
        assert abs(vis.opacidad-.18) < .01  # (el mensaje de las estrellas, K6.2)
        seguido(2.5, 4.8)
        assert vis.opacidad == 1. and vis.y_foco == 0
        ver(4.9)
        assert vis.foco == 1 and vis.y_foco > .5*vis.tam  # se adelanta un poco y sube deslizándose
        antes = vis.y_foco
        ver(5.)
        assert 0 < vis.y_foco < antes
        seguido(5., 6.5)
        assert vis.y_foco == 0 and total(6.5) > 0
        sim.saltar(16., 6.6)
        assert ver(6.6) and vis.foco == 3 and vis.y_foco > 0  # un salto corto: se desliza
        seguido(6.6, 7.2)
        assert vis.opacidad == 1.
        sim.saltar(1.3, 7.2, False)
        assert not ver(7.2) and vis.foco == 0 and vis.y_foco == 0  # uno largo: entra fundiendo, sin recorrer la letra
        assert not ver(8.5)  # y en pausa no entra
        sim.saltar(1.3, 9.)
        seguido(9., 10.)
        assert ver(10.)
        sim.saltar(2.3, 10., False)
        ver(10.3)
        assert 0 < vis.opacidad < 1  # al pausar, se va fundiendo
        assert not ver(11.5)
        assert not vis.sprites(11.6, None, None, "medio", False) and not vis.piezas
        # con lo que haga falta: muy largo, sin espacios, de derecha a izquierda
        for texto in ("árbol "*200, "x"*300, "שלום עולם", "漢字の歌詞"*20):
            p = versos.Verso(texto, l.tiempos_canto(texto, [], 0, 5), vis.tam, 710, versos.FUENTE)
            assert p.w <= 712 and p.h < vis.tam*1.35*versos.FILAS and p.trozos
            p.vestir(tono.NEUTRO)
            assert p.sprites(0, 0, 0., 2.5, 1., .5)
    silencio = l.Letra("[00:05.00]uno\n[00:08.00]\n[00:09.00]dos\n[00:12.00]\n[00:20.00]tres\n[00:22.00]")
    assert versos.columna(silencio, 30) == [(0., 5., None), (5., 8., 0), (9., 12., 2), (12., 20., None), (20., 22., 4)]
    # el color: legible sobre cualquier cielo, con el tono de la escena
    for op, hor, sa in ((1., (.62, .74, .92), 50.), (.9, (1., .6, .44), 1.), (.4, (.56, .48, .7), -5.), (0., (0., 0., 0.), -30.)):
        cielo_ = SimpleNamespace(opacidad=op, rgb=np.tile(np.array(hor, np.float32)*.6, (68, 121, 1)), q_rgb=16,
                                 color_horizonte=np.array(hor, np.float32))
        t = tono.de_la_escena(SimpleNamespace(cielo=cielo_, sa=sa, ecl=0.), 140, 100, 700, 300)
        assert tono.contraste(t.texto, t.fondo) >= 3, (op, tono.contraste(t.texto, t.fondo))  # (AA, texto grande)
        if op == .9:
            assert t.texto[0] > t.texto[2]+.1
        if op in (0., 1.):
            assert t.texto[2] > t.texto[0]
    print("Fundidos, pausa, saltos, mensaje K6.2, columna, silencios y color de la escena correctos")


if __name__ == "__main__":
    main()
