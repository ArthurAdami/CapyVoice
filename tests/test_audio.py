"""Testes de audio.py — gravação e detecção de silêncio (via stub sounddevice)."""
import time
import threading

import numpy as np

from audio import AudioRecorder


def test_start_stop_returns_audio():
    rec = AudioRecorder(sample_rate=16000)
    rec.start()
    # Simula o PortAudio alimentando blocos de áudio
    block = np.ones((1024, 1), dtype=np.float32) * 0.5
    for _ in range(5):
        rec._callback(block, 1024, None, None)
    audio = rec.stop()
    assert audio is not None
    assert audio.dtype == np.float32
    assert len(audio) == 5 * 1024


def test_stop_without_audio_returns_none():
    rec = AudioRecorder(sample_rate=16000)
    rec.start()
    audio = rec.stop()
    assert audio is None


def test_get_current_audio_snapshot():
    rec = AudioRecorder(sample_rate=16000)
    rec.start()
    block = np.ones((1024, 1), dtype=np.float32) * 0.3
    rec._callback(block, 1024, None, None)
    snap = rec.get_current_audio()
    assert snap is not None
    assert len(snap) == 1024
    rec.stop()


def test_silence_detection_fires_callback():
    fired = threading.Event()
    rec = AudioRecorder(sample_rate=16000, silence_timeout=0.05, silence_threshold=0.01)
    rec.on_silence = fired.set
    rec.start()

    silent = np.zeros((1024, 1), dtype=np.float32)
    # Alimenta silêncio por tempo suficiente para disparar o timeout
    deadline = time.monotonic() + 1.0
    while not fired.is_set() and time.monotonic() < deadline:
        rec._callback(silent, 1024, None, None)
        time.sleep(0.01)
    assert fired.is_set(), "on_silence deveria disparar após silêncio"
    rec.stop()


def test_voice_resets_silence_timer():
    rec = AudioRecorder(sample_rate=16000, silence_timeout=0.05, silence_threshold=0.01)
    fired = []
    rec.on_silence = lambda: fired.append(True)
    rec.start()
    loud = np.ones((1024, 1), dtype=np.float32) * 0.9
    for _ in range(10):
        rec._callback(loud, 1024, None, None)
        time.sleep(0.01)
    assert fired == [], "voz contínua não deve disparar silêncio"
    rec.stop()


# ── Espectro / waveform reativo ────────────────────────────────────────────────

def _feed_tone(rec, freq, sr=16000, n=1024, amp=0.5, reps=30):
    t = np.arange(n) / sr
    for _ in range(reps):
        rec._update_levels((amp * np.sin(2 * np.pi * freq * t)).astype(np.float32))


def test_get_levels_length_matches_request():
    rec = AudioRecorder(sample_rate=16000)
    _feed_tone(rec, 500)
    assert len(rec.get_levels(14)) == 14
    assert len(rec.get_levels(18)) == 18


def test_low_tone_lights_left_bars():
    rec = AudioRecorder(sample_rate=16000)
    _feed_tone(rec, 180)                       # grave
    levels = rec.get_levels(14)
    assert np.argmax(levels) < 7, "tom grave deveria acender as barras da esquerda"


def test_high_tone_lights_right_bars():
    rec = AudioRecorder(sample_rate=16000)
    _feed_tone(rec, 3000)                      # agudo
    levels = rec.get_levels(14)
    assert np.argmax(levels) >= 7, "tom agudo deveria acender as barras da direita"


def test_levels_decay_to_silence():
    rec = AudioRecorder(sample_rate=16000)
    _feed_tone(rec, 500)
    for _ in range(300):
        rec._update_levels(np.zeros(1024, dtype=np.float32))
    assert max(rec.get_levels(14)) < 0.05, "sem voz, as barras devem recuar"
