"""Lo pesado, en otro hilo (fase R, R5): mientras se prepara lo nuevo, la capa sigue pintando lo de antes y el fotograma no
da un tirón. Las pruebas lo apagan con cielofisico.EN_HILO = False: entonces se hace al pedirlo, en el mismo fotograma."""
import os
import threading
import time


class Aparte:
    """Un trabajo a la vez. Cada fotograma: r = ap.tomar() (None, o (resultado,) si ha terminado) y, si hace falta rehacerlo,
    ap.pedir(hacer). hacer() no toca nada de lo que se está pintando: devuelve lo nuevo, y lo pone quien lo toma."""

    ESPERA_FALLO = 30.0  # s hasta volver a intentar lo que ha fallado

    def __init__(self, nombre):
        self.nombre = nombre
        self.hilo, self.hecho, self.falla = None, None, None

    def ocupado(self):
        return self.hilo is not None

    def tomar(self):
        r, self.hecho = self.hecho, None
        if r is not None:
            self.hilo = None
        return r

    def pedir(self, hacer, ya=False):
        """ya: aquí mismo, sin otro hilo (lo primero que se ve, si no puede faltar)."""
        import cielofisico as cf  # (perezoso: cielofisico importa cielo, que importa este módulo)
        if self.hilo is not None:
            return
        if ya or not cf.EN_HILO:
            self.hecho = (hacer(),)
            return
        if self.falla is not None and time.monotonic() - self.falla[1] < self.ESPERA_FALLO:
            return

        def trabajar():
            try:
                os.setpriority(os.PRIO_PROCESS, threading.get_native_id(), 10)  # que no le quite tiempo al dibujo
            except OSError:
                pass
            try:
                r = (hacer(),)
                self.falla = None
            except Exception as e:  # noqa: BLE001 (nunca tumbar la capa: se queda lo de antes)
                que = f"{type(e).__name__}: {e}"
                if self.falla is None or self.falla[0] != que:  # (cada error, una vez)
                    print(f"{self.nombre}: {que}", flush=True)
                self.falla = (que, time.monotonic())
                self.hilo = None
                return
            self.hecho = r
        self.hilo = threading.Thread(target=trabajar, daemon=True, name=f"aparte-{self.nombre}")
        self.hilo.start()
