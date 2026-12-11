import json
import sqlite3
from datetime import datetime
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "board.db"


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_connection()
    try:
        with conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS posts(
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    body TEXT NOT NULL,
                    author TEXT NOT NULL,
                    tags TEXT NOT NULL DEFAULT '[]',
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS comments(
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    post_id INTEGER NOT NULL,
                    author TEXT NOT NULL,
                    body TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (post_id) REFERENCES posts (id) ON DELETE CASCADE                
                )    
                """
            )
    finally:
        conn.close()


def _row_to_post(row):
    post = dict(row)
    post["tags"] = json.loads(post["tags"])
    return post


def get_posts():
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM posts ORDER BY id DESC").fetchall()
        return [_row_to_post(row) for row in rows]
    finally:
        conn.close()


def get_post(post_id):
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM posts WHERE id = ?", (post_id,)).fetchone()
        if row is None:
            return None

        post = _row_to_post(row)
        comment_rows = conn.execute(
            "SELECT * FROM comments WHERE post_id = ? ORDER BY id ASC",
            (post_id,),
        ).fetchall()
        post["comments"] = [dict(c) for c in comment_rows]
        return post
    finally:
        conn.close()


def create_post(title, body, author, tags=None, created_at=None):
    tags = tags or []
    created_at = created_at or datetime.now().isoformat(timespec="seconds")

    conn = get_connection()
    try:
        with conn:
            cursor = conn.execute(
                """
                INSERT INTO posts (title, body, author, tags, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (title, body, author, json.dumps(tags, ensure_ascii=False), created_at),
            )
            post_id = cursor.lastrowid
    finally:
        conn.close()

    return get_post(post_id)


def create_comment(post_id, author, body, created_at=None):
    created_at = created_at or datetime.now().isoformat(timespec="seconds")

    conn = get_connection()
    try:
        with conn:
            cursor = conn.execute(
                """
                INSERT INTO comments (post_id, author, body, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (post_id, author, body, created_at),
            )
            comment_id = cursor.lastrowid
        row = conn.execute(
            "SELECT * FROM comments WHERE id = ?", (comment_id,)
        ).fetchone()
        return dict(row)
    finally:
        conn.close()
