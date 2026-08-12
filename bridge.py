"""
bridge.py — API Python exposta ao JavaScript via PyWebView (produção)

Sem comandos de voz, diarização ou modo reunião.
"""

import json as _json
import ctypes
import threading

import config
import usage
import auth
import design
import templates as _templates
import notes as _notes
import enhance as _enhance

_ALLOWED_SET_KEYS = {"hotkey", "popup_style", "transcription_mode", "theme", "TOAST_ENABLED"}


def _confirm_dialog(title: str, message: str) -> bool:
    """
    Exibe um diálogo nativo Sim/Não (Win32 MessageBox).
    Retorna True se o usuário confirmar (Sim). Em ambientes sem GUI
    (ex.: testes automatizados), retorna True para não bloquear o fluxo.
    """
    try:
        MB_YESNO       = 0x00000004
        MB_ICONWARNING = 0x00000030
        MB_TOPMOST     = 0x00040000
        IDYES          = 6
        res = ctypes.windll.user32.MessageBoxW(
            0, message, title, MB_YESNO | MB_ICONWARNING | MB_TOPMOST,
        )
        return res == IDYES
    except Exception:
        return True


class CapyAPI:

    # ── Histórico ────────────────────────────────────────────────────────────

    def get_history(self, days: int = 30) -> list:
        return usage.get_history(days)

    def confirm_clear_history(self) -> bool:
        """
        Diálogo nativo de confirmação antes de limpar o histórico.
        Retorna True se o usuário confirmar, False se cancelar.
        O frontend só chama clear_history() quando o retorno não é False.
        """
        return _confirm_dialog(
            "Limpar histórico",
            "Tem certeza que deseja apagar todo o histórico de transcrições?\n\n"
            "Esta ação não pode ser desfeita.",
        )

    def clear_history(self) -> bool:
        usage.clear_history()
        return True

    # ── Reuniões ─────────────────────────────────────────────────────────────

    def get_meetings(self, days: int = 90) -> list:
        return usage.get_meetings(days)

    def get_meeting(self, meeting_id: int) -> dict | None:
        return usage.get_meeting(meeting_id)

    def confirm_clear_meetings(self) -> bool:
        return _confirm_dialog(
            "Limpar reuniões",
            "Tem certeza que deseja apagar todas as transcrições de reunião?\n\n"
            "Esta ação não pode ser desfeita.",
        )

    def clear_meetings(self) -> bool:
        usage.clear_meetings()
        return True

    def get_usage_stats(self) -> dict:
        try:
            history = usage.get_history(9999)
            total_secs = sum(e.get("duration", 0) for e in history if e.get("duration"))
            return {
                "total_transcriptions": len(history),
                "total_minutes": round(total_secs / 60, 1),
            }
        except Exception:
            return {"total_transcriptions": 0, "total_minutes": 0}

    # ── Configuração ─────────────────────────────────────────────────────────

    def get_config(self) -> dict:
        keys = ["TRANSCRIBER", "THEME", "OVERLAY_STYLE", "TOAST_ENABLED", "RECORD_COMBOS"]
        raw = {k: config.get(k) for k in keys}

        combos = raw.get("RECORD_COMBOS") or [["ctrl", "space"]]
        hotkey_label = " / ".join(
            "+".join(k.capitalize() for k in c) for c in combos
        )
        raw.update({
            "hotkey":             hotkey_label,
            "theme":              raw.get("THEME") or "light",
            "popup_style":        raw.get("OVERLAY_STYLE") or "mini",
            "transcription_mode": raw.get("TRANSCRIBER") or "auto",
            "groq_key_set":       bool(config.get_groq_key()),
        })
        return raw

    _KEY_MAP = {
        "popup_style":        "OVERLAY_STYLE",
        "transcription_mode": "TRANSCRIBER",
        "theme":              "THEME",
    }

    _ALLOWED_REAL_KEYS = {"OVERLAY_STYLE", "TRANSCRIBER", "THEME", "TOAST_ENABLED"}

    def set_config(self, key: str, value) -> bool:
        if key not in _ALLOWED_SET_KEYS:
            return False
        if key == "hotkey":
            combos = []
            for combo_str in str(value).split("/"):
                keys = [k.strip().lower() for k in combo_str.strip().split("+") if k.strip()]
                if keys:
                    combos.append(keys)
            if combos:
                config.set_value("RECORD_COMBOS", combos)
            _notify_config("hotkey")
            return True
        real_key = self._KEY_MAP.get(key, key)
        if real_key not in self._ALLOWED_REAL_KEYS:
            return False
        config.set_value(real_key, value)
        _notify_config(key)
        return True

    def save_groq_key(self, key: str) -> bool:
        if not key or not key.strip():
            return False
        config.set_groq_key(key.strip())
        return True

    # ── Autenticação / Estado ─────────────────────────────────────────────────

    def can_use_groq(self) -> bool:
        return auth.can_use_groq()

    def get_groq_status(self):
        return bool(config.get_groq_key().strip())

    def get_hotkey_label(self) -> str:
        combos = config.get("RECORD_COMBOS") or [["ctrl", "space"]]
        return " / ".join(
            "+".join(k.capitalize() for k in combo) for combo in combos
        )

    def get_app_version(self) -> str:
        return config.APP_VERSION

    # ── Tema ─────────────────────────────────────────────────────────────────

    def get_theme_tokens(self) -> dict:
        palette = design.DARK if design.is_dark() else design.LIGHT
        return {
            "is_dark": design.is_dark(),
            **palette,
        }

    def set_theme(self, theme: str) -> bool:
        config.set_value("THEME", theme)
        design.init(theme)
        _notify_config("theme")
        return True

    # ── Modelo de transcrição local ───────────────────────────────────────────

    def get_model_status(self) -> dict:
        """
        Estado do modelo local para a UI (onboarding + card em Configurações).
          installed → arquivos já no cache
          ready     → modelo carregado em memória e pronto para transcrever
        """
        import models
        size = config.get("MODEL_SIZE") or models.DEFAULT_MODEL
        return {
            "size":      size,
            "approx_mb": models.approx_size_mb(size),
            "installed": models.is_installed(size),
            "ready":     _model_is_ready(),
        }

    def download_model(self) -> dict:
        """
        Dispara o download do modelo em background e faz push do progresso via
        window.onModelProgress / window.onModelState. Retorna imediatamente.
        Se já instalado, apenas garante o carregamento em memória.
        """
        import models
        size = config.get("MODEL_SIZE") or models.DEFAULT_MODEL

        if models.is_installed(size):
            if not _model_is_ready() and _model_loader:
                threading.Thread(target=_load_and_signal, daemon=True).start()
            else:
                push_model_state("ready")
            return {"ok": True, "already_installed": True}

        threading.Thread(
            target=_run_model_download, args=(size,), daemon=True,
        ).start()
        return {"ok": True, "started": True}

    # ── Inicialização (auto-start no login) ───────────────────────────────────

    def get_autostart(self) -> bool:
        return bool(config.get("AUTOSTART_ENABLED"))

    def set_autostart(self, enabled: bool) -> bool:
        """Liga/desliga o início automático no login e aplica na hora."""
        config.set_value("AUTOSTART_ENABLED", bool(enabled))
        if _autostart_apply_fn:
            try:
                _autostart_apply_fn()
            except Exception:
                pass
        return True

    # ── Modo reunião ──────────────────────────────────────────────────────────

    def get_meeting_config(self) -> dict:
        return {
            "enabled":       bool(config.get("MEETING_ENABLED")),
            "consent_shown": bool(config.get("MEETING_CONSENT_SHOWN")),
            "include_mic":   bool(config.get("MEETING_INCLUDE_MIC")),
        }

    def set_meeting_enabled(self, enabled: bool) -> bool:
        """Liga/desliga o modo reunião e aplica na hora (inicia/para a detecção)."""
        config.set_value("MEETING_ENABLED", bool(enabled))
        if _meeting_apply_fn:
            try:
                _meeting_apply_fn()
            except Exception:
                pass
        return True

    def set_meeting_consent_shown(self) -> bool:
        config.set_value("MEETING_CONSENT_SHOWN", True)
        return True

    def set_meeting_include_mic(self, include: bool) -> bool:
        config.set_value("MEETING_INCLUDE_MIC", bool(include))
        return True

    # ── Templates (Granola §3.6) ──────────────────────────────────────────────

    def list_templates(self) -> list:
        return _templates.list_templates()

    def get_template(self, template_id: str) -> dict | None:
        return _templates.get_template(template_id)

    def save_template(self, name: str, description: str = "",
                      structure: str = "") -> dict:
        try:
            tpl = _templates.save_custom_template(name, description, structure)
            return {"ok": True, "template": tpl}
        except ValueError as e:
            return {"ok": False, "reason": str(e)}

    def delete_template(self, template_id: str) -> bool:
        return _templates.delete_custom_template(template_id)

    # ── Notas enriquecidas por IA (Granola §3, "a mágica") ────────────────────

    def enhance_transcript(self, transcript: str, template_id: str = "general",
                           raw_notes: str = "", user_context: str = "") -> dict:
        """
        Gera notas enriquecidas a partir de uma transcrição.
        Retorna {"ok": True, "markdown": "..."} ou {"ok": False, "reason": "..."}.
        """
        try:
            md = _enhance.enhance(transcript, template_id, raw_notes, user_context)
            return {"ok": True, "markdown": md}
        except RuntimeError as e:
            reason = str(e)
            if reason == "sem_api_key":
                reason = "Configure sua chave Groq em Configurações para gerar notas."
            return {"ok": False, "reason": reason}
        except Exception as e:
            return {"ok": False, "reason": f"Erro ao gerar notas: {e}"}

    # ── Notas (Granola §10) ───────────────────────────────────────────────────

    def create_note(self, title: str, transcript: str = "",
                    summary_markdown: str = "", template_id: str = "general",
                    raw_notes: str = "") -> int:
        return _notes.create_note(title, transcript, summary_markdown,
                                  template_id, raw_notes)

    def list_notes(self, limit: int = 100) -> list:
        return _notes.list_notes(limit)

    def get_note(self, note_id: int) -> dict | None:
        return _notes.get_note(note_id)

    def update_note(self, note_id: int, title: str = None,
                    summary_markdown: str = None, raw_notes: str = None,
                    template_id: str = None) -> bool:
        return _notes.update_note(note_id, title=title,
                                  summary_markdown=summary_markdown,
                                  raw_notes=raw_notes, template_id=template_id)

    def delete_note(self, note_id: int) -> bool:
        return _notes.delete_note(note_id)

    def search_notes(self, query: str) -> list:
        return _notes.search_notes(query)

    def enhance_and_save_note(self, transcript: str, title: str = "",
                              template_id: str = "general",
                              raw_notes: str = "", user_context: str = "") -> dict:
        """
        Fluxo completo Granola: transcrição crua → notas enriquecidas → nota salva.
        Retorna {"ok": True, "note_id": int, "markdown": "..."} ou erro.
        """
        result = self.enhance_transcript(transcript, template_id, raw_notes, user_context)
        if not result.get("ok"):
            return result
        note_id = _notes.create_note(
            title or "Nota sem título", transcript,
            result["markdown"], template_id, raw_notes,
        )
        return {"ok": True, "note_id": note_id, "markdown": result["markdown"]}

    # ── Janela ────────────────────────────────────────────────────────────────

    def minimize(self) -> bool:
        if _main_win:
            _main_win.minimize()
        return True

    def minimize_to_tray(self) -> bool:
        if _save_window_fn:
            _save_window_fn()
        if _main_win:
            _main_win.hide()
        return True

    def get_window_rect(self) -> dict:
        """Retorna posição e tamanho atual da janela via Win32."""
        try:
            import ctypes.wintypes as _wt
            hwnd = ctypes.windll.user32.FindWindowW(None, "CapyVoice")
            if hwnd:
                rc = _wt.RECT()
                ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(rc))
                return {
                    "x": rc.left, "y": rc.top,
                    "width": rc.right - rc.left,
                    "height": rc.bottom - rc.top
                }
        except Exception:
            pass
        return {"x": 0, "y": 0, "width": 860, "height": 600}

    def resize_window(self, width: int, height: int, x: int, y: int) -> bool:
        """Redimensiona e move a janela via SetWindowPos Win32."""
        try:
            hwnd = ctypes.windll.user32.FindWindowW(None, "CapyVoice")
            if hwnd:
                SWP_NOACTIVATE = 0x0010
                SWP_NOZORDER   = 0x0004
                ctypes.windll.user32.SetWindowPos(
                    hwnd, 0,
                    int(x), int(y), int(width), int(height),
                    SWP_NOACTIVATE | SWP_NOZORDER
                )
        except Exception:
            pass
        return True


# Referências injetadas por main.py
_main_win          = None
_save_window_fn    = None
_model_loader      = None   # callable: carrega o modelo e marca pronto
_model_ready_fn    = None   # callable: retorna bool (modelo pronto?)
_autostart_apply_fn = None  # callable: aplica AUTOSTART_ENABLED (registra/remove)
_meeting_apply_fn  = None   # callable: aplica MEETING_ENABLED (inicia/para detecção)
_config_apply_fn   = None   # callable(key): aplica uma config ao vivo (overlay, hotkey, tema)


def set_main_window(win) -> None:
    global _main_win
    _main_win = win


def set_save_window_fn(fn) -> None:
    global _save_window_fn
    _save_window_fn = fn


def set_model_loader(fn) -> None:
    global _model_loader
    _model_loader = fn


def set_model_ready_fn(fn) -> None:
    global _model_ready_fn
    _model_ready_fn = fn


def set_autostart_apply_fn(fn) -> None:
    global _autostart_apply_fn
    _autostart_apply_fn = fn


def set_meeting_apply_fn(fn) -> None:
    global _meeting_apply_fn
    _meeting_apply_fn = fn


def set_config_apply_fn(fn) -> None:
    global _config_apply_fn
    _config_apply_fn = fn


def _notify_config(key: str) -> None:
    """Aplica uma mudança de configuração ao vivo (sem reiniciar o app)."""
    if _config_apply_fn:
        try:
            _config_apply_fn(key)
        except Exception:
            pass


def _model_is_ready() -> bool:
    try:
        return bool(_model_ready_fn and _model_ready_fn())
    except Exception:
        return False


def _load_and_signal() -> None:
    """Carrega o modelo em memória e avisa a UI (usado quando já instalado)."""
    ok = False
    try:
        if _model_loader:
            ok = bool(_model_loader())
    except Exception:
        ok = False
    push_model_state("ready" if ok else "error")


def _run_model_download(size: str) -> None:
    """Baixa o modelo com progresso, depois carrega em memória. Nunca derruba o app."""
    import models
    try:
        push_model_state("downloading")
        models.download(size, progress_cb=push_model_progress)
        push_model_state("installing")
        ok = True
        if _model_loader:
            ok = bool(_model_loader())
        push_model_state("ready" if ok else "error")
    except Exception as e:
        push_model_state("error", str(e))


def push_model_progress(frac: float) -> None:
    """Envia a fração de download (0.0–1.0) para a UI."""
    if _main_win:
        try:
            _main_win.evaluate_js(
                f"window.onModelProgress && window.onModelProgress({float(frac)})"
            )
        except Exception:
            pass


def push_model_state(state: str, detail: str = "") -> None:
    """
    Estados: needs_download | downloading | installing | ready | error.
    A UI decide o que mostrar (onboarding, barra, retry, etc.).
    """
    if _main_win:
        try:
            _main_win.evaluate_js(
                f"window.onModelState && window.onModelState("
                f"{_json.dumps(state)}, {_json.dumps(detail)})"
            )
        except Exception:
            pass


def push_new_transcription() -> None:
    """Notifica o frontend que uma nova transcrição foi salva."""
    if _main_win:
        try:
            _main_win.evaluate_js(f"onNewTranscription({_json.dumps('normal')})")
        except Exception:
            pass


def push_open_meeting(meeting_id: int) -> None:
    """Traz a janela à frente e abre a reunião recém-processada (tela de detalhe)."""
    if _main_win:
        try:
            _main_win.show()
            _main_win.evaluate_js(
                f"window.openMeeting && window.openMeeting({int(meeting_id)})"
            )
        except Exception:
            pass


def push_recording_state(state: str) -> None:
    """Mantém a barra contextual da janela sincronizada com a captura global."""
    if state not in {"idle", "recording", "transcribing"}:
        return
    if _main_win:
        try:
            _main_win.evaluate_js(f"window.updateRecordingState({_json.dumps(state)})")
        except Exception:
            pass
