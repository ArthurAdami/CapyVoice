"""
auth.py — Verificação da chave de API do Groq (open-source, sem backend)
"""

import os
import config


def can_use_groq() -> bool:
    """Retorna True se uma chave de API do Groq está configurada."""
    key = config.get_groq_key() or os.environ.get("GROQ_API_KEY", "")
    return bool(key and key.strip())
