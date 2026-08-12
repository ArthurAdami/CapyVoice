"""
transcriber.py — Wrapper do faster-whisper (Whisper local, sem custo)

Pipeline interno:
  numpy array (float32, 16kHz, mono)
    → faster-whisper (CTranslate2 + modelo GGML quantizado)
    → VAD interno (Silero) filtra silêncio automaticamente
    → string com o texto transcrito

O modelo é baixado automaticamente do HuggingFace na primeira execução
e cacheado em: C:/Users/<user>/.cache/huggingface/hub/
"""

import numpy as np
from typing import Optional
from faster_whisper import WhisperModel


class Transcriber:
    def __init__(
        self,
        model_size: str,
        device: str,
        compute_type: str,
        language: Optional[str],
    ):
        self.language = language
        self._model: Optional[WhisperModel] = None
        self._model_size = model_size
        self._device = device
        self._compute_type = compute_type

    @property
    def is_loaded(self) -> bool:
        return self._model is not None

    def load(self) -> None:
        """Carrega o modelo (faz download se necessário). Chame antes de transcrever."""
        print(f"[Transcriber] Carregando modelo '{self._model_size}'...")
        print(f"[Transcriber] Primeira execucao: download automatico do HuggingFace.")

        self._model = WhisperModel(
            self._model_size,
            device=self._device,
            compute_type=self._compute_type,
        )
        print(f"[Transcriber] Modelo pronto! ({self._device.upper()} / {self._compute_type})")

    def transcribe(self, audio: np.ndarray) -> str:
        """
        Transcreve um array de áudio para texto.

        Parâmetros
        ----------
        audio : np.ndarray
            Float32 mono 16kHz. Sem isso, o resultado é lixo.

        Retorna
        -------
        str : Texto transcrito (vazio se nada detectado)
        """
        if self._model is None:
            raise RuntimeError("Chame load() antes de transcrever.")

        if audio is None or len(audio) == 0:
            return ""

        # Normaliza amplitude para [-1, 1] se necessário
        max_val = np.abs(audio).max()
        if max_val > 1.0:
            audio = audio / max_val

        segments, info = self._model.transcribe(
            audio,
            language=self.language,   # None = detecção automática
            beam_size=1,              # Greedy decoding: mais rápido, qualidade similar
            vad_filter=True,          # Silero VAD interno: filtra silêncio/respiração
            vad_parameters={
                "min_silence_duration_ms": 300,  # ms de silêncio para separar segmentos
                "speech_pad_ms": 200,            # padding para não cortar início/fim
                "threshold": 0.5,                # sensibilidade VAD (0-1)
            },
            without_timestamps=True,  # Não calcula timestamps: ~20% mais rápido
            word_timestamps=False,
        )

        text = " ".join(seg.text for seg in segments).strip()

        if not self.language and info.language_probability > 0.5:
            print(f"[Transcriber] Idioma detectado: {info.language} ({info.language_probability:.0%})")

        return text

    def transcribe_words(self, audio: np.ndarray) -> list[tuple[str, float, float]]:
        """
        Transcreve com timestamps por palavra.

        Retorna lista de (palavra, start_s, end_s). Retorna [] se nada detectado.
        """
        if self._model is None or audio is None or len(audio) == 0:
            return []

        max_val = np.abs(audio).max()
        if max_val > 1.0:
            audio = audio / max_val

        try:
            all_segments, _ = self._model.transcribe(
                audio,
                language=self.language,
                beam_size=1,
                vad_filter=True,
                vad_parameters={
                    "min_silence_duration_ms": 300,
                    "speech_pad_ms": 200,
                    "threshold": 0.5,
                },
                word_timestamps=True,
            )
            words = []
            for segment in all_segments:
                if segment.words:
                    for w in segment.words:
                        word = w.word.strip()
                        if word:
                            words.append((word, w.start, w.end))
            return words
        except Exception:
            return []
