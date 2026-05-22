from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterable

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "video_generator.db"


def dict_factory(cursor: sqlite3.Cursor, row: tuple[Any, ...]) -> dict[str, Any]:
    return {col[0]: row[idx] for idx, col in enumerate(cursor.description)}


@contextmanager
def get_conn() -> Iterable[sqlite3.Connection]:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = dict_factory
    try:
        yield conn
    finally:
        conn.commit()
        conn.close()


def init_db() -> None:
    with get_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS projects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                niche TEXT NOT NULL,
                audience TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'novo',
                thumbnail TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS trends (
                project_id INTEGER PRIMARY KEY,
                data TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS scripts (
                project_id INTEGER PRIMARY KEY,
                data TEXT NOT NULL,
                settings TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS media_configs (
                project_id INTEGER PRIMARY KEY,
                data TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS renders (
                project_id INTEGER PRIMARY KEY,
                status TEXT NOT NULL DEFAULT 'idle',
                progress REAL NOT NULL DEFAULT 0,
                eta_seconds INTEGER,
                logs TEXT NOT NULL DEFAULT '[]',
                output_video TEXT,
                metadata TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE
            );
            """
        )


def fetch_one(query: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
    with get_conn() as conn:
        return conn.execute(query, params).fetchone()


def fetch_all(query: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
    with get_conn() as conn:
        return conn.execute(query, params).fetchall()


def execute(query: str, params: tuple[Any, ...] = ()) -> int:
    with get_conn() as conn:
        cur = conn.execute(query, params)
        return cur.lastrowid


def upsert_json(table: str, project_id: int, data: dict[str, Any], extra_column: str | None = None, extra_value: str | None = None) -> None:
    payload = json.dumps(data, ensure_ascii=False)
    with get_conn() as conn:
        columns = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}
        has_updated_at = "updated_at" in columns
        if extra_column is None:
            if has_updated_at:
                conn.execute(
                    f"""
                    INSERT INTO {table}(project_id, data, updated_at)
                    VALUES (?, ?, CURRENT_TIMESTAMP)
                    ON CONFLICT(project_id) DO UPDATE SET
                        data=excluded.data,
                        updated_at=CURRENT_TIMESTAMP
                    """,
                    (project_id, payload),
                )
            else:
                conn.execute(
                    f"""
                    INSERT INTO {table}(project_id, data)
                    VALUES (?, ?)
                    ON CONFLICT(project_id) DO UPDATE SET
                        data=excluded.data
                    """,
                    (project_id, payload),
                )
        else:
            if has_updated_at:
                conn.execute(
                    f"""
                    INSERT INTO {table}(project_id, data, {extra_column}, updated_at)
                    VALUES (?, ?, ?, CURRENT_TIMESTAMP)
                    ON CONFLICT(project_id) DO UPDATE SET
                        data=excluded.data,
                        {extra_column}=excluded.{extra_column},
                        updated_at=CURRENT_TIMESTAMP
                    """,
                    (project_id, payload, extra_value),
                )
            else:
                conn.execute(
                    f"""
                    INSERT INTO {table}(project_id, data, {extra_column})
                    VALUES (?, ?, ?)
                    ON CONFLICT(project_id) DO UPDATE SET
                        data=excluded.data,
                        {extra_column}=excluded.{extra_column}
                    """,
                    (project_id, payload, extra_value),
                )


def read_json(table: str, project_id: int) -> dict[str, Any] | None:
    row = fetch_one(f"SELECT data FROM {table} WHERE project_id = ?", (project_id,))
    if not row:
        return None
    return json.loads(row["data"])


def update_project_status(project_id: int, status: str, thumbnail: str | None = None) -> None:
    with get_conn() as conn:
        if thumbnail is None:
            conn.execute(
                "UPDATE projects SET status = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                (status, project_id),
            )
        else:
            conn.execute(
                "UPDATE projects SET status = ?, thumbnail = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                (status, thumbnail, project_id),
            )


def append_render_log(project_id: int, line: str) -> None:
    row = fetch_one("SELECT logs FROM renders WHERE project_id = ?", (project_id,))
    logs = json.loads(row["logs"]) if row and row["logs"] else []
    logs.append(line)
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO renders(project_id, logs, updated_at)
            VALUES (?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(project_id) DO UPDATE SET
                logs = excluded.logs,
                updated_at = CURRENT_TIMESTAMP
            """,
            (project_id, json.dumps(logs, ensure_ascii=False)),
        )


def set_render_state(
    project_id: int,
    *,
    status: str,
    progress: float,
    eta_seconds: int | None = None,
    output_video: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> None:
    existing = fetch_one("SELECT logs FROM renders WHERE project_id = ?", (project_id,))
    logs = existing["logs"] if existing else "[]"
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO renders(project_id, status, progress, eta_seconds, logs, output_video, metadata, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(project_id) DO UPDATE SET
                status=excluded.status,
                progress=excluded.progress,
                eta_seconds=excluded.eta_seconds,
                logs=excluded.logs,
                output_video=COALESCE(excluded.output_video, renders.output_video),
                metadata=COALESCE(excluded.metadata, renders.metadata),
                updated_at=CURRENT_TIMESTAMP
            """,
            (
                project_id,
                status,
                progress,
                eta_seconds,
                logs,
                output_video,
                json.dumps(metadata, ensure_ascii=False) if metadata else None,
            ),
        )
