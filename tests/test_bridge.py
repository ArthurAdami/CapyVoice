"""Testes de bridge.py — API exposta ao frontend + contrato frontend↔backend."""
import os
import re

import pytest

import bridge
import config
import usage


# Métodos que o frontend (ui/app/index.html) chama via callAPI('...').
FRONTEND_CALLS = {
    "clear_history", "confirm_clear_history",
    "get_config", "get_groq_status", "get_history",
    "get_window_rect", "minimize_to_tray", "resize_window",
    "save_groq_key", "set_config", "set_theme",
    "minimize",
}

REMOVED_PAYMENT_METHODS = {
    "start_payment_flow", "get_payment_status", "cancel_payment",
    "cancel_subscription",
}

@pytest.fixture
def api():
    return bridge.CapyAPI()


# ── Contrato frontend ↔ backend ───────────────────────────────────────────────

def test_frontend_contract_all_methods_exist(api):
    """Todo método chamado pelo frontend deve existir no bridge."""
    missing = [m for m in FRONTEND_CALLS if not hasattr(api, m)]
    assert missing == [], f"Bridge não implementa métodos chamados pelo frontend: {missing}"


def test_frontend_contract_matches_actual_html():
    """Extrai callAPI('...') do HTML real e confere contra o bridge."""
    html = os.path.join(
        os.environ.get("CAPY_SRC", os.path.dirname(os.path.dirname(__file__))),
        "ui", "app", "index.html",
    )
    with open(html, encoding="utf-8") as f:
        content = f.read()
    called = set(re.findall(r"callAPI\('([a-zA-Z_]+)'", content))
    called |= set(re.findall(r"pywebview\.api\.([a-zA-Z_]+)", content))
    api = bridge.CapyAPI()
    missing = sorted(m for m in called if not hasattr(api, m))
    assert missing == [], f"Métodos chamados no HTML e ausentes no bridge: {missing}"


def test_payment_api_and_frontend_are_removed(api):
    for method in REMOVED_PAYMENT_METHODS:
        assert not hasattr(api, method)

    html = os.path.join(os.environ["CAPY_SRC"], "ui", "app", "index.html")
    with open(html, encoding="utf-8") as f:
        content = f.read().lower()
    for term in ("start_payment_flow", "get_payment_status", "pix", "abacatepay",
                 "continuar para pagamento", "cartão recorrente"):
        assert term not in content


# ── Config ────────────────────────────────────────────────────────────────────

def test_get_config_shape(api):
    cfg = api.get_config()
    for key in ("hotkey", "theme", "popup_style", "transcription_mode", "groq_key_set"):
        assert key in cfg
    assert cfg["theme"] in ("light", "dark", "auto")
    assert cfg["groq_key_set"] is False


def test_set_config_allowed(api):
    assert api.set_config("theme", "dark") is True
    assert config.get("THEME") == "dark"


def test_set_config_rejects_unknown_key(api):
    assert api.set_config("EVIL_KEY", "x") is False


def test_set_config_hotkey_parsing(api):
    assert api.set_config("hotkey", "ctrl+space / alt+q") is True
    assert config.get("RECORD_COMBOS") == [["ctrl", "space"], ["alt", "q"]]


def test_save_groq_key(api):
    assert api.save_groq_key("gsk_xyz") is True
    assert config.get_groq_key() == "gsk_xyz"
    assert api.save_groq_key("   ") is False


def test_get_groq_status(api):
    assert api.get_groq_status() is False
    config.set_groq_key("gsk_1")
    assert api.get_groq_status() is True


# ── Histórico ─────────────────────────────────────────────────────────────────

def test_get_history_and_stats(api):
    usage.save_transcription("um", 10.0, "groq")
    usage.save_transcription("dois", 20.0, "groq")
    assert len(api.get_history(30)) == 2
    stats = api.get_usage_stats()
    assert stats["total_transcriptions"] == 2
    assert stats["total_minutes"] == 0.5


def test_clear_history(api):
    usage.save_transcription("x", 1.0, "groq")
    assert api.clear_history() is True
    assert api.get_history(30) == []


# ── Tema / versão ─────────────────────────────────────────────────────────────

def test_theme_tokens(api):
    tokens = api.get_theme_tokens()
    assert "is_dark" in tokens
    assert "accent" in tokens


def test_set_theme(api):
    assert api.set_theme("dark") is True
    assert config.get("THEME") == "dark"


def test_app_version(api):
    assert api.get_app_version() == config.APP_VERSION


# ── confirm_clear_history (fix esperado) ──────────────────────────────────────

def test_confirm_clear_history_returns_bool(api, monkeypatch):
    # Não deve abrir diálogo real durante o teste
    if hasattr(bridge, "_confirm_dialog"):
        monkeypatch.setattr(bridge, "_confirm_dialog", lambda *a, **k: True)
    result = api.confirm_clear_history()
    assert isinstance(result, bool)
