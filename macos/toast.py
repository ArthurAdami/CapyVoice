"""Notificações não bloqueantes do CapyVoice no macOS."""

from __future__ import annotations

import subprocess


def show(message: str) -> None:
    escaped = str(message).replace("\\", "\\\\").replace('"', '\\"')
    script = f'display notification "{escaped}" with title "CapyVoice"'
    try:
        subprocess.run(
            ["osascript", "-e", script],
            capture_output=True,
            timeout=3,
        )
    except Exception:
        pass
