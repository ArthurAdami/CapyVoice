"""Testes de inserter.py, design.py e icon.py."""
import os

import inserter as inserter_mod
import design
import icon
import tray


# ── inserter ──────────────────────────────────────────────────────────────────

def test_gui_app_uses_keyboard_write(monkeypatch):
    import keyboard  # stub
    keyboard._written.clear()
    monkeypatch.setattr(inserter_mod, "_hwnd_exe", lambda hwnd: "notepad.exe")
    monkeypatch.setattr(inserter_mod._u32, "GetForegroundWindow", lambda: 12345)
    ins = inserter_mod.TextInserter()
    ins.insert("olá mundo")
    assert "olá mundo" in keyboard._written


def test_terminal_uses_clipboard(monkeypatch):
    import keyboard  # stub
    keyboard._sent.clear()
    monkeypatch.setattr(inserter_mod, "_hwnd_exe", lambda hwnd: "cmd.exe")
    monkeypatch.setattr(inserter_mod._u32, "GetForegroundWindow", lambda: 999)
    monkeypatch.setattr(inserter_mod, "_clipboard_write", lambda text: True)
    ins = inserter_mod.TextInserter()
    ins.insert("comando")
    assert "ctrl+v" in keyboard._sent


def test_windows_terminal_uses_ctrl_shift_v(monkeypatch):
    import keyboard  # stub
    keyboard._sent.clear()
    monkeypatch.setattr(inserter_mod, "_hwnd_exe", lambda hwnd: "windowsterminal.exe")
    monkeypatch.setattr(inserter_mod._u32, "GetForegroundWindow", lambda: 1)
    monkeypatch.setattr(inserter_mod, "_clipboard_write", lambda text: True)
    ins = inserter_mod.TextInserter()
    ins.insert("x")
    assert "ctrl+shift+v" in keyboard._sent


def test_insert_empty_noop(monkeypatch):
    import keyboard
    keyboard._written.clear()
    ins = inserter_mod.TextInserter()
    ins.insert("")
    assert keyboard._written == []


# ── design ────────────────────────────────────────────────────────────────────

def test_design_init_light():
    design.init("light")
    assert design.is_dark() is False
    assert design.get("accent") == design.LIGHT["accent"]


def test_design_init_dark():
    design.init("dark")
    assert design.is_dark() is True
    assert design.get("bg") == design.DARK["bg"]


def test_design_invalid_token():
    design.init("light")
    assert design.get("nao_existe") == "#ff00ff"


# ── icon ──────────────────────────────────────────────────────────────────────

def test_icon_ensure_creates_file(monkeypatch, tmp_path):
    path = str(tmp_path / "icon.ico")
    monkeypatch.setattr(icon, "PATH", path)
    result = icon.ensure()
    assert result == path
    assert os.path.exists(path)
    assert os.path.getsize(path) > 0


def test_tray_make_icon():
    for state in ("idle", "recording", "transcribing", "command"):
        img = tray._make_icon(state)
        assert img.size == (64, 64)
