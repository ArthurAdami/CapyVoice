"""Testes das features alinhadas ao Granola: templates, enhance, notes."""
import pytest

import templates
import enhance
import notes
import config
import bridge


# ── templates ─────────────────────────────────────────────────────────────────

def test_builtin_templates_present():
    ids = {t["id"] for t in templates.list_templates()}
    assert {"general", "one_on_one", "sales_call", "standup"} <= ids


def test_get_builtin_template():
    t = templates.get_template("sales_call")
    assert t is not None
    assert t["builtin"] is True
    assert "structure" in t


def test_get_unknown_template_none():
    assert templates.get_template("xyz") is None


def test_save_custom_template():
    t = templates.save_custom_template("Minha Retro", "retrospectiva", "seções: bom/ruim")
    assert t["builtin"] is False
    assert t["id"] == "minha_retro"
    # Persistido e recuperável
    assert templates.get_template("minha_retro") is not None
    assert any(x["id"] == "minha_retro" for x in templates.list_templates())


def test_save_custom_template_empty_name_raises():
    with pytest.raises(ValueError):
        templates.save_custom_template("", "d", "s")


def test_custom_template_id_never_shadows_builtin():
    t = templates.save_custom_template("general", "d", "s")
    assert t["id"] == "general_custom"
    assert templates.get_template("general")["builtin"] is True


def test_delete_custom_template():
    templates.save_custom_template("Temp X", "", "")
    assert templates.delete_custom_template("temp_x") is True
    assert templates.get_template("temp_x") is None


def test_delete_builtin_template_refused():
    assert templates.delete_custom_template("general") is False


# ── enhance ───────────────────────────────────────────────────────────────────

class _Resp:
    def __init__(self, ok=True, status=200, payload=None):
        self.ok = ok
        self.status_code = status
        self._payload = payload or {}

    def json(self):
        return self._payload


def test_enhance_no_key_raises():
    with pytest.raises(RuntimeError) as e:
        enhance.enhance("qualquer transcrição")
    assert "sem_api_key" in str(e.value)


def test_enhance_empty_transcript_returns_empty():
    config.set_groq_key("gsk_k")
    assert enhance.enhance("   ") == ""


def test_enhance_success(monkeypatch):
    config.set_groq_key("gsk_valid")
    captured = {}

    def fake_post(url, headers=None, json=None, timeout=None):
        captured["url"] = url
        captured["model"] = json["model"]
        captured["messages"] = json["messages"]
        return _Resp(200, payload={
            "choices": [{"message": {"content": "## Resumo\nOk."}}]
        })

    monkeypatch.setattr(enhance._session, "post", fake_post)
    out = enhance.enhance("falei sobre orçamento", template_id="sales_call",
                          raw_notes="foco: preço", user_context="sou vendedor")
    assert out == "## Resumo\nOk."
    # As 3 fontes do Granola devem estar no prompt do usuário
    user_msg = captured["messages"][1]["content"]
    assert "orçamento" in user_msg
    assert "preço" in user_msg
    assert "vendedor" in user_msg


def test_enhance_401(monkeypatch):
    config.set_groq_key("gsk_bad")
    monkeypatch.setattr(enhance._session, "post",
                        lambda *a, **k: _Resp(ok=False, status=401))
    with pytest.raises(RuntimeError) as e:
        enhance.enhance("x")
    assert "inválida" in str(e.value)


def test_enhance_build_messages_structure():
    tpl = templates.get_template("standup")
    msgs = enhance.build_messages("transcript aqui", tpl, "notas", "contexto")
    assert msgs[0]["role"] == "system"
    assert msgs[1]["role"] == "user"
    assert tpl["structure"] in msgs[1]["content"]


# ── notes ─────────────────────────────────────────────────────────────────────

def test_note_create_and_get():
    nid = notes.create_note("Reunião X", "transcript...", "## Resumo", "one_on_one", "raw")
    assert isinstance(nid, int)
    n = notes.get_note(nid)
    assert n["title"] == "Reunião X"
    assert n["summary_markdown"] == "## Resumo"
    assert n["template_id"] == "one_on_one"


def test_note_list_desc():
    notes.create_note("Primeira")
    notes.create_note("Segunda")
    lst = notes.list_notes()
    assert len(lst) == 2
    titles = [n["title"] for n in lst]
    assert "Primeira" in titles and "Segunda" in titles


def test_note_update():
    nid = notes.create_note("Original")
    assert notes.update_note(nid, title="Novo título", summary_markdown="## X") is True
    n = notes.get_note(nid)
    assert n["title"] == "Novo título"
    assert n["summary_markdown"] == "## X"


def test_note_update_nonexistent():
    assert notes.update_note(99999, title="nada") is False


def test_note_delete():
    nid = notes.create_note("Apagar")
    assert notes.delete_note(nid) is True
    assert notes.get_note(nid) is None


def test_note_search():
    notes.create_note("Vendas Q3", "falamos de metas", "## resumo vendas")
    notes.create_note("Retro sprint", "outra coisa", "## retro")
    res = notes.search_notes("vendas")
    assert len(res) == 1
    assert res[0]["title"] == "Vendas Q3"


# ── bridge (integração das novas features) ────────────────────────────────────

def test_bridge_list_templates():
    api = bridge.CapyAPI()
    lst = api.list_templates()
    assert any(t["id"] == "general" for t in lst)


def test_bridge_save_template():
    api = bridge.CapyAPI()
    res = api.save_template("Bridge Tpl", "desc", "struct")
    assert res["ok"] is True
    assert res["template"]["id"] == "bridge_tpl"


def test_bridge_save_template_empty():
    api = bridge.CapyAPI()
    res = api.save_template("")
    assert res["ok"] is False


def test_bridge_enhance_no_key():
    api = bridge.CapyAPI()
    res = api.enhance_transcript("algo")
    assert res["ok"] is False
    assert "Groq" in res["reason"]


def test_bridge_enhance_and_save_note(monkeypatch):
    config.set_groq_key("gsk_ok")
    monkeypatch.setattr(enhance._session, "post",
                        lambda *a, **k: _Resp(200, payload={
                            "choices": [{"message": {"content": "## Notas"}}]}))
    api = bridge.CapyAPI()
    res = api.enhance_and_save_note("transcript completo", title="Call ACME",
                                    template_id="sales_call")
    assert res["ok"] is True
    assert res["markdown"] == "## Notas"
    saved = notes.get_note(res["note_id"])
    assert saved["title"] == "Call ACME"
    assert saved["summary_markdown"] == "## Notas"


def test_bridge_notes_crud():
    api = bridge.CapyAPI()
    nid = api.create_note("N1", "t", "## s")
    assert api.get_note(nid)["title"] == "N1"
    assert len(api.list_notes()) == 1
    assert api.update_note(nid, title="N2") is True
    assert api.get_note(nid)["title"] == "N2"
    assert api.delete_note(nid) is True
    assert api.list_notes() == []
