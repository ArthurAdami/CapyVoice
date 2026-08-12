"""Stub de faster_whisper.utils para testes (usado por models.py)."""

# Mesmo mapeamento tamanho→repo do faster_whisper real (subconjunto suficiente).
_MODELS = {
    "tiny":  "Systran/faster-whisper-tiny",
    "base":  "Systran/faster-whisper-base",
    "small": "Systran/faster-whisper-small",
}


def download_model(size_or_id, output_dir=None, local_files_only=False,
                   cache_dir=None):
    """
    Stub determinístico: finge que o modelo já está disponível localmente.
    Retorna um caminho fictício sem tocar a rede nem o HuggingFace Hub.
    """
    return f"/stub/models/{size_or_id}"
