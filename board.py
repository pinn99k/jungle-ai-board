"""SQLite persistence and shared input validation for the board."""

import json
import sqlite3
from collections import defaultdict
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent


class InputError(ValueError):
    pass


class NotFound(LookupError):
    pass


def field(data, key, limit, default=None):
    value = data.get(key, default)
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > limit:
        raise InputError(f"{key}는 1~{limit}자 문자열이어야 합니다.")
    return value.strip()


def read_post_id(value):
    if type(value) is int and 1 <= value <= 2**63 - 1:
        return value
    if isinstance(value, str) and value.isascii() and value.isdigit() and len(value) <= 19:
        return read_post_id(int(value))
    raise InputError("post_id는 양의 정수여야 합니다.")


def read_tags(values):
    if not isinstance(values, list) or len(values) > 8:
        raise InputError("tags는 최대 8개까지 담은 배열이어야 합니다.")
    tags = {}
    for value in values:
        tag = field({"tag": value}, "tag", 24)
        tags.setdefault(tag.casefold(), tag)
    return list(tags.values())


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


SCHEMA = """
CREATE TABLE IF NOT EXISTS posts (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    author TEXT NOT NULL,
    tags TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS comments (
    id INTEGER PRIMARY KEY,
    post_id INTEGER NOT NULL REFERENCES posts(id) ON DELETE CASCADE,
    author TEXT NOT NULL,
    body TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS comments_by_post ON comments(post_id, id);
CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS embeddings (
    model TEXT NOT NULL,
    digest TEXT NOT NULL,
    vector TEXT NOT NULL,
    PRIMARY KEY (model, digest)
);
CREATE TABLE IF NOT EXISTS execution_log (
    id INTEGER PRIMARY KEY,
    run_id TEXT NOT NULL,
    source TEXT NOT NULL,
    operation TEXT NOT NULL,
    status TEXT NOT NULL,
    details TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS logs_by_run ON execution_log(run_id, id);
"""


class Board:
    def __init__(self, path):
        self.path = Path(path).resolve()

    @contextmanager
    def connect(self):
        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        try:
            connection.execute("PRAGMA foreign_keys = ON")
            with connection:
                yield connection
        finally:
            connection.close()

    def initialize(self, seed=True):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.execute("PRAGMA journal_mode = WAL")
            db.executescript(SCHEMA)
            if not seed:
                return
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT 1 FROM metadata WHERE key = 'seed:v1'").fetchone():
                return
            records = json.loads((ROOT / "seed.json").read_text(encoding="utf-8"))
            for post in records:
                post_id = self._insert_post(db, post)
                db.executemany(
                    "INSERT INTO comments (post_id, author, body, created_at) VALUES (?, ?, ?, ?)",
                    [(post_id, c["author"], c["body"], c["created_at"]) for c in post["comments"]],
                )
            db.execute("INSERT INTO metadata (key) VALUES ('seed:v1')")

    @staticmethod
    def _insert_post(db, post):
        cursor = db.execute(
            "INSERT INTO posts (title, body, author, tags, created_at) VALUES (?, ?, ?, ?, ?)",
            (post["title"], post["body"], post["author"],
             json.dumps(post["tags"], ensure_ascii=False), post["created_at"]),
        )
        return cursor.lastrowid

    @staticmethod
    def _serialize_post(row):
        post = dict(row)
        post["tags"] = json.loads(post["tags"])
        return post

    def add_post(self, data):
        post = {
            "title": field(data, "title", 160),
            "body": field(data, "body", 12000),
            "author": field(data, "author", 40, "익명"),
            "tags": read_tags(data.get("tags", [])),
            "created_at": utc_now(),
        }
        with self.connect() as db:
            post_id = self._insert_post(db, post)
        return {"id": post_id, **post, "comments": []}

    def add_comment(self, post_id, data):
        author = field(data, "author", 40, "익명")
        body = field(data, "body", 3000)
        created_at = utc_now()
        with self.connect() as db:
            if not db.execute("SELECT 1 FROM posts WHERE id = ?", (post_id,)).fetchone():
                raise NotFound("게시글을 찾을 수 없습니다.")
            cursor = db.execute(
                "INSERT INTO comments (post_id, author, body, created_at) VALUES (?, ?, ?, ?)",
                (post_id, author, body, created_at),
            )
            return {"id": cursor.lastrowid, "author": author, "body": body, "created_at": created_at}

    def get_post(self, post_id):
        with self.connect() as db:
            db.execute("BEGIN")
            row = db.execute("SELECT * FROM posts WHERE id = ?", (post_id,)).fetchone()
            if row is None:
                raise NotFound("게시글을 찾을 수 없습니다.")
            comments = db.execute(
                "SELECT id, author, body, created_at FROM comments WHERE post_id = ? ORDER BY id",
                (post_id,),
            ).fetchall()
        return {**self._serialize_post(row), "comments": [dict(comment) for comment in comments]}

    def list_posts(self, *, documents=False):
        with self.connect() as db:
            db.execute("BEGIN")
            if not documents:
                rows = db.execute(
                    "SELECT id, title, author, tags, created_at FROM posts ORDER BY created_at DESC, id DESC"
                ).fetchall()
                return [self._serialize_post(row) for row in rows]
            posts = [self._serialize_post(row) for row in db.execute("SELECT * FROM posts ORDER BY id")]
            comments = defaultdict(list)
            for row in db.execute("SELECT * FROM comments ORDER BY id"):
                comments[row["post_id"]].append(dict(row))
        return [{**post, "comments": comments[post["id"]]} for post in posts]

    def cached_embeddings(self, model):
        with self.connect() as db:
            rows = db.execute("SELECT digest, vector FROM embeddings WHERE model = ?", (model,))
            return {row["digest"]: json.loads(row["vector"]) for row in rows}

    def cache_embeddings(self, model, vectors):
        with self.connect() as db:
            db.executemany(
                "INSERT OR IGNORE INTO embeddings (model, digest, vector) VALUES (?, ?, ?)",
                [(model, digest, json.dumps(vector, separators=(",", ":")))
                 for digest, vector in vectors.items()],
            )

    def log(self, run_id, source, operation, status, details):
        with self.connect() as db:
            db.execute(
                """INSERT INTO execution_log (run_id, source, operation, status, details, created_at)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (run_id, source, operation, status, json.dumps(details, ensure_ascii=False), utc_now()),
            )
