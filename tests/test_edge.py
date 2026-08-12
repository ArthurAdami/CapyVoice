"""
Casos-limite descobertos no pente fino: filtro de data do histórico,
fallback JSON sem keyring, forma real do request Groq e fallback de rede.
"""
import io
import types
import time
import threading

import numpy as np
import pytest

import usage
import config
import enhance
import transcriber_groq
import main


# ── usage: o filtro de dias exclui registros antigos? ─────────────────────────

def test_history_day_filter_excludes_old():
    conn = usage._db()
    # Insere uma transcrição com data de 40 dias atrás
    conn.execute(
        "INSERT INTO transcriptions (text, duration_seconds, model_used, created_at) "
        "VALUES (?, ?, ?, datetime('now','localtime','-40 days'))",
        ("antiga", 1.0, "groq"),
    )
    conn.commit()
    usage.save_transcription("recente", 1.0, "groq")
    got = usage.get_history(30)          # janela de 30 dias
    texts = [h["text"] for h in got]
    assert "recente" in texts
    assert "antiga" not in texts, "registro de 40 dias deveria ser filtrado"
    # search_history ignora a janela (busca tudo)
    assert any(h["text"] == "antiga" for h in usage.search_history("antiga"))


# ── config: fallback para JSON quando keyring indisponível ────────────────────

def test_groq_key_json_fallback_without_keyring(monkeypatch):
    import json
    monkeypatch.setattr(config, "_KEYRING_OK", False)   # simula keyring ausente
    config.set_groq_key("gsk_json_persist")
    assert config.get_groq_key() == "gsk_json_persist"
    # Deve persistir no JSON (única opção sem keyring)
    with open(config.CONFIG_PATH, encoding="utf-8") as f:
        saved = json.load(f)
    assert saved.get("GROQ_API_KEY") == "gsk_json_persist"
    # E sobreviver a um reload do disco
    config.load()
    assert config.get_groq_key() == "gsk_json_persist"


# ── enhance: request usa URL/headers corretos e modelo configurável ───────────

class _Resp:
    def __init__(self, ok=True, status=200, payload=None):
        self.ok, self.status_code, self._p = ok, status, payload or {}

    def json(self):
        return self._p


def test_enhance_request_shape_and_model_override(monkeypatch):
    config.set_groq_key("gsk_k")
    config.set_value("ENHANCE_MODEL", "llama-custom-99b")
    cap = {}

    def fake_post(url, headers=None, json=None, timeout=None):
        cap["url"] = url
        cap["ct"] = headers.get("Content-Type")
        cap["auth"] = headers.get("Authorization")
        cap["model"] = json["model"]
        cap["temp"] = json["temperature"]
        return _Resp(payload={"choices": [{"message": {"content": "ok"}}]})

    monkeypatch.setattr(enhance._session, "post", fake_post)
    enhance.enhance("transcrição", template_id="general")
    assert cap["url"].endswith("/openai/v1/chat/completions")
    assert cap["ct"] == "application/json"
    assert cap["auth"] == "Bearer gsk_k"
    assert cap["model"] == "llama-custom-99b"      # respeita ENHANCE_MODEL
    assert 0.0 <= cap["temp"] <= 1.0


def test_enhance_malformed_response_raises(monkeypatch):
    config.set_groq_key("gsk_k")
    monkeypatch.setattr(enhance._session, "post",
                        lambda *a, **k: _Resp(payload={"unexpected": True}))
    with pytest.raises(RuntimeError) as e:
        enhance.enhance("x")
    assert "inesperada" in str(e.value).lower()


# ── _process: erro de REDE na Groq cai para o Whisper local (fix do pente fino)

def test_process_network_error_falls_back_to_local(monkeypatch):
    inserted = []
    monkeypatch.setattr(main.inserter, "insert", lambda t: inserted.append(t))
    monkeypatch.setattr(main.usage, "save_transcription", lambda *a, **k: None)
    monkeypatch.setattr(main.bridge, "push_new_transcription", lambda: None)
    monkeypatch.setattr(main.toast, "show", lambda *a, **k: None)
    monkeypatch.setattr(main.overlay, "hide", lambda: None)
    monkeypatch.setattr(main.tray, "set_idle", lambda: None)
    monkeypatch.setattr(main._local_transcriber, "transcribe",
                        lambda audio: "salvo pelo fallback local")

    # Transcriber "groq" que estoura um erro de REDE (não RuntimeError)
    def net_boom(audio):
        raise ConnectionError("conexão caiu")
    groq_like = types.SimpleNamespace(transcribe=net_boom)

    main._process(np.zeros(16000, dtype=np.float32), 1.0, groq_like)
    assert inserted == ["salvo pelo fallback local"], \
        "erro de rede na Groq deveria cair para o Whisper local"


def test_process_local_error_no_fallback_loop(monkeypatch):
    # Se o PRÓPRIO local falhar, não deve haver inserção (sem loop infinito)
    inserted = []
    monkeypatch.setattr(main.inserter, "insert", lambda t: inserted.append(t))
    monkeypatch.setattr(main.toast, "show", lambda *a, **k: None)
    monkeypatch.setattr(main.overlay, "hide", lambda: None)
    monkeypatch.setattr(main.tray, "set_idle", lambda: None)
    monkeypatch.setattr(main._local_transcriber, "transcribe",
                        lambda audio: (_ for _ in ()).throw(RuntimeError("boom")))
    main._process(np.zeros(16000, dtype=np.float32), 1.0, main._local_transcriber)
    assert inserted == []
