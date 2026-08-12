"""Testes de orquestração do main.py — seleção de transcriber, toggle e pipeline."""
import types

import numpy as np
import pytest

import main
import config
import auth


@pytest.fixture(autouse=True)
def _reset_main(monkeypatch):
    monkeypatch.setattr(main, "_groq_module", None)
    monkeypatch.setattr(main, "_is_recording", False)
    monkeypatch.setattr(main, "_is_processing", False)
    monkeypatch.setattr(main, "_model_ready", True)
    monkeypatch.setattr(main, "_last_toggle", 0.0)


# ── _get_transcriber ──────────────────────────────────────────────────────────

def test_get_transcriber_local_pref():
    config.set_value("TRANSCRIBER", "local")
    assert main._get_transcriber() is main._local_transcriber


def test_get_transcriber_auto_no_key_falls_local():
    config.set_value("TRANSCRIBER", "auto")
    assert auth.can_use_groq() is False
    assert main._get_transcriber() is main._local_transcriber


def test_get_transcriber_auto_with_key_uses_groq():
    config.set_value("TRANSCRIBER", "auto")
    config.set_groq_key("gsk_ok")
    tr = main._get_transcriber()
    assert isinstance(tr, types.ModuleType)
    assert tr.__name__ == "transcriber_groq"


# ── _process ──────────────────────────────────────────────────────────────────

def test_process_inserts_and_saves(monkeypatch):
    inserted = []
    saved = []
    pushed = []

    fake_transcriber = types.SimpleNamespace(transcribe=lambda audio: "resultado ok")
    monkeypatch.setattr(main.inserter, "insert", lambda t: inserted.append(t))
    monkeypatch.setattr(main.usage, "save_transcription",
                        lambda *a, **k: saved.append(a))
    monkeypatch.setattr(main.bridge, "push_new_transcription",
                        lambda: pushed.append(True))
    monkeypatch.setattr(main.toast, "show", lambda *a, **k: None)
    monkeypatch.setattr(main.overlay, "hide", lambda: None)
    monkeypatch.setattr(main.tray, "set_idle", lambda: None)

    audio = np.zeros(16000, dtype=np.float32)
    main._process(audio, 1.0, fake_transcriber)

    assert inserted == ["resultado ok"]
    assert len(saved) == 1
    assert pushed == [True]


def test_process_empty_text_no_insert(monkeypatch):
    inserted = []
    fake = types.SimpleNamespace(transcribe=lambda audio: "")
    monkeypatch.setattr(main.inserter, "insert", lambda t: inserted.append(t))
    monkeypatch.setattr(main.toast, "show", lambda *a, **k: None)
    monkeypatch.setattr(main.overlay, "hide", lambda: None)
    monkeypatch.setattr(main.tray, "set_idle", lambda: None)
    main._process(np.zeros(1000, dtype=np.float32), 0.5, fake)
    assert inserted == []


def test_process_sem_api_key_falls_back_local(monkeypatch):
    inserted = []

    def raise_no_key(audio):
        raise RuntimeError("sem_api_key")

    fake = types.SimpleNamespace(transcribe=raise_no_key)
    monkeypatch.setattr(main._local_transcriber, "transcribe", lambda audio: "fallback local")
    monkeypatch.setattr(main.inserter, "insert", lambda t: inserted.append(t))
    monkeypatch.setattr(main.usage, "save_transcription", lambda *a, **k: None)
    monkeypatch.setattr(main.bridge, "push_new_transcription", lambda: None)
    monkeypatch.setattr(main.toast, "show", lambda *a, **k: None)
    monkeypatch.setattr(main.overlay, "hide", lambda: None)
    monkeypatch.setattr(main.tray, "set_idle", lambda: None)
    main._process(np.zeros(16000, dtype=np.float32), 1.0, fake)
    assert inserted == ["fallback local"]


# ── _toggle ───────────────────────────────────────────────────────────────────

def test_toggle_blocked_when_model_not_ready(monkeypatch):
    monkeypatch.setattr(main, "_model_ready", False)
    # Modelo instalado, mas ainda carregando → avisa via toast (não abre onboarding).
    monkeypatch.setattr(main.models, "is_installed", lambda size: True)
    shown = []
    monkeypatch.setattr(main.toast, "show", lambda msg, *a, **k: shown.append(msg))
    started = []
    monkeypatch.setattr(main.recorder, "start", lambda: started.append(True))
    main._toggle()
    assert started == []
    assert shown  # avisou o usuário


def test_toggle_starts_recording(monkeypatch):
    monkeypatch.setattr(main, "_model_ready", True)
    started = []
    monkeypatch.setattr(main.recorder, "start", lambda: started.append(True))
    monkeypatch.setattr(main.overlay, "show_recording", lambda: None)
    monkeypatch.setattr(main.tray, "set_recording", lambda: None)
    main._toggle()
    assert started == [True]
    assert main._is_recording is True
