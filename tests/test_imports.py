"""Smoke test: todo módulo do CapyVoice deve importar sem erro."""
import importlib
import pytest

MODULES = [
    "config", "auth", "usage", "design", "icon",
    "audio", "transcriber", "transcriber_groq", "inserter",
    "overlay", "tray", "watchdog", "app_webview",
    "bridge",
    "templates", "enhance", "notes",
    "windows", "windows.toast", "windows.widgets",
    "main",
]


@pytest.mark.parametrize("modname", MODULES)
def test_module_imports(modname):
    mod = importlib.import_module(modname)
    assert mod is not None
