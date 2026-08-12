"""
meeting_log.py — Log persistente do modo reunião.

O app roda em background (pythonw --background) e seu stderr não é capturado,
então falhas de captura/transcrição passavam despercebidas. Este log em
~/.capyvoice/meeting.log é a fonte de verdade para diagnosticar reuniões que
"não gravaram" ou "pararam sozinhas".
"""

import os
import time


def log(msg: str) -> None:
    try:
        import config
        path = os.path.join(config.DATA_DIR, "meeting.log")
        stamp = time.strftime("%Y-%m-%d %H:%M:%S")
        with open(path, "a", encoding="utf-8") as f:
            f.write(f"[{stamp}] {msg}\n")
    except Exception:
        pass
