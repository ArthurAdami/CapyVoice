"""
overlay.py — Popup flutuante do CapyVoice (produção)

Dois modos:
  mini — pílula escura com waveform centrado        (230×52 px)
  full — card com brand + divider + bars + status   (280×90 px)

Estados: recording | transcribing | hidden
Thread-safe via queue.Queue + polling (after 40 ms).
"""

import ctypes
import os
import queue
import random
import sys
import threading
from typing import Callable, Optional
import tkinter as tk

import config
import design


# ── Win32 ──────────────────────────────────────────────────────────────────────

GWL_EXSTYLE      = -20
WS_EX_NOACTIVATE = 0x08000000
WS_EX_TOOLWINDOW = 0x00000080
HWND_TOPMOST     = -1
SWP_NOMOVE       = 0x0002
SWP_NOSIZE       = 0x0001
SWP_NOACTIVATE   = 0x0010

_TRANSPARENT = "#F0E68C"

# ── Dimensões ─────────────────────────────────────────────────────────────────
# Dois estilos, ambos em formato de pílula:
#   full ("Completo") → bolinha + barras + rótulo ("Gravando"/"Transcrevendo")
#   mini              → só bolinha + barras, sem texto, menor
_DIMS = {
    "mini": (108, 40),
    "full": (230, 52),
}

_PILL_BG     = "#1a1612"
_PILL_BORDER = "#2e2a24"

# ── Layout das pílulas ──────────────────────────────────────────────────────────

N_FULL_BARS   = 14    # Completo (com rótulo)
N_MINI_BARS   = 12    # Mini (sem rótulo)
_DOT_CX_FULL  = 20
_DOT_CX_MINI  = 16
_BARS_X0_FULL = 34
_BARS_X0_MINI = 28

BAR_W       = 3
BAR_G       = 2
BAR_MAX     = 22
BAR_MIN     = 2
LERP        = 0.32


# ── Helpers ────────────────────────────────────────────────────────────────────

def _rounded_bg(cv: tk.Canvas, color: str, w: int, h: int,
                r: int = 14, border: str = "") -> None:
    r = min(r, w // 2, h // 2)
    cv.create_rectangle(r, 0, w - r, h, fill=color, outline="")
    cv.create_rectangle(0, r, w, h - r, fill=color, outline="")
    for ax, ay, start in [
        (0,         0,         90),
        (w - 2*r,   0,          0),
        (w - 2*r,   h - 2*r,  270),
        (0,         h - 2*r,  180),
    ]:
        cv.create_arc(ax, ay, ax + 2*r, ay + 2*r,
                      start=start, extent=90,
                      fill=color, outline=color, style="pieslice")
    if border:
        cv.create_line(r, 0, w - r, 0, fill=border)
        cv.create_line(w - 1, r, w - 1, h - r, fill=border)
        cv.create_line(w - r, h - 1, r, h - 1, fill=border)
        cv.create_line(0, h - r, 0, r, fill=border)
        for ax, ay, start in [
            (0, 0, 90), (w - 2*r, 0, 0),
            (w - 2*r, h - 2*r, 270), (0, h - 2*r, 180),
        ]:
            cv.create_arc(ax, ay, ax + 2*r, ay + 2*r,
                          start=start, extent=90,
                          fill="", outline=border, style="arc")


class Overlay:
    def __init__(self) -> None:
        design.init(config.get("THEME"))
        self._style      = config.get("OVERLAY_STYLE") or "mini"
        # Tk precisa ocupar a main thread no Cocoa, que já pertence ao PyWebView.
        # O estado continua disponível pelo ícone/menu e pelas notificações nativas.
        # macOS não usa o overlay Tk. No Windows a thread roda sempre (mesmo
        # com estilo "none"), para permitir trocar de estilo ao vivo.
        self._disabled   = sys.platform == "darwin"
        self._w, self._h = _DIMS.get(self._style, _DIMS["mini"])
        self._queue      = queue.Queue()
        self._ready      = threading.Event()
        self._root: Optional[tk.Tk] = None
        self._canvas: Optional[tk.Canvas] = None
        self._anim_id    = None
        self._state      = "hidden"
        self._h_arr      = [BAR_MIN] * N_FULL_BARS
        self._tgt_arr    = [BAR_MIN] * N_FULL_BARS
        self._bar_ids    = []
        self._bars_x0    = _BARS_X0_FULL
        self._dot_id     = None
        self._lbl_id     = None
        self._status_dot = None
        # Fonte de níveis do espectro (callable(n)->list[float]|None). Quando
        # presente e no estado "recording", as barras seguem a voz real.
        self._level_provider: Optional[Callable[[int], Optional[list]]] = None
        # Janelas do modo reunião (convite + indicador no topo).
        self._meeting_prompt_win = None
        self._meeting_indicator_win = None
        self._prompt_after = None
        self._ind_anim = None
        self._ind_cv = None
        self._ind_bar_ids: list = []
        self._ind_h: list = []
        self._ind_t: list = []
        if self._disabled:
            self._ready.set()
            return
        threading.Thread(target=self._run, daemon=True).start()
        self._ready.wait(timeout=8.0)

    # ── Thread do overlay ─────────────────────────────────────────────────────

    def _run(self) -> None:
        root = tk.Tk()
        self._root = root
        root.overrideredirect(True)
        root.wm_attributes("-topmost", True)
        root.wm_attributes("-transparentcolor", _TRANSPARENT)
        root.geometry(f"{self._w}x{self._h}")
        root.configure(bg=_TRANSPARENT)
        root.withdraw()

        cv = tk.Canvas(root, width=self._w, height=self._h,
                       bg=_TRANSPARENT, highlightthickness=0)
        cv.pack(fill="both", expand=True)
        self._canvas = cv

        # "full" = Completo (com rótulo); "mini" = só bolinha + barras.
        # "none": monta um mini de base (nunca exibido) para poder trocar ao vivo.
        build_full = self._style == "full"
        self._init_pill(cv, with_label=build_full)

        n = len(self._bar_ids)
        self._h_arr   = [BAR_MIN] * n
        self._tgt_arr = [BAR_MIN] * n

        root.after(150, self._apply_win32)
        root.after(40,  self._poll)
        self._ready.set()
        root.mainloop()

    # ── Canvas setup ──────────────────────────────────────────────────────────

    def _init_pill(self, cv: tk.Canvas, with_label: bool) -> None:
        """
        Desenha a pílula: bolinha de status + barras (espectro da voz).
        Com `with_label` ("Completo"), adiciona o texto Gravando/Transcrevendo.
        Sem ele ("Mini"), fica só bolinha + barras, num pop-up menor.
        """
        bg     = design.get("surface")
        border = design.get("border")
        text   = design.get("line_strong2")
        rec    = design.get("accent_rec")

        _rounded_bg(cv, bg, self._w, self._h, r=self._h // 2, border=border)

        cy     = self._h // 2
        dot_cx = _DOT_CX_FULL if with_label else _DOT_CX_MINI
        self._status_dot = cv.create_oval(
            dot_cx - 5, cy - 5, dot_cx + 5, cy + 5,
            fill=rec, outline="",
        )

        n            = N_FULL_BARS if with_label else N_MINI_BARS
        x0           = _BARS_X0_FULL if with_label else _BARS_X0_MINI
        self._bars_x0 = x0

        self._bar_ids = []
        for i in range(n):
            x   = x0 + i * (BAR_W + BAR_G)
            bid = cv.create_rectangle(x, cy - 1, x + BAR_W, cy + 1,
                                      fill=rec, outline="")
            self._bar_ids.append(bid)

        if with_label:
            total = n * BAR_W + (n - 1) * BAR_G
            self._lbl_id = cv.create_text(
                x0 + total + 10, cy,
                text="Gravando", anchor="w",
                fill=text, font=("Segoe UI", 10, "bold"),
            )
        else:
            self._lbl_id = None

    # ── Win32 ─────────────────────────────────────────────────────────────────

    def _apply_win32(self) -> None:
        try:
            hwnd   = self._root.winfo_id()
            parent = ctypes.windll.user32.GetParent(hwnd)
            target = parent if parent else hwnd
            ctypes.windll.user32.SetWindowPos(
                target, HWND_TOPMOST, 0, 0, 0, 0,
                SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE,
            )
            ex = ctypes.windll.user32.GetWindowLongW(target, GWL_EXSTYLE)
            ctypes.windll.user32.SetWindowLongW(
                target, GWL_EXSTYLE,
                ex | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW,
            )
        except Exception:
            pass

    # ── Polling thread-safe ───────────────────────────────────────────────────

    def _poll(self) -> None:
        while not self._queue.empty():
            try:
                cmd, arg = self._queue.get_nowait()
                if cmd == "show_recording":
                    self._do_show("recording")
                elif cmd == "show_transcribing":
                    self._do_show("transcribing")
                elif cmd == "hide":
                    self._do_hide()
                elif cmd == "set_style":
                    self._do_set_style(arg)
                elif cmd == "meeting_prompt":
                    self._do_meeting_prompt(*arg)
                elif cmd == "meeting_prompt_hide":
                    self._destroy_prompt()
                elif cmd == "meeting_indicator_show":
                    self._do_meeting_indicator_show(arg)
                elif cmd == "meeting_finalizing":
                    self._do_meeting_finalizing()
                elif cmd == "meeting_indicator_hide":
                    self._destroy_indicator()
            except queue.Empty:
                break
        if self._root:
            self._root.after(40, self._poll)

    # ── Lógica interna ────────────────────────────────────────────────────────

    def _do_show(self, state: str) -> None:
        self._state = state
        cv  = self._canvas
        acc = design.get("accent_rec") if state == "recording" else design.get("accent_trs")
        txt = "Gravando" if state == "recording" else "Transcrevendo"

        if self._dot_id:
            cv.itemconfig(self._dot_id, fill=acc)
        if self._status_dot:
            cv.itemconfig(self._status_dot, fill=acc)
        if self._lbl_id:
            cv.itemconfig(self._lbl_id, text=txt)
        for bid in self._bar_ids:
            cv.itemconfig(bid, fill=acc)

        if self._anim_id:
            self._root.after_cancel(self._anim_id)
        n = len(self._bar_ids)
        self._h_arr   = [BAR_MIN] * n
        self._tgt_arr = [BAR_MIN] * n
        self._animate()

        if os.name == "nt":
            sw = ctypes.windll.user32.GetSystemMetrics(0)
            sh = ctypes.windll.user32.GetSystemMetrics(1)
        else:
            sw = self._root.winfo_screenwidth()
            sh = self._root.winfo_screenheight()
        x  = (sw - self._w) // 2
        y  = sh - self._h - 84
        self._root.geometry(f"{self._w}x{self._h}+{x}+{y}")
        self._root.deiconify()
        self._root.lift()
        self._root.after(20, self._apply_win32)

    def _do_hide(self) -> None:
        if self._anim_id:
            self._root.after_cancel(self._anim_id)
            self._anim_id = None
        self._state = "hidden"
        self._root.withdraw()

    def _do_set_style(self, style: str) -> None:
        """Reconstrói o canvas para o novo estilo (ou tema), ao vivo."""
        if self._anim_id:
            try:
                self._root.after_cancel(self._anim_id)
            except Exception:
                pass
            self._anim_id = None

        self._style = style
        self._w, self._h = _DIMS.get(style, _DIMS["mini"])

        cv = self._canvas
        cv.delete("all")
        self._dot_id = None
        self._status_dot = None
        self._lbl_id = None
        self._bar_ids = []
        # "none" monta um mini de base que nunca é exibido.
        self._init_pill(cv, with_label=(style == "full"))
        cv.config(width=self._w, height=self._h)

        n = len(self._bar_ids)
        self._h_arr   = [BAR_MIN] * n
        self._tgt_arr = [BAR_MIN] * n

        # A troca ocorre com o app ocioso: esconde; a próxima captura já usa o novo estilo.
        self._state = "hidden"
        try:
            self._root.geometry(f"{self._w}x{self._h}")
            self._root.withdraw()
        except Exception:
            pass

    def _animate(self) -> None:
        cv  = self._canvas
        n   = len(self._bar_ids)
        amp = BAR_MAX if self._state == "recording" else int(BAR_MAX * 0.60)
        nH  = (n - 1) / 2

        # No estado "recording", as barras seguem o espectro real da voz.
        # Sem provider (ou transcrevendo), volta à animação aleatória.
        levels = None
        if self._state == "recording" and self._level_provider is not None:
            try:
                levels = self._level_provider(n)
            except Exception:
                levels = None

        for i in range(n):
            self._h_arr[i] += (self._tgt_arr[i] - self._h_arr[i]) * LERP
            if levels is not None:
                self._tgt_arr[i] = BAR_MIN + levels[i] * max(0, amp - BAR_MIN)
            elif random.random() < 0.38:
                bias             = 1.0 - abs(i - nH) / max(nH, 1) * 0.35
                self._tgt_arr[i] = BAR_MIN + random.random() * max(0, amp * bias - BAR_MIN)

            bh  = max(BAR_MIN, int(self._h_arr[i]))
            bid = self._bar_ids[i]

            # Ambos os estilos são pílula: barras centradas na vertical.
            x0 = self._bars_x0 + i * (BAR_W + BAR_G)
            cy = self._h // 2
            cv.coords(bid, x0, cy - bh // 2, x0 + BAR_W, cy + bh // 2)

        self._anim_id = self._root.after(16, self._animate)

    # ── Modo reunião: convite + indicador (rodam no thread do Tk) ─────────────

    def _make_pill_toplevel(self, w: int, h: int):
        """Cria um Toplevel em formato de pílula (cantos transparentes) + canvas."""
        sur    = design.get("surface")
        border = design.get("border")
        top = tk.Toplevel(self._root)
        top.overrideredirect(True)
        top.wm_attributes("-topmost", True)
        top.wm_attributes("-transparentcolor", _TRANSPARENT)
        top.configure(bg=_TRANSPARENT)
        cv = tk.Canvas(top, width=w, height=h, bg=_TRANSPARENT, highlightthickness=0)
        cv.pack()
        _rounded_bg(cv, sur, w, h, r=h // 2, border=border)
        return top, cv

    def _do_meeting_prompt(self, app_name: str, on_accept) -> None:
        self._destroy_prompt()
        sur   = design.get("surface")
        text  = design.get("line_strong")
        muted = design.get("line_muted")
        acc   = design.get("accent_trs")

        W, H = 320, 56
        top, cv = self._make_pill_toplevel(W, H)

        cy = H // 2 - 4
        cv.create_text(20, cy, text="Anotar esta reunião?", anchor="w",
                       fill=text, font=("Segoe UI", 10, "bold"))

        btns = tk.Frame(top, bg=sur)
        tk.Button(btns, text="✓ Anotar", bg=acc, fg="#ffffff", relief="flat", bd=0,
                  activebackground=acc, activeforeground="#ffffff",
                  font=("Segoe UI", 9, "bold"), cursor="hand2",
                  command=lambda: self._accept_prompt(on_accept)).pack(
                      side="left", padx=(0, 5), ipadx=6, ipady=1)
        tk.Button(btns, text="✕", bg=sur, fg=muted, relief="flat", bd=0,
                  activebackground=sur, activeforeground=text,
                  font=("Segoe UI", 10), cursor="hand2",
                  command=self._destroy_prompt).pack(side="left", ipadx=2)
        cv.create_window(W - 12, cy, anchor="e", window=btns)

        # Barra de countdown embaixo: encolhe até sumir em ~8s (recusa por omissão).
        bx0, bx1, by = 20, W - 20, H - 10
        bar = cv.create_rectangle(bx0, by, bx1, by + 3, fill=acc, outline="")

        top.update_idletasks()
        sw = self._root.winfo_screenwidth()
        sh = self._root.winfo_screenheight()
        top.geometry(f"{W}x{H}+{(sw - W) // 2}+{sh - H - 90}")
        self._meeting_prompt_win = top

        DURATION, STEP = 8000, 40
        state = {"elapsed": 0}

        def _tick():
            state["elapsed"] += STEP
            frac = max(0.0, 1.0 - state["elapsed"] / DURATION)
            try:
                cv.coords(bar, bx0, by, bx0 + (bx1 - bx0) * frac, by + 3)
            except Exception:
                return
            if state["elapsed"] >= DURATION:
                self._destroy_prompt()
            else:
                self._prompt_after = self._root.after(STEP, _tick)

        self._prompt_after = self._root.after(STEP, _tick)

    def _accept_prompt(self, on_accept) -> None:
        self._destroy_prompt()
        threading.Thread(target=on_accept, daemon=True).start()

    def _destroy_prompt(self) -> None:
        if self._prompt_after:
            try:
                self._root.after_cancel(self._prompt_after)
            except Exception:
                pass
            self._prompt_after = None
        if self._meeting_prompt_win:
            try:
                self._meeting_prompt_win.destroy()
            except Exception:
                pass
            self._meeting_prompt_win = None

    def _do_meeting_indicator_show(self, on_stop) -> None:
        """Indicador de reunião: a MESMA pílula mini, no topo, discreta."""
        self._destroy_indicator()
        acc = design.get("accent_trs")

        W, H = _DIMS["mini"]
        top, cv = self._make_pill_toplevel(W, H)
        cy = H // 2

        cv.create_oval(_DOT_CX_MINI - 5, cy - 5, _DOT_CX_MINI + 5, cy + 5,
                       fill=acc, outline="")
        self._ind_bar_ids = []
        for i in range(N_MINI_BARS):
            x = _BARS_X0_MINI + i * (BAR_W + BAR_G)
            self._ind_bar_ids.append(
                cv.create_rectangle(x, cy - 1, x + BAR_W, cy + 1, fill=acc, outline=""))
        self._ind_cv = cv
        self._ind_h = [BAR_MIN] * N_MINI_BARS
        self._ind_t = [BAR_MIN] * N_MINI_BARS

        # Clique na pílula para parar (afordância limpa, sem botão visível).
        if on_stop:
            cv.configure(cursor="hand2")
            cv.bind("<Button-1>", lambda e: self._stop_indicator(on_stop))

        sw = self._root.winfo_screenwidth()
        top.geometry(f"{W}x{H}+{(sw - W) // 2}+18")
        self._meeting_indicator_win = top
        self._animate_indicator()

    def _animate_indicator(self) -> None:
        if not self._meeting_indicator_win or not self._ind_cv:
            return
        cv = self._ind_cv
        cy = _DIMS["mini"][1] // 2
        amp = int(BAR_MAX * 0.55)
        for i in range(len(self._ind_bar_ids)):
            self._ind_h[i] += (self._ind_t[i] - self._ind_h[i]) * LERP
            if random.random() < 0.34:
                self._ind_t[i] = BAR_MIN + random.random() * max(0, amp - BAR_MIN)
            bh = max(BAR_MIN, int(self._ind_h[i]))
            x0 = _BARS_X0_MINI + i * (BAR_W + BAR_G)
            try:
                cv.coords(self._ind_bar_ids[i], x0, cy - bh // 2, x0 + BAR_W, cy + bh // 2)
            except Exception:
                return
        self._ind_anim = self._root.after(60, self._animate_indicator)

    def _do_meeting_finalizing(self) -> None:
        """Pílula 'Finalizando transcrição…' no topo (sem parar)."""
        self._destroy_indicator()
        text = design.get("line_strong")
        acc  = design.get("accent_trs")

        W, H = 210, 40
        top, cv = self._make_pill_toplevel(W, H)
        cy = H // 2
        cv.create_oval(16 - 4, cy - 4, 16 + 4, cy + 4, fill=acc, outline="")
        cv.create_text(30, cy, text="Finalizando transcrição…", anchor="w",
                       fill=text, font=("Segoe UI", 9, "bold"))

        sw = self._root.winfo_screenwidth()
        top.geometry(f"{W}x{H}+{(sw - W) // 2}+18")
        self._meeting_indicator_win = top

    def _stop_indicator(self, on_stop) -> None:
        self._destroy_indicator()
        if on_stop:
            threading.Thread(target=on_stop, daemon=True).start()

    def _destroy_indicator(self) -> None:
        if self._ind_anim:
            try:
                self._root.after_cancel(self._ind_anim)
            except Exception:
                pass
            self._ind_anim = None
        self._ind_cv = None
        self._ind_bar_ids = []
        if self._meeting_indicator_win:
            try:
                self._meeting_indicator_win.destroy()
            except Exception:
                pass
            self._meeting_indicator_win = None

    # ── API pública (thread-safe) ─────────────────────────────────────────────

    def show_meeting_prompt(self, app_name: str, on_accept) -> None:
        if self._disabled:
            return
        self._queue.put(("meeting_prompt", (app_name, on_accept)))

    def hide_meeting_prompt(self) -> None:
        if self._disabled:
            return
        self._queue.put(("meeting_prompt_hide", None))

    def show_meeting_indicator(self, on_stop) -> None:
        if self._disabled:
            return
        self._queue.put(("meeting_indicator_show", on_stop))

    def show_meeting_finalizing(self) -> None:
        if self._disabled:
            return
        self._queue.put(("meeting_finalizing", None))

    def hide_meeting_indicator(self) -> None:
        if self._disabled:
            return
        self._queue.put(("meeting_indicator_hide", None))

    def set_level_provider(self, fn: Optional[Callable[[int], Optional[list]]]) -> None:
        """Define a fonte dos níveis do espectro (ex.: recorder.get_levels)."""
        self._level_provider = fn

    def set_style(self, style: str) -> None:
        """Troca o estilo do pop-up ao vivo (mini / full / none), sem reiniciar."""
        if self._disabled:
            return
        self._queue.put(("set_style", style))

    def refresh(self) -> None:
        """Reconstrói o canvas com as cores atuais (ex.: após trocar o tema)."""
        if self._disabled:
            return
        self._queue.put(("set_style", self._style))

    def show_recording(self) -> None:
        if self._disabled or self._style == "none":
            return
        self._queue.put(("show_recording", ""))

    def show_transcribing(self) -> None:
        if self._disabled or self._style == "none":
            return
        self._queue.put(("show_transcribing", ""))

    def hide(self) -> None:
        if self._disabled:
            return
        self._queue.put(("hide", ""))
