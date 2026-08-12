"""Testes de auth.py, transcriber.py (stub) e transcriber_groq.py."""
import io
import wave

import numpy as np
import pytest

import auth
import config
import transcriber as transcriber_mod
import transcriber_groq


# ── auth ──────────────────────────────────────────────────────────────────────

def test_can_use_groq_false_by_default():
    assert auth.can_use_groq() is False


def test_can_use_groq_true_after_set():
    config.set_groq_key("gsk_abc")
    assert auth.can_use_groq() is True


# ── transcriber (Whisper local via stub) ──────────────────────────────────────

def test_transcriber_load_and_transcribe():
    t = transcriber_mod.Transcriber("base", "cpu", "int8", "pt")
    assert t.is_loaded is False
    t.load()
    assert t.is_loaded is True
    audio = np.zeros(16000, dtype=np.float32)
    text = t.transcribe(audio)
    assert isinstance(text, str)
    assert text == "texto transcrito de teste"


def test_transcriber_empty_audio_returns_empty():
    t = transcriber_mod.Transcriber("base", "cpu", "int8", "pt")
    t.load()
    assert t.transcribe(np.array([], dtype=np.float32)) == ""


def test_transcriber_requires_load():
    t = transcriber_mod.Transcriber("base", "cpu", "int8", "pt")
    with pytest.raises(RuntimeError):
        t.transcribe(np.zeros(100, dtype=np.float32))


def test_transcriber_words():
    t = transcriber_mod.Transcriber("base", "cpu", "int8", "pt")
    t.load()
    words = t.transcribe_words(np.zeros(16000, dtype=np.float32))
    assert isinstance(words, list)
    assert all(len(w) == 3 for w in words)


# ── transcriber_groq ──────────────────────────────────────────────────────────

def test_groq_no_key_raises():
    with pytest.raises(RuntimeError) as exc:
        transcriber_groq.transcribe(np.zeros(16000, dtype=np.float32))
    assert "sem_api_key" in str(exc.value)


class _FakeResp:
    def __init__(self, status=200, payload=None, ok=True):
        self.status_code = status
        self.ok = ok
        self._payload = payload or {}

    def json(self):
        return self._payload


def test_groq_success(monkeypatch):
    config.set_groq_key("gsk_valid")
    captured = {}

    def fake_post(url, headers=None, files=None, data=None, timeout=None):
        captured["url"] = url
        captured["auth"] = headers["Authorization"]
        # Valida que o WAV é bem-formado
        wav_bytes = files["file"][1].read()
        with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
            captured["channels"] = wf.getnchannels()
            captured["rate"] = wf.getframerate()
        return _FakeResp(200, {"text": " olá do groq "})

    monkeypatch.setattr(transcriber_groq._session, "post", fake_post)
    audio = np.zeros(16000, dtype=np.float32)
    out = transcriber_groq.transcribe(audio)
    assert out == "olá do groq"
    assert captured["auth"] == "Bearer gsk_valid"
    assert captured["channels"] == 1
    assert captured["rate"] == 16000


def test_groq_401_raises_invalid(monkeypatch):
    config.set_groq_key("gsk_bad")
    monkeypatch.setattr(transcriber_groq._session, "post",
                        lambda *a, **k: _FakeResp(401, ok=False))
    with pytest.raises(RuntimeError) as exc:
        transcriber_groq.transcribe(np.zeros(16000, dtype=np.float32))
    assert "inválida" in str(exc.value)


def test_groq_500_raises(monkeypatch):
    config.set_groq_key("gsk_x")
    monkeypatch.setattr(transcriber_groq._session, "post",
                        lambda *a, **k: _FakeResp(500, ok=False))
    with pytest.raises(RuntimeError) as exc:
        transcriber_groq.transcribe(np.zeros(16000, dtype=np.float32))
    assert "500" in str(exc.value)
