"""Stub de pystray para testes headless (sem system tray)."""


class MenuItem:
    SEPARATOR = object()

    def __init__(self, text, action, default=False, enabled=True, **k):
        self.text = text
        self.action = action
        self.default = default
        self.enabled = enabled


class Menu:
    SEPARATOR = object()

    def __init__(self, *items):
        self.items = items


class Icon:
    def __init__(self, name="", icon=None, title="", menu=None):
        self.name = name
        self.icon = icon
        self.title = title
        self.menu = menu
        self._running = False

    def run(self):
        self._running = True

    def run_detached(self):
        self._running = True

    def stop(self):
        self._running = False

    def notify(self, message, title=None):
        pass
