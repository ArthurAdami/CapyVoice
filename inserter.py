"""
inserter.py — Insere texto onde o cursor estiver

Estratégia:
  - Apps GUI (browsers, Electron, Win32): keyboard.write() via SendInput Unicode
  - Terminais (console apps): clipboard + paste shortcut
    Terminais leem input via PTY/console buffer — SendInput Unicode não chega.
    Clipboard é o único caminho confiável. O conteúdo anterior do clipboard
    NÃO é restaurado (evita colar conteúdo errado).
"""

import ctypes
import os
import subprocess
import sys
import time

if os.name == "nt":
    import ctypes.wintypes
    import keyboard
else:
    from macos import keyboard_backend as keyboard

_CF_UNICODETEXT = 13
_GMEM_MOVEABLE  = 0x0002

# Fix restype/argtypes para handles 64-bit (HGLOBAL é ponteiro, não int)
_k32 = ctypes.windll.kernel32 if os.name == "nt" else None
_u32 = ctypes.windll.user32 if os.name == "nt" else None

if os.name == "nt":
    _k32.GlobalAlloc.restype   = ctypes.c_void_p
    _k32.GlobalAlloc.argtypes  = [ctypes.wintypes.UINT, ctypes.c_size_t]

    _k32.GlobalLock.restype    = ctypes.c_void_p
    _k32.GlobalLock.argtypes   = [ctypes.c_void_p]

    _k32.GlobalUnlock.restype  = ctypes.wintypes.BOOL
    _k32.GlobalUnlock.argtypes = [ctypes.c_void_p]

    _u32.OpenClipboard.argtypes  = [ctypes.wintypes.HWND]
    _u32.OpenClipboard.restype   = ctypes.wintypes.BOOL
    _u32.EmptyClipboard.restype  = ctypes.wintypes.BOOL
    _u32.SetClipboardData.restype  = ctypes.c_void_p
    _u32.SetClipboardData.argtypes = [ctypes.wintypes.UINT, ctypes.c_void_p]
    _u32.CloseClipboard.restype  = ctypes.wintypes.BOOL

# Terminais que precisam de clipboard (SendInput Unicode não funciona neles)
_TERMINAL_EXES = {
    "windowsterminal.exe", "wt.exe",
    "cmd.exe", "powershell.exe", "pwsh.exe",
    "bash.exe", "zsh.exe", "sh.exe",
    "alacritty.exe", "mintty.exe", "conemu64.exe",
    "hyper.exe", "terminus.exe",
}


def _clipboard_write(text: str) -> bool:
    """Escreve text no clipboard. Retorna True se teve sucesso."""
    text_bytes = (text + "\x00").encode("utf-16-le")
    size = len(text_bytes)

    h = _k32.GlobalAlloc(_GMEM_MOVEABLE, size)
    if not h:
        return False

    ptr = _k32.GlobalLock(h)
    if not ptr:
        _k32.GlobalFree(h)
        return False

    ctypes.memmove(ptr, text_bytes, size)
    _k32.GlobalUnlock(h)

    ok = False
    if _u32.OpenClipboard(0):
        _u32.EmptyClipboard()
        result = _u32.SetClipboardData(_CF_UNICODETEXT, h)
        ok = bool(result)
        _u32.CloseClipboard()

    return ok


def _mac_clipboard_write(text: str) -> bool:
    try:
        from AppKit import NSPasteboard, NSPasteboardTypeString

        pasteboard = NSPasteboard.generalPasteboard()
        pasteboard.clearContents()
        return bool(pasteboard.setString_forType_(text, NSPasteboardTypeString))
    except Exception:
        try:
            result = subprocess.run(
                ["pbcopy"], input=text, text=True, timeout=2,
            )
            return result.returncode == 0
        except Exception:
            return False


def _hwnd_exe(hwnd: int) -> str:
    try:
        pid = ctypes.wintypes.DWORD()
        _u32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        h = _k32.OpenProcess(0x0410, False, pid.value)
        if not h:
            return ""
        buf = ctypes.create_unicode_buffer(260)
        ctypes.windll.psapi.GetModuleFileNameExW(h, None, buf, 260)
        _k32.CloseHandle(h)
        return os.path.basename(buf.value).lower()
    except Exception:
        return ""


class TextInserter:
    def insert(self, text: str) -> None:
        if not text:
            return

        if sys.platform == "darwin":
            time.sleep(0.18)
            if _mac_clipboard_write(text):
                time.sleep(0.08)
                keyboard.send("cmd+v")
            return

        hwnd = _u32.GetForegroundWindow()
        exe  = _hwnd_exe(hwnd)

        # Aguarda release da hotkey
        time.sleep(0.18)

        if exe in _TERMINAL_EXES:
            # Terminal: clipboard + atalho de paste
            # Não restaura conteúdo antigo — evita colar coisa errada
            if _clipboard_write(text):
                time.sleep(0.08)
                if exe in {"windowsterminal.exe", "wt.exe"}:
                    keyboard.send("ctrl+shift+v")
                else:
                    keyboard.send("ctrl+v")
                time.sleep(0.55)  # aguarda o terminal ler o clipboard
        else:
            # GUI apps: digita diretamente via SendInput Unicode
            # Não toca no clipboard
            keyboard.write(text, delay=0.004)
