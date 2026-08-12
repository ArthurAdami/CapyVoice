"""Testes de usage.py — histórico SQLite."""
import usage


def test_save_and_get_history():
    usage.save_transcription("olá mundo", 1.5, "groq")
    usage.save_transcription("segunda", 2.0, "local")
    hist = usage.get_history(30)
    assert len(hist) == 2
    # Ordem DESC (mais recente primeiro)
    texts = [h["text"] for h in hist]
    assert "segunda" in texts and "olá mundo" in texts
    assert hist[0]["duration"] in (1.5, 2.0)


def test_get_history_empty():
    assert usage.get_history(30) == []


def test_search_history():
    usage.save_transcription("comprar leite", 1.0, "groq")
    usage.save_transcription("reunião importante", 1.0, "groq")
    usage.save_transcription("outro leite qualquer", 1.0, "groq")
    res = usage.search_history("leite")
    assert len(res) == 2
    # search_history retorna ordem ASC (cronológica)
    assert res[0]["text"] == "comprar leite"


def test_search_case_insensitive():
    usage.save_transcription("Palavra Maiúscula", 1.0, "groq")
    assert len(usage.search_history("palavra")) == 1
    assert len(usage.search_history("MAIÚSCULA")) == 1


def test_clear_history():
    usage.save_transcription("apagar", 1.0, "groq")
    assert len(usage.get_history(30)) == 1
    usage.clear_history()
    assert usage.get_history(30) == []


def test_save_with_segments():
    usage.save_transcription("com segmentos", 1.0, "groq",
                             source="meeting", segments=[{"speaker": "A", "text": "oi"}])
    # Reunião não entra no histórico de ditados — vai para a seção de reuniões.
    assert usage.get_history(30) == []
    meetings = usage.get_meetings(90)
    assert len(meetings) == 1
    assert meetings[0]["model"] == "groq"


def test_meetings_separated_from_history():
    usage.save_transcription("ditado normal", 1.0, "local")
    usage.save_transcription("reunião importante", 5.0, "meeting", source="meeting")

    hist = usage.get_history(30)
    meetings = usage.get_meetings(90)
    assert [h["text"] for h in hist] == ["ditado normal"]
    assert [m["text"] for m in meetings] == ["reunião importante"]


def test_clear_history_keeps_meetings():
    usage.save_transcription("ditado", 1.0, "local")
    usage.save_transcription("reunião", 5.0, "meeting", source="meeting")
    usage.clear_history()
    assert usage.get_history(30) == []
    assert len(usage.get_meetings(90)) == 1


def test_clear_meetings_keeps_history():
    usage.save_transcription("ditado", 1.0, "local")
    usage.save_transcription("reunião", 5.0, "meeting", source="meeting")
    usage.clear_meetings()
    assert len(usage.get_history(30)) == 1
    assert usage.get_meetings(90) == []


def test_save_returns_id_and_get_meeting():
    mid = usage.save_transcription("reunião alfa", 12.0, "meeting", source="meeting")
    assert isinstance(mid, int) and mid > 0
    m = usage.get_meeting(mid)
    assert m is not None
    assert m["id"] == mid
    assert m["text"] == "reunião alfa"


def test_get_meeting_ignores_non_meeting():
    did = usage.save_transcription("ditado normal", 1.0, "local")
    assert usage.get_meeting(did) is None   # não é reunião


def test_get_meetings_includes_id():
    usage.save_transcription("reunião beta", 3.0, "meeting", source="meeting")
    meetings = usage.get_meetings(90)
    assert meetings and "id" in meetings[0]


def test_get_usage_stats_via_history():
    usage.save_transcription("a", 30.0, "groq")
    usage.save_transcription("b", 30.0, "groq")
    hist = usage.get_history(9999)
    total = sum(h["duration"] for h in hist)
    assert total == 60.0
