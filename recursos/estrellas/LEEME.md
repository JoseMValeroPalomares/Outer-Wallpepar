# Catálogo de estrellas (K6.3)

- `heasarc_bsc5p.tdat.gz`: el Yale Bright Star Catalogue, 5.ª edición revisada (Hoffleit y Warren, 1991; CDS V/50),
  9.110 entradas hasta magnitud ~6,5. Bajado el 2026-12-08, con el permiso del usuario, de la NASA HEASARC:
  https://heasarc.gsfc.nasa.gov/FTP/heasarc/dbase/tdat_files/heasarc_bsc5p.tdat.gz
  (`table_security = public`; datos públicos del Yale University Observatory / NASA, de libre uso).
- `bsc5.npz`: lo que usa la capa, sacado de lo anterior con `python3 src/catalogo_estrellas.py` (sin red): 9.096
  estrellas con posición (J2000), movimiento propio, magnitud V, color B−V, HR y designación de Bayer.

## Las figuras y los nombres (K6.3c y K6.5)

Sin más fuentes ni red: las líneas de las constelaciones (`src/constelaciones_reales.py`; la Osa Mayor entera y los
asterismos en `src/constelacion_viva.py`) son propias, unidas por la designación de Bayer de sus estrellas en el
catálogo de arriba; los nombres de las constelaciones y asterismos en español y los nombres tradicionales de las
estrellas (Betelgeuse, Sirio, Aldebarán…; en su forma española cuando la hay) están escritos a mano en
`src/constelacion_viva.py`: son nombres de uso común, sin licencia que respetar.
