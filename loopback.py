"""
loopback.py — Captura de áudio do sistema (loopback WASAPI) + microfone,
mixados em 16 kHz mono e entregues em blocos a um consumidor (streaming).

Usado pelo modo reunião. Windows-only (WASAPI via pyaudiowpatch). O import de
pyaudiowpatch é preguiçoso (dentro de start) para não pesar o boot do app nem
quebrar em plataformas/builds sem a lib.

Otimização: captura em callback (sem polling ocupado) e mistura por blocos de
~100 ms, sem acumular a reunião inteira em memória.
"""

import collections
import sys
import threading
import time

import numpy as np

TARGET_RATE = 16000
CHUNK = 1024
_MIX_INTERVAL = 0.1  # s


def _to_16k_mono(samples: np.ndarray, rate: int, channels: int) -> np.ndarray:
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
    xn = np.linspace(0.0, 1.0, num=n_out, endpoint=False)
    return np.interp(xn, xp, samples).astype(np.float32)


class SystemAudioCapture:
    """Captura loopback (+ mic) e chama on_block(np.ndarray 16k mono) por bloco."""

    def __init__(self, on_block, include_mic: bool = True):
        self.on_block = on_block
        self.include_mic = include_mic
        self._pa = None
        self._streams = []
        self._loop_buf = collections.deque()
        self._mic_buf = collections.deque()
        self._lock = threading.Lock()
        self._running = False
        self._mixer = None
        self._loop_rate, self._loop_ch = 48000, 2
        self._mic_rate, self._mic_ch = 16000, 1

    def start(self) -> None:
        if sys.platform != "win32":
            raise RuntimeError("Loopback WASAPI é Windows-only")
        try:
            import pyaudiowpatch as pa
        except ImportError as e:
            # Interpretador sem a lib (ex.: rodando no Python do sistema em vez do
            # venv). Mensagem explícita para o log do modo reunião.
            raise RuntimeError(
                f"pyaudiowpatch indisponível neste interpretador "
                f"({sys.executable}): {e}"
            ) from e

        self._pa = pa.PyAudio()
        wasapi = self._pa.get_host_api_info_by_type(pa.paWASAPI)
        default_out = self._pa.get_device_info_by_index(wasapi["defaultOutputDevice"])

        loop_dev = None
        for info in self._pa.get_loopback_device_info_generator():
            if default_out["name"] in info["name"]:
                loop_dev = info
                break
        if loop_dev is None:
            self._pa.terminate()
            self._pa = None
            raise RuntimeError("Loopback do dispositivo de saída não encontrado")

        self._loop_rate = int(loop_dev["defaultSampleRate"])
        self._loop_ch = int(loop_dev["maxInputChannels"])

        def loop_cb(in_data, frame_count, time_info, status):
            with self._lock:
                self._loop_buf.append(np.frombuffer(in_data, dtype=np.float32))
            return (None, pa.paContinue)

        self._streams.append(self._pa.open(
            format=pa.paFloat32, channels=self._loop_ch, rate=self._loop_rate,
            frames_per_buffer=CHUNK, input=True,
            input_device_index=loop_dev["index"], stream_callback=loop_cb,
        ))

        if self.include_mic:
            mic_dev = self._pa.get_device_info_by_index(wasapi["defaultInputDevice"])
            self._mic_rate = int(mic_dev["defaultSampleRate"])
            self._mic_ch = int(mic_dev["maxInputChannels"])

            def mic_cb(in_data, frame_count, time_info, status):
                with self._lock:
                    self._mic_buf.append(np.frombuffer(in_data, dtype=np.float32))
                return (None, pa.paContinue)

            self._streams.append(self._pa.open(
                format=pa.paFloat32, channels=self._mic_ch, rate=self._mic_rate,
                frames_per_buffer=CHUNK, input=True,
                input_device_index=mic_dev["index"], stream_callback=mic_cb,
            ))

        self._running = True
        for s in self._streams:
            s.start_stream()
        self._mixer = threading.Thread(target=self._mix_loop, daemon=True)
        self._mixer.start()

    def _drain(self, buf) -> np.ndarray:
        with self._lock:
            if not buf:
                return np.zeros(0, dtype=np.float32)
            data = np.concatenate(list(buf))
            buf.clear()
        return data

    def _mix_loop(self) -> None:
        while self._running:
            time.sleep(_MIX_INTERVAL)
            sys16 = _to_16k_mono(self._drain(self._loop_buf), self._loop_rate, self._loop_ch)
            if self.include_mic:
                mic16 = _to_16k_mono(self._drain(self._mic_buf), self._mic_rate, self._mic_ch)
            else:
                mic16 = np.zeros(0, dtype=np.float32)

            n = max(len(sys16), len(mic16))
            if n == 0:
                continue
            out = np.zeros(n, dtype=np.float32)
            if sys16.size:
                out[:len(sys16)] += 0.7 * sys16
            if mic16.size:
                out[:len(mic16)] += 0.9 * mic16
            peak = float(np.abs(out).max())
            if peak > 1.0:
                out /= peak
            try:
                self.on_block(out)
            except Exception:
                pass

    def stop(self) -> None:
        self._running = False
        for s in self._streams:
            try:
                s.stop_stream()
                s.close()
            except Exception:
                pass
        self._streams = []
        if self._pa:
            try:
                self._pa.terminate()
            except Exception:
                pass
            self._pa = None
