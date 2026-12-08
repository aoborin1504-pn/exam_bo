# database.py
import sqlite3
from contextlib import contextmanager

DB_PATH = "exam_bot.db"

def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS answers (
                user_id   INTEGER NOT NULL,
                question  INTEGER NOT NULL,
                text      TEXT NOT NULL,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (user_id, question)
            )
        """)
        conn.commit()

@contextmanager
def get_conn():
    conn = sqlite3.connect(DB_PATH)
    try:
        yield conn
    finally:
        conn.close()

def save_answer(user_id: int, question: int, text: str):
    with get_conn() as conn:
        conn.execute("""
            INSERT INTO answers(user_id, question, text)
            VALUES (?, ?, ?)
            ON CONFLICT(user_id, question) DO UPDATE SET
                text = excluded.text,
                updated_at = CURRENT_TIMESTAMP
        """, (user_id, question, text))
        conn.commit()

def get_answer(user_id: int, question: int):
    with get_conn() as conn:
        cur = conn.execute(
            "SELECT text FROM answers WHERE user_id=? AND question=?",
            (user_id, question),
        )
        row = cur.fetchone()
        return row[0] if row else None

def get_answered_questions(user_id: int):
    with get_conn() as conn:
        cur = conn.execute(
            "SELECT question FROM answers WHERE user_id=? ORDER BY question",
            (user_id,),
        )
        return [r[0] for r in cur.fetchall()]

def count_answered(user_id: int) -> int:
    with get_conn() as conn:
        cur = conn.execute("SELECT COUNT(*) FROM answers WHERE user_id=?", (user_id,))
        return cur.fetchone()[0]
