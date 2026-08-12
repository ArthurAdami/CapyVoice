"""
windows/widgets.py — Componentes reutilizáveis do CapyVoice

Centraliza: HoverButton, PlaceholderEntry, SketchDivider, Scrollable,
copy_to_clipboard, apply_win32_rounded.
"""
import ctypes
import tkinter as tk

import design


# ── Clipboard ────────────────────────────────────────────────────────────────

def copy_to_clipboard(text: str) -> None:
    """Copia text para o clipboard via Win32."""
    CF_UNICODETEXT = 13
    GMEM_MOVEABLE  = 0x0002
    data   = text.encode("utf-16-le") + b"\x00\x00"
    handle = ctypes.windll.kernel32.GlobalAlloc(GMEM_MOVEABLE, len(data))
    ptr    = ctypes.windll.kernel32.GlobalLock(handle)
    ctypes.memmove(ptr, data, len(data))
    ctypes.windll.kernel32.GlobalUnlock(handle)
    ctypes.windll.user32.OpenClipboard(0)
    ctypes.windll.user32.EmptyClipboard()
    ctypes.windll.user32.SetClipboardData(CF_UNICODETEXT, handle)
    ctypes.windll.user32.CloseClipboard()


# ── Win32 ────────────────────────────────────────────────────────────────────

def apply_win32_titlebar(hwnd: int) -> None:
    """Aplica title bar clara/escura (baseado no tema) + rounded corners (Windows 11).

    DWMWA_USE_IMMERSIVE_DARK_MODE = 20  → 0=claro, 1=escuro
    DWMWA_WINDOW_CORNER_PREFERENCE = 33 → bordas arredondadas
    """
    try:
        GA_ROOTOWNER = 3
        top    = ctypes.windll.user32.GetAncestor(hwnd, GA_ROOTOWNER)
        target = top if top else hwnd

        # Título claro ou escuro baseado no tema ativo
        dark_val = 1 if design.is_dark() else 0
        dark = ctypes.c_int(dark_val)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(
            target, 20,
            ctypes.byref(dark),
            ctypes.sizeof(dark),
        )
        # Bordas arredondadas
        DWMWCP_ROUND = ctypes.c_int(2)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(
            target, 33,
            ctypes.byref(DWMWCP_ROUND),
            ctypes.sizeof(DWMWCP_ROUND),
        )
    except Exception:
        pass


def apply_win32_rounded(hwnd: int) -> None:
    """Compat alias — chama apply_win32_titlebar."""
    apply_win32_titlebar(hwnd)


# ── ToggleSwitch ─────────────────────────────────────────────────────────────

class ToggleSwitch(tk.Frame):
    """Toggle switch estilo pill (iOS) — substitui tk.Checkbutton com visual arredondado."""

    _W, _H = 40, 22

    def __init__(self, parent, text: str = "", variable: tk.BooleanVar = None,
                 command=None, font=None, bg: str = "", fg: str = "", **kw):
        _bg = bg or design.get("bg")
        super().__init__(parent, bg=_bg, cursor="hand2", **kw)

        self._var    = variable if variable is not None else tk.BooleanVar(value=False)
        self._cmd    = command
        self._on_col = design.get("accent")
        self._off_col = design.get("border")
        W, H         = self._W, self._H

        self._cv = tk.Canvas(self, width=W, height=H,
                             bg=_bg, highlightthickness=0, cursor="hand2")
        self._cv.pack(side="left", padx=(0, 8))

        if text:
            _font = font or design.FONT_BODY
            _fg   = fg or design.get("line_strong")
            lbl = tk.Label(self, text=text, font=_font,
                           bg=_bg, fg=_fg, cursor="hand2", anchor="w")
            lbl.pack(side="left")
            lbl.bind("<Button-1>", self._on_click)

        self._cv.bind("<Button-1>", self._on_click)
        self.bind("<Button-1>", self._on_click)

        self._var.trace_add("write", lambda *_: self._draw())
        self._draw()

    def _draw(self) -> None:
        val  = self._var.get()
        W, H = self._W, self._H
        R    = H // 2
        col  = self._on_col if val else self._off_col

        self._cv.delete("all")

        # Pill background
        self._cv.create_rectangle(R, 0, W - R, H, fill=col, outline="")
        self._cv.create_rectangle(0, R, W, H - R, fill=col, outline="")
        for ax, ay, s in [(0, 0, 90), (W - 2*R, 0, 0),
                          (W - 2*R, H - 2*R, 270), (0, H - 2*R, 180)]:
            self._cv.create_arc(ax, ay, ax + 2*R, ay + 2*R,
                                start=s, extent=90, fill=col, outline=col)

        # Handle (bolinha branca)
        pad = 3
        hw  = H - 2*pad
        hx  = (W - pad - hw) if val else pad
        self._cv.create_oval(hx, pad, hx + hw, pad + hw,
                             fill="#ffffff", outline="")

    def _on_click(self, *_) -> None:
        self._var.set(not self._var.get())
        if self._cmd:
            self._cmd()

    def get(self) -> bool:
        return self._var.get()


# ── HoverButton ──────────────────────────────────────────────────────────────

class HoverButton(tk.Button):
    """tk.Button com hover state visual (Enter/Leave)."""

    def __init__(self, parent, variant: str = "secondary", **kwargs):
        sur     = design.get("surface")
        border  = design.get("border")
        border2 = design.get("border2")
        strong  = design.get("line_strong")
        muted   = design.get("line_muted")
        bg      = design.get("bg")
        accent  = design.get("accent")
        acc_er  = design.get("accent_rec")

        presets = {
            # primary: fundo sólido accent (âmbar), hover ligeiramente mais escuro
            "primary":   (accent,  bg,     accent, strong),
            # secondary: superfície com borda, hover escurece a borda
            "secondary": (sur,     strong, border2, strong),
            # ghost: transparente, hover traz superfície
            "ghost":     (bg,      muted,  sur,    strong),
            # danger: rec para ações destrutivas
            "danger":    (bg,      muted,  acc_er, bg),
        }
        self._bn, self._fn, self._bh, self._fh = presets.get(variant, presets["secondary"])

        super().__init__(
            parent,
            bg=self._bn, fg=self._fn,
            activebackground=self._bh, activeforeground=self._fh,
            relief="flat", bd=0, cursor="hand2",
            **kwargs,
        )
        self.bind("<Enter>", lambda _: self.configure(bg=self._bh, fg=self._fh))
        self.bind("<Leave>", lambda _: self.configure(bg=self._bn, fg=self._fn))


# ── PlaceholderEntry ─────────────────────────────────────────────────────────

class PlaceholderEntry(tk.Entry):
    """tk.Entry com placeholder gerenciado internamente."""

    def __init__(self, parent, placeholder: str = "", **kwargs):
        self._ph      = placeholder
        self._focused = False

        super().__init__(
            parent,
            bg=design.get("surface"),
            fg=design.get("line_muted"),
            insertbackground=design.get("line_strong"),
            relief="flat", bd=0,
            highlightthickness=1,
            highlightbackground=design.get("border"),
            highlightcolor=design.get("line_strong"),
            **kwargs,
        )
        if placeholder:
            self.insert(0, placeholder)
        self.bind("<FocusIn>",  self._on_in)
        self.bind("<FocusOut>", self._on_out)

    def _on_in(self, _):
        if not self._focused:
            self.delete(0, tk.END)
            self.configure(fg=design.get("line_strong"))
            self._focused = True

    def _on_out(self, _):
        if not self.get().strip():
            self._focused = False
            self.delete(0, tk.END)
            self.insert(0, self._ph)
            self.configure(fg=design.get("line_muted"))

    def real_value(self) -> str:
        """Valor real (vazio se somente placeholder)."""
        return self.get() if self._focused else ""


# ── SketchDivider ────────────────────────────────────────────────────────────

class SketchDivider(tk.Canvas):
    """Linha tracejada horizontal estilo rascunho/lápis."""

    def __init__(self, parent, padx: int = 0, **kwargs):
        super().__init__(
            parent,
            bg=design.get("bg"),
            height=3,
            highlightthickness=0,
            **kwargs,
        )
        self._padx = padx
        self.bind("<Configure>", self._draw)

    def _draw(self, e):
        self.delete("all")
        self.create_line(
            self._padx, 1, e.width - self._padx, 1,
            fill=design.get("border"), width=1, dash=(3, 3),
        )


# ── Scrollable ───────────────────────────────────────────────────────────────

class Scrollable(tk.Frame):
    """Frame com scroll vertical. self.inner é o container dos filhos."""

    def __init__(self, parent, bg: str = "", **kwargs):
        _bg = bg or design.get("bg")
        super().__init__(parent, bg=_bg, **kwargs)

        self._cv  = tk.Canvas(self, bg=_bg, highlightthickness=0)
        self._vsb = tk.Scrollbar(self, orient="vertical", command=self._cv.yview)
        self.inner = tk.Frame(self._cv, bg=_bg)

        self._cv.configure(yscrollcommand=self._vsb.set)
        self._vsb.pack(side="right", fill="y")
        self._cv.pack(side="left",   fill="both", expand=True)

        self._wid = self._cv.create_window((0, 0), window=self.inner, anchor="nw")
        self.inner.bind(
            "<Configure>",
            lambda e: self._cv.configure(scrollregion=self._cv.bbox("all")),
        )
        self._cv.bind(
            "<Configure>",
            lambda e: self._cv.itemconfig(self._wid, width=e.width),
        )
        # Scroll só quando mouse está dentro desta área
        self._cv.bind("<Enter>", lambda _: self._cv.bind_all("<MouseWheel>", self._scroll))
        self._cv.bind("<Leave>", lambda _: self._cv.unbind_all("<MouseWheel>"))

    def _scroll(self, e):
        self._cv.yview_scroll(-1 * (e.delta // 120), "units")


# ── RoundedCard ───────────────────────────────────────────────────────────────

class RoundedCard(tk.Canvas):
    """Card com fundo e borda arredondados desenhados no Canvas."""

    def __init__(self, parent, bg: str, outline: str, r: int = 8, **kw):
        try:
            p_bg = parent.cget("bg")
        except Exception:
            p_bg = bg
        super().__init__(parent, bg=p_bg, highlightthickness=0, **kw)
        self._bg   = bg
        self._oc   = outline
        self._r    = r
        self.inner = tk.Frame(self, bg=bg)
        self._wid  = self.create_window(1, 1, window=self.inner, anchor="nw")
        self.bind("<Configure>",       self._on_canvas)
        self.inner.bind("<Configure>", self._on_inner)

    def _on_canvas(self, e: tk.Event) -> None:
        if e.width > 2:
            self.itemconfig(self._wid, width=e.width - 2)
        self._redraw(e.width, self.winfo_height() or e.height)

    def _on_inner(self, e: tk.Event) -> None:
        h = e.height + 2
        self.config(height=h)
        self._redraw(self.winfo_width() or 400, h)

    def set_outline(self, color: str) -> None:
        self._oc = color
        self._redraw(self.winfo_width(), self.winfo_height())

    def _redraw(self, w: int, h: int) -> None:
        if w < 6 or h < 6:
            return
        self.delete("rc")
        r  = self._r
        bg = self._bg
        oc = self._oc

        # Preenchimento
        self.create_rectangle(r, 1, w - r, h - 1, fill=bg, outline="", tags="rc")
        self.create_rectangle(1, r, w - 1, h - r, fill=bg, outline="", tags="rc")
        for ax, ay, s in [
            (1,         1,         90),
            (w - 2*r-1, 1,         0),
            (w - 2*r-1, h - 2*r-1, 270),
            (1,         h - 2*r-1, 180),
        ]:
            self.create_arc(ax, ay, ax + 2*r, ay + 2*r,
                            start=s, extent=90,
                            fill=bg, outline=bg, style="pieslice", tags="rc")

        # Borda
        self.create_line(r, 0,   w - r, 0,   fill=oc, tags="rc")
        self.create_line(w - 1,  r, w - 1, h - r, fill=oc, tags="rc")
        self.create_line(w - r,  h - 1, r, h - 1, fill=oc, tags="rc")
        self.create_line(0,  h - r, 0, r,   fill=oc, tags="rc")
        for ax, ay, s in [
            (0,         0,         90),
            (w - 2*r,   0,         0),
            (w - 2*r,   h - 2*r,   270),
            (0,         h - 2*r,   180),
        ]:
            self.create_arc(ax, ay, ax + 2*r, ay + 2*r,
                            start=s, extent=90,
                            fill="", outline=oc, style="arc", tags="rc")
        self.tag_lower("rc")
