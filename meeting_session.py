"""
meeting_session.py — Sessão de transcrição de reunião.

Recebe blocos 16 kHz mono do loopback, segmenta por silêncio (leve, sem carregar
a reunião inteira na memória) e transcreve cada trecho localmente num worker
separado, chamando on_segment(texto) conforme fecha cada fala.
"""

import queue
import threading
import time

import numpy as np

from meeting_log import log as _log

_SR = 16000


class MeetingSession:
    def __init__(self, transcriber, on_segment, include_mic: bool = True,
                 silence_threshold: float = 0.012, silence_hang: float = 0.8,
                 max_segment_s: float = 18.0, min_segment_s: float = 1.0):
        self._transcriber = transcriber
        self._on_segment = on_segment
        self._include_mic = include_mic
        self._silence_threshold = silence_threshold
        self._silence_hang = silence_hang
        self._max = int(max_segment_s * _SR)
        self._min = int(min_segment_s * _SR)

        self._buf: list[np.ndarray] = []
        self._buf_len = 0
        self._silence_run = 0.0

        self._capture = None
        self._running = False
        self._transcribing = False   # há um trecho sendo transcrito agora?
        self._seg_q: queue.Queue = queue.Queue()
        self._worker = None

        self._got_audio = False      # já chegou pelo menos um bloco do loopback?
        self._seg_count = 0          # trechos enfileirados (prova de captação)

    def start(self) -> None:
        from loopback import SystemAudioCapture
        self._running = True
        self._worker = threading.Thread(target=self._transcribe_worker, daemon=True)
        self._worker.start()
        self._capture = SystemAudioCapture(self._on_block, include_mic=self._include_mic)
        self._capture.start()

    # ── Captura contínua (roda no thread do mixer) ────────────────────────────
    #
    # Diferente do ditado, a reunião NUNCA para de capturar por silêncio: todo
    # bloco é bufferizado, para não perder fala baixa nem cortar por pausa. O
    # silêncio serve só para FECHAR um trecho (segmentação), não para parar. A
    # VAD interna do Whisper filtra o silêncio dentro de cada trecho.

    def _on_block(self, block: np.ndarray) -> None:
        if not self._running or block.size == 0:
            return

        if not self._got_audio:
            self._got_audio = True
            _log("captura OK: primeiro bloco de áudio recebido do loopback")

        # Captura sempre — sem "portão de fala".
        self._buf.append(block)
        self._buf_len += len(block)

        rms = float(np.sqrt(np.mean(block ** 2)))
        if rms >= self._silence_threshold:
            self._silence_run = 0.0
        else:
            self._silence_run += len(block) / _SR

        # Fecha um trecho numa pausa natural (mantém segmentos alinhados à fala)
        # ou ao atingir o tamanho máximo. Nunca para a captura.
        if (self._silence_run >= self._silence_hang and self._buf_len >= self._min) \
                or self._buf_len >= self._max:
            self._flush()

    def _flush(self) -> None:
        if self._buf_len >= self._min:
            seg = np.concatenate(self._buf)
            # Só não gasta CPU com silêncio absoluto; qualquer fala (mesmo baixa)
            # passa e é transcrita.
            if float(np.abs(seg).max()) > 0.002:
                self._seg_q.put(seg)
                self._seg_count += 1
        self._buf = []
        self._buf_len = 0
        self._silence_run = 0.0

    # ── Worker de transcrição ─────────────────────────────────────────────────

    def _transcribe_worker(self) -> None:
        while self._running or not self._seg_q.empty():
            try:
                audio = self._seg_q.get(timeout=0.3)
            except queue.Empty:
                continue
            self._transcribing = True
            try:
                text = self._transcriber.transcribe(audio)
                if text:
                    self._on_segment(text)
            except Exception:
                pass
            finally:
                self._transcribing = False

    def pending(self) -> int:
        """Quantos trechos ainda faltam transcrever (fila + o em andamento)."""
        return self._seg_q.qsize() + (1 if self._transcribing else 0)

    def stop(self, timeout: float = 60.0, on_progress=None) -> None:
        """
        Encerra a captura e AGUARDA o worker terminar de transcrever tudo que
        ainda está na fila, antes de retornar. Assim o transcript salvo fica
        completo (inclui o final da reunião). Bloqueia até drenar ou o timeout.
        """
        self._running = False
        if self._capture:
            try:
                self._capture.stop()
            except Exception:
                pass
            self._capture = None
        self._flush()  # enfileira o último trecho

        if not self._got_audio:
            _log("ALERTA: nenhum bloco de áudio chegou durante a reunião "
                 "(loopback sem sinal ou captura não iniciou)")
        else:
            _log(f"captura encerrada: {self._seg_count} trecho(s) enfileirados")

        deadline = time.monotonic() + timeout
        while self.pending() > 0 and time.monotonic() < deadline:
            if on_progress:
                try:
                    on_progress(self.pending())
                except Exception:
                    pass
            time.sleep(0.15)
