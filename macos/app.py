"""Integração AppKit: Dock, ativação e ícone do bundle no macOS."""

from __future__ import annotations

import os
import plistlib
import sys


_activation_observer = None

BUNDLE_IDENTIFIER = "com.codefounder.CapyVoice"
_BUNDLE_EXECUTABLE_MARKER = ".app/Contents/MacOS/"

if sys.platform == "darwin":
    import objc
    from Foundation import NSObject

    class _ActivationObserver(NSObject):
        def initWithCallback_(self, callback):
            self = objc.super(_ActivationObserver, self).init()
            if self is not None:
                self._callback = callback
            return self

        def applicationDidBecomeActive_(self, notification):
            del notification
            try:
                self._callback()
            except Exception:
                pass


def _dispatch_on_main(callback) -> bool:
    if sys.platform != "darwin":
        return False
    try:
        from Foundation import NSThread
        from PyObjCTools import AppHelper

        if NSThread.isMainThread():
            callback()
        else:
            AppHelper.callAfter(callback)
        return True
    except Exception:
        return False


def current_bundle_path(executable: str | None = None) -> str | None:
    """Retorna o bundle que hospeda o processo, nunca o executavel do Python."""
    executable = executable or sys.executable
    normalized = executable.replace("\\", "/")
    marker_index = normalized.find(_BUNDLE_EXECUTABLE_MARKER)
    if marker_index < 0:
        return None
    return normalized[: marker_index + len(".app")]


def launch_agent_payload(bundle_path: str) -> dict:
    """Cria um login item que sempre reabre a mesma identidade do bundle."""
    return {
        "Label": BUNDLE_IDENTIFIER,
        "ProgramArguments": [
            "/usr/bin/open",
            "-a",
            bundle_path,
            "--args",
            "--background",
        ],
        "RunAtLoad": True,
        "KeepAlive": False,
        "ProcessType": "Interactive",
        "LimitLoadToSessionType": "Aqua",
    }


def register_login_item() -> bool:
    """Registra somente o .app empacotado; executar o fonte nao cria icone Python."""
    if sys.platform != "darwin":
        return False

    bundle_path = current_bundle_path()
    if not getattr(sys, "frozen", False) or not bundle_path:
        return False

    try:
        agents = os.path.expanduser("~/Library/LaunchAgents")
        os.makedirs(agents, exist_ok=True)
        plist_path = os.path.join(agents, f"{BUNDLE_IDENTIFIER}.plist")
        payload = launch_agent_payload(bundle_path)
        current = None
        if os.path.exists(plist_path):
            with open(plist_path, "rb") as stream:
                current = plistlib.load(stream)
        if current != payload:
            with open(plist_path, "wb") as stream:
                plistlib.dump(payload, stream, sort_keys=True)
        return True
    except Exception:
        return False


def unregister_login_item() -> bool:
    """Remove o login item (desliga o início automático no macOS)."""
    if sys.platform != "darwin":
        return False
    try:
        agents = os.path.expanduser("~/Library/LaunchAgents")
        plist_path = os.path.join(agents, f"{BUNDLE_IDENTIFIER}.plist")
        if os.path.exists(plist_path):
            os.remove(plist_path)
        return True
    except Exception:
        return False


def activate_application() -> bool:
    """Traz o bundle existente para frente sem criar outro ícone no Dock."""
    def _activate() -> None:
        from AppKit import NSApplication, NSApplicationActivationPolicyRegular

        app = NSApplication.sharedApplication()
        app.setActivationPolicy_(NSApplicationActivationPolicyRegular)
        app.unhide_(None)
        try:
            app.activate()
        except Exception:
            app.activateIgnoringOtherApps_(True)

    return _dispatch_on_main(_activate)


def configure_application(icon_path: str, start_hidden: bool = False) -> bool:
    """Configura um único app regular no Dock e aplica seu ícone nativo."""
    def _configure() -> None:
        from AppKit import (
            NSApplication,
            NSApplicationActivationPolicyRegular,
            NSImage,
        )

        app = NSApplication.sharedApplication()
        app.setActivationPolicy_(NSApplicationActivationPolicyRegular)
        if icon_path and os.path.isfile(icon_path):
            image = NSImage.alloc().initWithContentsOfFile_(icon_path)
            if image is not None:
                app.setApplicationIconImage_(image)
        if start_hidden:
            app.hide_(None)
        else:
            app.unhide_(None)
            try:
                app.activate()
            except Exception:
                app.activateIgnoringOtherApps_(True)

    return _dispatch_on_main(_configure)


def install_reopen_handler(callback) -> bool:
    """Reexibe a janela ao clicar no ícone do Dock ou retornar via Cmd+Tab."""
    def _install() -> None:
        global _activation_observer
        if _activation_observer is not None:
            return
        from AppKit import NSApplicationDidBecomeActiveNotification
        from Foundation import NSNotificationCenter

        _activation_observer = _ActivationObserver.alloc().initWithCallback_(callback)
        NSNotificationCenter.defaultCenter().addObserver_selector_name_object_(
            _activation_observer,
            "applicationDidBecomeActive:",
            NSApplicationDidBecomeActiveNotification,
            None,
        )

    return _dispatch_on_main(_install)


def is_window_position_visible(x: int, y: int, width: int, height: int) -> bool:
    """Confirma que uma parte útil da janela intersecta uma tela conectada."""
    if sys.platform != "darwin":
        return True
    try:
        from AppKit import NSScreen

        main_frame = NSScreen.mainScreen().frame()
        main_top = float(main_frame.size.height)
        visible_w = min(120, width)
        visible_h = min(80, height)
        for screen in NSScreen.screens():
            frame = screen.frame()
            screen_x = float(frame.origin.x)
            screen_y = main_top - float(frame.origin.y + frame.size.height)
            screen_right = screen_x + float(frame.size.width)
            screen_bottom = screen_y + float(frame.size.height)
            if (
                x + visible_w <= screen_right
                and y + visible_h <= screen_bottom
                and x + width - visible_w >= screen_x
                and y + height - visible_h >= screen_y
            ):
                return True
        return False
    except Exception:
        return True
