"""Stub de pywebview para testes headless (sem WebView2/GUI)."""

windows = []


class _Events:
    def __init__(self):
        self.closing = _Signal()


class _Signal:
    def __init__(self):
        self._handlers = []

    def __iadd__(self, fn):
        self._handlers.append(fn)
        return self

    def fire(self, *a, **k):
        for h in self._handlers:
            h(*a, **k)


class Window:
    def __init__(self, title="", url="", **kwargs):
        self.title = title
        self.url = url
        self.width = kwargs.get("width", 480)
        self.height = kwargs.get("height", 540)
        self.x = kwargs.get("x", 0)
        self.y = kwargs.get("y", 0)
        self.events = _Events()
        self._shown = False

    def show(self):
        self._shown = True

    def hide(self):
        self._shown = False

    def minimize(self):
        pass

    def evaluate_js(self, code):
        return None


def create_window(title="", url="", **kwargs):
    w = Window(title=title, url=url, **kwargs)
    windows.append(w)
    return w


def start(func=None, debug=False, gui=None):
    if func:
        func()
