"""
watchdog.py — Instância única e persistência do processo

Duas funções:
  1. ensure_single_instance() — impede que o app abra duas vezes
  2. register_startup()       — registra no Task Scheduler para iniciar
                                com o Windows e reiniciar se travar
"""

import os
import socket
import subprocess
import sys
import threading

if os.name == "nt":
    import ctypes
    import ctypes.wintypes

import config

# ── Mutex de instância única ──────────────────────────────────────────────────

_MUTEX_NAME   = "CapyVoice_SingleInstance_v1"
_ACTIVATION_EVENT_NAME = "CapyVoice_ActivateWindow_v1"
_mutex_handle = None
_activation_event = None
_activation_socket = None
_IS_WINDOWS = os.name == "nt"
_ACTIVATION_TCP_ADDRESS = ("127.0.0.1", 47651)


def _socket_path() -> str:
    return os.path.join(config.DATA_DIR, "capyvoice-activate.sock")


def activate_existing_instance() -> bool:
    """Mostra e traz para frente a janela da instância já em execução."""
    if not _IS_WINDOWS:
        return False
    try:
        user32 = ctypes.windll.user32
        hwnd = user32.FindWindowW(None, "CapyVoice")
        if not hwnd:
            return False

        SW_RESTORE = 9
        user32.ShowWindow(hwnd, SW_RESTORE)
        user32.BringWindowToTop(hwnd)
        user32.SetForegroundWindow(hwnd)
        return True
    except Exception:
        return False


def ensure_single_instance() -> bool:
    """
    Cria um mutex nomeado no Windows.
    Retorna True se esta é a primeira instância.
    Retorna False se já existe outra instância rodando — o caller deve fechar.
    """
    global _mutex_handle, _activation_event, _activation_socket
    if not _IS_WINDOWS:
        os.makedirs(config.DATA_DIR, exist_ok=True)
        use_unix_socket = hasattr(socket, "AF_UNIX")
        address = _socket_path() if use_unix_socket else _ACTIVATION_TCP_ADDRESS
        family = socket.AF_UNIX if use_unix_socket else socket.AF_INET
        server = socket.socket(family, socket.SOCK_STREAM)
        try:
            server.bind(address)
        except OSError:
            try:
                with socket.socket(family, socket.SOCK_STREAM) as client:
                    client.settimeout(1.0)
                    client.connect(address)
                    client.sendall(b"activate\n")
                server.close()
                return False
            except OSError:
                # Socket órfão após encerramento abrupto: recupera sem bloquear o app.
                if not use_unix_socket:
                    server.close()
                    return False
                try:
                    os.unlink(address)
                except OSError:
                    pass
                server.bind(address)
        if use_unix_socket:
            os.chmod(address, 0o600)
        server.listen(1)
        _activation_socket = server
        return True

    kernel32 = ctypes.windll.kernel32
    kernel32.CreateMutexW.argtypes = [
        ctypes.c_void_p, ctypes.wintypes.BOOL, ctypes.wintypes.LPCWSTR,
    ]
    kernel32.CreateMutexW.restype = ctypes.wintypes.HANDLE
    kernel32.CreateEventW.argtypes = [
        ctypes.c_void_p,
        ctypes.wintypes.BOOL,
        ctypes.wintypes.BOOL,
        ctypes.wintypes.LPCWSTR,
    ]
    kernel32.CreateEventW.restype = ctypes.wintypes.HANDLE
    kernel32.SetEvent.argtypes = [ctypes.wintypes.HANDLE]
    kernel32.SetEvent.restype = ctypes.wintypes.BOOL
    _mutex_handle = kernel32.CreateMutexW(None, False, _MUTEX_NAME)
    last_error = kernel32.GetLastError()
    _activation_event = kernel32.CreateEventW(
        None, False, False, _ACTIVATION_EVENT_NAME,
    )
    ERROR_ALREADY_EXISTS = 183
    if last_error == ERROR_ALREADY_EXISTS:
        if _activation_event:
            kernel32.SetEvent(_activation_event)
        activate_existing_instance()
        return False
    return True


def start_activation_listener(callback) -> None:
    """Executa ``callback`` sempre que outro lançamento pedir a janela."""
    if not _IS_WINDOWS:
        if not _activation_socket:
            return

        def _listen_socket() -> None:
            while True:
                try:
                    connection, _ = _activation_socket.accept()
                    with connection:
                        if connection.recv(32).startswith(b"activate"):
                            callback()
                except OSError:
                    return
                except Exception:
                    pass

        threading.Thread(
            target=_listen_socket,
            name="CapyVoiceActivation",
            daemon=True,
        ).start()
        return

    if not _activation_event:
        return

    def _listen() -> None:
        kernel32 = ctypes.windll.kernel32
        kernel32.WaitForSingleObject.argtypes = [
            ctypes.wintypes.HANDLE, ctypes.wintypes.DWORD,
        ]
        kernel32.WaitForSingleObject.restype = ctypes.wintypes.DWORD
        WAIT_OBJECT_0 = 0
        INFINITE = 0xFFFFFFFF
        while kernel32.WaitForSingleObject(_activation_event, INFINITE) == WAIT_OBJECT_0:
            try:
                callback()
            except Exception:
                pass

    threading.Thread(
        target=_listen,
        name="CapyVoiceActivation",
        daemon=True,
    ).start()


# ── Task Scheduler ────────────────────────────────────────────────────────────

_TASK_NAME = "CapyVoice"

_TASK_XML = """\
<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo>
    <Description>CapyVoice — transcrição de voz em tempo real</Description>
  </RegistrationInfo>
  <Triggers>
    <LogonTrigger>
      <Enabled>true</Enabled>
    </LogonTrigger>
  </Triggers>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <ExecutionTimeLimit>PT0S</ExecutionTimeLimit>
    <RestartOnFailure>
      <Count>999</Count>
      <Interval>PT1M</Interval>
    </RestartOnFailure>
  </Settings>
  <Actions>
    <Exec>
      <Command>{exe_path}</Command>
      <Arguments>"{script_path}" --background</Arguments>
      <WorkingDirectory>{work_dir}</WorkingDirectory>
    </Exec>
  </Actions>
</Task>
"""


def register_startup(exe_path: str | None = None) -> bool:
    """
    Registra o app no Task Scheduler do Windows.
    - Inicia automaticamente no login do usuário
    - Reinicia se o processo encerrar inesperadamente (a cada 1 min, até 999 vezes)

    exe_path: caminho do .exe. Se None, usa sys.executable (útil em dev).
    Retorna True se registrou com sucesso.
    """
    if not _IS_WINDOWS:
        return False

    if exe_path is None:
        # Usa pythonw.exe para não abrir janela de console
        pythonw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
        exe_path = pythonw if os.path.exists(pythonw) else sys.executable

    script_path = os.path.abspath(
        os.path.join(os.path.dirname(__file__), "main.py")
    )
    work_dir = os.path.dirname(script_path)

    xml_content = _TASK_XML.format(
        exe_path=exe_path,
        script_path=script_path,
        work_dir=work_dir,
    )
    xml_path    = os.path.join(config.DATA_DIR, "task.xml")

    os.makedirs(config.DATA_DIR, exist_ok=True)
    try:
        with open(xml_path, "w", encoding="utf-16") as f:
            f.write(xml_content)

        result = subprocess.run(
            ["schtasks", "/create", "/tn", _TASK_NAME, "/xml", xml_path, "/f"],
            capture_output=True,
        )
        return result.returncode == 0
    except Exception:
        return False
    finally:
        if os.path.exists(xml_path):
            os.unlink(xml_path)


def unregister_startup() -> bool:
    """Remove a tarefa do Task Scheduler (chamado pelo desinstalador)."""
    if not _IS_WINDOWS:
        return False
    try:
        result = subprocess.run(
            ["schtasks", "/delete", "/tn", _TASK_NAME, "/f"],
            capture_output=True,
        )
        return result.returncode == 0
    except Exception:
        return False
