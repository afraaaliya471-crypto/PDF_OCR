"""
Lightweight SQLite persistence for the prototype.

Two tables:
  - documents: one row per uploaded file (metadata + OCR result)
  - reviews:   one row per confirmed review (corrected fields + line items)

SQLite is built into Python — no install needed, perfect for prototyping.
Swap for PostgreSQL when moving to production.
"""
import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "storage" / "intake.db"
DB_PATH.parent.mkdir(parents=True, exist_ok=True)


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


@contextmanager
def get_db():
    conn = _connect()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    with get_db() as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS documents (
                id           TEXT PRIMARY KEY,
                filename     TEXT NOT NULL,
                page_count   INTEGER NOT NULL,
                pages_json   TEXT NOT NULL,
                fields_json  TEXT NOT NULL,
                line_items_json TEXT NOT NULL,
                created_at   TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS reviews (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                document_id  TEXT NOT NULL REFERENCES documents(id),
                fields_json  TEXT NOT NULL,
                line_items_json TEXT NOT NULL,
                reviewed_at  TEXT NOT NULL DEFAULT (datetime('now'))
            );
        """)


def save_document(doc_id: str, filename: str, page_count: int,
                  pages: list, fields: dict, line_items: list) -> None:
    with get_db() as db:
        db.execute(
            """INSERT OR REPLACE INTO documents
               (id, filename, page_count, pages_json, fields_json, line_items_json)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (doc_id, filename, page_count,
             json.dumps(pages), json.dumps(fields), json.dumps(line_items)),
        )


def get_document(doc_id: str) -> dict | None:
    with get_db() as db:
        row = db.execute(
            "SELECT * FROM documents WHERE id = ?", (doc_id,)
        ).fetchone()
    if row is None:
        return None
    return {
        "document_id": row["id"],
        "filename": row["filename"],
        "page_count": row["page_count"],
        "pages": json.loads(row["pages_json"]),
        "fields": json.loads(row["fields_json"]),
        "line_items": json.loads(row["line_items_json"]),
        "created_at": row["created_at"],
    }


def save_review(doc_id: str, fields: dict, line_items: list) -> int:
    with get_db() as db:
        cursor = db.execute(
            """INSERT INTO reviews (document_id, fields_json, line_items_json)
               VALUES (?, ?, ?)""",
            (doc_id, json.dumps(fields), json.dumps(line_items)),
        )
        return cursor.lastrowid


def get_review(doc_id: str) -> dict | None:
    with get_db() as db:
        row = db.execute(
            "SELECT * FROM reviews WHERE document_id = ? ORDER BY reviewed_at DESC LIMIT 1",
            (doc_id,),
        ).fetchone()
    if row is None:
        return None
    return {
        "review_id": row["id"],
        "document_id": row["document_id"],
        "fields": json.loads(row["fields_json"]),
        "line_items": json.loads(row["line_items_json"]),
        "reviewed_at": row["reviewed_at"],
    }


def list_documents(limit: int = 50) -> list[dict]:
    with get_db() as db:
        rows = db.execute(
            """SELECT d.id, d.filename, d.page_count, d.created_at,
                      (SELECT reviewed_at FROM reviews WHERE document_id = d.id
                       ORDER BY reviewed_at DESC LIMIT 1) AS reviewed_at
               FROM documents d ORDER BY d.created_at DESC LIMIT ?""",
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]
