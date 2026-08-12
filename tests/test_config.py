"""Testes de config.py — persistência, defaults e chave Groq."""
import json
import os


def test_defaults(config_mod):
    assert config_mod.get("MODEL_SIZE") == "base"
    assert config_mod.get("LANGUAGE") == "pt"
    assert config_mod.get("RECORD_COMBOS") == [["ctrl", "space"]]
    assert config_mod.get("TRANSCRIBER") == "auto"


def test_unknown_key_returns_none(config_mod):
    assert config_mod.get("DOES_NOT_EXIST") is None


def test_set_value_persists(config_mod):
    config_mod.set_value("THEME", "dark")
    assert config_mod.get("THEME") == "dark"
    # Relê do disco
    with open(config_mod.CONFIG_PATH, encoding="utf-8") as f:
        saved = json.load(f)
    assert saved["THEME"] == "dark"


def test_groq_key_roundtrip_via_keyring(config_mod):
    assert config_mod.get_groq_key() == ""
    config_mod.set_groq_key("gsk_test_ABC123")
    assert config_mod.get_groq_key() == "gsk_test_ABC123"
    # Nunca deve vazar a chave para o JSON quando keyring está disponível
    if os.path.exists(config_mod.CONFIG_PATH):
        with open(config_mod.CONFIG_PATH, encoding="utf-8") as f:
            saved = json.load(f)
        assert "GROQ_API_KEY" not in saved


def test_write_env_key_sets_environ(config_mod):
    config_mod.write_env_key("gsk_env_KEY")
    assert os.environ.get("GROQ_API_KEY") == "gsk_env_KEY"
    assert config_mod.get_groq_key() == "gsk_env_KEY"
    os.environ.pop("GROQ_API_KEY", None)


def test_load_reads_saved_file(config_mod):
    config_mod.set_value("OVERLAY_STYLE", "full")
    config_mod.load()
    assert config_mod.get("OVERLAY_STYLE") == "full"
