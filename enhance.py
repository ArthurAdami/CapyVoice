"""
enhance.py — Notas enriquecidas por IA (alinhado ao Granola §3, "a mágica")

Núcleo do fluxo Granola: funde três fontes numa nota estruturada e limpa:
  1. Transcrição completa da reunião.
  2. Anotações cruas que o usuário digitou durante a call.
  3. Contexto (perfil/título/participantes).

Usa a Groq Chat API (compatível com OpenAI) com a mesma chave já configurada
pelo usuário para a transcrição. Não guarda áudio nem envia dados a terceiros
além do provider de LLM, coerente com a política de privacidade do produto.

Levanta RuntimeError("sem_api_key") se nenhuma chave estiver configurada.
"""

import os

import requests

import config
import templates as _templates

_session = requests.Session()

_CHAT_URL = "https://api.groq.com/openai/v1/chat/completions"
_DEFAULT_MODEL = "llama-3.3-70b-versatile"

_SYSTEM_PROMPT = (
    "Você é um assistente que transforma transcrições cruas de reuniões em notas "
    "limpas, estruturadas e fiéis. Regras:\n"
    "- Escreva em português do Brasil, em Markdown.\n"
    "- Baseie-se SOMENTE no conteúdo fornecido; nunca invente fatos, nomes ou números.\n"
    "- Priorize o que o usuário marcou como importante nas anotações cruas.\n"
    "- Seja conciso: remova ruído, hesitações e repetições da transcrição.\n"
    "- Se algo não estiver claro, não afirme — omita."
)


def build_messages(transcript: str, template: dict | None,
                   raw_notes: str = "", user_context: str = "") -> list[dict]:
    """Monta as mensagens (system+user) para a Chat API."""
    structure = (template or {}).get("structure", "") if template else ""

    parts: list[str] = []
    if user_context.strip():
        parts.append(f"# Contexto\n{user_context.strip()}")
    if structure:
        parts.append(f"# Estrutura desejada\n{structure}")
    if raw_notes.strip():
        parts.append(
            "# Anotações cruas do usuário (dê peso a estes pontos)\n"
            f"{raw_notes.strip()}"
        )
    parts.append(f"# Transcrição\n{transcript.strip()}")
    parts.append("Gere as notas enriquecidas em Markdown seguindo a estrutura.")

    return [
        {"role": "system", "content": _SYSTEM_PROMPT},
        {"role": "user", "content": "\n\n".join(parts)},
    ]


def enhance(transcript: str, template_id: str = "general",
            raw_notes: str = "", user_context: str = "",
            model: str | None = None, timeout: int = 60) -> str:
    """
    Gera notas enriquecidas a partir da transcrição.

    Retorna o Markdown das notas. Levanta RuntimeError em falhas (sem chave,
    401, erro de API). Se a transcrição for vazia, retorna string vazia.
    """
    if not transcript or not transcript.strip():
        return ""

    api_key = config.get_groq_key() or os.environ.get("GROQ_API_KEY", "")
    if not api_key or not api_key.strip():
        raise RuntimeError("sem_api_key")

    template = _templates.get_template(template_id) or _templates.get_template("general")
    messages = build_messages(transcript, template, raw_notes, user_context)

    res = _session.post(
        _CHAT_URL,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json={
            "model": model or config.get("ENHANCE_MODEL") or _DEFAULT_MODEL,
            "messages": messages,
            "temperature": 0.3,
        },
        timeout=timeout,
    )

    if res.status_code == 401:
        raise RuntimeError("Chave de API inválida")
    if not res.ok:
        raise RuntimeError(f"Erro Groq {res.status_code}")

    data = res.json()
    try:
        return data["choices"][0]["message"]["content"].strip()
    except (KeyError, IndexError, TypeError):
        raise RuntimeError("Resposta inesperada da API")
