"""
Teste de integração ponta-a-ponta do pipeline real do CapyVoice.

Dirige as funções reais do main.py (não mocks): _toggle → recorder.start →
alimenta áudio → _toggle → _stop_recording → _process (thread) → transcriber →
inserter.insert → usage.save_transcription. Só o hardware (mic/GUI/modelo) é
substituído por stubs; toda a lógica de orquestração é a real.
"""
import time
import threading

import numpy as np
import pytest

import main
import config
import usage


@pytest.fixture(autouse=True)
def _prep(monkeypatch):
    # Estado inicial limpo do main
    monkeypatch.setattr(main, "_is_recording", False)
    monkeypatch.setattr(main, "_is_processing", False)
    monkeypatch.setattr(main, "_model_ready", True)
    monkeypatch.setattr(main, "_last_toggle", 0.0)
    # Usa Whisper local (stub) — determinístico, sem chave
    config.set_value("TRANSCRIBER", "local")
    main._local_transcriber.load()
    # Silencia UI/toast (tkinter/tray) mantendo a lógica de gravação real
    monkeypatch.setattr(main.overlay, "show_recording", lambda: None)
    monkeypatch.setattr(main.overlay, "show_transcribing", lambda: None)
    monkeypatch.setattr(main.overlay, "hide", lambda: None)
    monkeypatch.setattr(main.tray, "set_recording", lambda: None)
    monkeypatch.setattr(main.tray, "set_transcribing", lambda: None)
    monkeypatch.setattr(main.tray, "set_idle", lambda: None)
    monkeypatch.setattr(main.toast, "show", lambda *a, **k: None)


def _feed(seconds=1.0):
    """Alimenta o recorder real com áudio 'alto' (não dispara silêncio)."""
    n_blocks = int(seconds * config.SAMPLE_RATE / 1024) + 1
    block = (np.ones((1024, 1), dtype=np.float32) * 0.5)
    for _ in range(n_blocks):
        main.recorder._callback(block, 1024, None, None)


def test_full_record_transcribe_insert_cycle(monkeypatch):
    inserted = []
    pushed = []
    monkeypatch.setattr(main.inserter, "insert", lambda t: inserted.append(t))
    monkeypatch.setattr(main.bridge, "push_new_transcription", lambda: pushed.append(True))

    # 1) Primeiro toggle → começa a gravar (lógica real)
    main._toggle()
    assert main._is_recording is True
    assert main.recorder.is_recording is True

    # 2) Fala (alimenta ~1s de áudio no recorder real)
    _feed(1.0)

    # 3) Segundo toggle → para e dispara _process em thread
    main._last_toggle = 0.0  # zera debounce
    main._toggle()

    # 4) Espera o pipeline assíncrono concluir POR COMPLETO.
    #    push_new_transcription() é o ÚLTIMO efeito de _process (vem depois de
    #    insert e save), então esperar por `pushed` garante que tudo já rodou.
    deadline = time.monotonic() + 5.0
    while not pushed and time.monotonic() < deadline:
        time.sleep(0.02)

    assert inserted == ["texto transcrito de teste"], "texto não foi inserido"
    assert pushed == [True], "frontend não foi notificado"
    # 5) Persistência real no histórico
    hist = usage.get_history(30)
    assert len(hist) == 1
    assert hist[0]["text"] == "texto transcrito de teste"
    assert hist[0]["duration"] > 0


def test_too_short_audio_is_discarded(monkeypatch):
    inserted = []
    monkeypatch.setattr(main.inserter, "insert", lambda t: inserted.append(t))
    monkeypatch.setattr(main.bridge, "push_new_transcription", lambda: None)

    main._toggle()               # começa a gravar
    _feed(0.1)                   # < MIN_AUDIO_SECONDS (0.4s) → deve descartar
    main._last_toggle = 0.0
    main._toggle()               # para

    time.sleep(0.4)
    assert inserted == [], "áudio curto demais não deveria gerar transcrição"
    assert usage.get_history(30) == []


def test_toggle_ignored_during_debounce(monkeypatch):
    monkeypatch.setattr(main.inserter, "insert", lambda t: None)
    started = []
    orig_start = main.recorder.start
    monkeypatch.setattr(main.recorder, "start",
                        lambda: (started.append(True), orig_start())[1])

    main._toggle()               # inicia (started=1)
    # segundo toggle DENTRO do debounce (não zera _last_toggle) → ignorado
    main._toggle()
    assert len(started) == 1, "debounce deveria ignorar o segundo toggle imediato"
    # limpa: para a gravação
    main._last_toggle = 0.0
    main._is_recording = True
    main.recorder.stop()
