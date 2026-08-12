"""
config.py — Configuração do CapyVoice (produção)

Carrega de ~/.capyvoice/config.json ao importar.
Apenas configurações do core de transcrição — sem diarização, comandos ou clap.
"""

import json
import os

try:
    import keyring as _keyring
    _KEYRING_OK = True
except Exception:
    _KEYRING_OK = False

_KEYRING_SERVICE = "capyvoice"
_KEYRING_GROQ    = "groq_api_key"

# ── Caminhos ──────────────────────────────────────────────────────────────────

DATA_DIR    = os.path.join(os.path.expanduser("~"), ".capyvoice")
CONFIG_PATH = os.path.join(DATA_DIR, "config.json")

_APP_DIR  = os.path.dirname(os.path.abspath(__file__))
_ENV_PATH = os.path.join(_APP_DIR, ".env")

# ── Defaults ──────────────────────────────────────────────────────────────────

_DEFAULTS: dict = {
    # Modelo e hardware
    "MODEL_SIZE":         "base",
    "LANGUAGE":           "pt",
    "DEVICE":             "cpu",
    "COMPUTE_TYPE":       "int8",

    # Áudio
    "SAMPLE_RATE":        16000,
    "MIN_AUDIO_SECONDS":  0.4,
    "SILENCE_TIMEOUT":    2.0,
    "SILENCE_THRESHOLD":  0.01,

    # Hotkeys
    "RECORD_COMBOS": [["ctrl", "space"]],

    # API Groq
    "GROQ_API_KEY":       "",
    "TRANSCRIBER":        "auto",  # "auto" | "groq" | "local"

    # Experiência
    "THEME":              "light",
    "OVERLAY_STYLE":      "mini",
    "TOAST_ENABLED":      True,
    "welcomed":           True,

    # Inicialização
    "AUTOSTART_ENABLED":  True,   # abre o app junto com o Windows/macOS (bandeja)

    # Modo reunião (transcrição de calls — Zoom/Meet/Teams)
    "MEETING_ENABLED":       False,  # desligado por padrão (privacidade)
    "MEETING_CONSENT_SHOWN": False,  # onboarding de consentimento já visto?
    "MEETING_INCLUDE_MIC":   True,   # capturar também o seu microfone

    # Estado da janela
    "WINDOW_W":          980,
    "WINDOW_H":          700,
    "WINDOW_X":          None,
    "WINDOW_Y":          None,
    "WINDOW_MAXIMIZED":  False,
}

_cfg: dict = {}


# ── Persistência ──────────────────────────────────────────────────────────────

def load() -> None:
    global _cfg
    _cfg = _DEFAULTS.copy()
    os.makedirs(DATA_DIR, exist_ok=True)
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                saved = json.load(f)
            changed = False
            # Migra chave Groq do JSON antigo para o keyring (roda uma vez).
            if _KEYRING_OK and saved.get("GROQ_API_KEY"):
                try:
                    _keyring.set_password(_KEYRING_SERVICE, _KEYRING_GROQ, saved.pop("GROQ_API_KEY"))
                    changed = True
                except Exception:
                    pass
            if changed:
                with open(CONFIG_PATH, "w", encoding="utf-8") as f:
                    json.dump(saved, f, indent=2, ensure_ascii=False)
            _cfg.update(saved)
        except Exception:
            pass


def save() -> None:
    os.makedirs(DATA_DIR, exist_ok=True)
    # Se keyring disponível, nunca persiste GROQ_API_KEY no JSON (fica só no keychain).
    # Se não disponível, persiste no JSON com chmod 600 como fallback.
    to_save = {k: v for k, v in _cfg.items() if k != "GROQ_API_KEY" or not _KEYRING_OK}
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(to_save, f, indent=2, ensure_ascii=False)
    try:
        os.chmod(CONFIG_PATH, 0o600)
    except Exception:
        pass


def get(key: str):
    return _cfg.get(key, _DEFAULTS.get(key))


def get_groq_key() -> str:
    if _KEYRING_OK:
        try:
            key = _keyring.get_password(_KEYRING_SERVICE, _KEYRING_GROQ)
            if key:
                return key
        except Exception:
            pass
    return _cfg.get("GROQ_API_KEY", os.environ.get("GROQ_API_KEY", ""))


def set_groq_key(key: str) -> None:
    if _KEYRING_OK:
        try:
            _keyring.set_password(_KEYRING_SERVICE, _KEYRING_GROQ, key)
            _cfg.pop("GROQ_API_KEY", None)
            save()
            return
        except Exception:
            pass
    _cfg["GROQ_API_KEY"] = key
    save()


def set_value(key: str, value) -> None:
    _cfg[key] = value
    save()


def write_env_key(key: str) -> None:
    set_groq_key(key)
    os.environ["GROQ_API_KEY"] = key


# ── Carrega ao importar ───────────────────────────────────────────────────────

load()

# ── Constantes uppercase ──────────────────────────────────────────────────────

MODEL_SIZE        = _cfg["MODEL_SIZE"]
LANGUAGE          = _cfg["LANGUAGE"]
DEVICE            = _cfg["DEVICE"]
COMPUTE_TYPE      = _cfg["COMPUTE_TYPE"]
SAMPLE_RATE       = _cfg["SAMPLE_RATE"]
RECORD_COMBOS     = _cfg["RECORD_COMBOS"]
MIN_AUDIO_SECONDS = _cfg["MIN_AUDIO_SECONDS"]
SILENCE_TIMEOUT   = _cfg["SILENCE_TIMEOUT"]
SILENCE_THRESHOLD = _cfg["SILENCE_THRESHOLD"]
APP_VERSION       = "1.0.0"
