import json
import os
import re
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
        _mark_for_index(conn, post_id)
    return post_id

def count_posts(conn):
    """저장된 글 개수를 돌려준다."""
    return conn.execute("SELECT COUNT(*) FROM posts").fetchone()[0]

# 글 + 태그 배열을 한 번에 읽는 공통 조각. list_posts · search_posts · get_post가 같이 쓴다 (알려주기 #3)
_TAGS_COLUMN = "json_group_array(t.name) FILTER (WHERE t.name IS NOT NULL) AS tags"
_FROM_POSTS_WITH_TAGS = """
    FROM posts p
    LEFT JOIN post_tags pt ON pt.post_id = p.id
    LEFT JOIN tags t ON t.id = pt.tag_id
"""

def _with_tags(row):
    """조회한 줄을 dict로 바꾸고, JSON 글자로 온 태그를 파이썬 리스트로 바꾼다 (Q9)."""
    return {**dict(row), "tags": json.loads(row["tags"])}

def list_posts(conn):
    """글 목록을 최신순으로 돌려준다. 글마다 태그를 리스트로 붙이고, 본문은 뺀다."""
    rows = conn.execute(
        "SELECT p.id, p.title, p.author, p.created_at, " + _TAGS_COLUMN
        + _FROM_POSTS_WITH_TAGS
        + "GROUP BY p.id ORDER BY p.id DESC"
    ).fetchall()
    return [_with_tags(row) for row in rows]

def search_posts(conn, keyword=None, tag=None, since=None, until=None, limit=20):
    """키워드(제목 · 본문), 태그, 작성일 범위로 글을 찾아 최신순으로 돌려준다. 빈 조건은 거르지 않는다.
    입력이 규칙에 어긋나면 validate.ValidationError를 던진다."""
    keyword, tag, since, until, limit = validate.clean_search(keyword, tag, since, until, limit)
    # LIKE에서 %와 _는 "아무 글자"라는 명령이라, 검색어 속 글자는 글자 그대로 찾게 막는다
    pattern = None
    if keyword:
        pattern = "%" + re.sub(r"([\\%_])", r"\\\1", keyword) + "%"
    rows = conn.execute(
        "SELECT p.id, p.title, p.author, p.created_at, " + _TAGS_COLUMN
        + _FROM_POSTS_WITH_TAGS
        + """
        WHERE (:pattern IS NULL OR p.title LIKE :pattern ESCAPE '\\' OR p.body LIKE :pattern ESCAPE '\\')
          AND (:tag IS NULL OR p.id IN (
                SELECT pt2.post_id FROM post_tags pt2 JOIN tags t2 ON t2.id = pt2.tag_id
                WHERE t2.name = :tag))
          AND (:since IS NULL OR p.created_at >= :since)
          AND (:until IS NULL OR p.created_at < date(:until, '+1 day'))
        GROUP BY p.id ORDER BY p.id DESC LIMIT :limit
        """,
        {"pattern": pattern, "tag": tag, "since": since, "until": until, "limit": limit},
    ).fetchall()
    return [_with_tags(row) for row in rows]

def suggest_tags(conn, title, body, limit=5):
    """제목 · 본문에 이름이 나오는 기존 태그를 많이 쓰인 순으로 돌려준다. 새 태그는 지어내지 않는다.
    영문 · 숫자 태그는 단어 경계로 맞춘다('C'가 'TCP' 안에서 걸리지 않게)."""
    title, body, limit = validate.clean_suggest(title, body, limit)
    text = f"{title}\n{body}".lower()
    rows = conn.execute(
        """
        SELECT t.name, COUNT(pt.post_id) AS uses
        FROM tags t LEFT JOIN post_tags pt ON pt.tag_id = t.id
        GROUP BY t.id ORDER BY uses DESC, t.name
        """
    ).fetchall()
    found = []
    for row in rows:
        if re.search(r"(?<![a-z0-9])" + re.escape(row["name"].lower()) + r"(?![a-z0-9])", text):
            found.append({"name": row["name"], "uses": row["uses"]})
    return found[:limit]

def get_post(conn, post_id):
    """글 하나를 본문 · 태그 · 댓글(오래된 순)과 함께 돌려준다. 없으면 None."""
    row = conn.execute(
        "SELECT p.id, p.title, p.body, p.author, p.created_at, " + _TAGS_COLUMN
        + _FROM_POSTS_WITH_TAGS
        + "WHERE p.id = ? GROUP BY p.id",
        (post_id,),
    ).fetchone()
    if row is None:
        return None
    comments = conn.execute(
        "SELECT id, author, body, created_at FROM comments WHERE post_id = ? ORDER BY id",
        (post_id,),
    ).fetchall()
    return {**_with_tags(row), "comments": [dict(c) for c in comments]}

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
        _mark_for_index(conn, post_id)  # 댓글도 RAG 문서의 일부라 다시 색인해야 한다
    return {"id": cur.lastrowid, "author": author, "body": body, "created_at": created_at}


def _mark_for_index(conn, post_id):
    """색인 메모를 적는다. 저장 트랜잭션 안에서만 부른다 (저장되면 메모도 반드시 남게). 이미 있으면 그대로."""
    conn.execute("INSERT OR IGNORE INTO index_queue (post_id) VALUES (?)", (post_id,))

def take_index_queue(conn):
    """색인 메모를 전부 떼어 가며 글 번호 목록을 돌려준다. 지우기와 읽기가 한 문장이라 동시에 와도 한쪽만 가져간다."""
    with conn:
        rows = conn.execute("DELETE FROM index_queue RETURNING post_id").fetchall()
    return [row["post_id"] for row in rows]

def put_back_index_queue(conn, post_ids):
    """색인에 실패한 글 번호를 메모로 되돌린다. 다음 검색이 다시 시도한다."""
    with conn:
        conn.executemany("INSERT OR IGNORE INTO index_queue (post_id) VALUES (?)", [(i,) for i in post_ids])

def chunk_hashes(conn):
    """색인된 글마다 문서 지문을 {글 번호: doc_hash}로 돌려준다. 색인 안 된 글은 빠진다."""
    rows = conn.execute("SELECT DISTINCT post_id, doc_hash FROM chunks").fetchall()
    return {row["post_id"]: row["doc_hash"] for row in rows}

def replace_chunks(conn, post_id, doc_hash, chunks):
    """글 하나의 조각을 지우고 새 조각으로 바꾼다. chunks = [(text, vector 바이트), ...]. 트랜잭션 하나."""
    with conn:
        conn.execute("DELETE FROM chunks WHERE post_id = ?", (post_id,))
        conn.executemany(
            "INSERT INTO chunks (post_id, seq, text, doc_hash, vector) VALUES (?, ?, ?, ?, ?)",
            [(post_id, seq, text, doc_hash, vector) for seq, (text, vector) in enumerate(chunks)],
        )

def load_chunks(conn):
    """모든 조각을 글 제목과 함께 돌려준다. vector는 바이트 그대로 (RAG 안에서만 쓰고 API로 내보내지 않는다)."""
    rows = conn.execute(
        "SELECT c.post_id, p.title, c.seq, c.text, c.vector "
        "FROM chunks c JOIN posts p ON p.id = c.post_id ORDER BY c.post_id, c.seq"
    ).fetchall()
    return [dict(row) for row in rows]


if __name__ == "__main__":
    conn = connect()
    init_db(conn)
    rows = conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    print(DB_PATH, [row["name"] for row in rows])
    conn.close()