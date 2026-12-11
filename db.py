import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from seed import POSTS

DATA = Path(__file__).resolve().parent / "data"


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@contextmanager
def connect():
    DATA.mkdir(exist_ok=True)
    conn = sqlite3.connect(DATA / "board.sqlite3", timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def init_db():
    with connect() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS posts (
                id INTEGER PRIMARY KEY, title TEXT NOT NULL, body TEXT NOT NULL,
                author TEXT NOT NULL, tags TEXT NOT NULL, created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS comments (
                id INTEGER PRIMARY KEY, post_id INTEGER NOT NULL REFERENCES posts(id),
                body TEXT NOT NULL, author TEXT NOT NULL, created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY, run_id TEXT, kind TEXT NOT NULL,
                name TEXT NOT NULL, ok INTEGER NOT NULL, detail TEXT, created_at TEXT NOT NULL
            );
        """)
        conn.execute("BEGIN IMMEDIATE")
        if not conn.execute("SELECT 1 FROM posts LIMIT 1").fetchone():
            for index, (title, tags, body, comment) in enumerate(POSTS, 1):
                stamp = f"2026-08-{(index - 1) % 15 + 1:02d}T09:00:00+00:00"
                post_id = insert_post(conn, title, body, f"student{index:02d}", tags.split(","), stamp)
                conn.execute(
                    "INSERT INTO comments(post_id, body, author, created_at) VALUES (?, ?, ?, ?)",
                    (post_id, comment, "jungle-mentor", stamp),
                )


def insert_post(conn, title, body, author, tags, stamp):
    return conn.execute(
        "INSERT INTO posts(title, body, author, tags, created_at) VALUES (?, ?, ?, ?, ?)",
        (title, body, author, json.dumps(tags, ensure_ascii=False), stamp),
    ).lastrowid


def read_posts(post_id=None, with_comments=False):
    where = " WHERE id = ?" if post_id is not None else ""
    params = (post_id,) if post_id is not None else ()
    with connect() as conn:
        conn.execute("BEGIN")
        posts = [dict(row) for row in conn.execute("SELECT * FROM posts" + where + " ORDER BY id DESC", params)]
        for item in posts:
            item["tags"] = json.loads(item["tags"])
            if with_comments:
                rows = conn.execute(
                    "SELECT * FROM comments WHERE post_id = ? ORDER BY id", (item["id"],)
                )
                item["comments"] = [dict(row) for row in rows]
    return posts


def get_post(post_id):
    rows = read_posts(post_id=post_id, with_comments=True)
    if not rows:
        raise LookupError("해당 게시글을 찾을 수 없어요.")
    return rows[0]


def log(kind, name, ok, detail="", run_id=None):
    with connect() as conn:
        conn.execute(
            "INSERT INTO events(run_id, kind, name, ok, detail, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (run_id, kind, name, ok, detail, now()),
        )
