"""
models.py — Gerência do modelo de transcrição local (faster-whisper).

Motivação
---------
Antes, o modelo baixava escondido dentro do carregamento em background: sem
aviso, sem progresso e — se a internet caísse — o app fechava com erro fatal.
Este módulo torna o download explícito e sob controle do usuário:

  • is_installed(size)          → detecta se o modelo já está no cache (não baixa)
  • download(size, progress_cb) → baixa com progresso real (0.0–1.0) e sem crash
  • approx_size_mb(size)        → tamanho aproximado, só para exibição na UI

O download reaproveita o mapeamento de repositórios do próprio faster-whisper
(_MODELS) e o snapshot_download do HuggingFace Hub.
"""

import threading
from typing import Callable, Optional

from faster_whisper.utils import _MODELS, download_model as _fw_download_model

DEFAULT_MODEL = "base"

# Tamanho aproximado do download por modelo (MB) — apenas para exibição.
_MODEL_SIZES_MB: dict[str, int] = {
    "tiny":  75,
    "base":  145,
    "small": 484,
}


def repo_for(size: str) -> Optional[str]:
    """Repositório HuggingFace para o tamanho de modelo (ou None se inválido)."""
    return _MODELS.get(size)


def approx_size_mb(size: str = DEFAULT_MODEL) -> int:
    """Tamanho aproximado do download em MB (para o texto do onboarding)."""
    return _MODEL_SIZES_MB.get(size, 145)


def is_installed(size: str = DEFAULT_MODEL) -> bool:
    """
    True se o modelo já está no cache local. Nunca baixa nada:
    usa local_files_only=True, que resolve o caminho se existir ou levanta.
    """
    try:
        _fw_download_model(size, local_files_only=True)
        return True
    except Exception:
        return False


def download(
    size: str = DEFAULT_MODEL,
    progress_cb: Optional[Callable[[float], None]] = None,
) -> str:
    """
    Baixa o modelo com progresso agregado (0.0–1.0 via progress_cb).

    Retorna o caminho local do modelo. Levanta exceção em falha irrecuperável
    (ex.: sem internet) — o chamador decide se oferece "Tentar de novo".
    """
    repo_id = _MODELS.get(size)
    if repo_id is None:
        raise ValueError(
            f"Modelo inválido: {size!r}. Esperado um de: {', '.join(_MODELS)}"
        )

    import huggingface_hub
    from tqdm import tqdm

    lock = threading.Lock()
    state = {"total": 0, "done": 0}

    class _ProgressTqdm(tqdm):
        """
        tqdm customizado: agrega bytes de todos os downloads de arquivo do
        snapshot e reporta a fração total. Ignora barras que não são de bytes
        (ex.: a barra 'Fetching N files', cujo unit != 'B').
        """

        def __init__(self, *args, **kwargs):
            kwargs["disable"] = True  # sem saída no console (app --noconsole)
            super().__init__(*args, **kwargs)
            self._track = (getattr(self, "unit", "") == "B")
            if self._track:
                with lock:
                    state["total"] += (self.total or 0)

        def update(self, n=1):
            super().update(n)
            if not self._track or not progress_cb:
                return
            with lock:
                state["done"] += (n or 0)
                total = state["total"] or 1
                frac = min(state["done"] / total, 1.0)
            try:
                progress_cb(frac)
            except Exception:
                pass

    allow_patterns = [
        "config.json",
        "preprocessor_config.json",
        "model.bin",
        "tokenizer.json",
        "vocabulary.*",
    ]

    path = huggingface_hub.snapshot_download(
        repo_id,
        allow_patterns=allow_patterns,
        tqdm_class=_ProgressTqdm,
    )

    if progress_cb:
        try:
            progress_cb(1.0)
        except Exception:
            pass

    return path
