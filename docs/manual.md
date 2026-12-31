# Manual de «Párate a mirar»

Todo lo que se puede tocar, con detalle. Para verlo e instalarlo, el [README](../README.md).

Fondo de escritorio animado y original (inspirado en Outer Wilds, sin copiar nada): un campamento con hoguera bajo un
cielo que vive. Dos piezas:

- **awww** pinta los fotogramas del ciclo de 22 min (la estrella que nace, envejece y estalla en supernova). Los pone
  `bin/rotar.sh` (servicio `outer-wallpaper`).
- **Una capa GTK4** encima (`src/cielo_vivo.py`, servicio `cielo-vivo`) con todo lo vivo: el Sol, la Luna, los planetas y
  la Vía Láctea reales de Jaén, el tiempo de verdad (Open-Meteo), eventos, temporada, avisos de Panel Maestro (solo
  lectura) y lo que aparece cuando te paras a mirar.

Lo caro de la capa (el cielo de día, la luz y las sombras del paisaje, las nubes reales, la niebla y la Vía Láctea) se
pinta en la GPU integrada con shaders (`src/shaders/`), y GTK lo pone en pantalla sin copias. Si la GPU falla, cada
pieza vuelve sola a numpy (mismo aspecto) y lo dice una vez en el registro. Se puede apagar entera o por piezas: sección
`[gpu]` de los ajustes (`activa = false`, o `cielo`, `luz`, `nubes`, `clima`, `via`), o `OUTER_SHADERS=0` al probar.
Mientras llueve o nieva, lo que cae va a 30 fps en una capa propia encima (`cielo-vivo-lluvia`).

En el valle, ante la montaña, hay una laguna que refleja lo que pase encima (el Sol, la Luna, las nubes, una aurora, los
fuegos), se riza con el viento real y tiene cortijos en la otra orilla. Necesita la GPU. Se quita en el panel: Ajustes → «Laguna».

Quien vive en el campamento hace su vida según la hora: cocina en la hoguera (14–15 h y 21–22 h), lee en la hamaca (16:30–19 h), toca la
guitarra (19:30–21 h) y mira por el telescopio (23–1 h, si está despejado). Si llueve, a la hamaca. De vez en cuando se acercan un zorro o un
erizo (de noche) y conejos o ciervos (al amanecer y al atardecer). Se quitan en Ajustes → «Quien vive aquí» y «Animales».

Con Sol y nubes sueltas, sus sombras cruzan la loma y la montaña; con viento, las rachas recorren la hierba. La montaña se nieva según la
temperatura media de estos días (más abajo cuanto más frío). Se quitan en Ajustes → «Sombras de nubes», «Hierba con el viento» y «Nieve en
la montaña». Las dos primeras necesitan la GPU.

## Encender y apagar

```sh
outer-fondo on        # ponerlo (y que vuelva tras reiniciar)
outer-fondo off       # quitarlo del todo (vuelve el último fondo elegido)
outer-fondo pausa     # pararlo sin olvidarlo; «on» lo devuelve
outer-fondo estado    # activo / pausado / apagado
```

También desde SUPER+U (selector de fondos): «Párate a mirar» lo pone; elegir otro fondo lo apaga. Los servicios están
enlazados en systemd: **no uses `systemctl --user disable`** (borraría el enlace); para apagarlo, `outer-fondo off`.

## Elegir el paisaje

**Lumbre** es el paisaje predeterminado. En `outer-menu` → **Ajustes → Paisaje** también puedes elegir
**Original**, **Sierra** o **Sierra viva**.
Sierra dibuja cuatro crestas, olivares y espigas a contraluz. Al ponerse el Sol, la sombra sube
desde la orilla hasta la cumbre. La laguna refleja el relieve y los cortijos.
Sierra viva añade arboledas, flores más detalladas, hierba que cambia con la estación y nubes
con bordes de luz. En las mañanas frescas y tranquilas se levanta una bruma sobre el agua.
Lumbre conserva Sierra viva y da más volumen a los árboles. La hoguera ilumina el prado, las
chispas siguen el viento y las luces de la guirnalda quedan más separadas. La noche sigue oscura.

En Lumbre, **Ajustes → El cielo real → Prado silvestre** permite quitar o volver a poner las
flores y espigas de las esquinas, las matas de la loma y la luz sobre la valla. El cambio
se aplica sin reiniciar. Puedes dejar los tallos quietos con **Hierba con el viento**.

En el mismo apartado, **Refugio y leña** muestra u oculta la cabaña junto al farol.
La ventana se enciende con la guirnalda. Cuando hace frío sale humo de la chimenea
y, si cuaja la nieve, se cubre el tejado. Para volver a la tienda de lona, desactiva
**Cabaña de madera**.

**Sendero de tierra** dibuja un camino entre las flores hasta la portilla de la valla.
El farol del poste se enciende con la guirnalda. Desactiva esta opción para recuperar
el prado abierto sin cambiar el resto del paisaje.

**Prado de temporada** cambia la vegetación del prado silvestre durante el año. Las amapolas
de primavera dan paso a las espigas de verano. En otoño aparecen hojas cobrizas y frutos rojos.
En invierno quedan tallos secos. Al desactivarlo vuelven las flores y espigas del prado fijo.
Puedes probar una estación con `outer-evento --estacion otoño` y volver al calendario con
`outer-evento --estacion real`.

**Amaneceres y atardeceres** da a Lumbre una luz de melocotón y azul suave al amanecer,
y tonos coral e índigo al atardecer. Se guía por la posición del Sol y se atenúa con las
nubes. Puedes recuperar el cielo anterior en **Ajustes → El cielo real**.

**Lluvia y niebla** deja que los bancos de niebla recorran el valle con el viento. La
llovizna cae en trazos finos y los chaparrones dibujan ondas en los charcos y la laguna.
En **Ajustes → El cielo real** puedes volver al aspecto anterior sin cambiar el tiempo.

**Nubes cinematográficas** dibuja cirros largos por encima de bancos de nubes con más
volumen. El Sol ilumina los bordes al amanecer y al atardecer. Puedes desactivar esta
opción por separado en **Ajustes → El cielo real**. El cambio tarda tres segundos.

```sh
outer-estilo lumbre
outer-estilo sierra-viva
outer-estilo sierra
outer-estilo original
outer-estilo estado
```

La elección queda en `~/.local/state/outer-wallpaper/estilo` y se conserva al reiniciar.
El cambio recarga la capa `cielo-vivo` si está en marcha y conserva la hora, el clima, los monitores y los
fotogramas. Si ejecutas los comandos desde el repositorio puedes usar `bin/outer-estilo`.

## Configuración

Todo lo que se toca a mano está en **`config/`**, comentado:

| Archivo | Qué |
|---|---|
| `config/ajustes.toml` | lugar, mundo real, tiempo, contemplación, avisos y celebraciones, nubes, constelación, temporada… |
| `config/fechas.toml` | cumpleaños, fechas especiales y aniversarios (más cómodo con `outer-fecha`) |

El fondo relee los dos al cambiarlos. Los interruptores del menú van por encima y se guardan en
`~/.local/state/outer-wallpaper/ajustes.json`.

### Recordatorio del registro diario

Desde las 19:00 hasta medianoche, si falta el registro de **hoy** en Panel Maestro,
el fondo sortea cada hora un diario de estrellas o unas luciérnagas que escriben
«¿Qué tal el día?». Duran nueve segundos. El modo discreto solo muestra el diario.
Si el escritorio está tapado, el aviso espera y el siguiente sale al menos una hora
después. No se acumulan avisos. Se usa el reloj real aunque hayas cambiado la hora del paisaje.

Se desactiva en **Ajustes → Avisos y celebraciones → Recordatorio del registro**.
Por compatibilidad conserva el interruptor `nubes.activa` y la celebración de `nubes.celebrar`.
Los antiguos ajustes de horario y opacidad de las nubes ya no se usan.

Puedes probarlos en **Escena → El campamento** o con `outer-evento --registro diario`
y `outer-evento --registro luciernagas`. Las pruebas no cambian el registro ni el siguiente aviso.

## Comandos

| Comando | Qué hace |
|---|---|
| `outer-menu` | el panel (también desde SUPER+U → «Ajustes de Outer…»); con `--rofi`, el menú de rofi de antes |
| `outer-fondo on\|off\|pausa\|estado` | encender, apagar, pausar |
| `outer-disposicion panoramica\|uno\|solo MONITOR\|estado` | una escena entre los dos monitores, la misma en cada uno, o solo en uno |
| `outer-calibrar [--estado]` | dónde está cada monitor en la mesa (hueco, altura, tamaño aparente) para la panorámica física; también en el menú → Versiones |
| `outer-fecha add "Ana" 14-03 [cumpleaños\|especial\|aniversario]` · `rm "Ana"` · `list` | fechas que vuelven cada año |
| `outer-discreto [on\|off]` | sin texto en avisos y celebraciones (se pone solo al compartir pantalla) |
| `outer-volumen [0–100\|+5\|-5\|silencio]` | el volumen de lo que suena en el fondo; sin nada, una barra (también en el menú, Alt+7) |
| `outer-version normal\|contemplativa` | contemplativa: discreta, y despierta si te paras a mirar |
| `outer-evento -h` | lanzar eventos y probar cosas (hora, tiempo, temporada, fecha, batería…) sin esperar |
| `outer-evento --claro cometa` | lo mismo con el cielo despejado mientras dure; luego vuelve el tiempo que hubiera (el menú lo ofrece si las nubes lo taparían) |
| `outer-evento --manual hora dorada` · `tiempo lluvia fuerte` · `fecha 06-21` · `modo corre` · `real` · `estado` | la hora y el clima a tu gusto, sin caducidad (como «Escena» del menú) |

## El panel (`outer-mando`)

Un cajón a la derecha que deja ver el fondo mientras lo cambias. Esc, pinchar fuera o volver a llamarlo lo cierran; Ctrl+1…5, los apartados.

- **Escena**: el día entero con el Sol a su altura real; arrástralo y el fondo lo sigue (← → 10 min, Mayús 1 min, RePág y AvPág el
  momento siguiente). Cerca de un momento con nombre se queda con él. Debajo, fecha, clima, volumen y campamento. Se queda hasta «Volver a lo real».
- **Eventos**: escribe para buscar (Intro lanza el primero); la estrella los guarda en Favoritos.
- **Fechas**, **Ajustes** (versión del fondo, interruptores, calidad y temporada) y **Estado**.
- **El ojo** de arriba enseña un escritorio vacío mientras el panel está abierto; al cerrarlo, vuelves al tuyo.

## El menú de rofi (`outer-menu --rofi`)

Arriba, un resumen (disposición, clima, temporada, lo que esté cambiado) y, si hay algo cambiado, **Volver a lo real**, que
lo quita todo. Secciones, cada cosa en un solo sitio:

- **Escena**: la hora (un momento del día o la que escribas, y si el reloj corre), la fecha y temporada (estaciones, fiestas,
  días señalados u otra fecha), el clima con su intensidad, el arco iris y el estado del campamento (batería, nubes del
  registro, agujero negro). Se queda, también al reiniciar, hasta «Volver a lo real».
- **Eventos**: por grupos o todos juntos para buscar escribiendo. Pasan una vez y se van.
- **Versiones** (disposición, día y noche, modo, calibrar), **Fechas** (lo que va a pasar; añadir y borrar),
  **Interruptores** (qué se ve y qué suena, cada temporada y la calidad gráfica) y **Estado**.

- **Volumen**: una barra encima de todo (arrastrar, rueda o flechas; `m` silencia). El 50 % es el volumen de siempre.

Atajos Alt+1…6 en ese orden, Alt+7 para el volumen y Alt+0 para volver a lo real; Esc vuelve. Las miniaturas se hacen en segundo plano con prioridad
mínima (`src/menu_datos.py --cache`); mientras falten, esa pantalla sale como lista de texto. Las pruebas de la terminal
(`outer-evento`) caducan a las 3 h.

## Carpetas

| Carpeta | Qué hay |
|---|---|
| `config/` | la configuración (arriba) |
| `bin/` | los comandos; `~/.local/bin/outer-*` apuntan aquí |
| `src/` | el código Python; `src/shaders/` los shaders (GLSL), `gl.py` y `gpu.py` lo que los pinta, `escena.py` la geometría común |
| `systemd/` | los dos servicios (enlazados en `~/.config/systemd/user/`) |
| `rofi/` | el tema del menú |
| `recursos/` | efemérides de421 y Skyfield (no se regeneran sin red) |
| `cache/` | todo lo regenerable: fotogramas, caché astronómica, sonidos. Fuera de git |
| `pruebas/` | scripts de prueba, imágenes de referencia; `pruebas/salidas/` lo que dejan |
| `docs/historial/` | planes ya terminados |
| `~/.local/state/outer-wallpaper/` | el estado: interruptores del menú, pruebas, registros (`panel.log`, `tiempo.log`, `fondo.log`) |

Regenerar los fotogramas (~30 min; siempre con `nice`, si no, hay tirones):
`nice -n 19 ionice -c 3 python3 src/generate.py` (y `--panoramica` para la de los dos monitores).
Registros de los servicios: `journalctl --user -u cielo-vivo -u outer-wallpaper`.
