"""
design.py — Sistema de design do CapyVoice
Tokens 1:1 com o site (spokeBackend/public/index.html).

Paleta Light: papel quente com dot-grid sutil.
Paleta Dark:  inversão fiel, mesmas proporções.

Tipografia:
  Display/Headings → Segoe UI     (análogo ao IBM Plex Sans do site)
  Brand/UI         → Caveat       (identidade handwritten do app)
  Técnico/Mono     → Cascadia Code (análogo ao JetBrains Mono)
"""

import subprocess
import sys

try:
    import winreg
except ImportError:  # macOS/Linux
    winreg = None

# ── Famílias de fonte ─────────────────────────────────────────────────────────

_DISPLAY = "Segoe UI"        # IBM Plex Sans → sistema Windows
_BODY    = "Caveat"          # identidade handwritten
_MONO    = "Cascadia Code"   # JetBrains Mono → Windows Terminal

# ── Paletas ───────────────────────────────────────────────────────────────────

LIGHT = {
    # Fundos — espelha site: --bg, --bg2, --surface
    "bg":           "#f7f7f2",
    "surface":      "#ffffff",
    "sidebar":      "#eff0e9",

    # Bordas — site: --border, --border2
    "border":       "#dedfd7",
    "border2":      "#cfd1c7",

    # Texto — site: --text, --text2, --muted
    "line_strong":  "#191a16",
    "line_strong2": "#3f413a",
    "line_muted":   "#74776d",

    # Acentos — site: --accent, --accent2, --green, --rec
    "accent":       "#798f18",
    "accent_rec":   "#cf493b",
    "accent_trs":   "#798f18",
    "accent_cmd":   "#58730f",
}

DARK = {
    "bg":           "#191b18",
    "surface":      "#232620",
    "sidebar":      "#1f221d",
    "border":       "#383d34",
    "border2":      "#4c5247",
    "line_strong":  "#f3f4ee",
    "line_strong2": "#d4d7cd",
    "line_muted":   "#9da297",
    "accent":       "#c7dc49",
    "accent_rec":   "#e26052",
    "accent_trs":   "#c7dc49",
    "accent_cmd":   "#c7dc49",
}

# ── Tokens de tipografia ──────────────────────────────────────────────────────

# Títulos / display (Segoe UI — préciso, técnico)
FONT_HERO    = (_DISPLAY, 18, "bold")   # hero/onboarding — título principal
FONT_TITLE   = (_DISPLAY, 14, "bold")   # títulos de seção
FONT_HEADING = (_DISPLAY, 12, "bold")   # header da janela
FONT_NAV     = (_DISPLAY, 11)           # sidebar navigation
FONT_STATUS  = (_DISPLAY, 13, "bold")   # overlay — label de status

# UI / handwritten (Caveat — identidade da marca)
FONT_BRAND   = (_BODY, 12, "bold")      # brand e labels primários
FONT_BODY    = (_BODY, 11)             # corpo de texto
FONT_SMALL   = (_BODY, 10)             # labels auxiliares

# Técnico / monospace (Cascadia Code — metadados, chaves)
FONT_MONO    = (_MONO, 10)             # atalhos, metadados
FONT_META    = (_MONO, 10)             # alias semântico

# ── Misc ──────────────────────────────────────────────────────────────────────

SKETCH_GRAIN = 4   # intensidade do grain no toast (0 = desativado)

# ── Estado global ─────────────────────────────────────────────────────────────

_theme: dict = {}


# ── API pública ───────────────────────────────────────────────────────────────

def init(override: str = "auto") -> None:
    """Inicializa o tema. override: 'auto' | 'light' | 'dark'"""
    global _theme
    if override == "dark":
        _theme = DARK.copy()
    elif override == "light":
        _theme = LIGHT.copy()
    else:
        _theme = DARK.copy() if _system_is_dark() else LIGHT.copy()


def get(token: str) -> str:
    """Retorna o valor hex do token no tema ativo."""
    if not _theme:
        init()
    return _theme.get(token, "#ff00ff")   # magenta = token inválido


def is_dark() -> bool:
    if not _theme:
        init()
    return _theme.get("bg") == DARK["bg"]


# ── Detecção do sistema ───────────────────────────────────────────────────────

def _system_is_dark() -> bool:
    if sys.platform == "darwin":
        try:
            result = subprocess.run(
                ["defaults", "read", "-g", "AppleInterfaceStyle"],
                capture_output=True,
                text=True,
                timeout=2,
            )
            return result.returncode == 0 and "dark" in result.stdout.lower()
        except Exception:
            return False
    if winreg is None:
        return False
    try:
        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
        )
        value, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
        return value == 0
    except Exception:
        return False
