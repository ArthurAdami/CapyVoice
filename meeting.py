"""
meeting.py — Controlador do modo reunião.

Fluxo: detecta reunião → convida ("posso anotar?", botão some em ~8 s) → se
aceito, captura (sistema + mic), transcreve por segmento e mostra um indicador
discreto no canto → ao sair da reunião (ou o usuário parar), salva o transcript.

Tudo guardado por try/except: uma falha aqui nunca derruba o app. Ativado só no
Windows e quando MEETING_ENABLED está ligado.
"""

import sys
import threading

from meeting_log import log as _log


class MeetingController:
    def __init__(self, transcriber, overlay, on_save):
        self._transcriber = transcriber
        self._overlay = overlay
        self._on_save = on_save            # callable(text) — persiste o transcript
        self._detector = None
        self._session = None
        self._active = False
        self._parts: list[str] = []
        self._lock = threading.Lock()

    # ── Ciclo de vida ─────────────────────────────────────────────────────────

    def start(self) -> None:
        """Liga a detecção de reuniões (não grava nada até o usuário aceitar)."""
        if sys.platform != "win32":
            return
        if self._detector is not None:
            return
        try:
            from meeting_detector import MeetingDetector
            self._detector = MeetingDetector(self._on_meeting_start, self._on_meeting_stop)
            self._detector.start()
        except Exception as e:
            print(f"[meeting] detector não iniciou: {e}", file=sys.stderr)

    def stop(self) -> None:
        """Desliga tudo (detecção + sessão em andamento)."""
        self.stop_current()
        try:
            if self._detector:
                self._detector.stop()
        except Exception:
            pass
        self._detector = None

    # ── Detecção → convite ────────────────────────────────────────────────────

    def _on_meeting_start(self, app: str) -> None:
        if self._active:
            return
        _log(f"reunião detectada: {app} — mostrando convite")
        try:
            self._overlay.show_meeting_prompt(app_name=app, on_accept=lambda: self._begin(app))
        except Exception as e:
            _log(f"ERRO no convite: {e!r}")
            print(f"[meeting] convite falhou: {e}", file=sys.stderr)

    def _on_meeting_stop(self, app: str) -> None:
        if self._active:
            _log(f"reunião encerrada ({app}) — finalizando após ausência sustentada")
        self.stop_current()

    # ── Sessão ────────────────────────────────────────────────────────────────

    def _begin(self, app: str) -> None:
        with self._lock:
            if self._active:
                return
            self._active = True
            self._parts = []
        try:
            import config
            from meeting_session import MeetingSession
            self._session = MeetingSession(
                self._transcriber, self._on_segment,
                include_mic=bool(config.get("MEETING_INCLUDE_MIC")),
            )
            self._session.start()
            self._overlay.show_meeting_indicator(on_stop=self.stop_current)
            _log(f"captura iniciada (app={app}, mic={bool(config.get('MEETING_INCLUDE_MIC'))})")
        except Exception as e:
            # Falha ao iniciar a captura (ex.: pyaudiowpatch ausente no interpretador,
            # sem dispositivo de loopback). NÃO deixa o usuário achar que está
            # gravando: esconde o indicador e registra o motivo no log.
            _log(f"ERRO: sessão não iniciou (app={app}): {e!r}")
            print(f"[meeting] sessão não iniciou: {e}", file=sys.stderr)
            self._session = None
            self._active = False
            try:
                self._overlay.hide_meeting_indicator()
            except Exception:
                pass
            try:
                self._overlay.show_meeting_finalizing()
                threading.Timer(2.5, self._overlay.hide_meeting_indicator).start()
            except Exception:
                pass

    def _on_segment(self, text: str) -> None:
        with self._lock:
            self._parts.append(text)

    def stop_current(self) -> None:
        with self._lock:
            if not self._active:
                return
            self._active = False
        session = self._session
        self._session = None

        # Mostra "Finalizando…" e AGUARDA o worker terminar de transcrever o que
        # ainda estava na fila — assim o transcript salvo inclui o final da reunião.
        try:
            self._overlay.show_meeting_finalizing()
        except Exception:
            pass
        try:
            if session:
                session.stop(timeout=60.0)
        except Exception:
            pass
        try:
            self._overlay.hide_meeting_indicator()
        except Exception:
            pass

        # Só agora, com tudo drenado, lê o transcript completo e salva.
        with self._lock:
            parts = self._parts
            self._parts = []
        transcript = " ".join(p.strip() for p in parts if p.strip()).strip()
        if transcript and self._on_save:
            try:
                self._on_save(transcript)
                _log(f"salvo: {len(parts)} trecho(s), {len(transcript)} caracteres")
            except Exception as e:
                _log(f"ERRO ao salvar transcript: {e!r}")
                print(f"[meeting] falha ao salvar transcript: {e}", file=sys.stderr)
        else:
            # Encerrou sem nada transcrito — registra para diagnóstico (ex.: captura
            # sem áudio, reunião mudo, ou parada logo no início).
            _log(f"encerrou SEM transcript (trechos={len(parts)}) — nada salvo")
