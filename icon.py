"""Gera o ícone multi-resolução do CapyVoice para Windows."""

import os
import sys

from PIL import Image, ImageDraw


_DIR = os.path.dirname(os.path.abspath(__file__))
ICO_PATH = os.path.join(_DIR, "icon.ico")
ICNS_PATH = os.path.join(_DIR, "icon.icns")
PATH = ICNS_PATH if sys.platform == "darwin" else ICO_PATH

# Paleta do shell editorial atual.
_OLIVE = (121, 143, 24, 255)
_LIME_LIGHT = (224, 239, 137, 255)
_WHITE = (255, 255, 252, 255)


def _make_logo(size: int) -> Image.Image:
    """Gera um bloco oliva com waveform legível até 16 px."""
    scale = 4
    canvas_size = size * scale
    image = Image.new("RGBA", (canvas_size, canvas_size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)

    inset = int(canvas_size * 0.055)
    radius = int(canvas_size * 0.255)
    draw.rounded_rectangle(
        [inset, inset, canvas_size - inset - 1, canvas_size - inset - 1],
        radius=radius,
        fill=_OLIVE,
    )

    # Contorno interno sutil para manter definição em fundos claros e escuros.
    edge_width = max(scale, int(canvas_size * 0.018))
    draw.rounded_rectangle(
        [
            inset + edge_width,
            inset + edge_width,
            canvas_size - inset - edge_width - 1,
            canvas_size - inset - edge_width - 1,
        ],
        radius=max(scale, radius - edge_width),
        outline=_LIME_LIGHT,
        width=edge_width,
    )

    center_x = canvas_size // 2
    center_y = canvas_size // 2
    bar_count = 5 if size >= 24 else 3
    heights = (
        [0.30, 0.55, 0.82, 0.55, 0.30]
        if bar_count == 5
        else [0.48, 0.82, 0.48]
    )
    bar_width = max(scale * 2, int(canvas_size * (0.070 if bar_count == 5 else 0.095)))
    bar_gap = max(scale, int(canvas_size * 0.045))
    max_height = int(canvas_size * 0.48)
    total_width = bar_count * bar_width + (bar_count - 1) * bar_gap
    start_x = center_x - total_width // 2

    for index, ratio in enumerate(heights):
        bar_height = max(scale * 2, int(max_height * ratio))
        x = start_x + index * (bar_width + bar_gap)
        draw.rounded_rectangle(
            [x, center_y - bar_height // 2, x + bar_width, center_y + bar_height // 2],
            radius=max(scale, bar_width // 2),
            fill=_WHITE,
        )

    return image.resize((size, size), Image.Resampling.LANCZOS)


def ensure() -> str:
    """Gera o arquivo ICO em todos os tamanhos padrão do Windows."""
    if getattr(sys, "frozen", False) and os.path.isfile(PATH):
        return PATH
    try:
        ico_path = PATH if PATH.lower().endswith(".ico") else ICO_PATH
        icns_path = PATH if PATH.lower().endswith(".icns") else ICNS_PATH
        sizes = [16, 24, 32, 48, 64, 128, 256]
        images = [_make_logo(size) for size in sizes]
        images[-1].save(
            ico_path,
            format="ICO",
            sizes=[(size, size) for size in sizes],
            append_images=images[:-1],
        )
        _make_logo(1024).save(icns_path, format="ICNS")
    except Exception:
        pass
    return PATH
