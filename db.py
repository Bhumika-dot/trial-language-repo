"""
SQLite database for chat history and metrics tracking.
"""
import sqlite3
import json
import time
from pathlib import Path
from threading import Lock

DB_PATH = Path(__file__).parent / "chat_history.db"
_lock = Lock()


def _get_conn():
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Create tables if they don't exist."""
    conn = _get_conn()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            sender_id TEXT NOT NULL,
            receiver_id TEXT NOT NULL,
            src_lang TEXT NOT NULL,
            tgt_lang TEXT NOT NULL,
            original_text TEXT,
            translated_text TEXT,
            audio_size_bytes INTEGER DEFAULT 0,
            stt_latency_ms REAL DEFAULT 0,
            translation_latency_ms REAL DEFAULT 0,
            tts_latency_ms REAL DEFAULT 0,
            total_latency_ms REAL DEFAULT 0,
            timestamp REAL NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS sessions (
            id TEXT PRIMARY KEY,
            sender_id TEXT NOT NULL,
            receiver_id TEXT NOT NULL,
            src_lang TEXT NOT NULL,
            tgt_lang TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            message_count INTEGER DEFAULT 0
        );
    """)
    conn.commit()
    conn.close()


def save_message(
    session_id: str,
    sender_id: str,
    receiver_id: str,
    src_lang: str,
    tgt_lang: str,
    original_text: str,
    translated_text: str,
    audio_size_bytes: int = 0,
    stt_latency_ms: float = 0,
    translation_latency_ms: float = 0,
    tts_latency_ms: float = 0,
    total_latency_ms: float = 0,
) -> int:
    """Save a converted message to the database. Returns message ID."""
    with _lock:
        conn = _get_conn()
        cursor = conn.execute(
            """INSERT INTO messages
               (session_id, sender_id, receiver_id, src_lang, tgt_lang,
                original_text, translated_text, audio_size_bytes,
                stt_latency_ms, translation_latency_ms, tts_latency_ms,
                total_latency_ms, timestamp)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                session_id, sender_id, receiver_id, src_lang, tgt_lang,
                original_text, translated_text, audio_size_bytes,
                stt_latency_ms, translation_latency_ms, tts_latency_ms,
                total_latency_ms, time.time(),
            ),
        )
        msg_id = cursor.lastrowid

        # Update session message count
        conn.execute(
            """UPDATE sessions SET message_count = message_count + 1 WHERE id = ?""",
            (session_id,),
        )
        conn.commit()
        conn.close()
        return msg_id


def save_session(
    session_id: str, sender_id: str, receiver_id: str,
    src_lang: str, tgt_lang: str,
):
    """Create or update a chat session."""
    with _lock:
        conn = _get_conn()
        conn.execute(
            """INSERT OR IGNORE INTO sessions (id, sender_id, receiver_id, src_lang, tgt_lang)
               VALUES (?, ?, ?, ?, ?)""",
            (session_id, sender_id, receiver_id, src_lang, tgt_lang),
        )
        conn.commit()
        conn.close()


def get_session_history(session_id: str, limit: int = 50) -> list:
    """Get chat history for a session."""
    conn = _get_conn()
    rows = conn.execute(
        """SELECT * FROM messages WHERE session_id = ?
           ORDER BY timestamp ASC LIMIT ?""",
        (session_id, limit),
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_session_metrics(session_id: str) -> dict:
    """Get aggregate metrics for a session."""
    conn = _get_conn()
    row = conn.execute(
        """SELECT
            COUNT(*) as total_messages,
            AVG(stt_latency_ms) as avg_stt_latency,
            AVG(translation_latency_ms) as avg_translation_latency,
            AVG(tts_latency_ms) as avg_tts_latency,
            AVG(total_latency_ms) as avg_total_latency,
            SUM(audio_size_bytes) as total_audio_bytes
        FROM messages WHERE session_id = ?""",
        (session_id,),
    ).fetchone()
    conn.close()
    return dict(row) if row else {}


def get_all_sessions() -> list:
    """Get all sessions."""
    conn = _get_conn()
    rows = conn.execute(
        "SELECT * FROM sessions ORDER BY created_at DESC"
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]
