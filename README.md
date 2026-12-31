# Párate a mirar

Un fondo de escritorio animado para Hyprland: un campamento con hoguera bajo un cielo que vive. El Sol, la Luna, los
planetas y las estrellas están donde están de verdad, el tiempo puede ser el de tu ciudad y, si dejas de tocar el
ordenador un rato, empiezan a pasar cosas.

![El Sol se pone junto a la montaña y la laguna; un sendero cruza el prado](docs/img/atardecer.webp)

Está inspirado en *Outer Wilds*, pero todo el dibujo es original y se genera con código. No es un producto oficial ni
tiene relación con Mobius Digital o Annapurna Interactive.

## Cómo se ve

| | |
|---|---|
| ![El campamento al atardecer, con alguien cocinando en la hoguera](docs/img/campamento.webp) Atardecer en el campamento | ![Aurora verde sobre la guirnalda encendida](docs/img/aurora.webp) Aurora |
| ![Mediodía con nubes sueltas y el prado en flor](docs/img/dia.webp) Mediodía de primavera | ![Amanecer con nubes rosadas](docs/img/amanecer.webp) Amanecer |
| ![Cielo cubierto y lluvia sobre la laguna](docs/img/lluvia.webp) Lluvia | ![Copos de nieve al anochecer y la montaña nevada](docs/img/nieve.webp) Nieve |

Son fotogramas de la propia escena, con el paisaje «Lumbre», el que viene puesto.

## Qué tiene

- **Cielo real.** Sol, Luna (con su fase y sus eclipses), Venus, Marte, Júpiter, Saturno, la Vía Láctea y 9.096 estrellas
  del catálogo de Yale, calculados para tus coordenadas. Viene con Jaén (España).
- **Tiempo real, si quieres.** Nubes por capas, lluvia, nieve, niebla, tormenta, viento que mece los árboles, halos y arcoíris.
- **Una estrella propia.** Cada 22 minutos nace, envejece y estalla en una supernova.
- **Alguien vive ahí.** Cocina, lee en la hamaca, toca la guitarra o mira por el telescopio según la hora. A veces se
  acercan un zorro, un erizo, conejos o ciervos.
- **Una laguna** que refleja lo que pase encima.
- **Cuatro paisajes**: Lumbre, Sierra viva, Sierra y Original.
- **Sonido ambiente** opcional: lluvia, viento, grillos, búhos y la hoguera.
- **Uno o dos monitores**, con la misma escena en cada uno o una panorámica que respeta el hueco que hay entre ellos.
- **Contemplación.** Mientras trabajas es discreto; cuando te paras a mirar, despierta.

## Eventos

Salen solos de vez en cuando. También puedes lanzarlos desde el panel o la terminal.

![24 eventos: cometa, bólido, constelación, luna roja, protuberancia, agujero negro, animales, fiestas y días señalados](docs/img/eventos.webp)

*Estos recortes son del paisaje «Original».*

| Grupo | Algunos |
|---|---|
| Cielo de noche | fugaces, bólidos, cometas, lluvias de estrellas, auroras, satélites, luna roja, constelaciones que se dibujan solas |
| La estrella y el agujero negro | protuberancias, llamaradas, eyecciones de masa, una estrella tragada por el agujero negro |
| El campamento | la nave, pájaros, zorro, erizo, conejos, ciervos, guitarra, cena, lectura, telescopio |
| Estaciones y fiestas | Navidad, Nochevieja, Reyes, Carnaval, San Juan, Halloween, mariposas, vencejos, cigüeñas |
| Días señalados | Año Nuevo Chino, Darwin, Andalucía, Pi, la Noche de Yuri, la Tierra, el Libro, la llegada a la Luna |

```sh
outer-evento cometa                       # uno
outer-evento aurora bolido                # varios a la vez
outer-evento --claro cometa               # con el cielo despejado mientras dure
outer-evento --temporada halloween        # la decoración de una fiesta
outer-evento --temporada-evento dragon    # una animación de temporada
outer-evento --manual hora 21:00          # la hora que quieras, hasta «--manual real»
outer-evento -h                           # todo lo demás
```

Hay alguna sorpresa que no está en esta lista.

## El panel

`outer-mando` abre un cajón a la derecha para cambiar la hora, la fecha, el clima y los ajustes mientras ves el resultado.

![El panel en tres apartados: Escena, Eventos y Ajustes](docs/img/panel.webp)

## Instalación

Está hecho y probado en **Arch Linux con Hyprland** y una gráfica integrada Intel. En otros sistemas tendrás que adaptar cosas:
la ruta `/usr/lib/libgtk4-layer-shell.so` está escrita en `systemd/cielo-vivo.service`, en `bin/` y en `src/`.

### 1. Dependencias

```sh
sudo pacman -S --needed git python python-pip python-numpy python-scipy python-pillow python-gobject python-cairo \
  gtk4 gtk4-layer-shell awww ffmpeg noto-fonts adwaita-fonts
```

Opcionales: `rofi` (el menú `outer-menu --rofi`), `playerctl` (que la escena siga la música), `pipewire-audio` (el sonido)
y `libfyaml` (las letras de canciones, palabra a palabra).

### 2. Descargar el proyecto

Clónalo en esta ruta exacta; los servicios de systemd la usan:

```sh
git clone https://github.com/JoseMValeroPalomares/Outer-Wallpepar.git ~/Projects/outer-wallpaper
cd ~/Projects/outer-wallpaper
```

### 3. El cielo

Skyfield y las efemérides DE421 de la NASA (16 MB) no van en el repositorio:

```sh
python3 -m pip install --no-deps --target recursos/vendor skyfield==1.55 jplephem==2.24 sgp4==2.27 certifi
mkdir -p recursos/efemerides
curl -L -o recursos/efemerides/de421.bsp https://ssd.jpl.nasa.gov/ftp/eph/planets/bsp/de421.bsp
```

Pon tus coordenadas en `[lugar]`, dentro de `config/ajustes.toml`, y calcula los próximos 400 días (unos segundos):

```sh
python3 src/astro.py --calcular
```

### 4. Los fotogramas

Se generan en tu equipo, a la resolución de tu monitor. Mira cómo se llama con `hyprctl monitors` y ponlo en lugar de `DP-1`:

```sh
nice -n 19 ionice -c 3 python3 src/generate.py --monitor DP-1
```

Puede tardar entre unos minutos y media hora, según el procesador. Si te quedas corto de memoria, pon `OUTER_PROCESOS=4` delante.

- **Dos monitores:** escribe sus nombres en `MONITORES`, al principio de `src/generate.py`, y lánzalo sin `--monitor`. Para la
  panorámica, añade después `--panoramica` y elígela con `outer-disposicion panoramica`.
- **Miniaturas del panel:** se hacen a partir de un monitor llamado `eDP-1`. Si el tuyo se llama de otra forma, crea un enlace:
  `ln -s DP-1 cache/frames/uno/eDP-1`.

### 5. Comandos y servicios

```sh
mkdir -p ~/.local/bin
ln -s "$PWD"/bin/outer-* ~/.local/bin/
systemctl --user enable "$PWD"/systemd/*.service
outer-fondo on
```

`~/.local/bin` tiene que estar en tu `PATH`. Si usas otro programa de fondos (hyprpaper, swaybg…), quítalo del arranque.

### 6. Que despierte cuando paras

Añade esto a `~/.config/hypr/hypridle.conf` (los segundos, a tu gusto) y reinicia hypridle:

```ini
listener {
    timeout = 120
    on-timeout = touch $HOME/.local/state/outer-wallpaper/quieto
    on-resume = rm -f $HOME/.local/state/outer-wallpaper/quieto
}
```

### Quitarlo

```sh
outer-fondo off
rm ~/.config/systemd/user/{outer-wallpaper,cielo-vivo}.service ~/.local/bin/outer-*
systemctl --user daemon-reload
```

## Uso diario

| Comando | Qué hace |
|---|---|
| `outer-fondo on\|off\|pausa\|estado` | encender, apagar, pausar |
| `outer-mando` | el panel |
| `outer-estilo lumbre\|sierra-viva\|sierra\|original` | cambiar de paisaje |
| `outer-evento …` | lanzar eventos y probar horas, climas y fechas |
| `outer-disposicion panoramica\|uno\|solo MONITOR` | cómo se reparte entre los monitores |
| `outer-fecha add "Ana" 14-03 cumpleaños` | fechas que se celebran cada año |
| `outer-volumen 40` | el volumen |
| `outer-discreto on\|off` | sin textos en pantalla |

Los ajustes están comentados en [`config/ajustes.toml`](config/ajustes.toml) y se aplican al guardar. El resto, en el
[manual](docs/manual.md).

El cartel del campamento enseña una rutina de entrenamiento. Cámbiala o quítala en `[rutina]` (`activa = false`).

## Red y privacidad

De partida, el fondo no se conecta a nada. Solo lo hace si enciendes esto:

- **Tiempo real:** manda tus coordenadas de `[lugar]` a [Open-Meteo](https://open-meteo.com/) (el tiempo y el polvo en el aire).
- **Letras de canciones:** manda título, artista, álbum y duración a [LRCLIB](https://lrclib.net/).

Para seguir el ritmo de la música analiza el audio que suena, solo en memoria. Se apaga con `ritmo = false` en `[mundo]`.

Los avisos de exámenes, entregas y notas leen una aplicación mía, Panel Maestro, que no es pública. Sin ella, esa parte no
aparece y lo demás funciona igual.

## Si algo falla

- **Qué ha pasado:** `journalctl --user -u cielo-vivo -u outer-wallpaper -f`
- **La gráfica da problemas:** pon `activa = false` en `[gpu]`. Lo dibuja el procesador, sin laguna ni sombras de nubes.
- **Consume mucho:** baja la calidad en el panel, en Ajustes → Calidad gráfica.

## Cómo está hecho

Dos piezas. `awww` muestra los fotogramas del ciclo de 22 minutos, generados con NumPy y Cairo. Encima, una capa de GTK 4 pinta
todo lo vivo con shaders de OpenGL.

| Carpeta | Qué hay |
|---|---|
| `src/` | el código en Python; los shaders, en `src/shaders/` |
| `bin/` | los comandos |
| `config/` | los ajustes |
| `systemd/` | los dos servicios |
| `rofi/` | el tema del menú |
| `recursos/` | el catálogo de estrellas y los sonidos |
| `pruebas/` | pruebas y herramientas para sacar fotos de la escena |
| `docs/` | el manual y notas de diseño |
| `cache/` | lo que se genera en tu equipo (fuera de git) |

## Licencia y créditos

© 2026 José M. Valero Palomares. Licencia
[Creative Commons Atribución-NoComercial 4.0 Internacional](https://creativecommons.org/licenses/by-nc/4.0/deed.es)
([texto completo](LICENSE)).

Puedes usarlo, modificarlo y compartirlo si **citas al autor**, enlazas la licencia, indicas tus cambios y **no lo usas con
fines comerciales**. Por ejemplo:

> «Párate a mirar», de José M. Valero Palomares
> (https://github.com/JoseMValeroPalomares/Outer-Wallpepar), CC BY-NC 4.0.

Hay material de otras personas que conserva su propia licencia:

- **Sonidos** (`recursos/sonido/`, salvo `melodia_original.ogg`, que es propia): grabaciones de Wikimedia Commons, recortadas y
  procesadas, con licencias CC0, CC BY y CC BY-SA. Autores y enlaces, en [docs/sonidos.md](docs/sonidos.md). Los recortes de las
  CC BY-SA siguen siendo CC BY-SA.
- **Estrellas:** Yale Bright Star Catalogue, 5.ª edición, a través de NASA HEASARC
  ([detalles](recursos/estrellas/LEEME.md)).
