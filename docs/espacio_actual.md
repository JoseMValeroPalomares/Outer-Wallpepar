# El espacio, tal como es hoy (K6, 2026-12-07)

Para decidir el rediseño (PLAN.md §5, K6): **aquí no se cambia nada**, solo se describe cómo se ve y cómo funciona
cada pieza. Las capturas son de un monitor, el 2026-12-09, despejado (`pruebas/k6_espacio.sh`; las originales, a
tamaño real, en `pruebas/salidas/k6/`). Los eventos únicos y la celebración legendaria existen, pero no se describen
aquí (a propósito).

## Capturas

- `espacio_actual/hoja_espacio.jpg`: de izquierda a derecha y de arriba abajo:
  1. Día (13:30).
  2. Crepúsculo (18:05).
  3. Noche al nacer la estrella del ciclo (minuto 0:40).
  4. Noche a mitad del ciclo (11:40).
  5. Noche con la gigante roja (20:30).
  6. La supernova: justo antes, el estallido, la onda y la nebulosa.
  7. El resto al empezar el ciclo siguiente.
  8. La contemplación (despierta) de noche y de día.
- `espacio_actual/recortes_estrella.jpg`: la estrella del ciclo a tamaño real (al nacer, a mitad, gigante roja y de
  día).
- `espacio_actual/recortes_espiral.jpg`: la espiral con la frase a tamaño real, dormida, despierta y despierta con el
  brillo ×3 (para leerla).
- `espacio_actual/supernova_compuesta.jpg`: la supernova con la capa encima, de noche y de día.
- `espacio_actual/hoja_noche.jpg`:
  - eventos de noche: cometa, aurora, el agujero negro desgarrando una estrella, lluvia de estrellas recién empezada
    y nave;
  - la panorámica de noche en la mesa.

## Las piezas

### 1. La estrella del ciclo y su sistema (el «sistema solar»)

- **Qué es.** Una estrella inventada, con cinco planetas también inventados, que vive y muere en un ciclo de
  **22 minutos** que se repite todo el día:
  - nace;
  - vive amarilla;
  - se hincha en gigante roja;
  - palpita los últimos 3 minutos;
  - estalla en supernova;
  - deja una nebulosa, de la que nace la siguiente.
- **Dónde.** Fija en la pantalla, arriba a la derecha (`ESTRELLA_POS` = 0,74 · 0,27 del cielo). No está en el cielo
  real: no se mueve con la hora ni con la estación.
- **Cómo.**
  - Fases (`src/cielo.py`):
    - la energía vuelve en espiral (s 18–118);
    - ignición (s 112);
    - crece (112–200);
    - disco protoplanetario de polvo (95–340);
    - se forman los planetas (170–330);
    - vida normal;
    - palpita (desde el paso 37);
    - supernova en el paso 43 (minuto 21:30).
  - Radio de 32,5 px al nacer y 70,5 px de gigante roja (`ESTRELLA_RADIO`).
  - Gira una vez cada 5 min (se ve en sus manchas).
  - La actividad va de tranquila a violenta (`ACTIVIDAD`), con protuberancias, llamaradas y eyecciones (CME, que
    traen aurora).
  - La gigante roja tiñe de rojo la escena (`LUZ_GIGANTE`).
  - Los planetas (`PLANETAS_SISTEMA`), con órbitas finísimas en un plano inclinado:
    - uno rocoso, cerca;
    - un gigante gaseoso;
    - uno de hielo;
    - uno con anillos;
    - uno rocoso, lejos, con su luna.
  - Pasan por delante de la estrella (tránsitos: el punto negro de la captura).
  - El telescopio del campamento la sigue.
- **Quién la pinta.** La capa en vivo (`src/cielo.py`, clase `Cielo`: `estrella`, `planeta`, `orbitas`, `renacer`).
  La supernova, en cambio, va dentro de los fotogramas (ver 2).
- **De día se ve** como un disco pálido con sus órbitas, del tamaño de la Luna y cerca de ella (captura «día» y el
  recorte). A mitad del ciclo, de noche, también se parece a una Luna llena con manchas.

### 2. La supernova y su nebulosa

- **Qué es.** El final de cada ciclo:
  - colapso;
  - destello blanco con rayos;
  - onda expansiva (`RADIO_SUPERNOVA` = 620 px), que ilumina la escena (`LUZ_SUPERNOVA`);
  - una nebulosa de colores que se va disolviendo durante el ciclo siguiente (`AMP_RESTO`).
- **Cómo.**
  - Es el paso 43 de los fotogramas (`src/generate.py`, `Escena.supernova`): una animación de 34 s, sin bucle, a
    12 fps (408 cuadros, 111 MB por monitor), que pinta awww.
  - Con batería, una imagen fija.
  - La nebulosa del ciclo anterior también va en los fotogramas (`Escena.nebulosa_anterior`).
  - La capa en vivo sigue encima (cielo real, luz, decoración):
    - de noche, la onda se ve entera;
    - de día, el cielo de día casi la tapa (`espacio_actual/supernova_compuesta.jpg`: 22:30 y 13:30, a los 9 s).
  - Las capturas «supernova_*» de la hoja son solo el fotograma, sin la capa, para ver la animación.
- **Coste.** El archivo más pesado de los fotogramas. awww tarda hasta 15 s en cargarlo la primera vez; rotar.sh lo
  carga por adelantado.

### 3. La espiral con la frase

- **Qué es.** «El tiempo que quise ahorrarme era lo único que de verdad valía la pena vivir. Párate a mirar.» escrito
  en una espiral que gira hacia dentro en el sentido de las agujas del reloj, junto al sistema (`ESPIRAL_CENTRO` =
  0,86 · 0,49).
- **Cómo.**
  - Va en los fotogramas (`src/generate.py`, clase `Espiral`), en Noto Serif Display Light Italic de 16 px
    (`FUENTE`, `TAM_FUENTE`).
  - Por fuera de la frase, la espiral se abre y se desvanece.
  - Es casi invisible a propósito: un 6 % de contraste con el cielo (`CONTRASTE["frase"]`, y la espiral un 4 %).
  - Al contemplar (la versión «contemplativa»: si no tocas nada ~2,5 min, el fondo «despierta»), la capa le suma un
    10 % (`CONTEMPLACION["frase"]`) y se lee. Ver los recortes.
  - En la panorámica, se pinta con los píxeles de su monitor, para que se lea.

### 4. El cielo real (lo que no es inventado)

- **El Sol, la Luna y la luz.** Los reales de Jaén, con su fase y su posición (`src/astro.py`, Skyfield;
  `src/cielofisico.py`; `src/mundo.py`).
- **Los planetas reales.** Venus, Marte, Júpiter y Saturno en su sitio real (`mundo.Planetas`): puntos con halo.
  Venus sale ya en el crepúsculo.
- **La Vía Láctea.** En su sitio real según la hora y la estación (la pinta la capa: `VIA_LACTEA_EN_VIVO`).
- **Las estrellas de fondo.** Inventadas, con una ley de potencias: muchísimas diminutas y pocas grandes
  (`ESTRELLAS_POR_MPX`).
  - Unas 260 titilan.
  - Unas pocas se apagan o están apagadas.
  - También hay polvo de estrellas.
- **Las constelaciones.** 4 inventadas, con líneas al 4,5 % de contraste (`CONSTELACIONES`).
- **Las lluvias de estrellas reales.** Cuadrántidas, Perseidas y Gemínidas, en sus fechas y desde su radiante
  aproximado (`LLUVIAS_REALES`).

### 5. Lo que crece contigo

- **La estrella del año** (`cielo.EstrellaDelAnyo`, `ESTRELLA_DEL_ANYO`). Una estrella discreta que envejece a lo
  largo de un año real desde la instalación y estalla en el aniversario. Si ese día no te paras a mirar, estalla a las
  21:00. Su nebulosa se queda para siempre. Estado en `irreversible.json`. Prueba: `outer-evento
  --estrella-del-anyo X`.
- **El agujero negro** (`src/agujero.py`). Lejano, casi imperceptible al principio; crece muy despacio con el tiempo
  real (meses, años) y nunca encoge.
  - Lente gravitacional de verdad sobre lo que tiene detrás: anillo de Einstein, arcos e imágenes dobles.
  - Disco de acreción tenue.
  - De vez en cuando desgarra una estrella en un hilo de luz en espiral («disrupción», arriba a la izquierda en
    `hoja_noche`).
  - Prueba: `outer-evento --agujero-edad AÑOS`.
- **La constelación del conocimiento** (`src/conocimiento.py`). Cada nota de Panel Maestro (solo lectura) es una
  estrella diminuta en su zona del cielo, agrupada por categoría, y sus enlaces son líneas finísimas. Una nota nueva
  se enciende con un destello. Se descubre al contemplar.
- **La racha.** Piedras que se encienden en el suelo del campamento por cada día de repaso: suelo, no cielo; se cita
  para que esté todo.

### 6. Los eventos del cielo (`src/cielo.py`, `EVENTOS` en `src/generate.py`)

Cada uno con su frecuencia media, duración y espera mínima. Nunca coinciden dos «grandes». Los de la estrella se
multiplican por su actividad.

- **Comunes:** estrella fugaz (cada ~3 min) y satélite (~7 min).
- **Poco comunes:** bólido, pájaros (o un búho) y nave (cada 20–25 min).
- **Raros:**
  - cometa (~15 h, con cola de polvo y de iones, contraria a la estrella);
  - lluvia de estrellas (~20 h);
  - sonda (~13 h);
  - disrupción del agujero negro (~25 h).
- **De la estrella:**
  - protuberancia (~12 min);
  - llamarada (~18 min);
  - eyección de masa coronal (~17 h), seguida de una **aurora** (verde con rayos, rojo arriba).
- **Contemplación:** al despertar, fugaces ×4 y actividad de la estrella ×2.
- **Guiños** (`src/guinos.py`):
  - una roca «cuántica» que solo cambia de sitio cuando nadie la ve;
  - una luz en el horizonte que parpadea «PARATE A MIRAR» en morse;
  - la celebración de los aniversarios (fechas.toml).

## Lo que he visto al hacer las capturas (para pensar el rediseño; no lo he tocado)

- **La estrella del ciclo y la Luna se confunden.** A mitad del ciclo la estrella es un disco claro con manchas,
  del tamaño de la Luna. De día se ve como un disco pálido cerca de la Luna, como si hubiera dos.
- **De día, la supernova apenas se ve**: va en los fotogramas, debajo del cielo de día que pinta la capa. Y es el
  archivo más pesado de todos.
- **La frase solo se lee al contemplar, y aun así cuesta** (16 px y un 16 % de contraste).
- **El ciclo de 22 minutos no tiene que ver con la hora real.** La estrella puede estallar a mediodía, y de día la
  supernova y el nacimiento apenas se ven.
- **Tres cosas inventadas viven arriba a la derecha**: el sistema, la espiral y, a veces, el cometa. A la izquierda
  quedan el agujero negro y la aurora; el centro queda para la Vía Láctea real.
- **En la panorámica**, el sistema y la espiral caen en el monitor externo, a la escala de su monitor (fase F).
