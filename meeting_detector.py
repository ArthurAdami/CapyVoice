"""
meeting_detector.py — Detecta reuniões ativas.

  • Zoom / Teams: por processo (psutil) — sinal forte.
  • Google Meet (no navegador): por título de janela em call ("Meet - <código>")
    via ctypes/EnumWindows — sem dependência extra.

Chama on_start(app) quando uma reunião aparece e on_stop(app) quando some.
Como a detecção só dispara um convite ("posso anotar?"), um eventual falso
positivo apenas mostra um botão que o usuário ignora — nada é gravado sem aceite.
"""

import ctypes
import sys
import threading
import time

try:
    import psutil
except Exception:  # pragma: no cover
    psutil = None

_PROC_APPS = {
    "zoom.exe":    "Zoom",
    "teams.exe":   "Microsoft Teams",
    "ms-teams.exe": "Microsoft Teams",
    "msteams.exe": "Microsoft Teams",
}

# Padrões conservadores (aparecem quando você está DENTRO da call).
_TITLE_HINTS = (
    ("zoom meeting", "Zoom"),
    ("meet - ",      "Google Meet"),
)


def _detect_by_process():
    if psutil is None:
        return None
    try:
        for p in psutil.process_iter(["name"]):
            name = (p.info.get("name") or "").lower()
            if name in _PROC_APPS:
                return _PROC_APPS[name]
    except Exception:
        pass
    return None


def _detect_by_title():
    if sys.platform != "win32":
        return None
    result = {"app": None}
    try:
        user32 = ctypes.windll.user32
        EnumProc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

        def cb(hwnd, lparam):
            if not user32.IsWindowVisible(hwnd):
                return True
            length = user32.GetWindowTextLengthW(hwnd)
            if length == 0:
                return True
            buf = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buf, length + 1)
            title = buf.value.lower()
            for hint, app in _TITLE_HINTS:
                if hint in title:
                    result["app"] = app
                    return False
            return True

        user32.EnumWindows(EnumProc(cb), 0)
    except Exception:
        pass
    return result["app"]


class MeetingDetector:
    """
    Detecta início/fim de reuniões com CARÊNCIA na saída.

    A detecção do Google Meet depende do título da janela ativa do navegador
    ("Meet - …"). Trocar de aba muda o título e, sem carência, isso seria lido
    como "a reunião acabou" — parando a gravação nos primeiros minutos. Por isso
    só chamamos ``on_stop`` depois que a reunião fica AUSENTE de forma sustentada
    (``absence_grace_s``); qualquer reaparecimento dentro desse tempo zera o
    contador e a gravação continua. Zoom/Teams são detectados por processo
    (sinal forte) e nem chegam a piscar.
    """

    def __init__(self, on_start, on_stop, poll: float = 4.0,
                 absence_grace_s: float = 40.0):
        self._on_start = on_start
        self._on_stop = on_stop
        self._poll = poll
        self._absence_grace = absence_grace_s
        self._running = False
        self._thread = None
        self._active_app = None
        self._absent_for = 0.0

    def start(self) -> None:
        self._running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def _loop(self) -> None:
        while self._running:
            app = _detect_by_process() or _detect_by_title()
            if app:
                if not self._active_app:
                    self._active_app = app
                    self._absent_for = 0.0
                    try:
                        self._on_start(app)
                    except Exception:
                        pass
                else:
                    # Continua/reapareceu (ex.: voltou para a aba do Meet): zera
                    # a carência — a reunião segue ativa.
                    self._absent_for = 0.0
            elif self._active_app:
                # Detecção sumiu. NÃO encerra na hora: pode ser só troca de aba.
                # Só encerra após ausência sustentada além da carência.
                self._absent_for += self._poll
                if self._absent_for >= self._absence_grace:
                    prev = self._active_app
                    self._active_app = None
                    self._absent_for = 0.0
                    try:
                        self._on_stop(prev)
                    except Exception:
                        pass
            time.sleep(self._poll)

    def stop(self) -> None:
        self._running = False
