"""El paisaje se elige al iniciar la capa. OUTER_ESTILO permite pruebas aisladas."""
import os

from rutas import ESTADO

ARCHIVO = ESTADO / "estilo"
PREDETERMINADO = "lumbre"
PAISAJES = {"original": "Original", "sierra": "Sierra", "sierra-viva": "Sierra viva", "lumbre": "Lumbre"}


def elegido():
    try:
        nombre = ARCHIVO.read_text().strip()
        return nombre if nombre in PAISAJES else PREDETERMINADO
    except (OSError, UnicodeError):
        return PREDETERMINADO


ACTUAL = os.environ.get("OUTER_ESTILO")
if ACTUAL not in PAISAJES:
    ACTUAL = elegido()
LUMBRE = ACTUAL == "lumbre"
VIVA = LUMBRE or ACTUAL == "sierra-viva"
SIERRA = VIVA or ACTUAL == "sierra"
GLSL = f"const bool VIVA = {str(VIVA).lower()};\n"


def meteo(cfg):
    """Un interruptor para el aire, el suelo y el agua de Lumbre."""
    return LUMBRE and cfg.get("meteo_detalle", True)
