"""K5: la melodía original de la contemplación (la que suena si no hay una propia en recursos/sonido/propios/).

Compuesta aquí (no copia ninguna): un vals lento en re mayor, de hoguera, silbado, con una guitarra que arpegia los
acordes debajo. Se sintetiza: el silbido es casi un seno puro (con su vibrato que entra tarde, el deslizamiento entre
notas y algo de aire), la guitarra es Karplus-Strong (una cuerda pulsada de verdad: ruido que se filtra en un bucle) y
todo pasa por una sala pequeña (reverberación por convolución). Estéreo a 48 kHz.

  python3 src/melodia_original.py   → recursos/sonido/melodia_original.ogg
"""
import subprocess
from pathlib import Path

import numpy as np

SR = 48000
BPM = 76
NEGRA = 60 / BPM
RE4 = 62  # MIDI

# La melodía: (nota, tiempos) por compás de 3/4. Nota en MIDI (None: silencio).
D4, E4, Fs4, G4, A4, B4, Cs5, D5, Cs4 = 62, 64, 66, 67, 69, 71, 73, 74, 61
A = [  # 16 compases
    (A4, 2), (Fs4, 1), (D4, 3), (E4, 1), (Fs4, 1), (A4, 1), (B4, 3),
    (A4, 2), (Fs4, 1), (E4, 2), (D4, 1), (E4, 3), (None, 3),
    (A4, 2), (B4, 1), (D5, 3), (Cs5, 1), (B4, 1), (A4, 1), (B4, 3),
    (A4, 1), (Fs4, 1), (E4, 1), (D4, 2), (E4, 1), (D4, 3), (None, 3),
]
B = [
    (Fs4, 2), (G4, 1), (A4, 3), (B4, 1), (A4, 1), (G4, 1), (Fs4, 3),
    (E4, 2), (Fs4, 1), (G4, 2), (B4, 1), (A4, 3), (None, 3),
    (D5, 2), (Cs5, 1), (B4, 2), (A4, 1), (G4, 1), (Fs4, 1), (E4, 1), (Fs4, 3),
    (A4, 2), (Fs4, 1), (E4, 2), (Cs4, 1), (D4, 3), (None, 3),
]
# acordes por compás (raíz MIDI en la octava 3, tipo)
ACORDES_A = ["D", "D", "G", "G", "D", "A", "A", "A", "D", "Bm", "G", "G", "D", "A", "D", "D"]
ACORDES_B = ["D", "D", "G", "D", "A", "G", "D", "D", "Bm", "G", "Em", "D", "D", "A", "D", "D"]
TIPOS = {"D": (50, (0, 4, 7)), "G": (43, (0, 4, 7)), "A": (45, (0, 4, 7)), "Bm": (47, (0, 3, 7)), "Em": (40, (0, 3, 7))}


def hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def silbido(notas, rng):
    """Las notas (nota, tiempos) → silbido mono."""
    dur = sum(t for _, t in notas) * NEGRA
    n = int(dur * SR) + SR
    f = np.zeros(n)
    amp = np.zeros(n)
    vib_on = np.zeros(n)
    i = 0
    prev = None
    for nota, tiempos in notas:
        L = int(tiempos * NEGRA * SR)
        if nota is None:
            prev = None
            i += L
            continue
        f0 = hz(nota)
        tt = np.arange(L) / SR
        if prev is not None:  # se desliza desde la anterior (unos 45 ms)
            g = np.clip(tt / 0.045, 0, 1)
            f[i : i + L] = hz(prev) + (f0 - hz(prev)) * (g * g * (3 - 2 * g))
        else:
            f[i : i + L] = f0 * (1 - 0.03 * np.exp(-tt / 0.03))  # entra un pelín baja
        dur_n = L / SR
        sube = np.clip(tt / 0.05, 0, 1)
        baja = np.clip((dur_n - tt) / 0.12, 0, 1)
        cuerpo = 1 - 0.18 * np.clip((tt - 0.1) / max(dur_n, 0.2), 0, 1)  # se apaga un poco al sostener
        acento = 1.0 if prev is None else 0.88
        amp[i : i + L] = sube * baja * cuerpo * acento * rng.uniform(0.92, 1.0)
        vib_on[i : i + L] = np.clip((tt - 0.18) / 0.35, 0, 1)
        prev = nota
        i += L
    t = np.arange(n) / SR
    vib = 1 + 0.006 * vib_on * np.sin(2 * np.pi * 5.3 * t + 0.4 * np.sin(2 * np.pi * 0.7 * t))
    fase = 2 * np.pi * np.cumsum(f * vib) / SR
    amp_s = np.convolve(amp, np.ones(240) / 240, "same")  # sin chasquidos
    tono = np.sin(fase) + 0.035 * np.sin(2 * fase)
    # el aire: ruido que sigue al tono (modulado por él: suena a soplo, no a siseo aparte)
    aire = rng.normal(0, 1, n)
    aire = np.convolve(aire, np.ones(6) / 6, "same") * (0.5 + 0.5 * np.sin(fase))
    return (tono * 0.9 + aire * 0.06) * amp_s


def cuerda(f0, dur, rng, brillo=0.5, caida=0.9965):
    """Karplus-Strong: una cuerda pulsada (vectorizado por periodos)."""
    N = max(2, int(round(SR / f0)))
    n = int(dur * SR)
    y = np.zeros(n + N + 1)
    exc = rng.uniform(-1, 1, N)
    exc = np.convolve(exc, np.ones(3) / 3, "same") * brillo + exc * (1 - brillo) * 0.3  # púa blanda
    y[:N] = exc
    k = N
    while k < n:
        e = min(k + N, n)
        prev = y[k - N : e - N]
        prev1 = y[k - N - 1 : e - N - 1] if k - N - 1 >= 0 else np.concatenate([[0.0], y[k - N : e - N - 1]])
        y[k:e] = caida * 0.5 * (prev + prev1)
        k = e
    out = y[:n]
    out *= np.clip((dur - np.arange(n) / SR) / 0.25, 0, 1)  # se apaga con la mano al final
    return out


def guitarra(acordes, rng):
    """Por compás: el bajo en el 1 y dos notas del acorde en el 2 y el 3 (arpegio de vals)."""
    n = int(len(acordes) * 3 * NEGRA * SR) + 3 * SR
    s = np.zeros(n)
    for c, nombre in enumerate(acordes):
        raiz, inter = TIPOS[nombre]
        t0 = c * 3 * NEGRA
        notas = [(raiz - 12 if raiz > 47 else raiz, 0.0, 1.0), (raiz + inter[1] + 12, 1.0, 0.55), (raiz + inter[2] + 12, 2.0, 0.55)]
        if c % 2 == 1:
            notas[1] = (raiz + inter[2] + 12, 1.0, 0.5)
            notas[2] = (raiz + 24, 2.0, 0.45)
        for nota, tiempo, a in notas:
            i = int((t0 + tiempo * NEGRA + rng.uniform(0, 0.012)) * SR)
            x = cuerda(hz(nota), 2.6, rng, brillo=0.7) * a * rng.uniform(0.85, 1.0)
            s[i : i + len(x)] += x[: n - i]
    return s


def sala(x, rng, largo=1.4, mezcla=0.22):
    """Reverberación: convolución con un ruido que decae (distinto en cada oído) → estéreo."""
    n_ir = int(largo * SR)
    t = np.arange(n_ir) / SR
    out = []
    for c in range(2):
        ir = rng.normal(0, 1, n_ir) * np.exp(-t / (largo / 6.9) * 3)
        ir = np.convolve(ir, np.ones(8) / 8, "same")  # la sala se come los agudos
        ir[: int(0.012 * SR)] = 0  # primeros 12 ms: el sonido directo
        ir /= np.sqrt((ir ** 2).sum())
        m = len(x) + n_ir
        nfft = 1 << (m - 1).bit_length()
        hum = np.fft.irfft(np.fft.rfft(x, nfft) * np.fft.rfft(ir, nfft), nfft)[: len(x)]
        out.append(x * (1 - mezcla) + hum * mezcla * 2.2)
    return np.stack(out, 1)


def componer(semilla=7):
    rng = np.random.default_rng(semilla)
    notas = A + B + A[:13] + [(A4, 1), (Fs4, 1), (E4, 1), (D4, 3), (None, 3), (None, 3)]
    acordes = ACORDES_A + ACORDES_B + ACORDES_A[:8] + ["A", "D", "D", "D"]
    s = silbido(notas, rng)
    g = guitarra(acordes, rng)
    n = max(len(s), len(g))
    s, g = np.pad(s, (0, n - len(s))), np.pad(g, (0, n - len(g)))
    s = s / (np.sqrt(np.mean(s ** 2)) + 1e-9)
    g = g / (np.sqrt(np.mean(g ** 2)) + 1e-9)
    st_s = sala(s * 0.5, rng, 1.6, 0.25)
    st_g = sala(g * 0.32, rng, 1.2, 0.18)
    st_g[:, 0] *= 1.12  # la guitarra, algo a la izquierda; el silbido, en medio
    st_g[:, 1] *= 0.88
    x = st_s + st_g
    fin = int(2.0 * SR)
    x[-fin:] *= np.linspace(1, 0, fin)[:, None] ** 2
    x = x / (np.abs(x).max() + 1e-9) * 0.7
    return x.astype(np.float32)


if __name__ == "__main__":
    x = componer()
    ruta = Path(__file__).resolve().parent.parent / "recursos" / "sonido" / "melodia_original.ogg"
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-",
                    "-c:a", "libopus", "-b:a", "128k", str(ruta)], input=x.tobytes(), check=True)
    print(ruta, f"{len(x) / SR:.1f} s")
