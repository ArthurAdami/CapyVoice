"""
tray.py — Ícone na bandeja do sistema (system tray)

Substitui keyboard.wait() do terminal por um app real que:
  - Aparece como ícone no canto direito da barra de tarefas
  - Muda de cor conforme o estado (idle / gravando / transcrevendo)
  - Menu de clique direito: Status, Hotkey, Separador, Sair
  - Duplo clique abre o menu
  - Nenhuma janela, nenhum terminal
"""

import threading
import pystray
from PIL import Image, ImageDraw

import config

# ─── Paleta de cores dos ícones (espelha design.py) ──────────────────────────

_FILL = {
    "idle":         (121, 143,  24, 255),
    "recording":    (207,  73,  59, 255),
    "transcribing": (121, 143,  24, 255),
    "command":      ( 88, 115,  15, 255),
}

_WHITE_210 = (255, 255, 255, 210)


# ─── Geração de ícone ─────────────────────────────────────────────────────────

def _make_icon(state: str = "idle") -> Image.Image:
    """
    Ícone 64×64: logo CapyVoice (círculo + anel + waveform).
    Design 1:1 com o site — cor do círculo muda por estado.
    4× supersampling para antialiasing.
    """
    SIZE  = 64
    SCALE = 4
    s     = SIZE * SCALE

    fill  = _FILL.get(state, _FILL["idle"])
    img  = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    inset  = int(s * 0.055)
    radius = int(s * 0.255)
    draw.rounded_rectangle(
        [inset, inset, s - inset - 1, s - inset - 1],
        radius=radius,
        fill=fill,
    )

    cx, cy = s // 2, s // 2

    # Waveform bars
    heights = [0.22, 0.42, 0.62, 0.42, 0.22]
    bar_w   = int(s * 0.070)
    bar_gap = int(s * 0.045)
    max_bh  = int(s * 0.48)
    total_w = 5 * bar_w + 4 * bar_gap
    bx0     = cx - total_w // 2

    for i, ratio in enumerate(heights):
        bh = max(SCALE * 2, int(max_bh * ratio))
        bx = bx0 + i * (bar_w + bar_gap)
        draw.rounded_rectangle(
            [bx, cy - bh // 2, bx + bar_w, cy + bh // 2],
            radius=bar_w // 2,
            fill=_WHITE_210,
        )

    return img.resize((SIZE, SIZE), Image.Resampling.LANCZOS)


# ─── Tray ─────────────────────────────────────────────────────────────────────

class TrayIcon:
    """
    Gerencia o ícone da bandeja.
    Roda em thread própria (pystray é bloqueante).
    """

    def __init__(self, hotkey_display: str, on_quit_callback):
        self._hotkey         = hotkey_display
        self._on_quit        = on_quit_callback
        self._icon: pystray.Icon | None = None
        self._state          = "idle"
        self._status_msg     = f"Pronto — {hotkey_display} para gravar"
        self._on_settings    = None   # injetado pelo main.py
        self._on_history     = None   # injetado pelo main.py
        self._on_open        = None   # injetado pelo main.py

    # ─── API pública ──────────────────────────────────────────────────────────

    def start(self) -> None:
        """Inicia o tray em background (não bloqueia). Tkinter fica na thread principal."""
        self._build_icon()
        self._icon.run_detached()

    def set_idle(self) -> None:
        self._update_state("idle", f"Pronto — {self._hotkey} para gravar")

    def set_recording(self) -> None:
        self._update_state("recording", "Gravando...")

    def set_transcribing(self) -> None:
        self._update_state("transcribing", "Transcrevendo...")

    def notify(self, title: str, message: str) -> None:
        """Exibe notificação nativa via pystray (balloon tip)."""
        if self._icon:
            try:
                self._icon.notify(message, title)
            except Exception:
                pass

    def stop(self) -> None:
        if self._icon:
            self._icon.stop()

    # ─── Internals ────────────────────────────────────────────────────────────

    def _build_icon(self) -> None:
        menu = pystray.Menu(
            pystray.MenuItem(
                "Abrir CapyVoice",
                lambda icon, item: self._on_open() if self._on_open else None,
                default=True,
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(lambda _: self._status_msg, None, enabled=False),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(
                "Configurações",
                lambda icon, item: self._on_settings() if self._on_settings else None,
            ),
            pystray.MenuItem(
                "Histórico",
                lambda icon, item: self._on_history() if self._on_history else None,
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Sair", self._quit),
        )

        self._icon = pystray.Icon(
            name  = "CapyVoice",
            icon  = _make_icon("idle"),
            title = "CapyVoice",
            menu  = menu,
        )

    def _update_state(self, state: str, msg: str) -> None:
        self._state      = state
        self._status_msg = msg
        if self._icon:
            self._icon.icon  = _make_icon(state)
            self._icon.title = f"CapyVoice — {msg}"

    def _quit(self, icon, item) -> None:
        icon.stop()
        if self._on_quit:
            self._on_quit()
