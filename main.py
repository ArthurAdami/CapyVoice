"""
main.py — CapyVoice (produção)

App de bandeja: roda em background, sem terminal, sem janela visível.
Apenas transcrição core: hotkey → grava → Groq ou local → insere texto.

Lógica de toggle:
  Ctrl+Space → começa a gravar  → overlay + ícone vermelho
  Ctrl+Space → para de gravar   → overlay azul + transcreve
  Silêncio por 2s → para automaticamente
"""

import os
import sys
import ctypes
import threading
import time

if os.name == "nt":
    import ctypes.wintypes

from dotenv import load_dotenv

load_dotenv()

import config
import usage
import auth
import design
import watchdog
import icon
import models

icon.ensure()

from audio       import AudioRecorder
from transcriber import Transcriber
from inserter    import TextInserter
from overlay     import Overlay
from tray        import TrayIcon
from app_webview import app as _app_instance
import bridge

if os.name == "nt":
    from windows import toast
    from windows.app_id import set_shortcut_app_id, set_window_app_id
    import keyboard
else:
    from macos import toast
    from macos import keyboard_backend as keyboard
    from macos.app import (
        configure_application,
        install_reopen_handler,
        is_window_position_visible as _mac_window_position_visible,
        register_login_item,
    )
import webview

APP_USER_MODEL_ID = "CodeFounder.CapyVoice"
START_HIDDEN = "--background" in sys.argv

try:
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_USER_MODEL_ID)
except Exception:
    pass

# ── DPI awareness ─────────────────────────────────────────────────────────────
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

# ─────────────────────────────────────────────────────────────────────
# Estado global
# ─────────────────────────────────────────────────────────────────────

_is_recording  = False
_is_processing = False
_model_ready   = False
_last_toggle   = 0.0
DEBOUNCE       = 0.4
_rec_lock      = threading.Lock()

# ─────────────────────────────────────────────────────────────────────
# Instâncias dos módulos
# ─────────────────────────────────────────────────────────────────────

recorder = AudioRecorder(
    sample_rate       = config.SAMPLE_RATE,
    silence_timeout   = config.SILENCE_TIMEOUT,
    silence_threshold = config.SILENCE_THRESHOLD,
)

_local_transcriber = Transcriber(
    model_size   = config.MODEL_SIZE,
    device       = config.DEVICE,
    compute_type = config.COMPUTE_TYPE,
    language     = config.LANGUAGE,
)

inserter = TextInserter()
overlay  = Overlay()
# Waveform reativo: as barras do overlay seguem o espectro da voz captada.
overlay.set_level_provider(recorder.get_levels)

_hotkeys_display = " / ".join(
    "+".join(k.capitalize() for k in combo)
    for combo in config.RECORD_COMBOS
)
tray = TrayIcon(hotkey_display=_hotkeys_display, on_quit_callback=lambda: os._exit(0))


# ─────────────────────────────────────────────────────────────────────
# Seletor de transcriber
# ─────────────────────────────────────────────────────────────────────

_groq_module = None


def _get_transcriber():
    """Retorna transcriber_groq se chave Groq configurada, senão o local."""
    global _groq_module
    pref = config.get("TRANSCRIBER") or "auto"

    if pref == "local":
        return _local_transcriber

    if pref == "groq" or pref == "auto":
        if auth.can_use_groq():
            if _groq_module is None:
                try:
                    import transcriber_groq as _tg
                    _groq_module = _tg
                except Exception:
                    pass
            if _groq_module is not None:
                return _groq_module

    return _local_transcriber


# ─────────────────────────────────────────────────────────────────────
# Lógica de gravação
# ─────────────────────────────────────────────────────────────────────

def _fallback_to_local(audio):
    try:
        return _local_transcriber.transcribe(audio)
    except Exception:
        return None


def _process(audio, duration: float, transcriber) -> None:
    global _is_processing
    _is_processing = True
    text = None

    try:
        text = transcriber.transcribe(audio)
    except RuntimeError as e:
        err = str(e)
        if err == "sem_api_key":
            text = _fallback_to_local(audio)
            toast.show("Configure sua chave Groq em Configurações")
        elif "inválida" in err or "inválido" in err:
            text = _fallback_to_local(audio)
            toast.show("Chave Groq inválida — verifique em Configurações")
        elif transcriber is not _local_transcriber:
            text = _fallback_to_local(audio)
        else:
            text = None
    except Exception:
        # Falha genérica (ex.: erro de rede na Groq). Se o transcriber ativo
        # não for o local, cai para o Whisper local em vez de perder o ditado.
        if transcriber is not _local_transcriber:
            text = _fallback_to_local(audio)
        else:
            text = None
    finally:
        overlay.hide()
        tray.set_idle()
        bridge.push_recording_state("idle")
        _is_processing = False

    if not text:
        return

    inserter.insert(text)
    usage.save_transcription(text, duration, "auto", "normal", segments=[])
    bridge.push_new_transcription()
    toast.show(f"{duration:.1f}s")


def _stop_recording() -> None:
    global _is_recording
    with _rec_lock:
        if not _is_recording:
            return
        _is_recording = False

    audio = recorder.stop()

    if audio is None or len(audio) < config.SAMPLE_RATE * config.MIN_AUDIO_SECONDS:
        overlay.hide()
        tray.set_idle()
        bridge.push_recording_state("idle")
        return

    duration    = len(audio) / config.SAMPLE_RATE
    transcriber = _get_transcriber()

    overlay.show_transcribing()
    tray.set_transcribing()
    bridge.push_recording_state("transcribing")
    threading.Thread(target=_process, args=(audio, duration, transcriber), daemon=True).start()


def _on_silence() -> None:
    _stop_recording()


def _toggle() -> None:
    global _is_recording, _is_processing, _last_toggle

    if not _model_ready:
        # Se o modelo nem foi baixado, abre a janela no onboarding de download.
        if not models.is_installed(config.MODEL_SIZE):
            _app_instance.show()
        else:
            toast.show("CapyVoice ainda carregando, aguarde...")
        return

    now = time.perf_counter()
    if now - _last_toggle < DEBOUNCE:
        return
    _last_toggle = now

    if _is_processing:
        return

    with _rec_lock:
        currently_recording = _is_recording
        if not _is_recording:
            _is_recording = True

    if not currently_recording:
        recorder.start()
        overlay.show_recording()
        tray.set_recording()
        bridge.push_recording_state("recording")
    else:
        _stop_recording()


# ─────────────────────────────────────────────────────────────────────
# Salvar posição da janela
# ─────────────────────────────────────────────────────────────────────

def _is_window_position_visible(x, y, width, height) -> bool:
    """Aceita a posição somente se parte útil da janela estiver em algum monitor."""
    try:
        x, y, width, height = map(int, (x, y, width, height))
        if x <= -30000 or y <= -30000 or width < 1 or height < 1:
            return False
        if sys.platform == "darwin":
            return _mac_window_position_visible(x, y, width, height)
        if os.name != "nt":
            return True

        user32 = ctypes.windll.user32
        virtual_x = user32.GetSystemMetrics(76)  # SM_XVIRTUALSCREEN
        virtual_y = user32.GetSystemMetrics(77)  # SM_YVIRTUALSCREEN
        virtual_w = user32.GetSystemMetrics(78)  # SM_CXVIRTUALSCREEN
        virtual_h = user32.GetSystemMetrics(79)  # SM_CYVIRTUALSCREEN
        if virtual_w < 1 or virtual_h < 1:
            return True

        visible_w = min(120, width)
        visible_h = min(80, height)
        return (
            x + visible_w <= virtual_x + virtual_w
            and y + visible_h <= virtual_y + virtual_h
            and x + width - visible_w >= virtual_x
            and y + height - visible_h >= virtual_y
        )
    except (TypeError, ValueError):
        return False


def _save_window_state() -> None:
    try:
        wins = webview.windows
        if not wins:
            return
        w = wins[0]
        if not _is_window_position_visible(w.x, w.y, w.width, w.height):
            return
        config.set_value("WINDOW_W", w.width)
        config.set_value("WINDOW_H", w.height)
        config.set_value("WINDOW_X", w.x)
        config.set_value("WINDOW_Y", w.y)
    except Exception:
        pass


def _window_state_autosave() -> None:
    while True:
        time.sleep(30)
        _save_window_state()


# ─────────────────────────────────────────────────────────────────────
# Inicialização em background
# ─────────────────────────────────────────────────────────────────────

def _apply_window_icon() -> None:
    """Aplica o ícone nativo e a identidade visual da plataforma."""
    if sys.platform == "darwin":
        configure_application(icon.PATH, START_HIDDEN)
        return
    if os.name != "nt":
        return
    try:
        WM_SETICON      = 0x0080
        IMAGE_ICON      = 1
        LR_LOADFROMFILE = 0x0010
        user32 = ctypes.windll.user32
        user32.FindWindowW.argtypes = [
            ctypes.wintypes.LPCWSTR, ctypes.wintypes.LPCWSTR,
        ]
        user32.FindWindowW.restype = ctypes.wintypes.HWND
        user32.LoadImageW.argtypes = [
            ctypes.wintypes.HINSTANCE,
            ctypes.wintypes.LPCWSTR,
            ctypes.wintypes.UINT,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.wintypes.UINT,
        ]
        user32.LoadImageW.restype = ctypes.wintypes.HANDLE
        user32.SendMessageW.argtypes = [
            ctypes.wintypes.HWND,
            ctypes.wintypes.UINT,
            ctypes.wintypes.WPARAM,
            ctypes.wintypes.LPARAM,
        ]
        user32.SendMessageW.restype = ctypes.wintypes.LPARAM

        hwnd = user32.FindWindowW(None, "CapyVoice")
        if not hwnd:
            return

        set_window_app_id(hwnd, APP_USER_MODEL_ID)

        hicon_small = user32.LoadImageW(
            None, icon.PATH, IMAGE_ICON, 16, 16, LR_LOADFROMFILE,
        )
        hicon_big = user32.LoadImageW(
            None, icon.PATH, IMAGE_ICON, 32, 32, LR_LOADFROMFILE,
        )
        if hicon_small:
            user32.SendMessageW(hwnd, WM_SETICON, 0, hicon_small)
        if hicon_big:
            user32.SendMessageW(hwnd, WM_SETICON, 1, hicon_big)
    except Exception:
        pass


def _on_webview_started() -> None:
    _apply_window_icon()
    # O callback pode ocorrer antes de o HWND final do WebView existir.
    # Reaplica após a criação nativa para evitar o ícone padrão do Python.
    threading.Timer(1.0, _apply_window_icon).start()
    if sys.platform == "darwin":
        install_reopen_handler(_app_instance.go_main_from_thread)
    watchdog.start_activation_listener(_app_instance.go_main_from_thread)
    threading.Thread(target=_window_state_autosave, daemon=True).start()
    threading.Thread(target=_background_init, daemon=True).start()


def _sync_shortcut_app_ids() -> None:
    """Mantém os atalhos do Windows no mesmo grupo da janela aberta."""
    if os.name != "nt":
        return
    appdata = os.environ.get("APPDATA", "")
    shortcuts = (
        os.path.join(appdata, r"Microsoft\Windows\Start Menu\Programs\CapyVoice.lnk"),
        os.path.join(appdata, r"Microsoft\Windows\Start Menu\Programs\Startup\CapyVoice.lnk"),
        os.path.join(
            appdata,
            r"Microsoft\Internet Explorer\Quick Launch\User Pinned\TaskBar\CapyVoice.lnk",
        ),
    )
    for shortcut in shortcuts:
        set_shortcut_app_id(shortcut, APP_USER_MODEL_ID)


def _load_local_model() -> bool:
    """
    Carrega o modelo local em memória e marca _model_ready. Assume que os
    arquivos já estão no cache (não dispara download). Retorna True se OK.

    Chamado tanto no boot (quando já instalado) quanto pela bridge, logo após
    o download concluído pelo onboarding. Nunca derruba o app: em falha,
    apenas retorna False para o chamador decidir o próximo passo.
    """
    global _model_ready
    try:
        _local_transcriber.load()
    except Exception as e:
        print(f"[CapyVoice] Falha ao carregar o modelo local: {e}", file=sys.stderr)
        return False
    recorder.on_silence = _on_silence
    _model_ready = True
    return True


def _hotkey_fire() -> None:
    threading.Thread(target=_toggle, daemon=True).start()


def _register_hotkeys() -> None:
    """Registra os atalhos de gravação a partir do config atual."""
    for combo in config.get("RECORD_COMBOS") or [["ctrl", "space"]]:
        try:
            keyboard.add_hotkey("+".join(combo), _hotkey_fire, suppress=True)
        except Exception as e:
            print(f"[CapyVoice] falha ao registrar atalho {combo}: {e}", file=sys.stderr)


def _rebind_hotkeys() -> None:
    """Remove os atalhos antigos e registra os novos — aplica troca de atalho ao vivo."""
    for attr in ("unhook_all_hotkeys", "clear_all_hotkeys", "remove_all_hotkeys"):
        fn = getattr(keyboard, attr, None)
        if fn:
            try:
                fn()
                break
            except Exception:
                pass
    _register_hotkeys()


def _on_config_changed(key: str) -> None:
    """Aplica ao vivo mudanças feitas em Configurações, sem reiniciar o app."""
    try:
        if key == "popup_style":
            overlay.set_style(config.get("OVERLAY_STYLE") or "mini")
        elif key == "hotkey":
            _rebind_hotkeys()
        elif key == "theme":
            overlay.refresh()
    except Exception as e:
        print(f"[CapyVoice] aplicar '{key}' ao vivo falhou: {e}", file=sys.stderr)


def _background_init() -> None:
    _sync_shortcut_app_ids()

    # Registra hotkeys ANTES de carregar o modelo — responde imediatamente
    _register_hotkeys()

    tray.start()

    # A captura precisa do callback de silêncio mesmo antes do modelo carregar.
    recorder.on_silence = _on_silence

    # Só carrega o modelo se ele JÁ estiver instalado. Se não estiver, não
    # baixamos escondido nem derrubamos o app: sinalizamos a UI para exibir o
    # onboarding, onde o usuário acompanha o download com progresso real.
    if models.is_installed(config.MODEL_SIZE):
        ok = _load_local_model()
        bridge.push_model_state("ready" if ok else "error")
    else:
        bridge.push_model_state("needs_download")

    # Auto-start no login — respeita a preferência do usuário (liga/desliga)
    _apply_autostart()

    # Modo reunião — só ativa se o usuário ligou (desligado por padrão)
    _apply_meeting_mode()


def _apply_autostart() -> None:
    """Aplica a preferência AUTOSTART_ENABLED: registra ou remove o início no login."""
    if config.get("AUTOSTART_ENABLED"):
        _register_startup()
    else:
        _unregister_startup()


def _unregister_startup() -> None:
    """Remove o registro de início automático no login (Windows/macOS)."""
    if sys.platform == "darwin":
        try:
            from macos.app import unregister_login_item
            unregister_login_item()
        except Exception as e:
            print(f"[CapyVoice] _unregister_startup (macOS) falhou: {e}", file=sys.stderr)
        return

    if os.name != "nt":
        return
    try:
        startup = os.path.join(
            os.environ.get("APPDATA", ""),
            r"Microsoft\Windows\Start Menu\Programs\Startup",
        )
        lnk_path = os.path.join(startup, "CapyVoice.lnk")
        if os.path.exists(lnk_path):
            os.remove(lnk_path)
    except Exception as e:
        print(f"[CapyVoice] _unregister_startup falhou: {e}", file=sys.stderr)


def _register_startup() -> None:
    """Registra início silencioso no login para Windows ou macOS."""
    if sys.platform == "darwin":
        if not register_login_item():
            print(
                "[CapyVoice] login item ignorado: use o bundle CapyVoice.app instalado.",
                file=sys.stderr,
            )
        return

    if os.name != "nt":
        return
    try:
        import subprocess
        startup = os.path.join(
            os.environ.get("APPDATA", ""),
            r"Microsoft\Windows\Start Menu\Programs\Startup",
        )
        lnk_path = os.path.join(startup, "CapyVoice.lnk")

        if getattr(sys, "frozen", False):
            # Build empacotado (.exe): o atalho aponta para o próprio executável.
            target  = sys.executable
            args    = "--background"
            workdir = os.path.dirname(sys.executable)
        else:
            # Dev (fonte): roda o script com pythonw para não abrir console.
            pythonw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
            if not os.path.exists(pythonw):
                pythonw = sys.executable
            script  = os.path.abspath(__file__)
            target  = pythonw
            args    = f'"{script}" --background'
            workdir = os.path.dirname(script)

        # (Re)escreve sempre: garante que um atalho antigo/quebrado seja corrigido.
        ps = (
            f"$wsh = New-Object -ComObject WScript.Shell;"
            f"$lnk = $wsh.CreateShortcut('{lnk_path}');"
            f"$lnk.TargetPath = '{target}';"
            f"$lnk.Arguments = '{args}';"
            f"$lnk.WorkingDirectory = '{workdir}';"
            f"$lnk.WindowStyle = 7;"
            f"$lnk.Save()"
        )
        subprocess.run(["powershell", "-NoProfile", "-Command", ps],
                       capture_output=True, timeout=10)
    except Exception as e:
        print(f"[CapyVoice] _register_startup falhou: {e}", file=sys.stderr)


# ─────────────────────────────────────────────────────────────────────
# Modo reunião
# ─────────────────────────────────────────────────────────────────────

_meeting_controller = None


def _meeting_on_save(text: str) -> None:
    """Persiste o transcript da reunião, avisa a UI e abre a reunião processada."""
    try:
        meeting_id = usage.save_transcription(text, 0.0, "meeting", source="meeting")
        bridge.push_new_transcription()
        if meeting_id:
            bridge.push_open_meeting(meeting_id)
    except Exception as e:
        print(f"[CapyVoice] falha ao salvar reunião: {e}", file=sys.stderr)


def _apply_meeting_mode() -> None:
    """Liga/desliga a detecção de reuniões conforme MEETING_ENABLED. Nunca derruba o app."""
    global _meeting_controller
    if os.name != "nt":
        return
    try:
        if config.get("MEETING_ENABLED"):
            if _meeting_controller is None:
                from meeting import MeetingController
                _meeting_controller = MeetingController(
                    _local_transcriber, overlay, _meeting_on_save,
                )
            _meeting_controller.start()
        elif _meeting_controller is not None:
            _meeting_controller.stop()
    except Exception as e:
        print(f"[CapyVoice] modo reunião falhou: {e}", file=sys.stderr)


# ─────────────────────────────────────────────────────────────────────
# Entrypoint
# ─────────────────────────────────────────────────────────────────────

def main() -> None:
    if not watchdog.ensure_single_instance():
        sys.exit(0)

    _ui_app  = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ui", "app", "index.html")
    _url_app = "file:///" + _ui_app.replace("\\", "/")

    api = bridge.CapyAPI()

    _win_w   = min(max(int(config.get("WINDOW_W") or 980), 720), 1200)
    _win_h   = min(max(int(config.get("WINDOW_H") or 700), 520), 900)
    _win_x   = config.get("WINDOW_X")
    _win_y   = config.get("WINDOW_Y")

    _wv_kwargs = dict(
        title            = "CapyVoice",
        url              = _url_app,
        js_api           = api,
        width            = _win_w,
        height           = _win_h,
        min_size         = (640, 480),
        resizable        = True,
        frameless        = True,
        easy_drag        = True,
        on_top           = False,
        maximized        = False,
        hidden           = START_HIDDEN,
        background_color = "#f7f7f2",
    )
    if (
        _win_x is not None
        and _win_y is not None
        and _is_window_position_visible(_win_x, _win_y, _win_w, _win_h)
    ):
        _wv_kwargs["x"] = int(_win_x)
        _wv_kwargs["y"] = int(_win_y)

    main_win = webview.create_window(**_wv_kwargs)

    # Fechar pelo X oculta a janela — app continua na bandeja
    def _on_closing():
        _save_window_state()
        main_win.hide()
        return False

    main_win.events.closing += _on_closing

    _app_instance.set_window(main_win)
    bridge.set_main_window(main_win)
    bridge.set_save_window_fn(_save_window_state)
    bridge.set_model_loader(_load_local_model)
    bridge.set_model_ready_fn(lambda: _model_ready)
    bridge.set_autostart_apply_fn(_apply_autostart)
    bridge.set_meeting_apply_fn(_apply_meeting_mode)
    bridge.set_config_apply_fn(_on_config_changed)

    tray._on_open     = _app_instance.go_main_from_thread
    tray._on_settings = _app_instance.go_main_from_thread
    tray._on_history  = _app_instance.go_main_from_thread

    webview.start(
        func = _on_webview_started,
        debug = False,
        gui   = "edgechromium" if os.name == "nt" else "cocoa",
    )


if __name__ == "__main__":
    main()
