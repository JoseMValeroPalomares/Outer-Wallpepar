# Guía de estilo — «Párate a mirar» (fase E)

Cómo tiene que verse el fondo con los efectos nuevos, sacado de las referencias del usuario (2026-12-05). Es la
referencia para todas las sesiones: antes de tocar algo visual, léela; al terminar, compara con
`pruebas/comparar_ref.py` (escena y referencia lado a lado, mismo momento y tiempo) y apunta aquí lo que cambie.

Referencias (en `pruebas/referencia/`):

| Archivo | Momento y tiempo | Para qué sirve sobre todo |
|---|---|---|
| `referencia_fase_E.png` | mediodía, despejado con cúmulos sueltos | la cúpula, el suelo de día, la guirnalda larga, el fondo |
| `referencia_fase_E_efectos.png` | hora dorada, nubes a medias | contraluz, primer plano, rocas y flores, rayos del Sol |
| `referencia_fase_E_navidad_nieve.png` | Navidad, atardecer nevando, Luna | nieve (copos, acumulada, suelo lavanda), valla, temporada |
| `referencia_fase_E_tormenta.png` | tormenta de noche | rayo, charcos con reflejos, suelo mojado, lluvia |

Las de antes (`dia.png`, `lluvia.png`, `navidad_*.png`) eran siluetas oscuras: **las de la fase E mandan**. Se
mantiene de ellas el cielo (color, nubes, Luna) y la composición del campamento.

## 1. Lo que no cambia

- **Lo oculto, con su contraste** (`generate.CONTRASTE`): siluetas contra el cielo 5 %, constelaciones 4,5 %, frase 6 %
  (+10 % al final), espiral 4 %, planetas, Vía Láctea, nebulosas y órbitas. Nada de esta fase sube o baja esos
  contrastes: el suelo nuevo está **debajo** del horizonte y las siluetas siguen midiéndose contra el cielo.
- La astronomía: el Sol y la Luna salen y se ponen a la hora oficial (±1 min) por la línea que se ve (`escena.py`).
- El cielo físico (Preetham, nubes reales, niebla, Vía Láctea) y su paleta: las referencias lo confirman.
- El rendimiento: todo lo nuevo, en shaders en la Intel o en los fotogramas; nada caro por fotograma en Python.
- Los eventos únicos y la celebración legendaria: ni se nombran ni se tocan.

## 2. La luz: dónde está y dónde no (lo que en E1 se llamó «gradación»)

**Decisión: fuera la gradación global** (la curva de película de E1 aclaraba todo por igual; en las referencias la luz
no está repartida por igual). En su lugar, la luz se reparte **por zonas**:

1. **Las fuentes brillan de verdad** (Sol, hoguera, farol, guirnalda, rayo, Luna): núcleo casi blanco (sRGB ≥ 240) con
   halo (bloom) de su color. Es lo más brillante de la imagen y lo único que llega al blanco.
2. **El cielo** no cambia (es el físico); junto al Sol bajo, rayos suaves y halo amplio.
3. **El suelo es intenso y saturado**, nunca gris: verde hierba de día, oliva y ocre al atardecer, azul marino de noche,
   lavanda con nieve. Más luminoso **en la cresta** (le da la luz rasante y el cielo) y más oscuro y frío **abajo**,
   hacia el espectador (primer plano en sombra). Es la mayor diferencia con lo de ahora (suelo casi negro).
4. **Las siluetas del campamento** siguen oscuras contra el cielo (contraste de lo oculto), con un borde de luz del
   lado del Sol al atardecer.
5. **El fondo** (colinas del horizonte), claro y desaturado hacia el color del cielo (perspectiva atmosférica).

Valores medidos en las referencias (mediana de cada zona, sRGB; L = luminancia de los valores sRGB):

| Zona | Mediodía | Hora dorada | Navidad nieve (atardecer) | Tormenta (noche) |
|---|---|---|---|---|
| Cénit | `#274f95` L 0,30 | `#385085` L 0,31 | `#313f7c` L 0,25 | `#171d33` L 0,12 |
| Junto al horizonte / Sol | `#92aacf` L 0,66 | `#fed379` L 0,84 | `#feaa61` L 0,72 | nube del rayo `#7f7cc8` L 0,51 |
| Suelo en la cresta | verde `#3d4a2a`–`#4a5a30` (*) | `#382f21` L 0,19 | `#715c97` L 0,40 | `#1a1f32` L 0,12 |
| Suelo a media altura | `#202a1e` | `#232420` L 0,14 | `#4b4d90` L 0,32 | `#101520` L 0,08 |
| Suelo abajo (primer plano) | `#151b28` L 0,11 | `#191f1d` L 0,12 | `#404687` L 0,29 | `#090d17` L 0,05 |
| Fondo (colinas lejanas) | `#c9d3e0`, casi cielo | `#a47885` L 0,51 | `#8f679c` L 0,45 | `#475087` L 0,32 |

(*) En la de mediodía, la franja iluminada de la cresta es un verde de hierba al sol y abajo cae a azul marino; la
mediana de la zona mezcla las dos. Objetivo por momento (lo que se ajusta en el shader de la luz del suelo):

- **Mediodía**: cresta verde hierba (tono ~85–95°, saturación 0,4–0,5, L 0,22–0,30); abajo, sombra fría (tono ~220°,
  L 0,10). El paso de una a otra, gradual, a lo largo de ~60 % de la altura del suelo.
- **Hora dorada**: cresta oliva-ocre con luz rasante (tono 35–60°, L 0,18–0,25, con briznas encendidas); abajo, verde
  muy oscuro (L 0,11–0,13). Las caras que miran al Sol, cálidas.
- **Noche**: suelo azul marino (tono 220–230°, saturación ~0,5, L 0,05–0,12): **se ve** el terreno, no es negro. La
  hoguera, la guirnalda y el farol lo calientan en un radio.
- **Nieve**: lavanda-azul (tono 235–260°, saturación 0,4–0,5, L 0,29–0,40) en sombra, con reflejos cálidos melocotón
  del Sol bajo o de la hoguera y destellos sueltos.

## 3. Capas de profundidad (de delante hacia atrás)

1. **Primer plano** (abajo, sobre todo en las esquinas): hierba alta, oscura, **desenfocada**; al atardecer, a
   contraluz (briznas con el borde dorado). En la de nieve, matas asomando de la nieve. Tamaño: briznas de 60–120 px
   de alto a 1080p; desenfoque ~2–4 px.
2. **Plano medio** (el cuerpo de la loma): rocas redondeadas medio enterradas (40–110 px de ancho cerca, 15–30 px a
   media altura) con el **borde de arriba iluminado** del lado del Sol y sombra de contacto; matas de **flores blancas**
   (puntos de 3–6 px en grupos de 5–12); matas de hierba; con nieve, caperuzas blancas en rocas y matas. Todo más
   pequeño, más apretado y más tenue hacia la cresta.
3. **La cresta**: el campamento (hoguera, hamaca, árboles, telescopio, farol), la **valla** de madera y la **guirnalda**.
   Es donde la luz está más viva (la hoguera y las luces la calientan).
4. **Fondo**: **colinas sucesivas** (2–3 bandas) que asoman **solo por debajo de la curva de la cúpula, a los lados**
   (sobre todo a la derecha, donde el planeta cae), cada una más clara y más del color del cielo (azulada de día,
   morada al atardecer y con nieve, añil de noche), con **siluetas pequeñas de árboles** (8–20 px). Nunca por encima del
   campamento ni tapando el Sol que se pone por la línea de la cúpula.
5. **La curvatura del planeta**: la loma es una **cúpula**: el horizonte cae hacia los dos lados. Medido en las
   referencias: la cresta, a ~0,40 del ancho; a la izquierda baja ~10 % de la altura en el borde, a la derecha ~22 %
   (con la panorámica entera). Equivale a un planeta de radio ≈ 2,9 anchos con el centro en x ≈ 0,40 (hoy: 2,3 anchos,
   centro en 0,30: a la derecha el suelo se sale de la pantalla en x ≈ 0,75). **Encaja con la fase D**: los 0° siguen
   en la línea del terreno de cada columna (`escena.py` lee el perfil); donde asoman colinas, los 0° van por **lo más
   alto de las dos** (cúpula o colina, suavizado), para que el Sol se ponga a la hora oficial por la línea que se ve.

## 4. Elementos (dónde y cómo)

- **Valla de madera**: postes cada ~55 px (a 1080p) con dos travesaños, siguiendo la cresta **por detrás** del
  campamento, desde el farol hasta el horizonte de la derecha (y un tramo corto a la izquierda), perdiéndose con la
  curvatura; algún poste algo torcido. Madera marrón cálida; de noche, silueta con brillos de la guirnalda; con nieve,
  una línea blanca encima de cada travesaño y un gorro en cada poste.
- **Farola con farol**: el poste de madera con brazo y farol que hoy sale solo en Navidad (`temporada.py`) pasa a estar
  siempre, a la izquierda de la hoguera; el farol se enciende al anochecer (luz cálida que ilumina el poste, el suelo y
  la valla). En Navidad, con su corona y su lazo (como ahora).
- **Guirnalda larga**: de los árboles de la hamaca hasta el horizonte por la valla, con la curva de un cable que cuelga
  entre postes. Siempre, encendida desde la hora azul hasta la medianoche (y de día apagada, bombillas visibles). En
  Navidad y Nochevieja, como hoy (colores y parpadeo). Bombillas cálidas (`#ffd9a0`) de 2–3 px con halo.
- **Charcos**: en las hondonadas del suelo mojado, alargados en horizontal (relación 1:6–1:10), reflejan la hoguera,
  las luces, el cielo y el rayo con ondas cuando llueve; aparecen al llover y se secan en ~1–2 h después.

## 4 bis. Composición: un monitor y la panorámica (K3, 2026-12-07)

Una sola composición que se adapta a las dos disposiciones (`src/generate.py`, `Lienzo.__init__`, `_colinas`,
`_montana`). Las medidas van **en proporción del monitor que las ve**, no del lienzo: en un monitor todo cae en el
portátil; en la panorámica, el campamento cae en el portátil y la caída, el valle y la montaña en el externo.

- **Coordenada de la escena** `v` (en anchos de un monitor): 0 en la cresta (`PLANETA_X` = 0,40 del ancho de antes),
  −0,40 en el borde izquierdo y +0,60 en el derecho, sea cual sea el ancho del lienzo. En la panorámica, lo que hay
  entre la cresta y el borde derecho se reparte en esas mismas 0,60: la loma no acaba antes por ser más ancha.
- **Cúpula**: la de siempre en `v` (radio `RADIO_PLANETA` = 2,9 anchos), en alturas del monitor de cada lado
  (`escala_v`: el alto del monitor del borde izquierdo a la izquierda, el del derecho a la derecha, con una transición
  suave entre `v` = −0,1 y 0,4), y por la derecha `CAIDA_DER` = 1,6 veces más (el fondo de la derecha asoma más en un
  monitor). Caída de la cresta al borde derecho: **~18 % del alto del monitor en los dos** (193 px en el portátil;
  305 px del lienzo, ~193 px del externo, en la panorámica). Ya no se allana más allá del borde (`ALLANA`, quitado).
  El campamento queda a la altura de siempre (`HORIZONTE_Y`, fase D).
- **Colinas y valle**: bajo la cresta, a la misma escala `escala_v`: el mismo trozo de fondo en proporción en las dos
  (antes, en la panorámica, un valle enorme y estirado; en un monitor, casi nada).
- **Montaña**: los anchos en px de un monitor (1920 · k), no del ancho del lienzo (en la panorámica salía el doble de
  ancha), y su tamaño, el del monitor que la ve (`e_montana`: 1 en un monitor; ~1,5 px de lienzo por px del portátil
  en la panorámica, es decir, en el externo ocupa la misma parte de la pantalla que en el portátil en un monitor). El
  centro: en un monitor, en su acimut de siempre (`MONTANA_CENTRO` = 0,86). **En la panorámica** (el usuario,
  2026-12-07), a la derecha, encima de las tres capas de colinas, con lo que asoma de su ladera derecha acabando
  justo en el borde de la pantalla (`_montana_al_borde`); el dentado va con ella (la misma forma que en un monitor).
- **Rocas**: las grandes de delante, dos (no tres) de 85–165 k de ancho (antes 120–250); las del plano medio, 10 + las
  grandes (antes 17); las del horizonte, 10 (antes 16). Hacia la derecha, cada vez menos (hasta el 85 % se quitan
  desde el 35–80 % del ancho: allí la loma cae y queda casi solo hierba). Contorno (`_contorno_roca`): asimétrico (un
  lado más alto, la cara de arriba inclinada y a distinta altura), con menos lados y cada arista quebrada en dos.
- **No cambia**: el campamento, la valla y la guirnalda (siguen al perfil), la decoración de temporada (se apoya en el
  terreno nuevo sola: `pruebas/hoja_temporada.py`) y el cielo.
- Cómo se mira: `pruebas/k3_vista.sh ETIQUETA` (solo el paso 23, en `pruebas/salidas/tmp_k3/`, ~2 min) y
  `pruebas/hoja_k3.py HOJA antes ETIQUETA` (un monitor y la panorámica en la mesa, a mediodía y al atardecer).

## 5. Efectos

- **Lluvia** (aprobada en E1): 4 distancias; las lejanas tapadas por la loma, los árboles y la valla; las cercanas
  gruesas y desenfocadas; las que pasan cerca de una luz brillan con ella; salpicaduras pequeñas según la distancia.
  En la referencia de tormenta: trazos largos, inclinados, azul lavanda, más densos lejos.
- **Nieve** (en E1 quedó sosa; objetivo de la referencia):
  - Copos en 4 capas: delante, grandes (8–18 px), desenfocados y rápidos; detrás, pequeños (1–3 px) y lentos. Con
    el viento real y un **remolino** suave (cada copo con su vaivén; de vez en cuando una ráfaga que los arremolina).
    Algunos cercanos, como estrellitas de 6 puntas (los de la referencia).
  - **Acumulación que crece despacio** (con la nieve caída, `clima.json`): caperuzas en rocas, ramas, valla, hamaca,
    telescopio y farol, más gruesas cuanto más tiempo nieva; se derriten al subir la temperatura.
  - Suelo: lavanda en sombra, reflejo cálido donde da el Sol bajo o la hoguera, destellos sueltos que titilan.
- **Bloom, contraluz y destello** (aprobados en E1): halo de las luces; borde dorado en hojas y briznas a contraluz;
  destello suave del Sol bajo y rayos cuando está a menos de ~10°.
- **Luces inteligentes**:
  - **Temporales** (rayo, fuegos artificiales, supernova, bólidos, cohetes de los avisos): iluminan la escena un
    momento y **todo vuelve exactamente a como estaba** (una luz que se suma, nunca un cambio de los mapas). El rayo:
    2–4 destellos en ~0,6 s, ilumina las nubes **desde dentro** (alrededor del canal), las colinas del fondo, la
    valla, el suelo y los charcos (con reflejo), sombras duras un instante (en sentido contrario al rayo) y vuelta
    suave a la oscuridad en ~1,5 s.
  - **De la escena** (hoguera, farol, guirnalda): iluminan lo que tienen cerca (suelo, valla, rocas, árboles) con caída
    por distancia y se reflejan en el suelo mojado o nevado.

## 5 bis. Nubes: criterios para elegir la técnica (el usuario, 2026-12-06, tras K2)

Referencias de realismo: `pruebas/referencia/nubes_reales.avif` (cúmulos de día) y `pruebas/referencia/nublado`
(AVIF: manto con claros y rayos). El estilo, el de las referencias de la fase E (pictórico, no foto).

1. **Sin contorno ni borde gris**: la densidad se pierde poco a poco; bordes deshilachados a varias escalas.
2. **Volumen por dentro**: zonas densas y finas, base más oscura y plana, lado en sombra, borde plateado con el Sol
   cerca o detrás, y al atardecer la luz por debajo y en los bordes.
3. **Estructura real**: los tipos según las capas reales (cúmulos, altocúmulos, cirros, estratos), cada capa con sus
   bases a la misma altura, en perspectiva hacia el horizonte y con la cobertura real (no manchas iguales repartidas
   por todo el cielo).
4. **Que evolucionen**: cambian de forma despacio (crecen, se deshacen) mientras se mueven con el viento real; las
   bajas, más rápido que las altas.
5. **Coherentes con el estilo pictórico** de las referencias.
6. **Coste** aproximado de cada técnica en la Intel (sin optimizar: solo para saber si es viable).

### Los tres prototipos (2026-12-07): cómo es cada uno y qué sale

Las mismas nubes en los tres (la densidad está en `src/shaders/nubes_comun.glsl`): ruido 3D periódico de
`src/nubes_ruido.py` (Perlin-Worley para la forma, Worley en tres octavas para los montones, Worley fino para el borde),
con mipmaps y nivel de detalle según lo que mide el píxel en profundidad. Cada capa a su altura real sobre una Tierra
curva: cúmulos 1,4–3,4 km (cada nube con su cima, el centro más alto; abajo, jirones; arriba, coliflor), altocúmulos
3,9–4,4 km (copos de tamaños distintos en bancos, con mucho cielo entre ellos), cirros 8,5–8,9 km (hebras estiradas,
translúcidas, sin borde neto). Se mueven con el viento real (las altas, más deprisa) y evolucionan: cada nube crece o se
deshace en ~8 min; el detalle cambia más despacio (sin «hervir»). Junto al horizonte (< 15°), varias miradas por píxel.
Lienzo a 1/2. Fotos: `pruebas/salidas/k2bis/` (ver PROGRESS.md, K2 bis).

| | Volumétricas (`vol`) | 2D con falso volumen (`falso`) | Híbrido (`hibrido`) |
|---|---|---|---|
| Técnica | marcha por dentro de cada capa (pasos largos fuera, cortos dentro), luz hacia el Sol con dispersión múltiple (3 octavas), fase de Henyey-Greenstein | un punto por capa; la columna de nube (3 alturas) da el grosor; relieve por cómo cambia el grosor; sombra por las columnas hacia el Sol | cúmulos volumétricos; altocúmulos y cirros con el falso volumen |
| 1. Sin contorno | sí: el borde se pierde poco a poco | sí, pero el borde de los cúmulos cercanos es liso | como `vol` en los cúmulos |
| 2. Volumen por dentro | sí: base gris y plana, lado en sombra, cimas encendidas; al atardecer, rosa por debajo | a medias: base oscura y relieve, pero los cúmulos cercanos parecen lentejas | sí en los cúmulos; los altocúmulos, más planos |
| 3. Estructura real | sí: tres tipos a su altura, en perspectiva hasta el horizonte | la misma, pero sin altura: los cúmulos de lado no se levantan | como `vol` |
| 4. Evolucionan | sí (tira `vol_seguidas.png`) | sí (mismo ruido) | sí |
| 5. Estilo | el más parecido a las referencias (cúmulos y cubierto «nublado») | el más plano, casi ilustración | intermedio |
| 6. Coste (GPU, panorámica entera, cada repintado) | **~110 ms** (cubierto ~90) | **~20 ms** | **~88 ms** (71 + 17) |

Viabilidad (estimación, sin probar): hoy las nubes se repintan en cada fotograma en que se mueven. Con `vol`, eso no se
puede: habría que repintarlas cada 1–2 s con fundido entre repintados y repartir cada repintado en 4 fotogramas (un
cuarto de los píxeles cada vez, acumulados: además quita los dientes del horizonte), ~25–30 ms por fotograma cada 1–2 s.
El híbrido apenas ahorra (lo caro son los cúmulos). El `falso` cabe casi tal cual.

**Decisión (el usuario, 2026-12-07): las nubes antiguas** (las de antes de `f4d99b2`), ni las de K2 ni los
prototipos. Lo de arriba queda como historia; el código de los prototipos, en git (`5a0db4d`).

## 6. Cómo se comprueba

`pruebas/comparar_ref.py` pone cada referencia en su momento y tiempo con el **modo manual** (en un estado temporal:
nunca el real) y saca la escena y la referencia lado a lado, más recortes al 100 % de las mismas zonas. Cada pasada
apunta las diferencias más grandes aquí abajo, se corrigen y se repite. Además, por cada cambio: `pruebas/foto.py` con
y sin GPU, `gpu_vs_numpy.py`, hojas de clima y temporada, `contraste.py` (lo oculto) y CPU/RAM (`banco.py`).

| Referencia | Escena | Manual |
|---|---|---|
| `referencia_fase_E` | 2026-12-12 13:30 | `pocas` |
| `referencia_fase_E_efectos` | 2026-12-12 hora dorada (Sol a 6°) | `medias` |
| `referencia_fase_E_navidad_nieve` | 2026-12-24 atardecer | `nieve` normal, con 6 cm caídos |
| `referencia_fase_E_tormenta` | 2026-12-12 22:30 | `tormenta`, con un rayo |

## 7. Diferencias encontradas (se va rellenando)

### Pasada 0 — de partida (2026-12-05, `pruebas/salidas/ref/0_partida/`)

El cielo ya coincide (cénit y horizonte a ±0,05 de luminancia en día, hora dorada y tormenta). Lo demás, de mayor a
menor:

1. **Suelo negro** en todo: L 0,03–0,04, sin color (tono 0–30°, saturación ≤ 0,27), igual arriba que abajo. Las
   referencias: 0,05–0,19 según el momento, verde/oliva/añil, con la cresta más clara que el primer plano. Con nieve:
   gris uniforme (L 0,41, saturación 0,06) frente a lavanda (0,29–0,40, saturación 0,4–0,5) que se oscurece hacia abajo.
2. **El Sol bajo** (hora dorada): disco pequeño, apagado, sin halo; en la referencia, núcleo blanco, halo amplio y rayos.
   El horizonte junto al Sol: L 0,55 gris frente a 0,84 dorado.
3. **La forma**: una pendiente larga que se sale de la pantalla a la derecha; en las referencias, una cúpula que cae a
   los dos lados, con colinas de fondo a los lados.
4. **Faltan** la valla, las rocas, las flores, la hierba de primer plano y los charcos.
5. **Nubes** con nieve (cubierto al 85 %: manchas planas anaranjadas) y en la tormenta (cielo gris liso, sin nubes que
   se vean); en las referencias, cúmulos con volumen, y en la tormenta iluminados por el rayo desde dentro.
6. **La altura de la cresta**: en las referencias, ~72 % de la altura; aquí 81,7 % (`HORIZONTE_Y` 0,817, elegido por el
   usuario en la fase D). **No se toca sin preguntar.**
7. La hoguera y la guirnalda brillan poco (sin halo).

### Pasada E3 — el suelo con luz (2026-12-05, `pruebas/salidas/ref/6_e3/`)

Suelo (escena frente a referencia, L y tono):

| Momento | Cresta | Media altura | Abajo |
|---|---|---|---|
| Mediodía | 0,24 · 93° (verde hierba) | 0,14 · 126° | 0,10 · 208° ≈ ref 0,10 · 221° |
| Hora dorada | 0,17 · 55° (oliva-ocre) ≈ ref 0,19 · 37° | 0,13 · 73° ≈ 0,14 · 75° | 0,12 · 120° ≈ 0,12 · 160° |
| Navidad nieve | 0,37 · 245° ≈ 0,39 · 261° | 0,34 · 242° ≈ 0,32 · 238° | 0,29 · 238° = 0,29 · 235° |
| Tormenta | 0,12 · 235° = 0,12 · 227° | 0,08 · 235° = 0,08 · 221° | 0,07 · 240° ≈ 0,05 · 223° |

Cómo:
- **Hora dorada**: con el Sol por debajo de ~16°, su luz directa ve la hierba con un albedo seco y ocre
  (`SUELO_E["dorado"]`), solo hacia la cresta (peso `cresta²`); el resplandor bajo el Sol, con ese mismo albedo
  (multiplicado por el verde salía amarillo verdoso, 71–80°). Abajo, algo más de luz y menos frío a esa hora.
- **Nieve** (`clima.Manto`): en sombra, del color del cielo: lavanda en la cresta, más azul y oscura abajo (con
  `dia_relieve`); con el día gris (cubierto con el Sol alto), casi blanca; con el Sol alto, hacia el blanco; con el Sol
  bajo, la cresta y las caras que lo miran, melocotón; de noche, la hoguera la calienta; destellos sueltos, más cerca.
  La escarcha, del mismo frío (antes tomaba el rosa del alba y parecía arena).

Lo que queda, de mayor a menor: el cielo junto al Sol bajo (L 0,55 gris frente a 0,84 dorado: halo y rayos, E9); la
forma de cúpula y el fondo (E4); los elementos (E5); las nubes con nieve y tormenta; la hoguera sin halo (E8–E9).

### Pasada E4 — la cúpula y el fondo (2026-12-05, `pruebas/salidas/ref/7_cupula/`)

- **Cúpula**: radio 2,9 anchos, cresta en x = 0,40 (`RADIO_PLANETA`, `PLANETA_X`); el campamento, a la altura que se
  eligió en la fase D (896 px en la panorámica, igual que antes): la cresta sube 21 px y los lados caen (a la izquierda
  ~100 px, a la derecha sale por el borde de abajo en el último 3 % de la panorámica).
- **Colinas lejanas** (`COLINAS`): tres bandas que solo asoman bajo la curva, a los lados (sobre todo a la derecha),
  con arbolitos de 8–20 px. Se pintan de noche en los fotogramas; de día, la capa les pone el color del cielo del
  horizonte según su bruma (`dia_lejos`, `luz.frag`: 0,72 / 0,55 / 0,38) y, en lo que no es bruma, hierba lejana con
  la luz del día. Con nieve, el manto las cubre y deja ver su bruma.
- **Dos líneas**: `perfil` = lo que se ve contra el cielo (cúpula o colina, con la esquina suavizada): ahí acaba el
  cielo vivo y van los 0°; `cupula` = el suelo de cerca: los objetos de los fotogramas y de la capa (guirnaldas,
  muñeco, camellos, cohetes…) y la luz del suelo.
- **Astronomía**: todas las puestas de la prueba se ven ahora (antes cinco de seis eran por debajo de la pantalla);
  peor diferencia con Skyfield 0,6 min (el disco cuenta como visible desde un 15 % de un píxel; con el 2 % de antes,
  las salidas se adelantaban y las puestas se retrasaban ~0,7 min).
- Bajo el Sol de la hora dorada, el resplandor más suave y rojizo: L 0,28 · 34° frente a la referencia 0,26 · 21°.
- Lo que queda: las colinas de la hora dorada salen grises porque el cielo junto al horizonte es gris (en la
  referencia, malva y dorado): se arregla con el cielo del Sol bajo (E9).

### Pasada E5 — capas y elementos (2026-12-05, `pruebas/salidas/fase_e/e5/`)

- **Valla** (`generate.valla`): postes cada 55 px (±4) de 17 px con dos travesaños, por la línea de la cúpula desde
  la farola hasta el borde derecho (y un tramo corto a la izquierda); uno de cada ocho, algo torcido. Silueta como los
  árboles, con la luz del día por su forma. Sus postes van en `cielo.npz` (`valla`) para la guirnalda.
- **Farola** (`generate.farola`): siempre, en los fotogramas; el farol se enciende en la capa con el Sol por debajo de
  +1° (del todo a −3°). En Navidad, la capa le pone solo la corona.
- **Plano medio** (`plano_medio`): ~25 rocas medio enterradas (38–80 px abajo, menos de 10 junto a la cresta),
  matas de flores blancas (alguna lila) con el centro amarillo de cerca, y matas de hierba por manchas (con ruido: si
  no, parecen sellos), lejos del campamento. Lo que está sobre el suelo recibe la luz del día **como el suelo**
  (`ganancia=("suelo", abajo, extra)`: `GANANCIA_SUELO` 3,8; la silueta, 1): las rocas, con el borde de arriba
  encendido del lado del Sol y su sombra; las flores, blancas de día y rosadas al atardecer.
- **Primer plano** (`primer_plano`): briznas oscuras de 20–110 px en las dos esquinas (y alguna suelta por abajo),
  desenfocadas 2,6 px (`objeto(desenfoque=…)`), con algo más de luz que una silueta (×2,2) para que el Sol bajo les
  encienda el borde.
- **Guirnalda larga** (`temporada.siempre`): entre los dos de la hamaca, luego al primer poste a la derecha del
  telescopio y de poste en poste (uno sí y otro no, colgando 5 px) hasta el horizonte. Blanca cálida (`#ffd9a0`),
  encendida de la hora azul (de tarde, Sol de −1° a −4°) a medianoche; de día, apagada (bombillas al 20 %). En
  Navidad y Nochevieja, sus colores y su parpadeo todo el día, y las luces de las ramas aparte. El cable, en teselas.
- Todo se quita con `OUTER_ELEMENTOS=0` (fotogramas); la guirnalda y el farol de la capa, con `guirnalda = false` junto
  a `estaciones` en `config/ajustes.toml` (no está escrita: por defecto, sí).
- Lo que queda para más adelante: la nieve sobre la valla, rocas y matas (E7) y que el farol y la guirnalda iluminen
  lo que tienen cerca (E8).

### Revisión de E5 y E6 (2026-12-05)

- **Nubes**: cúmulos de pompas con base plana y oscura y coliflor arriba; altocúmulos con relieve; cirros en hebras
  con huecos (nunca vetas por todo el cielo; cubierto, un velo). Luz por la forma: cara al Sol, filo encendido; al
  atardecer, bajos y bordes rosa y naranja del lado del Sol; en la hora dorada, la luz de día ya dorada.
- **Valla**: entra por la derecha y acaba pasado el telescopio (el campamento, libre), con el último poste vencido y un
  travesaño caído. La guirnalda va de los árboles de la hamaca a la valla.
- **Hierba de las esquinas**: en la capa en vivo, hasta ~30 % del alto, dos capas desenfocadas, mecida por el viento
  real; la derecha, más fina y con espigas (no simétrica); a contraluz, filo dorado.
- **Suelo**: rocas con cara iluminada, cara en sombra, filo y sombra de contacto; de 8 px en la cresta a 120–250 px
  abajo; briznas gruesas cerca, finas lejos, con dirección. De noche, lo alto de los objetos coge el añil del cielo.
- **Lluvia (E6)**: 4 distancias, lavanda; las lejanas solo contra el cielo; las cercanas gruesas y desenfocadas;
  salpicaduras pequeñas lejos; charcos alargados en los pliegues que reflejan el cielo y la hoguera, con ondas.
### Pasada E8 — luces (2026-12-05, `pruebas/salidas/fase_e/e8/`, `pruebas/salidas/ref/e8/`)

- **Guirnalda y farol**: franja cálida (`#ffb866` aprox.) en el suelo justo bajo la valla y charco ámbar bajo el
  farol con un halo ancho y tenue; caída suave (sin bordes), aplastada por la perspectiva; sobre el suelo lavanda de
  la noche, se lee cálida porque el albedo es neutro. Poca luz sobre los objetos claros (si no, se queman).
- **Rayo**: destellos irregulares (2–4) y un resplandor que se apaga en ~1,5 s; la nube se enciende por dentro por su
  forma (base y caras hacia el canal), no como un círculo; el suelo, lavanda (sin color de tierra), con más luz cerca y
  sombras hacia fuera; los charcos, de espejo. De día, casi nada de esto.
- Frente a la referencia de tormenta, lo que queda: las nubes de la escena son un manto casi liso (en la referencia,
  cúmulos con mucho relieve), así que el resplandor se ve más redondo; se mira con las nubes (E10).

- **Montaña** (elegida el 2026-12-05): posición B (oeste-suroeste), con el aspecto de
  `pruebas/referencia/referencia_montaña.png`: crestas escalonadas que se aclaran y se vuelven malva con la
  distancia, laderas con luz rasante, valles en sombra con niebla baja, coníferas en silueta al pie. Se hace en E11.

### Pasada E9 — nubes (2026-12-05, `pruebas/salidas/comparativas/E9_nubes/`, `pruebas/salidas/ref/e9/`)

Regla nueva: **nada de aspecto plástico, de espuma o liso**; todo con irregularidad, textura y detalle pictórico.

- Cúmulos: la silueta sale de la distancia a la unión de las pompas deformada por ruido a dos escalas (montones de
  coliflor y hebras), con borde translúcido proporcional al tamaño y base plana algo rota; el relieve, con los mismos
  bultos. Más pequeños (150–640 px en el cénit, log-normal), más bajos (0,3–0,55 del ancho) y aplanados hacia el
  horizonte (hasta la mitad). Luz con más contraste: cimas casi blancas (la luz de día viene sobre todo de arriba),
  sombra gris azulada y base más oscura; lo fino, más claro (translúcido). Hora dorada: luz naranja y sombra malva.
- Altocúmulos: bancos (regiones de ruido lento hasta la cobertura) con nubecillas al tresbolillo, deformadas, de
  tamaño variado, que se juntan en el centro del banco y se sueltan en el borde. Ya no hay manchas por todo el cielo.
- Perspectiva atmosférica: cerca del horizonte, las nubes toman el color del aire (`bruma_nube`, hasta 55 %).
- Queda para E12: el resplandor dorado alrededor del Sol bajo (la referencia de hora dorada lo tiene mucho más fuerte).

## Pasada E12 (efectos de luz)

- La luz fuerte se derrama un poco (halos), pero nunca tapa lo que alumbra: la hoguera sigue siendo una llama, no
  una mancha.
- La hora dorada se nota en el aire: el resplandor del Sol bajo es ancho y cálido, y la montaña y la loma lo tapan.
- Contraluz: solo el filo que mira al Sol y lo fino de la copa; el árbol sigue siendo una silueta.
- El destello de lente, discreto y solo en Ultra: es cosa de cámara, no del paisaje.

## Paisaje Sierra (2026-12-24)

Se selecciona desde Ajustes → Paisaje o con `bin/outer-estilo sierra`. Para comparar sin cambiar el escritorio,
usar `OUTER_ESTILO=original` o `OUTER_ESTILO=sierra` con `pruebas/sierra_vista.py`. Por defecto muestra la tarde de
verano del boceto en el monitor derecho, o la escena completa en un monitor. Admite fecha, hora y clima.

- `src/sierra.py` sitúa las cuatro crestas a partir del mapa de roca existente. La cobertura se reparte entre
  la montaña y el cielo visible, respetando la valla y la loma. El perfil astronómico sigue en su sitio.
  Los mapas de visibilidad usan copias privadas y el de luz recupera el recorte al releerlo.
- Las laderas se enfrían en sombra y la luz se retira hacia las cumbres al ponerse el Sol. El prado recibe
  esa misma luz en las puntas de la hierba. Mantener los dos caminos de luz en `cielofisico.py` y `luz.frag`.
- En la laguna se distinguen los huecos de los cortijos y reflejos horizontales. Las nubes conservan el viento
  real y la cobertura meteorológica. Los bordes más finos se calculan con el shader de alta resolución.

### Sierra viva

`outer-estilo sierra-viva` conserva la cresta de Sierra y añade grupos de olivos y cipreses en las dos
lomas bajas. Sus siluetas se calculan al cargar los mapas y también se ven en el reflejo. La hierba
recupera el calendario de color de la flora. En el cielo, el malva da paso al coral cerca del Sol bajo.

La bruma de la orilla sigue el reloj del agua y respeta el ajuste de niebla. Se disipa al subir el Sol,
al calentarse el aire o al arreciar el viento. Para ver un amanecer de prueba sin tocar el escritorio
en este equipo, desde la raíz del proyecto se puede ejecutar

```sh
LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so OUTER_ESTILO=sierra-viva \
  python3 pruebas/sierra_vista.py /tmp/amanecer.png "2027-04-10 07:55" "10 0 30 3 270 temp=8"
```

### Lumbre (predeterminado)

`outer-estilo lumbre` conserva la montaña y la laguna de Sierra viva. Las copas de `src/lumbre.py`
se apoyan en el dibujo de cada tronco y comparten sus franjas de viento. Las flores de primavera
se distribuyen por las copas. El árbol seco sigue sin hojas.

La hoguera da luz a las puntas de la hierba. Las chispas se atenúan con la lluvia y desaparecen
en modo quieto o con el fuego en brasas. La noche conserva la oscuridad de Sierra viva salvo
una franja junto al horizonte que suma como máximo cuatro niveles de azul sobre 255.

El último argumento de la vista previa elige la pantalla en panorámica. Usa `0` para el
campamento o `-1` para la laguna.

```sh
LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so OUTER_ESTILO=lumbre \
  python3 pruebas/sierra_vista.py /tmp/campamento.png "2027-07-14 23:35" "6 0 3 8 270 temp=21" 0
```

### Prado silvestre

En Lumbre, `mundo.prado_silvestre` está activo de forma predeterminada. Se puede desactivar
en Ajustes para recuperar el aspecto de la versión `6ac7ec3`. La silueta de la loma y los
postes de la valla guían el dibujo. Las flores y espigas crecen desde el borde inferior
de cada pantalla, incluso en la panorámica con monitores a distintas alturas.

`src/silvestre.py` prepara las texturas en segundo plano. La luz rasante destaca las puntas
de la hierba y el borde de la madera. El movimiento comparte el reloj del viento de
`src/prado.py`. El efecto se atenúa con la nieve y desaparece al bajar el Sol a −5°.

### Refugio junto a la hoguera

En Lumbre, `mundo.tienda` controla el alojamiento y la leña. `mundo.refugio` elige entre
la cabaña de madera (predeterminada) y la tienda de lona (desactivado). Ambas se colocan
entre el extremo izquierdo y el farol, a la altura de la loma. Si falta espacio se reduce
la escala. Reciben luz del cielo y de la hoguera mediante `figuras.Pintor`.

En `src/tienda.py`, la ventana y la lámpara siguen el horario de la guirnalda. La nieve
del tejado usa el nivel del manto del suelo. Por debajo de 12 °C, si está activado
`mundo.humo_vivo`, la chimenea aprovecha la textura de humo de la hoguera a menor escala.

### Sendero de tierra

En Lumbre, `mundo.sendero` está activado de forma predeterminada. En `src/sendero.py`
la portilla ocupa el hueco de la valla más próximo al punto medio entre los dos árboles
aislados. La curva se adapta al espacio que queda hasta el borde inferior de la imagen,
tanto en una pantalla como en panorámica. La lluvia oscurece la tierra y la nieve cubre
el camino y sus márgenes. El farol del poste se enciende con la guirnalda.

### Prado de temporada

En Lumbre, `mundo.prado_estacional` usa el día del año y el calendario de `src/prado_anual.py`.
Las cuatro variantes de las esquinas y los grupos de vegetación se preparan en el mismo hilo
que el prado. Durante unas semanas se mezclan dos variantes sin cambiar el viento ni los árboles.
Con el cambio de año se mantiene la vegetación de invierno. Desactivar la opción, la flora o
las estaciones recupera las esquinas de verano. El interruptor general del prado sigue
ocultando también las variantes.

Al forzar una estación, `DIAS_MUESTRA` selecciona un día representativo para el prado, las
flores y el color de la hierba. El reloj solar sigue su curso. Para comprobar el resultado
con la fecha y el tiempo fijados, sin tocar el escritorio, se puede ejecutar

```sh
LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so OUTER_ESTILO=lumbre \
  python3 pruebas/sierra_vista.py /tmp/primavera.png "2027-04-24 16:25" "18 8 12 7 270 temp=14" 1
```

### Amaneceres y atardeceres

En Lumbre, `mundo.crepusculos` controla el color del cielo y el contraste del disco solar.
`cielofisico.luz_rasante` calcula la paleta según la altura y el acimut del Sol. La mezcla
se desvanece fuera del intervalo de −6° a 12° y con cielo cubierto. Frente al Sol aparece
una banda rosada sobre la sombra de la Tierra. La laguna refleja el cielo de la misma escena.

`cielofisico.crepusculo` y `src/shaders/cielo.frag` comparten los colores y las curvas.
`pruebas/crepusculos.py` compara ambos dibujos, comprueba los límites del efecto y prueba
el interruptor sin reiniciar.

### Lluvia y niebla

En Lumbre, `mundo.meteo_detalle` controla el dibujo de la lluvia, los reflejos en los
charcos, las ondas de la laguna y los bancos de niebla. La distancia a la cresta del
prado determina la densidad de la niebla. El viento desplaza dos muestras de la misma
textura que se funden al llegar al borde. La mayor parte de la niebla se dibuja antes
de los árboles y la tienda. `tiempo.niebla` permite quitar también la calima.

### Nubes cinematográficas

En Lumbre, `mundo.nubes_cine` cambia la forma de las tres capas de nubes. Las altas
se estiran en hebras, las medias forman bancos y las bajas crecen en vertical. Las tres
conservan la cobertura y el viento del parte meteorológico. El dibujo de alta resolución
estima cuánta luz atraviesa la nube en dirección al Sol. El brillo cálido de los bordes
se desvanece cuando el Sol baja a −5°.

Cada dibujo conserva su estilo durante el fundido. `pruebas/nubes_cine.py` comprueba
en NumPy y GPU que el interruptor recupera el cielo inicial con el tiempo detenido.
