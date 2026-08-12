"""
templates.py — Templates de estruturação de notas (alinhado ao Granola §3.6)

Um template define COMO a IA deve estruturar as notas enriquecidas a partir da
transcrição crua. Existem templates embutidos (por tipo de reunião) e templates
custom criados pelo usuário (persistidos em config sob CUSTOM_TEMPLATES).

Cada template:
  {
    "id":          "one_on_one",
    "name":        "1:1",
    "description": "Reunião individual (manager ↔ report)",
    "structure":   "<orientação de estrutura para o prompt de enhancement>",
    "builtin":     True | False,
  }
"""

import re
import config

# ── Templates embutidos ───────────────────────────────────────────────────────

BUILTIN: dict[str, dict] = {
    "general": {
        "id": "general",
        "name": "Geral",
        "description": "Notas estruturadas para qualquer reunião",
        "structure": (
            "Organize em seções: ## Resumo (2-3 frases), ## Pontos principais "
            "(bullets), ## Decisões, ## Action items (com responsável quando "
            "mencionado). Omita seções sem conteúdo."
        ),
    },
    "one_on_one": {
        "id": "one_on_one",
        "name": "1:1",
        "description": "Reunião individual (manager ↔ report)",
        "structure": (
            "Seções: ## Contexto, ## Temas discutidos, ## Feedback, "
            "## Bloqueios/Preocupações, ## Próximos passos (action items com dono)."
        ),
    },
    "sales_call": {
        "id": "sales_call",
        "name": "Sales call",
        "description": "Ligação de vendas / discovery",
        "structure": (
            "Seções: ## Empresa & participantes, ## Dores/Necessidades, "
            "## Objeções, ## Orçamento & timeline, ## Próximos passos. "
            "Destaque sinais de compra e riscos."
        ),
    },
    "standup": {
        "id": "standup",
        "name": "Stand-up",
        "description": "Daily / status do time",
        "structure": (
            "Para cada pessoa mencionada: **Nome** — Feito / Fazendo / Bloqueios. "
            "Ao final: ## Bloqueios do time (consolidado)."
        ),
    },
}

_CONFIG_KEY = "CUSTOM_TEMPLATES"
_ID_RE = re.compile(r"[^a-z0-9_]+")


def _slugify(name: str) -> str:
    slug = _ID_RE.sub("_", name.strip().lower()).strip("_")
    return slug or "custom"


def _load_custom() -> dict:
    raw = config.get(_CONFIG_KEY)
    return dict(raw) if isinstance(raw, dict) else {}


def list_templates() -> list[dict]:
    """Retorna todos os templates: embutidos primeiro, custom depois."""
    out = [dict(t, builtin=True) for t in BUILTIN.values()]
    for t in _load_custom().values():
        out.append(dict(t, builtin=False))
    return out


def get_template(template_id: str) -> dict | None:
    """Retorna um template por id (embutido ou custom), ou None."""
    if template_id in BUILTIN:
        return dict(BUILTIN[template_id], builtin=True)
    custom = _load_custom()
    if template_id in custom:
        return dict(custom[template_id], builtin=False)
    return None


def save_custom_template(name: str, description: str, structure: str) -> dict:
    """
    Cria/atualiza um template custom. Retorna o template salvo.
    Levanta ValueError se name vazio ou colidir com um id embutido.
    """
    if not name or not name.strip():
        raise ValueError("Nome do template é obrigatório")
    tid = _slugify(name)
    if tid in BUILTIN:
        tid = f"{tid}_custom"

    custom = _load_custom()
    template = {
        "id": tid,
        "name": name.strip(),
        "description": (description or "").strip(),
        "structure": (structure or "").strip(),
    }
    custom[tid] = template
    config.set_value(_CONFIG_KEY, custom)
    return dict(template, builtin=False)


def delete_custom_template(template_id: str) -> bool:
    """Remove um template custom. Retorna False se não existir ou for embutido."""
    if template_id in BUILTIN:
        return False
    custom = _load_custom()
    if template_id not in custom:
        return False
    del custom[template_id]
    config.set_value(_CONFIG_KEY, custom)
    return True
