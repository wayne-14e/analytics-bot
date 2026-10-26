"""
database.py — SQLite persistence layer for the Telegram Analytics Bot.

Stores channel posts and exposes helpers used by the report command.
"""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any

# ── Constants ────────────────────────────────────────────────────────────────

DB_PATH = Path(__file__).parent / "analytics.db"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS posts (
    message_id   INTEGER PRIMARY KEY,
    date         TEXT    NOT NULL,           -- ISO-8601 timestamp
    post_type    TEXT    NOT NULL DEFAULT 'text',
    views        INTEGER NOT NULL DEFAULT 0,
    reactions    INTEGER NOT NULL DEFAULT 0
);
"""


# ── Connection helper ────────────────────────────────────────────────────────

@contextmanager
def _connection():
    """Yield an auto-committing SQLite connection."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


# ── Lifecycle ────────────────────────────────────────────────────────────────

def init_db() -> None:
    """Create the posts table if it does not already exist."""
    with _connection() as conn:
        conn.execute(_SCHEMA)


# ── Write operations ────────────────────────────────────────────────────────

def upsert_post(
    message_id: int,
    date: datetime,
    post_type: str = "text",
    views: int = 0,
    reactions: int = 0,
) -> None:
    """Insert a new post or update view/reaction counts for an existing one.

    Uses SQLite ``INSERT … ON CONFLICT`` so that the same message_id is
    never duplicated.  On conflict the counters are *replaced* with the
    latest values (Telegram always sends absolute counts, not deltas).
    """
    with _connection() as conn:
        conn.execute(
            """
            INSERT INTO posts (message_id, date, post_type, views, reactions)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(message_id) DO UPDATE SET
                views     = excluded.views,
                reactions = excluded.reactions
            """,
            (message_id, date.isoformat(), post_type, views, reactions),
        )


# ── Read operations (used by /report) ───────────────────────────────────────

def total_posts() -> int:
    """Return the total number of tracked posts."""
    with _connection() as conn:
        row = conn.execute("SELECT COUNT(*) AS cnt FROM posts").fetchone()
        return row["cnt"]


def total_views_reactions() -> tuple[int, int]:
    """Return *(total_views, total_reactions)* across all posts."""
    with _connection() as conn:
        row = conn.execute(
            "SELECT COALESCE(SUM(views), 0)     AS v, "
            "       COALESCE(SUM(reactions), 0)  AS r "
            "FROM posts"
        ).fetchone()
        return row["v"], row["r"]


def top_posts(n: int = 3) -> list[dict[str, Any]]:
    """Return the *n* most popular posts sorted by ``views + reactions``."""
    with _connection() as conn:
        rows = conn.execute(
            """
            SELECT message_id, date, post_type, views, reactions,
                   (views + reactions) AS score
            FROM   posts
            ORDER  BY score DESC
            LIMIT  ?
            """,
            (n,),
        ).fetchall()
        return [dict(row) for row in rows]


def post_type_breakdown() -> dict[str, int]:
    """Return a mapping ``{post_type: count}`` for every stored type."""
    with _connection() as conn:
        rows = conn.execute(
            "SELECT post_type, COUNT(*) AS cnt FROM posts GROUP BY post_type"
        ).fetchall()
        return {row["post_type"]: row["cnt"] for row in rows}
