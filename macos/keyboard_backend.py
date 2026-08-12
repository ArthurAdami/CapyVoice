"""Compatibilidade mínima com a API de ``keyboard`` usando pynput no macOS."""

from __future__ import annotations

import time

from pynput import keyboard as _pynput


_listeners = []
_controller = _pynput.Controller()
_HOTKEY_NAMES = {
    "ctrl": "<ctrl>",
    "control": "<ctrl>",
    "alt": "<alt>",
    "option": "<alt>",
    "shift": "<shift>",
    "cmd": "<cmd>",
    "command": "<cmd>",
    "space": "<space>",
    "enter": "<enter>",
    "tab": "<tab>",
}
_KEYS = {
    "ctrl": _pynput.Key.ctrl,
    "control": _pynput.Key.ctrl,
    "alt": _pynput.Key.alt,
    "option": _pynput.Key.alt,
    "shift": _pynput.Key.shift,
    "cmd": _pynput.Key.cmd,
    "command": _pynput.Key.cmd,
    "space": _pynput.Key.space,
    "enter": _pynput.Key.enter,
    "tab": _pynput.Key.tab,
}


def add_hotkey(combination: str, callback, suppress: bool = False):
    del suppress  # pynput não oferece supressão portátil no macOS.
    normalized = "+".join(
        _HOTKEY_NAMES.get(part.strip().lower(), part.strip().lower())
        for part in combination.split("+")
    )
    listener = _pynput.GlobalHotKeys({normalized: callback})
    listener.start()
    _listeners.append(listener)
    return listener


def send(combination: str) -> None:
    keys = [
        _KEYS.get(part.strip().lower(), part.strip())
        for part in combination.split("+")
    ]
    for key in keys:
        _controller.press(key)
    for key in reversed(keys):
        _controller.release(key)


def write(text: str, delay: float = 0.0) -> None:
    if not delay:
        _controller.type(text)
        return
    for character in text:
        _controller.type(character)
        time.sleep(delay)
