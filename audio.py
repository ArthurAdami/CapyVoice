"""
audio.py — Captura de áudio do microfone

Responsabilidade única: gravar amostras Float32 a 16kHz mono
enquanto is_recording=True e devolver o numpy array ao parar.
"""

import threading
import time
import numpy as np
import sounddevice as sd
from typing import Optional, Callable

# ── Espectro para o waveform reativo ────────────────────────────────────────────
# O overlay lê get_levels(n) e usa como altura das barras. Calculamos um espectro
# fixo de _SPECTRUM_BANDS faixas log-espaçadas na banda útil da voz e reamostramos
# para n barras sob demanda.
_SPECTRUM_BANDS = 24
_FREQ_LOW       = 80.0     # Hz — base da voz humana
_FREQ_HIGH      = 4000.0   # Hz — topo útil para inteligibilidade
_PEAK_DECAY     = 0.985    # decaimento do pico adaptativo (normalização automática)


class AudioRecorder:
    def __init__(
        self,
        sample_rate: int = 16000,
        silence_timeout: float = 2.0,
        silence_threshold: float = 0.01,
    ):
        self.sample_rate = sample_rate
        self.silence_timeout = silence_timeout
        self.silence_threshold = silence_threshold
        self._frames: list[np.ndarray] = []
        self._recording = False
        self._stream: Optional[sd.InputStream] = None
        self._lock = threading.Lock()
        self._silence_start: Optional[float] = None
        self._silence_fired = False
        self.on_silence: Optional[Callable] = None

        # ── Espectro (waveform reativo) ──
        self._levels: list[float] = [0.0] * _SPECTRUM_BANDS
        self._level_peak = 1e-6
        self._levels_lock = threading.Lock()
        self._band_cache_n: Optional[int] = None
        self._band_idx_cached: list[np.ndarray] = []
        self._window_cache_n: Optional[int] = None
        self._window_cached: Optional[np.ndarray] = None

    # ─── API pública ─────────────────────────────────────────────────

    def start(self) -> None:
        """Inicia a gravação do microfone padrão."""
        with self._lock:
            self._frames = []
            self._recording = True
        self._silence_start = None
        self._silence_fired = False

        self._stream = sd.InputStream(
            samplerate=self.sample_rate,
            channels=1,
            dtype=np.float32,
            blocksize=1024,
            callback=self._callback,
        )
        self._stream.start()

    def stop(self) -> Optional[np.ndarray]:
        """
        Para a gravação e devolve o áudio como array Float32 mono 16kHz.
        Retorna None se não houver áudio capturado.
        """
        self._recording = False

        if self._stream:
            self._stream.stop()
            self._stream.close()
            self._stream = None

        with self._lock:
            if not self._frames:
                return None
            # Concatena todos os blocos em um array 1D
            audio = np.concatenate(self._frames, axis=0).flatten()

        return audio.astype(np.float32)

    def get_current_audio(self) -> Optional[np.ndarray]:
        """Snapshot do áudio acumulado sem interromper a gravação."""
        with self._lock:
            if not self._frames:
                return None
            return np.concatenate(self._frames, axis=0).flatten().astype(np.float32)

    @property
    def is_recording(self) -> bool:
        return self._recording

    # ─── Espectro (waveform reativo) ─────────────────────────────────

    def get_levels(self, n: int) -> Optional[list[float]]:
        """
        Níveis (0.0–1.0) por barra para o overlay, do grave (0) ao agudo (n-1),
        derivados do espectro da voz captada. Reamostra o espectro interno para
        `n` barras. Retorna None se não houver nada capturado ainda.
        """
        with self._levels_lock:
            src = list(self._levels)
        if not src or n <= 0:
            return None
        m = len(src)
        if n == m:
            return src
        xs = np.linspace(0, m - 1, n)
        return np.interp(xs, np.arange(m), src).tolist()

    def _band_indices(self, nfft: int) -> list[np.ndarray]:
        """Índices de bins da rFFT para cada faixa log-espaçada (cacheado por nfft)."""
        if self._band_cache_n == nfft:
            return self._band_idx_cached
        freqs = np.fft.rfftfreq(nfft, d=1.0 / self.sample_rate)
        edges = np.logspace(
            np.log10(_FREQ_LOW), np.log10(_FREQ_HIGH), _SPECTRUM_BANDS + 1,
        )
        bands = []
        for b in range(_SPECTRUM_BANDS):
            idx = np.where((freqs >= edges[b]) & (freqs < edges[b + 1]))[0]
            bands.append(idx)
        self._band_cache_n = nfft
        self._band_idx_cached = bands
        return bands

    def _update_levels(self, block: np.ndarray) -> None:
        """Calcula o espectro do bloco e atualiza os níveis normalizados."""
        n = block.shape[0]
        if n < 16:
            return
        if self._window_cache_n != n:
            self._window_cached = np.hanning(n).astype(np.float32)
            self._window_cache_n = n
        mags = np.abs(np.fft.rfft(block * self._window_cached))
        bands = self._band_indices(n)
        vals = np.array(
            [mags[idx].mean() if idx.size else 0.0 for idx in bands],
            dtype=np.float64,
        )
        vals = np.sqrt(vals)  # compressão suave (aproxima da percepção)
        peak = float(vals.max())
        # Pico adaptativo com decaimento: as barras preenchem bem em qualquer
        # ganho de microfone e recuam quando você para de falar.
        self._level_peak = max(peak, self._level_peak * _PEAK_DECAY, 1e-6)
        norm = np.clip(vals / self._level_peak, 0.0, 1.0)
        with self._levels_lock:
            self._levels = norm.tolist()

    # ─── Callback interno ────────────────────────────────────────────

    def _callback(
        self,
        indata: np.ndarray,
        frames: int,
        time_info,
        status,
    ) -> None:
        """Chamado pelo sounddevice a cada bloco de ~21ms (1024 samples)."""
        if not self._recording:
            return

        with self._lock:
            self._frames.append(indata.copy())

        # Espectro para o waveform reativo (canal mono).
        block = indata[:, 0] if indata.ndim > 1 else indata.reshape(-1)
        self._update_levels(np.ascontiguousarray(block, dtype=np.float32))

        if self._silence_fired:
            return

        # ── Detecção de silêncio ──────────────────────────────────────
        rms = float(np.sqrt(np.mean(indata ** 2)))
        now = time.monotonic()

        if rms >= self.silence_threshold:
            self._silence_start = None  # há voz — reseta o timer
        else:
            if self._silence_start is None:
                self._silence_start = now
            elif (
                not self._silence_fired
                and now - self._silence_start >= self.silence_timeout
                and self.on_silence is not None
            ):
                self._silence_fired = True
                threading.Thread(target=self.on_silence, daemon=True).start()
