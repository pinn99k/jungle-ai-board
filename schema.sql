CREATE TABLE IF NOT EXISTS posts (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    title      TEXT NOT NULL,
    body       TEXT NOT NULL,
    author     TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS comments (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    post_id    INTEGER NOT NULL REFERENCES posts(id) ON DELETE CASCADE,
    author     TEXT NOT NULL,
    body       TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS tags (
    id   INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE COLLATE NOCASE
);

CREATE TABLE IF NOT EXISTS post_tags (
    post_id INTEGER NOT NULL REFERENCES posts(id) ON DELETE CASCADE,
    tag_id  INTEGER NOT NULL REFERENCES tags(id),
    PRIMARY KEY (post_id, tag_id)
);

CREATE INDEX IF NOT EXISTS idx_post_tags_tag ON post_tags(tag_id);
CREATE INDEX IF NOT EXISTS idx_comments_post ON comments(post_id);

-- RAG 조각 (Q16). 글 하나 = 조각 여러 개. 벡터는 float32 바이트(768 × 4).
-- doc_hash: 조각을 만든 문서 · 모델의 지문. 글이나 댓글이 바뀌면 달라져서 다시 색인한다
CREATE TABLE IF NOT EXISTS chunks (
    post_id  INTEGER NOT NULL REFERENCES posts(id) ON DELETE CASCADE,
    seq      INTEGER NOT NULL,
    text     TEXT NOT NULL,
    doc_hash TEXT NOT NULL,
    vector   BLOB NOT NULL,
    PRIMARY KEY (post_id, seq)
);

-- 색인 메모 (Q18 outbox). 글 · 댓글 저장과 같은 트랜잭션에서 적고, 검색 요청이 떼어 가서 처리한다
CREATE TABLE IF NOT EXISTS index_queue (
    post_id INTEGER PRIMARY KEY REFERENCES posts(id) ON DELETE CASCADE
);
