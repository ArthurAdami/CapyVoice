"""Testes das regras que mantem uma unica identidade no Dock do macOS."""

import plistlib

from macos import app


def test_current_bundle_path_extracts_host_app():
    executable = "/Applications/CapyVoice.app/Contents/MacOS/CapyVoice"
    assert app.current_bundle_path(executable) == "/Applications/CapyVoice.app"


def test_current_bundle_path_rejects_python_source_process():
    assert app.current_bundle_path("/usr/local/bin/python3") is None


def test_launch_agent_reopens_the_same_bundle_in_background():
    payload = app.launch_agent_payload("/Applications/CapyVoice.app")

    assert payload["Label"] == app.BUNDLE_IDENTIFIER
    assert payload["ProgramArguments"] == [
        "/usr/bin/open",
        "-a",
        "/Applications/CapyVoice.app",
        "--args",
        "--background",
    ]
    assert payload["RunAtLoad"] is True
    assert payload["KeepAlive"] is False


def test_register_login_item_is_disabled_off_macos():
    assert app.register_login_item() is False


def test_register_login_item_writes_bundle_only(monkeypatch, tmp_path):
    executable = "/Applications/CapyVoice.app/Contents/MacOS/CapyVoice"
    monkeypatch.setattr(app.sys, "platform", "darwin")
    monkeypatch.setattr(app.sys, "frozen", True, raising=False)
    monkeypatch.setattr(app.sys, "executable", executable)
    monkeypatch.setattr(app.os.path, "expanduser", lambda _: str(tmp_path))

    assert app.register_login_item() is True

    plist_path = tmp_path / f"{app.BUNDLE_IDENTIFIER}.plist"
    with plist_path.open("rb") as stream:
        payload = plistlib.load(stream)
    assert payload == app.launch_agent_payload("/Applications/CapyVoice.app")
