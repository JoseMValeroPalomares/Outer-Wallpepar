# Letra de Spotify en el fondo

Las letras pertenecen a sus autores. Se usan exclusivamente para mostrarlas en la pantalla personal del usuario.
No se redistribuyen, se exportan ni se incluyen en el repositorio. Las capturas de prueba usan versos de la
Rima LIII de Gustavo Adolfo Bécquer, de dominio público.

## Presentación

Desde el 22 de diciembre de 2026 (K9 ter), al estilo de la extensión Beautiful Lyrics de Spicetify, a petición del usuario; el
código es propio. Arriba a la izquierda del primer monitor (opción A; `[letras]` de `config/ajustes.toml`: `ubicacion` y
`fuente`; sin `fuente`, `Adwaita Sans Bold`), a 5,8 mm. En `src/versos.py`:

- Los versos forman una columna que se desliza con un muelle. El que suena, nítido; los demás, más tenues y desenfocados
  cuanto más lejos: uno por encima y hasta tres por debajo. Los largos siguen en otra fila (tres como mucho).
- Cada palabra se llena de luz de lado a lado mientras se canta, con un borde ancho y suave; se levanta, crece un 3 % y
  resplandece, más cuanto más larga es la nota.
- En los silencios de 3 s o más, tres puntos que se encienden uno a uno y laten; su sitio se abre y se cierra solo.
- Un salto corto en la canción desliza la columna; uno largo o un cambio de canción entra fundiendo.

El color sale de la escena en cada momento (`src/tono.py`), no de una tabla de horas: el texto toma el tinte del horizonte
(azul hielo de día, melocotón al amanecer, malva al anochecer), marfil con nubes y plata de noche; el resplandor, el de la
fuente de luz (el Sol o, de noche, la estrella del ciclo); la sombra, el del cielo de detrás, más fuerte cuanto más claro.
La claridad es fija para que el verso que suena se lea siempre: contraste de 4,7 a 17 en las ocho escenas de `pruebas/k9_colores.sh`.

Las líneas se apartan de los astros y se atenúan durante el mensaje de las estrellas. El cálculo parte de la posición de MPRIS.
[Vídeo de 26 segundos](../pruebas/salidas/k9/canto.mp4) · [Los colores](../pruebas/salidas/k9/colores.png).

La [API de LRCLIB](https://lrclib.net/docs) distingue las letras con tiempos de palabra mediante
`hasWordSync`. El adaptador lee los tiempos en milisegundos de [Lyricsfile](https://lrclib.net/lyricsfile)
con `fy-dump` de libfyaml. Si faltan usa las marcas de LRC ampliado. Si solo hay tiempos de línea,
el avance dentro de cada verso es una estimación por longitud y puntuación. No se analiza la voz.

## Privacidad y permisos

- «Interruptores → Sonido → Letra de Spotify» está apagado de partida. Al encenderlo, la capa solo escucha
  el servicio local `org.mpris.MediaPlayer2.spotify` mediante D-Bus. Lee título, primer artista, álbum,
  duración, posición, estado y la referencia de pista para filtrar. Se excluyen otros reproductores, anuncios,
  episodios y archivos locales. Sin cookies ni sesión de Spotify.
- «Estado» muestra título, artista y disponibilidad. La capa escribe una huella de los cuatro campos,
  disponibilidad y hora monotónica en `letras.json` del directorio de estado del usuario, con permisos 0600.
  El menú pide el título a MPRIS y exige coincidencia reciente. El modo discreto puesto a mano y el
  bloqueo retiran las líneas y paran el lector. Al compartir pantalla la letra se queda (decisión del usuario, 22 de diciembre de
  2026) aunque lo demás pase a discreto: quien vea ese monitor ve también la letra.
- Hay dos maneras de pedir la letra; las dos, solo si no está ya guardada:
  - «Interruptores → Sonido → Buscar la letra sin preguntar» (`letras.automatica`, apagado de partida; aprobado por el
    usuario el 21 de diciembre de 2026). Con la letra encendida y sin modo discreto a mano ni bloqueo (compartiendo pantalla, también),
    pregunta cuando una canción nueva lleva 3 s sonando (al saltar canciones deprisa no sale nada). Tres peticiones por canción
    como mucho mientras la capa siga en marcha (las dos últimas, aprobadas por el usuario el 22 de diciembre de 2026): la normal; si
    falla la conexión, un reintento a los 8 s con los mismos datos; y si LRCLIB no la tiene, la misma sin el álbum (título, primer
    artista y duración: LRCLIB solo admite ±2 s, así que no cuela otra versión). Si LRCLIB pide esperar (`Retry-After`), espera.
  - Con ese interruptor apagado, «Escena → Autorizar letra de Spotify» presenta los cuatro valores concretos de la pista.
    Cancelar o cerrar conserva la privacidad. El OK autoriza una sola consulta de esa pista durante diez segundos.
    Cambiar de pista invalida el permiso. Encender solo «Letra de Spotify» no autoriza peticiones.
- El adaptador prepara un GET a `https://lrclib.net/api/get` con `track_name` (título),
  `artist_name` (primer artista), `album_name` (álbum) y `duration` (segundos redondeados).
  Identifica OuterWallpaper y la biblioteca HTTP de Python en `User-Agent`. Solicita JSON. La API ofrece
  acceso sin clave y aplica límites. Se respeta `Retry-After` sin reintentos automáticos. Como en cualquier conexión directa,
  el servidor ve la IP de origen. La posición, el estado, la referencia de Spotify y la ciudad quedan en el equipo.
- Solo se interpretan `lyricsfile` y `syncedLyrics` con marcas de tiempo. No se siguen redirecciones ni se busca por otros
  medios. Si no hay sincronización o la petición falla, no se muestran letras ni avisos.
- Las letras encontradas se guardan en `~/.local/state/outer-wallpaper/letras/` (carpeta 0700, archivos 0600, fuera
  de git): el nombre de cada archivo es la huella de los cuatro valores, sin el título en claro, y dentro va solo la
  letra ya interpretada (versos y tiempos), no la respuesta. También se apunta «sin letra sincronizada» (404, instrumental
  o sin tiempos) durante 30 días, para no volver a preguntar; un fallo de red no se apunta. Como mucho 1000 canciones o
  20 MB (unos 10 KB cada una): al pasarse se borran las menos usadas. Un archivo roto se ignora y se borra.
  «Interruptores → Sonido → Borrar letras guardadas…», con confirmación, vacía la carpeta.
- La respuesta se espera 15 s como mucho y se guarda aunque el fondo se pause mientras llega: al volver, sale del disco sin
  pedirla otra vez. Si LRCLIB falla, el registro de `cielo-vivo` lo dice («letra: LRCLIB…»), sin el título.
- El lector mira primero la memoria (las dos últimas pistas, siete días como máximo), luego el disco y solo después la
  red. Solo obtiene la pista que anuncia MPRIS: no adivina la cola ni consulta la siguiente canción.
- «Estado» dice si la letra es «guardada» (del disco) o «de LRCLIB» (descargada en esta sesión), o si la canción ya se
  consultó y no la tiene.

## Cómo se dibuja (20 de diciembre de 2026)

La letra no hace que la escena vaya más deprisa: tiene su propio temporizador (`CieloVivo.tic_letra`, 30 fps) que solo
mueve sus versos, encima del nodo de GTK que cada capa guarda de la escena (`Capa.do_snapshot`). Se para sola en pausa,
sin letra o cuando ya se ha fundido. Cada verso guarda sus texturas (nítida, dos
desenfoques, sombra y una por palabra) y GTK las mueve, escala y funde; en cada fotograma solo se rehace la palabra que suena.
Al cambiar el color de la escena se vuelven a teñir las máscaras, sin dibujar otra vez el texto. Consumo: `pruebas/k9_capa_real.py` y `pruebas/k9_vigilar.sh`
(la capa de verdad con la canción que suene o con `K9_SIMULADO=1`), y `pruebas/k9_memoria.py` (fuera de pantalla).

## Comprobación local

Con estado temporal en `pruebas/salidas/k9` y gtk4-layer-shell precargado, ejecutar
`python3 pruebas/k9_letras.py` para probar MPRIS, permisos, respuestas simuladas, saltos, silencios y fundidos, las
letras guardadas en disco y la búsqueda automática con un reloj simulado (siempre sin red).
`pruebas/k9_vista.sh` monta las escenas en procesos aislados. `nice -n 19 ionice -c 3 python3 pruebas/k9_canto.py`
usa el recorte nocturno para animar la letra con el cielo quieto. Después, ejecutar
`nice -n 19 ionice -c 3 python3 pruebas/k9_hoja.py` para generar la [galería](../pruebas/salidas/k9/index.html).

El 19 de diciembre de 2026 se revisó la documentación y se hizo una única consulta autorizada mediante curl.
El servicio devolvió 404. Se pudo comprobar la detección de Spotify y la ausencia de letra. La sincronía
por palabra se probó con datos locales. Queda por contrastarla con una pista real que tenga letra disponible.
