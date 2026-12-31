"""Leer de vuelta una Gdk.Texture (para las pruebas)."""
import numpy as np
from gi.repository import Gdk


def descargar(tex):
    d = Gdk.TextureDownloader.new(tex)
    d.set_format(Gdk.MemoryFormat.R8G8B8A8_PREMULTIPLIED)
    datos, fila = d.download_bytes()
    return np.frombuffer(datos.get_data(), np.uint8).reshape(tex.get_height(), fila // 4, 4)[:, : tex.get_width()].astype(np.float32) / 255
