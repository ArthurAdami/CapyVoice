"""
notes.py — Modelo de notas de reunião (alinhado ao Granola §10)

Persiste notas estruturadas no mesmo SQLite do histórico (~/.capyvoice/usage.db),
numa tabela dedicada `notes`. Uma nota reúne: título, transcrição crua,
anotações cruas do usuário, notas enriquecidas (markdown), template e timestamps.

Reaproveita a conexão de usage.py para manter um único arquivo de banco.
"""

import json
import threading
import time

import usage

_lock = threading.Lock()


def _ensure_table(conn) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS notes (
            id               INTEGER PRIMARY KEY AUTOINCREMENT,
            title            TEXT,
            transcript       TEXT,
            raw_notes        TEXT    DEFAULT '',
            summary_markdown TEXT    DEFAULT '',
            template_id      TEXT    DEFAULT 'general',
            segments_json    TEXT    DEFAULT NULL,
            created_at       TEXT    DEFAULT (datetime('now', 'localtime')),
            updated_at       TEXT    DEFAULT (datetime('now', 'localtime'))
        );
        """
    )
    conn.commit()


def _db():
    conn = usage._db()
    _ensure_table(conn)
    return conn


def create_note(title: str, transcript: str = "", summary_markdown: str = "",
                template_id: str = "general", raw_notes: str = "",
                segments: list | None = None) -> int:
    """Cria uma nota e retorna seu id."""
    segments_json = json.dumps(segments, ensure_ascii=False) if segments else None
    with _lock:
        cur = _db().execute(
            "INSERT INTO notes (title, transcript, raw_notes, summary_markdown, "
            "template_id, segments_json) VALUES (?, ?, ?, ?, ?, ?)",
            (title, transcript, raw_notes, summary_markdown, template_id, segments_json),
        )
        _db().commit()
        return cur.lastrowid


def _row_to_dict(r) -> dict:
    return {
        "id": r[0],
        "title": r[1],
        "transcript": r[2],
        "raw_notes": r[3],
        "summary_markdown": r[4],
        "template_id": r[5],
        "created_at": r[6],
        "updated_at": r[7],
    }


_COLS = "id, title, transcript, raw_notes, summary_markdown, template_id, created_at, updated_at"


def list_notes(limit: int = 100) -> list[dict]:
    try:
        rows = _db().execute(
            f"SELECT {_COLS} FROM notes ORDER BY created_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [_row_to_dict(r) for r in rows]
    except Exception:
        return []


def get_note(note_id: int) -> dict | None:
    try:
        r = _db().execute(
            f"SELECT {_COLS} FROM notes WHERE id = ?", (note_id,)
        ).fetchone()
        return _row_to_dict(r) if r else None
    except Exception:
        return None


def update_note(note_id: int, *, title: str | None = None,
                summary_markdown: str | None = None,
                raw_notes: str | None = None,
                template_id: str | None = None) -> bool:
    """Atualiza campos não-nulos de uma nota. Retorna True se a nota existe."""
    sets, params = [], []
    if title is not None:
        sets.append("title = ?"); params.append(title)
    if summary_markdown is not None:
        sets.append("summary_markdown = ?"); params.append(summary_markdown)
    if raw_notes is not None:
        sets.append("raw_notes = ?"); params.append(raw_notes)
    if template_id is not None:
        sets.append("template_id = ?"); params.append(template_id)
    if not sets:
        return get_note(note_id) is not None

    sets.append("updated_at = datetime('now', 'localtime')")
    params.append(note_id)
    with _lock:
        cur = _db().execute(
            f"UPDATE notes SET {', '.join(sets)} WHERE id = ?", params
        )
        _db().commit()
        return cur.rowcount > 0


def delete_note(note_id: int) -> bool:
    with _lock:
        cur = _db().execute("DELETE FROM notes WHERE id = ?", (note_id,))
        _db().commit()
        return cur.rowcount > 0


def search_notes(query: str) -> list[dict]:
    q = f"%{query.strip().lower()}%"
    try:
        rows = _db().execute(
            f"SELECT {_COLS} FROM notes "
            "WHERE lower(title) LIKE ? OR lower(transcript) LIKE ? "
            "OR lower(summary_markdown) LIKE ? "
            "ORDER BY created_at DESC",
            (q, q, q),
        ).fetchall()
        return [_row_to_dict(r) for r in rows]
    except Exception:
        return []
