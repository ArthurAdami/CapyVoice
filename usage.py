"""
usage.py — Histórico local de transcrições (SQLite)

Armazena transcrições em ~/.capyvoice/usage.db para consulta no histórico.
"""

import json
import sqlite3
import os
import threading
from typing import Optional

import config

# ── Caminhos ──────────────────────────────────────────────────────────────────

_DB_PATH = os.path.join(config.DATA_DIR, "usage.db")
_lock    = threading.Lock()


# ── Banco de dados ────────────────────────────────────────────────────────────

def _get_conn() -> sqlite3.Connection:
    os.makedirs(config.DATA_DIR, exist_ok=True)
    conn = sqlite3.connect(_DB_PATH, check_same_thread=False)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS transcriptions (
            id               INTEGER PRIMARY KEY AUTOINCREMENT,
            text             TEXT,
            duration_seconds REAL,
            model_used       TEXT,
            source           TEXT    DEFAULT 'normal',
            segments_json    TEXT    DEFAULT NULL,
            created_at       TEXT    DEFAULT (datetime('now', 'localtime'))
        );
    """)
    conn.commit()
    # Migrations para bancos existentes (ignora se coluna já existe)
    for migration in [
        "ALTER TABLE transcriptions ADD COLUMN source TEXT DEFAULT 'normal'",
        "ALTER TABLE transcriptions ADD COLUMN segments_json TEXT DEFAULT NULL",
    ]:
        try:
            conn.execute(migration)
            conn.commit()
        except Exception:
            pass
    return conn


_conn: Optional[sqlite3.Connection] = None

def _db() -> sqlite3.Connection:
    global _conn
    if _conn is None:
        _conn = _get_conn()
    return _conn


# ── API pública ───────────────────────────────────────────────────────────────

# ── Histórico de transcrições ────────────────────────────────────────────────

def save_transcription(
    text: str, duration_seconds: float, model_used: str,
    source: str = "normal", segments: list | None = None,
) -> int | None:
    """Salva a transcrição e retorna o id da linha (ou None em falha)."""
    segments_json = json.dumps(segments, ensure_ascii=False) if segments else None
    with _lock:
        cur = _db().execute(
            "INSERT INTO transcriptions (text, duration_seconds, model_used, source, segments_json) VALUES (?, ?, ?, ?, ?)",
            (text, duration_seconds, model_used, source, segments_json)
        )
        _db().commit()
        return cur.lastrowid


def get_meeting(meeting_id: int) -> dict | None:
    """Uma reunião específica pelo id (para a tela de detalhe)."""
    try:
        row = _db().execute("""
            SELECT id, text, duration_seconds, model_used, created_at
            FROM   transcriptions
            WHERE  id = ? AND source = 'meeting'
        """, (meeting_id,)).fetchone()
        if not row:
            return None
        return {
            "id": row[0], "text": row[1], "duration": row[2],
            "model": row[3], "created_at": row[4],
        }
    except Exception:
        return None


def get_history(days: int = 30) -> list[dict]:
    """Histórico de ditados. Exclui reuniões — elas têm sua própria seção."""
    try:
        rows = _db().execute("""
            SELECT text, duration_seconds, model_used, created_at
            FROM   transcriptions
            WHERE  created_at >= datetime('now', 'localtime', ?)
              AND  (source IS NULL OR source != 'meeting')
            ORDER  BY created_at DESC
        """, (f"-{days} days",)).fetchall()
        return [
            {"text": r[0], "duration": r[1], "model": r[2], "created_at": r[3]}
            for r in rows
        ]
    except Exception:
        return []


def get_meetings(days: int = 90) -> list[dict]:
    """Transcrições de reunião (source='meeting'), mais recentes primeiro."""
    try:
        rows = _db().execute("""
            SELECT id, text, duration_seconds, model_used, created_at
            FROM   transcriptions
            WHERE  source = 'meeting'
              AND  created_at >= datetime('now', 'localtime', ?)
            ORDER  BY created_at DESC
        """, (f"-{days} days",)).fetchall()
        return [
            {"id": r[0], "text": r[1], "duration": r[2], "model": r[3], "created_at": r[4]}
            for r in rows
        ]
    except Exception:
        return []


def search_history(query: str) -> list[dict]:
    """
    Busca transcrições que contenham a palavra em todo o histórico.
    Retorna em ordem cronológica (mais antigo primeiro).
    """
    try:
        rows = _db().execute("""
            SELECT text, duration_seconds, model_used, created_at
            FROM   transcriptions
            WHERE  lower(text) LIKE ?
            ORDER  BY created_at ASC
        """, (f"%{query.strip().lower()}%",)).fetchall()
        return [
            {"text": r[0], "duration": r[1], "model": r[2], "created_at": r[3]}
            for r in rows
        ]
    except Exception:
        return []


def clear_history() -> None:
    """Apaga só os ditados — mantém as reuniões (têm limpeza própria)."""
    with _lock:
        _db().execute(
            "DELETE FROM transcriptions WHERE source IS NULL OR source != 'meeting'"
        )
        _db().commit()


def clear_meetings() -> None:
    """Apaga só as transcrições de reunião."""
    with _lock:
        _db().execute("DELETE FROM transcriptions WHERE source = 'meeting'")
        _db().commit()
