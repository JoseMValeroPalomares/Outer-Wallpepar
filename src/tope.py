"""Red de seguridad de memoria para lo pesado que se lanza aparte (K0): generar fotogramas, las miniaturas del menú, la
caché astronómica. Cada uno va en su propio ámbito de systemd (`systemd-run --user --scope`) con MemoryHigh (a partir de
ahí el núcleo lo frena y le quita memoria) y MemoryMax (si lo pasa, lo mata a él, no al escritorio). Si systemd-run no
está o no hay sesión de usuario de systemd, se lanza como antes.

La capa (`cielo-vivo`) ya tiene los suyos en su servicio (systemd/cielo-vivo.service).
"""
import os
import shutil
import sys

# (MemoryHigh, MemoryMax). El portátil tiene 16 GB: lo de fuera deja siempre ≥ 4,5 GB al escritorio.
TOPES = {
    "generar": ("9G", "11G"),  # la panorámica física, con 6 procesos, llegó a ~8 GB
    "miniaturas": ("2G", "3G"),  # una capa sin pantalla (menu_escenas.py)
    "astro": ("1G", "2G"),
}

# lo que no corre prisa, sin pasar de ahí (de un núcleo): las miniaturas se hacen justo después de abrir el menú, con el
# usuario delante (2026-12-13: un núcleo entero durante 15–40 min, más que el propio fondo)
CUOTAS = {"miniaturas": "40%"}


def disponible():
    return shutil.which("systemd-run") is not None and bool(os.environ.get("DBUS_SESSION_BUS_ADDRESS")
                                                             or os.environ.get("XDG_RUNTIME_DIR"))


def _en_los_pequeños(args):
    """(2026-12-13) Las miniaturas del menú tardan más de 10 min a un núcleo entero, mientras el usuario mira el fondo: en los
    núcleos de bajo consumo (Intel híbrido), sin quitarle sitio ni calor a la capa. Sin ellos o sin taskset, donde toque."""
    try:
        cuales = open("/sys/devices/cpu_atom/cpus").read().strip()
    except OSError:
        return list(args)
    return ["taskset", "-c", cuales, *args] if cuales and shutil.which("taskset") else list(args)


def orden(args, cual, nombre=None):
    """args con el tope de `cual` delante (y con nice/ionice ya puestos por quien llama)."""
    if cual == "miniaturas":
        args = _en_los_pequeños(args)
    if not disponible() or os.environ.get("OUTER_TOPE") == "0":
        return list(args)
    alto, maximo = TOPES[cual]
    pre = ["systemd-run", "--user", "--scope", "--quiet", "--collect", "-p", f"MemoryHigh={alto}", "-p",
           f"MemoryMax={maximo}"]
    if cual in CUOTAS:
        pre += ["-p", f"CPUQuota={CUOTAS[cual]}"]
    if nombre:
        pre += [f"--unit=outer-{nombre}-{os.getpid()}"]
    return pre + ["--"] + list(args)


def dentro_de_tope(cual):
    """Para un programa que se lanza a mano (generate.py): si no está ya en su ámbito, se vuelve a lanzar dentro
    (con la misma orden y el mismo entorno). No vuelve si lo consigue."""
    if os.environ.get("OUTER_TOPE") in ("0", "dentro") or not disponible():
        return
    os.environ["OUTER_TOPE"] = "dentro"
    a = orden([sys.executable, *sys.argv], cual)
    try:
        os.execvp(a[0], a)
    except OSError:
        os.environ["OUTER_TOPE"] = "0"
