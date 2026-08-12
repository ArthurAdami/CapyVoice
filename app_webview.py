"""
app_webview.py — Janela principal do CapyVoice via PyWebView

Substitui windows/app_window.py (tkinter).
Interface pública compatível para que main.py não precise mudar.
"""

import json as _json
import os
import sys

if sys.platform == "darwin":
    from macos.app import activate_application

_UI_DIR   = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ui", "app")
_HTML_URL = "file:///" + _UI_DIR.replace("\\", "/") + "/index.html"


class CapyApp:
    """
    Wrapper fino sobre webview.Window.
    A janela PyWebView é criada por main.py e injetada via set_window().
    """

    def __init__(self) -> None:
        self._win = None   # webview.Window — injetado por main.py

    def set_window(self, win) -> None:
        self._win = win

    # ── Interface compatível com main.py ──────────────────────────────────────

    def go_main_from_thread(self) -> None:
        """Thread-safe: traz a janela para frente."""
        if self._win:
            try:
                self._win.show()
                if sys.platform == "darwin":
                    activate_application()
            except Exception:
                pass

    def show(self) -> None:
        if self._win:
            try:
                self._win.show()
                if sys.platform == "darwin":
                    activate_application()
            except Exception:
                pass

    def update_recording_state(self, state: str) -> None:
        """
        Atualiza o indicador de gravação no header HTML.
        state: 'recording' | 'transcribing' | 'idle'
        """
        if self._win:
            try:
                self._win.evaluate_js(f"updateRecordingState({_json.dumps(state)})")
            except Exception:
                pass

    def run(self) -> None:
        """Não faz nada — PyWebView.start() já está rodando em main.py."""
        pass


# Instância global — importada por main.py
app = CapyApp()
