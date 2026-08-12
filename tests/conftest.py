"""
conftest.py — isolamento total para a suíte do CapyVoice (portátil).

- Redireciona o HOME para um diretório temporário (DATA_DIR isolado).
- Injeta stubs de hardware (sounddevice, keyboard, webview, pystray, faster_whisper).
- Usa um backend de keyring em memória (sem tocar o Windows Credential Manager real).
- Adiciona o código-fonte do CapyVoice (diretório-pai desta pasta) ao sys.path.

Rode com:  python -m pytest tests/ -q
"""
import os
import sys
import tempfile
import pathlib

# ── 1. HOME temporário (antes de qualquer import de config) ───────────────────
_TMP_HOME = tempfile.mkdtemp(prefix="capyvoice_test_home_")
for _var in ("USERPROFILE", "HOME"):
    os.environ[_var] = _TMP_HOME
os.environ["HOMEDRIVE"] = _TMP_HOME[:2] if len(_TMP_HOME) > 1 else "C:"
os.environ["HOMEPATH"] = _TMP_HOME[2:] if len(_TMP_HOME) > 2 else _TMP_HOME
os.environ.pop("GROQ_API_KEY", None)

# ── 2. sys.path: stubs primeiro, depois o código-fonte (diretório-pai) ────────
_HERE = pathlib.Path(__file__).resolve().parent          # .../CapyVoice/tests
_SRC = _HERE.parent                                       # .../CapyVoice
_STUBS = _HERE / "_stubs"

# CAPY_SRC deixa os testes acharem recursos (ex.: ui/app/index.html)
os.environ.setdefault("CAPY_SRC", str(_SRC))

sys.path.insert(0, str(_STUBS))
sys.path.insert(1, str(_SRC))

# ── 3. Keyring em memória (determinístico) ────────────────────────────────────
import keyring
import keyring.backend


class _MemoryKeyring(keyring.backend.KeyringBackend):
    priority = 100

    def __init__(self):
        super().__init__()
        self._store = {}

    def get_password(self, service, username):
        return self._store.get((service, username))

    def set_password(self, service, username, password):
        self._store[(service, username)] = password

    def delete_password(self, service, username):
        self._store.pop((service, username), None)


keyring.set_keyring(_MemoryKeyring())

# ── 4. Fixtures ───────────────────────────────────────────────────────────────
import pytest


@pytest.fixture(autouse=True)
def _isolate(tmp_path, monkeypatch):
    """Isola config, usage.db e keyring por teste."""
    import config as _config
    import usage as _usage

    data_dir = tmp_path / ".capyvoice"
    data_dir.mkdir(parents=True, exist_ok=True)

    monkeypatch.setattr(_config, "DATA_DIR", str(data_dir))
    monkeypatch.setattr(_config, "CONFIG_PATH", str(data_dir / "config.json"))
    _config._cfg = _config._DEFAULTS.copy()

    monkeypatch.setattr(_usage, "_DB_PATH", str(data_dir / "usage.db"))
    if _usage._conn is not None:
        try:
            _usage._conn.close()
        except Exception:
            pass
    monkeypatch.setattr(_usage, "_conn", None)

    kr = keyring.get_keyring()
    if isinstance(kr, _MemoryKeyring):
        kr._store.clear()

    yield

    if _usage._conn is not None:
        try:
            _usage._conn.close()
        except Exception:
            pass


@pytest.fixture
def config_mod():
    import config as _config
    return _config
