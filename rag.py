"""RAG: 글 → 문서 → 조각 → 임베딩 → 검색. 외부(Gemini)와 닿는 곳은 embed() 하나뿐이다 (Q15)."""
import hashlib
import re
import sys
import threading

import numpy as np

import db

MODEL = "gemini-embedding-2"
DIM = 768
CHUNK_CHARS = 500  # 조각 하나의 최대 글자 수 (알려주기)

_client = None
_client_lock = threading.Lock()  # 동시에 처음 부르면 클라이언트가 둘 생기고, 버려진 쪽이 닫히며 다른 요청을 끊는다


def _gemini():
    """Gemini 클라이언트를 처음 쓸 때 한 번 만든다. 키는 환경 변수 GEMINI_API_KEY에서 SDK가 읽는다."""
    global _client
    with _client_lock:
        if _client is None:
            from google import genai
            _client = genai.Client()
    return _client


def embed(texts, kind, titles=None):
    """글자 목록을 벡터 행렬(N × DIM, 길이 1)로 바꾼다. kind는 "query"(질문) 또는 "document"(조각).
    gemini-embedding-2는 task_type 대신 글 앞 접두어로 질문과 문서를 구분한다."""
    from google.genai import types
    if kind == "query":
        inputs = [f"task: search result | query: {t}" for t in texts]
    else:
        inputs = [f"title: {title or 'none'} | text: {t}" for t, title in zip(texts, titles)]
    # 문자열 목록을 그대로 넘기면 한 덩어리로 보고 벡터 1개만 돌려준다. 하나씩 Content로 감싼다
    result = _gemini().models.embed_content(
        model=MODEL,
        contents=[types.Content(parts=[types.Part(text=s)]) for s in inputs],
        config=types.EmbedContentConfig(output_dimensionality=DIM),
    )
    vectors = np.array([e.values for e in result.embeddings], dtype=np.float32)
    return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)


def to_document(post):
    """글 dict를 임베딩할 글자 하나로 합친다. 제목은 embed()가 접두어로 붙이므로 여기선 뺀다."""
    lines = []
    if post["tags"]:
        lines.append("태그: " + ", ".join(post["tags"]))
    lines.append(post["body"])
    if post["comments"]:
        lines.append("댓글: " + " / ".join(c["body"] for c in post["comments"]))
    return "\n".join(lines)


def chunk(text):
    """문서를 CHUNK_CHARS 이하 조각으로 나눈다. 문장 단위로 채우고, 앞 조각의 마지막 문장을 다음 조각 앞에 겹친다."""
    sentences = [s for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]
    chunks, current = [], []
    for s in sentences:
        if current and len(" ".join(current + [s])) > CHUNK_CHARS:
            chunks.append(" ".join(current))
            current = [current[-1]]  # 겹침: 문맥이 조각 경계에서 끊기지 않게
        current.append(s)
    if current:
        chunks.append(" ".join(current))
    return chunks


def _doc_hash(document):
    """문서와 모델 설정의 지문. 둘 중 하나라도 바뀌면 값이 달라져 다시 색인된다."""
    return hashlib.sha256(f"{MODEL}|{DIM}|{CHUNK_CHARS}|{document}".encode()).hexdigest()


def _index(conn, posts):
    """글 목록을 조각 내고 임베딩해 chunks에 넣는다. 조각 전부를 요청 한 번에 보낸다. 색인한 글 수를 돌려준다."""
    todo = [(post, to_document(post)) for post in posts]
    todo = [(post, _doc_hash(doc), chunk(doc)) for post, doc in todo]
    if not todo:
        return 0
    texts = [c for _, _, pieces in todo for c in pieces]
    titles = [post["title"] for post, _, pieces in todo for _ in pieces]
    vectors = iter(embed(texts, "document", titles))
    for post, doc_hash, pieces in todo:
        db.replace_chunks(conn, post["id"], doc_hash, [(c, next(vectors).tobytes()) for c in pieces])
    return len(todo)


def drain(conn):
    """색인 메모(index_queue)를 떼어 가서 그 글만 색인한다 (Q18). 검색마다 부른다.
    동시에 온 다른 요청은 빈 메모를 받고 기다리지 않는다. 실패하면 메모를 되돌리고 오류를 그대로 올린다."""
    post_ids = db.take_index_queue(conn)
    posts = [p for p in (db.get_post(conn, i) for i in post_ids) if p is not None]
    try:
        return _index(conn, posts)
    except Exception:
        db.put_back_index_queue(conn, post_ids)
        raise


def sync(conn):
    """전체 대조: 모든 글의 문서 지문을 저장된 지문과 비교해 다른 글만 다시 색인한다.
    메모가 빠진 경우 · 모델이나 조각 크기를 바꾼 경우의 복구용 (python rag.py). 검색 경로에서는 부르지 않는다."""
    indexed = db.chunk_hashes(conn)
    posts = [db.get_post(conn, p["id"]) for p in db.list_posts(conn)]
    return _index(conn, [p for p in posts if indexed.get(p["id"]) != _doc_hash(to_document(p))])


def search(conn, question, k=5):
    """질문과 뜻이 가까운 글 k개를 점수 높은 순으로 돌려준다. 글 점수 = 그 글 조각 중 가장 높은 점수."""
    drain(conn)
    rows = db.load_chunks(conn)
    if not rows:
        return []
    matrix = np.frombuffer(b"".join(r["vector"] for r in rows), dtype=np.float32).reshape(len(rows), DIM)
    scores = matrix @ embed([question], "query")[0]  # 조각 N개 × 질문 1개 = 점수 N개 (길이 1이라 코사인 유사도)
    best = {}
    for row, score in zip(rows, scores):
        if row["post_id"] not in best or score > best[row["post_id"]]["score"]:
            best[row["post_id"]] = {"id": row["post_id"], "title": row["title"],
                                    "score": round(float(score), 3), "chunk": row["text"]}
    return sorted(best.values(), key=lambda h: h["score"], reverse=True)[:k]


if __name__ == "__main__":
    conn = db.connect()
    db.init_db(conn)
    print("전체 대조로 다시 색인한 글:", sync(conn))
    for hit in search(conn, " ".join(sys.argv[1:]) or "연결 맺을 때 왜 세 번이나 주고받아?"):
        print(hit["score"], hit["id"], hit["title"])
    conn.close()
