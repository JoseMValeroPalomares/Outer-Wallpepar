# La Luna desde Jaén

La posición y la iluminación se calculan sin red con Skyfield y DE421, desde las coordenadas y la altitud de
`[lugar]`. En el fondo se interpola entre muestras separadas diez minutos. La dirección del Sol se proyecta
sobre la tangente local a la Luna. En la imagen 0° apunta a la derecha y 90° hacia arriba. La dirección
cambia al avanzar la noche. La fracción iluminada fija la componente de la luz hacia el observador.
El producto escalar con la normal de cada punto de la esfera da el terminador.

## Aspecto y escala

La textura de **512 × 256** se genera en `src/luna.py` con semilla fija. Es original del proyecto, sin
imágenes descargadas ni licencias de terceros. Los mares tienen posiciones aproximadas. El relieve, los
cráteres y los rayos son ilustrativos. La orientación usa el polo lunar medio sin simular la libración.
El [CGI Moon Kit de la NASA](https://svs.gsfc.nasa.gov/4720/) queda propuesto para una posible sustitución.
Antes de descargar hay que enseñar el mapa y comprobar las condiciones y créditos del archivo elegido.

Propuesta para `[mundo]`, ya activa por defecto en el código. No hace falta editar el TOML.

```toml
TAMANO_LUNA = 2.0
```

Multiplica `radio_luna` (12 px a 1080p) antes de corregir por distancia, de modo que a 384 400 km de distancia
y en altura el diámetro es de 48 px. Cerca del horizonte aumenta gradualmente hasta un 12 %. Se conserva
el aumento especial de la Luna de la cosecha. El tono naranja normal depende de la altura y se acentúa con
baja visibilidad o calor, usados como indicios de calima. No se mide directamente la concentración de polvo.
La cara oscura se desvanece contra el azul diurno. Las nubes, los árboles y la montaña pueden tapar la Luna.
La posición física puede quedar fuera de pantalla o en el hueco entre monitores.

## Eclipses y prueba

«Fechas → Próximas fechas» incluye los eclipses de Luna de los próximos cinco años. La hora indica el máximo
global en hora local. Se indica la fase más profunda que llega a verse con el centro de la Luna por encima
del horizonte geométrico, sin tener en cuenta relieve, nubes ni refracción. Por ejemplo, el 31 de diciembre de
2028 el máximo cae bajo el horizonte de Jaén y la Luna sale durante la totalidad.

Skyfield clasifica los eclipses. `src/eclipses_luna.py` toma los radios de sombra en el máximo y muestrea
la trayectoria cada minuto. Interpola los contactos y proyecta el eje antisolar en el plano local.
La luz ambiental depende del solapamiento de los discos. El tono cobre y el halo son interpretaciones visuales.
La caché normal cubre 400 días y se renueva automáticamente. Incluye además dos días en torno a una totalidad
nocturna encuadrada para la prueba. En la caché del 19 de diciembre de 2026 corresponde al 26 de junio de 2029.

«Eventos → Luna roja» fija fecha y hora manuales. Conserva el clima y reemplaza la fecha y hora de prueba.
«Escena → Volver a lo real» sale del modo manual. En la terminal se puede recorrer el mismo eclipse.

```sh
bin/outer-evento --luna-roja
bin/outer-evento --manual hora 04:00
bin/outer-evento --manual hora 05:22
bin/outer-evento --manual real hora
```

La primera orden abre la totalidad, la segunda muestra la entrada en sombra y la tercera vuelve a la totalidad.
La última devuelve solo el reloj y la fecha a la realidad. Para ver el avance continuo se usa
`bin/outer-evento --manual modo corre` dentro de la ventana de la prueba.

## Verificación visual

La hoja toma los instantes de paso por el meridiano de [timeanddate para Jaén en diciembre de 2026](https://www.timeanddate.com/moon/spain/jaen?month=12&year=2026).
Así se comparan las ocho fracciones a las mismas horas. La diferencia máxima fue de 0,18 puntos porcentuales.
Se eligieron los tránsitos más cercanos a los cuartos dentro de cada mitad del ciclo. La referencia de
timeanddate es la iluminación. La inclinación se contrasta por separado con `position_angle_of` de Skyfield
en los ocho instantes, con un error inferior a 0,1° respecto al cálculo directo. Los discos de la hoja se
amplían sobre un fondo oscuro para que se distinga el terminador incluso en las muestras diurnas.

```sh
nice -n 19 ionice -c 3 python3 pruebas/k7_luna.py
pruebas/k7_vista.sh
nice -n 19 ionice -c 3 python3 pruebas/k7_hoja.py
```

Se abre `pruebas/salidas/k7/index.html`. La prueba de fases usa su propia caché temporal. Las fotos usan la
caché de la aplicación con los días de las tomas y la ventana del eclipse de junio de 2029.
