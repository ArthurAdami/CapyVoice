"""
transcriber_groq.py — Transcrição direta via Groq API

Envia o áudio direto para api.groq.com usando a chave configurada pelo usuário.
Levanta RuntimeError("sem_api_key") se nenhuma chave estiver configurada.
"""

import io
import os
import wave

import numpy as np
import requests

import config

_session = requests.Session()  # conexão persistente — reutiliza TCP/TLS entre chamadas


def transcribe(audio: np.ndarray, sample_rate: int = 16000, language: str | None = None) -> str:
    """
    Transcreve áudio via Groq API.

    audio       — array float32 mono normalizado em [-1, 1]
    sample_rate — taxa de amostragem (padrão 16000 Hz)
    language    — código ISO 639-1 ("pt", "en", etc.) ou None para usar config
    """
    if language is None:
        language = config.get("LANGUAGE") or "pt"

    api_key = config.get_groq_key() or os.environ.get("GROQ_API_KEY", "")
    if not api_key or not api_key.strip():
        raise RuntimeError("sem_api_key")

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes((audio * 32767).astype(np.int16).tobytes())
    buf.seek(0)

    res = _session.post(
        "https://api.groq.com/openai/v1/audio/transcriptions",
        headers={"Authorization": f"Bearer {api_key}"},
        files={"file": ("audio.wav", buf, "audio/wav")},
        data={"model": "whisper-large-v3", "language": language},
        timeout=30,
    )

    if res.status_code == 401:
        raise RuntimeError("Chave de API inválida")

    if not res.ok:
        raise RuntimeError(f"Erro Groq {res.status_code}")

    return res.json().get("text", "").strip()
