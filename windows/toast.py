"""
windows/toast.py — Notificação discreta pós-transcrição

Janela sem borda, 260×40px, canto inferior direito.
Aparece após a transcrição e some após 3s.
WS_EX_NOACTIVATE — não rouba foco do app em uso.

Fundo renderizado via Pillow (4× supersampling + paper grain) —
mesmo pipeline do overlay.py para consistência visual.
"""

import ctypes
import random
import threading
import tkinter as tk

from PIL import Image, ImageDraw, ImageTk

import design
import config

GWL_EXSTYLE      = -20
WS_EX_NOACTIVATE = 0x08000000
WS_EX_TOOLWINDOW = 0x00000080
CHROMA           = "#010101"
_CHROMA_RGB      = (1, 1, 1)

W      = 288
H      = 44
RADIUS = 10


def show(message: str) -> None:
    """Exibe o toast em thread daemon. Retorna imediatamente."""
    if not config.get("TOAST_ENABLED"):
        return
    threading.Thread(target=_run, args=(message,), daemon=True).start()


# ── Rendering Pillow ───────────────────────────────────────────────────────────

def _hex_to_rgb(h: str) -> tuple:
    h = h.lstrip("#")
    return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))


def _render_bg() -> Image.Image:
    """
    Renderiza o fundo do toast com Pillow 4× supersampling + paper grain.
    Mesmo pipeline visual do overlay — cantos suaves, textura de papel.
    """
    sur_rgb = _hex_to_rgb(design.get("surface"))
    brd_rgb = _hex_to_rgb(design.get("border"))

    SCALE = 4
    bw, bh = W * SCALE, H * SCALE

    big = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    draw = ImageDraw.Draw(big)
    draw.rounded_rectangle(
        [2, 2, bw - 3, bh - 3],
        radius=RADIUS * SCALE,
        fill=sur_rgb + (255,),
        outline=brd_rgb + (255,),
        width=SCALE,
    )

    # Grain na RGBA 4x antes do composite — CHROMA nunca é tocado
    intensity = design.SKETCH_GRAIN
    if intensity > 0:
        px = big.load()
        for _ in range(int(bw * bh * 0.07)):
            x = random.randint(0, bw - 1)
            y = random.randint(0, bh - 1)
            r_, g_, b_, a = px[x, y]
            if a < 200:
                continue
            d = random.randint(-intensity, intensity)
            px[x, y] = (max(0, min(255, r_+d)), max(0, min(255, g_+d)), max(0, min(255, b_+d)), a)

    # Downscale com LANCZOS — cantos anti-aliasados
    small = big.resize((W, H), Image.Resampling.LANCZOS)

    # Composite sobre CHROMA limpo
    result = Image.new("RGB", (W, H), _CHROMA_RGB)
    r_ch, g_ch, b_ch, alpha = small.split()
    result.paste(Image.merge("RGB", (r_ch, g_ch, b_ch)), mask=alpha)
    return result


# ── Run ───────────────────────────────────────────────────────────────────────

def _run(message: str) -> None:
    design.init(config.get("THEME"))

    strong = design.get("line_strong")
    acc    = design.get("accent_trs")

    root = tk.Tk()
    root.overrideredirect(True)
    root.attributes("-topmost",          True)
    root.attributes("-alpha",            0.94)
    root.attributes("-transparentcolor", CHROMA)
    root.configure(bg=CHROMA)

    # Posição: canto inferior direito (acima da taskbar)
    sw = root.winfo_screenwidth()
    sh = root.winfo_screenheight()
    root.geometry(f"{W}x{H}+{sw - W - 24}+{sh - H - 72}")

    cv = tk.Canvas(root, width=W, height=H, bg=CHROMA, highlightthickness=0)
    cv.pack()

    # Fundo anti-aliasado com grain
    bg_photo = ImageTk.PhotoImage(_render_bg())
    cv.create_image(0, 0, image=bg_photo, anchor="nw")
    cv._bg_photo = bg_photo  # manter referência para não ser coletado pelo GC

    # Dot colorido (accent principal do tema)
    cx, cy = 16, H // 2
    cv.create_oval(cx - 4, cy - 4, cx + 4, cy + 4, fill=acc, outline="")

    # Mensagem — Segoe UI para consistência com o site
    cv.create_text(
        cx + 14, cy,
        text=message,
        font=("Segoe UI", 10),
        fill=strong,
        anchor="w",
    )

    root.after(50,   lambda: _apply_flags(root))
    root.after(3000, root.destroy)
    root.mainloop()


def _apply_flags(root: tk.Tk) -> None:
    try:
        inner  = root.winfo_id()
        parent = ctypes.windll.user32.GetParent(inner)
        hwnd   = parent if parent else inner
        ex     = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        ctypes.windll.user32.SetWindowLongW(
            hwnd, GWL_EXSTYLE,
            ex | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW,
        )
    except Exception:
        pass
