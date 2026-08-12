"""Stub de keyboard para testes headless (sem hooks de teclado)."""

_hotkeys = {}
_written = []
_sent = []


def add_hotkey(combo, callback, suppress=False, **k):
    _hotkeys[combo] = callback
    return combo


def remove_hotkey(combo):
    _hotkeys.pop(combo, None)


def write(text, delay=0):
    _written.append(text)


def send(combo):
    _sent.append(combo)


def wait(*a, **k):
    pass


# Helper de teste
def _trigger(combo):
    if combo in _hotkeys:
        _hotkeys[combo]()
