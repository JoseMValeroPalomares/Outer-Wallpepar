"""Sonidos cortos (campanadas, trueno, melodías, el sonido de contemplar) con pw-play o paplay, sin dejar zombis.

sonar(ruta, volumen) → el proceso (o None); un hilo lo espera al acabar. parar(proc) lo corta y lo espera."""
import shutil
import subprocess
import threading


def sonar(ruta, volumen):
    rep = shutil.which("pw-play") or shutil.which("paplay")
    if not rep:
        return None
    arg = f"--volume={volumen:.2f}" if "pw-play" in rep else f"--volume={int(volumen * 65536)}"
    try:
        proc = subprocess.Popen([rep, arg, str(ruta)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        return None
    threading.Thread(target=proc.wait, daemon=True).start()  # al acabar, se recoge (sin esto, queda un zombi)
    return proc


def parar(proc):
    if proc is None or proc.poll() is not None:
        return
    proc.terminate()
    try:
        proc.wait(timeout=2)
    except subprocess.TimeoutExpired:
        proc.kill()
