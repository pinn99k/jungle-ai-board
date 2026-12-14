import json
import os
import sqlite3
from pathlib import Path
from datetime import datetime, timedelta, timezone

import validate

DB_PATH = os.environ.get("DB_PATH", "board.db")
SCHEMA_PATH = Path(__file__).with_name("schema.sql")
SEOUL = timezone(timedelta(hours=9))  # 한국은 서머타임이 없어서 +9 고정 (Q12)

def connect():
    """DB 파일을 열고 연결(conn)을 돌려준다. 행을 이름으로 읽고 외래 키 검사를 켠 상태."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db(conn):
    """schema.sql을 실행해 테이블과 색인을 만든다. 이미 있으면 그대로 둔다."""
    conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))

def _now():
    """서울 시각을 'YYYY-MM-DDTHH:MM:SS' 글자로 돌려준다 (Q12). 저장 시각은 모두 이 함수로 정한다."""
    return datetime.now(SEOUL).strftime("%Y-%m-%dT%H:%M:%S")

def create_post(conn, title, body, author, tags):
    """글과 태그를 트랜잭션 하나로 저장하고 새 글 번호를 돌려준다.
    없는 태그는 새로 만들고, 대소문자만 다른 태그는 기존 것을 쓴다.
    입력이 규칙에 어긋나면 저장하지 않고 validate.ValidationError를 던진다."""
    title, body, author, tags = validate.clean_post(title, body, author, tags)
    created_at = _now()
    with conn:
        cur = conn.execute(
            "INSERT INTO posts (title, body, author, created_at) VALUES (?, ?, ?, ?)",
            (title, body, author, created_at),
        )
        post_id = cur.lastrowid
        for name in tags:
            conn.execute(
                "INSERT INTO tags (name) VALUES (?) ON CONFLICT(name) DO NOTHING",
                (name,),
            )
            tag_id = conn.execute(
                "SELECT id FROM tags WHERE name = ?", (name,)
            ).fetchone()["id"]
            conn.execute(
                "INSERT INTO post_tags (post_id, tag_id) VALUES (?, ?) "
                "ON CONFLICT DO NOTHING",
                (post_id, tag_id),
            )
    return post_id

def count_posts(conn):
    """저장된 글 개수를 돌려준다."""
    return conn.execute("SELECT COUNT(*) FROM posts").fetchone()[0]

def list_posts(conn):
    """글 목록을 최신순으로 돌려준다. 글마다 태그를 리스트로 붙이고, 본문은 뺀다."""
    rows = conn.execute(
        """
        SELECT p.id, p.title, p.author, p.created_at,
               json_group_array(t.name) FILTER (WHERE t.name IS NOT NULL) AS tags
        FROM posts p
        LEFT JOIN post_tags pt ON pt.post_id = p.id
        LEFT JOIN tags t ON t.id = pt.tag_id
        GROUP BY p.id
        ORDER BY p.id DESC
        """
    ).fetchall()
    return [{**dict(row), "tags": json.loads(row["tags"])} for row in rows]

def get_post(conn, post_id):
    """글 하나를 본문 · 태그 · 댓글(오래된 순)과 함께 돌려준다. 없으면 None."""
    row = conn.execute(
        """
        SELECT p.id, p.title, p.body, p.author, p.created_at,
               json_group_array(t.name) FILTER (WHERE t.name IS NOT NULL) AS tags
        FROM posts p
        LEFT JOIN post_tags pt ON pt.post_id = p.id
        LEFT JOIN tags t ON t.id = pt.tag_id
        WHERE p.id = ?
        GROUP BY p.id
        """,
        (post_id,),
    ).fetchone()
    if row is None:
        return None
    comments = conn.execute(
        "SELECT id, author, body, created_at FROM comments WHERE post_id = ? ORDER BY id",
        (post_id,),
    ).fetchall()
    return {
        **dict(row),
        "tags": json.loads(row["tags"]),
        "comments": [dict(c) for c in comments],
    }

def create_comment(conn, post_id, author, body):
    """글에 댓글을 저장하고 저장된 댓글을 돌려준다. 글이 없으면 저장하지 않고 None.
    입력이 규칙에 어긋나면 validate.ValidationError를 던진다."""
    author, body = validate.clean_comment(author, body)
    created_at = _now()
    with conn:
        if conn.execute("SELECT 1 FROM posts WHERE id = ?", (post_id,)).fetchone() is None:
            return None
        cur = conn.execute(
            "INSERT INTO comments (post_id, author, body, created_at) VALUES (?, ?, ?, ?)",
            (post_id, author, body, created_at),
        )
    return {"id": cur.lastrowid, "author": author, "body": body, "created_at": created_at}


if __name__ == "__main__":
    conn = connect()
    init_db(conn)
    rows = conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    print(DB_PATH, [row["name"] for row in rows])
    conn.close()