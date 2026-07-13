"""
Минимальная БД для MVP — SQLite. В продакшене (см. раздел 2.1 ТЗ) стоит
перейти на PostgreSQL, а файлы заявителя (raw base64) выносить в S3/MinIO,
храня в БД только текстовые извлечения и ссылки на файлы.
"""
import json
import sqlite3
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

DB_PATH = Path(__file__).parent / "data" / "applications.db"
DB_PATH.parent.mkdir(exist_ok=True)


@contextmanager
def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db():
    with get_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS applications (
                id TEXT PRIMARY KEY,
                status TEXT NOT NULL DEFAULT 'draft',
                conversation TEXT NOT NULL DEFAULT '[]',
                profile TEXT,
                screening TEXT,
                report TEXT,
                round_number INTEGER NOT NULL DEFAULT 0,
                created_at REAL NOT NULL,
                updated_at REAL NOT NULL
            )
            """
        )


def create_application() -> str:
    app_id = str(uuid.uuid4())
    now = time.time()
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO applications (id, status, conversation, created_at, updated_at) VALUES (?, 'draft', '[]', ?, ?)",
            (app_id, now, now),
        )
    return app_id


def get_application(app_id: str):
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM applications WHERE id = ?", (app_id,)).fetchone()
        return dict(row) if row else None


def list_applications():
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT id, status, profile, round_number, updated_at FROM applications ORDER BY updated_at DESC"
        ).fetchall()
    result = []
    for r in rows:
        d = dict(r)
        company_name = None
        if d.get("profile"):
            try:
                profile = json.loads(d["profile"])
                company_name = (
                    profile.get("extracted_fields", {}).get("company_name", {}).get("value")
                )
            except (json.JSONDecodeError, AttributeError):
                pass
        result.append(
            {
                "id": d["id"],
                "status": d["status"],
                "company_name": company_name,
                "round_number": d["round_number"],
                "updated_at": d["updated_at"],
            }
        )
    return result


def update_application(app_id: str, **fields):
    if not fields:
        return
    fields["updated_at"] = time.time()
    columns = ", ".join(f"{k} = ?" for k in fields)
    values = list(fields.values()) + [app_id]
    with get_conn() as conn:
        conn.execute(f"UPDATE applications SET {columns} WHERE id = ?", values)


def append_conversation(app_id: str, message: dict):
    app = get_application(app_id)
    conv = json.loads(app["conversation"]) if app and app["conversation"] else []
    conv.append(message)
    update_application(app_id, conversation=json.dumps(conv, ensure_ascii=False))
    return conv
