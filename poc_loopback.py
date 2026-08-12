"""
poc_loopback.py — Prova de conceito: captura de reunião (sistema + microfone).

ISOLADO DE PROPÓSITO: este script NÃO faz parte do app. Serve só para provar,
na sua máquina, que dá para:
  1. Capturar o áudio do sistema (o que os outros participantes falam) via
     loopback WASAPI (pyaudiowpatch);
  2. Capturar o seu microfone em paralelo;
  3. Misturar os dois, reamostrar para 16 kHz mono e transcrever localmente
     com o mesmo Whisper (faster-whisper) que o app já usa.

Como rodar (com algo tocando — um vídeo no YouTube, uma call de teste):

    .venv/Scripts/python.exe poc_loopback.py            # 8 s (padrão)
    .venv/Scripts/python.exe poc_loopback.py 15         # 15 s

Ele grava por N segundos, salva 3 WAVs para você conferir e imprime a
transcrição de cada fonte. Nada é enviado para a nuvem.

Notas de otimização (para a versão de produção, não aqui):
  - O WASAPI compartilhado é fixo no formato do dispositivo (aqui, 48 kHz
    estéreo); por isso capturamos nativo e reamostramos.
  - A reamostragem abaixo é linear (leve e suficiente para fala). Em produção,
    idealmente um resampler polifásico e captura em blocos contínuos (streaming)
    em vez de acumular tudo em memória.
"""

import sys
import time
import wave
import tempfile
import threading
import os

import numpy as np
import pyaudiowpatch as pyaudio

TARGET_RATE = 16000
CHUNK = 1024


# ── Reamostragem / downmix ──────────────────────────────────────────────────────

def to_16k_mono(samples: np.ndarray, rate: int, channels: int) -> np.ndarray:
    """Interleaved float32 → 16 kHz mono float32 (downmix + reamostragem linear)."""
    if samples.size == 0:
        return samples.astype(np.float32)
    if channels > 1:
        samples = samples.reshape(-1, channels).mean(axis=1)
    if rate == TARGET_RATE:
        return samples.astype(np.float32)
    n_out = int(round(len(samples) * TARGET_RATE / rate))
    if n_out <= 1:
        return np.zeros(0, dtype=np.float32)
    xp = np.linspace(0.0, 1.0, num=len(samples), endpoint=False)
    xnew = np.linspace(0.0, 1.0, num=n_out, endpoint=False)
    return np.interp(xnew, xp, samples).astype(np.float32)


def save_wav(path: str, mono16k: np.ndarray) -> None:
    pcm = np.clip(mono16k, -1.0, 1.0)
    pcm16 = (pcm * 32767.0).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(TARGET_RATE)
        w.writeframes(pcm16.tobytes())


# ── Captura de um stream por N segundos (thread) ────────────────────────────────

def _record_stream(p, device_index, rate, channels, seconds, out_list):
    stream = p.open(
        format=pyaudio.paFloat32,
        channels=channels,
        rate=rate,
        frames_per_buffer=CHUNK,
        input=True,
        input_device_index=device_index,
    )
    frames = []
    deadline = time.monotonic() + seconds
    try:
        while time.monotonic() < deadline:
            data = stream.read(CHUNK, exception_on_overflow=False)
            frames.append(np.frombuffer(data, dtype=np.float32))
    finally:
        stream.stop_stream()
        stream.close()
    out_list.append(np.concatenate(frames) if frames else np.zeros(0, dtype=np.float32))


# ── Main ────────────────────────────────────────────────────────────────────────

def main() -> None:
    seconds = int(sys.argv[1]) if len(sys.argv) > 1 else 8
    p = pyaudio.PyAudio()

    try:
        wasapi = p.get_host_api_info_by_type(pyaudio.paWASAPI)
        default_out = p.get_device_info_by_index(wasapi["defaultOutputDevice"])

        # Loopback correspondente à saída padrão (áudio do sistema / a reunião).
        loop_dev = None
        for info in p.get_loopback_device_info_generator():
            if default_out["name"] in info["name"]:
                loop_dev = info
                break
        if loop_dev is None:
            print("ERRO: não achei o dispositivo de loopback da saída padrão.")
            return

        # Microfone padrão (a sua voz).
        mic_dev = p.get_device_info_by_index(wasapi["defaultInputDevice"])

        lb_rate, lb_ch = int(loop_dev["defaultSampleRate"]), int(loop_dev["maxInputChannels"])
        mic_rate, mic_ch = int(mic_dev["defaultSampleRate"]), int(mic_dev["maxInputChannels"])

        print(f"Sistema  (loopback): {loop_dev['name']}  [{lb_rate} Hz, {lb_ch} ch]")
        print(f"Microfone          : {mic_dev['name']}  [{mic_rate} Hz, {mic_ch} ch]")
        print(f"\n>>> Gravando {seconds}s — deixe uma call/vídeo tocando e fale algo...\n")
        for i in (3, 2, 1):
            print(f"  começando em {i}...")
            time.sleep(1)

        loop_out, mic_out = [], []
        t_loop = threading.Thread(
            target=_record_stream, args=(p, loop_dev["index"], lb_rate, lb_ch, seconds, loop_out))
        t_mic = threading.Thread(
            target=_record_stream, args=(p, mic_dev["index"], mic_rate, mic_ch, seconds, mic_out))
        t_loop.start(); t_mic.start()
        t_loop.join(); t_mic.join()

        sys_16k = to_16k_mono(loop_out[0], lb_rate, lb_ch)
        mic_16k = to_16k_mono(mic_out[0], mic_rate, mic_ch)

        # Mistura alinhando pelo menor comprimento (soma ponderada + normalização suave).
        n = min(len(sys_16k), len(mic_16k))
        mixed = (0.7 * sys_16k[:n] + 0.9 * mic_16k[:n]).astype(np.float32)
        peak = float(np.abs(mixed).max()) if mixed.size else 0.0
        if peak > 1.0:
            mixed = mixed / peak
    finally:
        p.terminate()

    out_dir = tempfile.mkdtemp(prefix="capy_poc_")
    paths = {
        "sistema": os.path.join(out_dir, "sistema.wav"),
        "microfone": os.path.join(out_dir, "microfone.wav"),
        "mixado": os.path.join(out_dir, "mixado.wav"),
    }
    save_wav(paths["sistema"], sys_16k)
    save_wav(paths["microfone"], mic_16k)
    save_wav(paths["mixado"], mixed)
    print(f"\nWAVs salvos em: {out_dir}")

    # Transcreve localmente com o mesmo motor do app.
    print("\nCarregando modelo local (base)...")
    import config
    from transcriber import Transcriber
    tr = Transcriber(
        model_size=config.MODEL_SIZE, device=config.DEVICE,
        compute_type=config.COMPUTE_TYPE, language=config.LANGUAGE,
    )
    tr.load()

    for label, audio in (("SISTEMA (a call)", sys_16k),
                         ("MICROFONE (você)", mic_16k),
                         ("MIXADO (reunião)", mixed)):
        text = tr.transcribe(audio)
        print(f"\n── {label} ──\n{text or '(vazio)'}")


if __name__ == "__main__":
    main()
