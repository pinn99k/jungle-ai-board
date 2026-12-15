from google import genai
from google.genai import types
from dotenv import load_dotenv
from db import db

import re
import numpy as np

load_dotenv()
client = genai.Client()

MODEL = 'gemini-embedding-001'
BATCH = 100   # 한 번의 embed_content 호출에 넣을 최대 텍스트 수

# 인삿말 댓글 거르기
# 1단계: 짧거나, 인삿말 표현만 있는 짧은 댓글은 API 호출 전에 버린다
# 2단계: 규칙을 통과한 댓글도 인삿말 예시와 의미가 너무 비슷하면 버린다
GREETING_RE = re.compile(r'잘\s*보고\s*갑니다|잘\s*봤습니다|감사(합니다|해요)|고마(워요|워|습니다)|좋은\s*(글|정보)|유익|최고|퍼가요|ㅋㅋ|ㅎㅎ|ㄳ|👍')
GREETING_MIN_LEN = 8      # 이보다 짧으면 정보가 없다고 보고 버림
GREETING_MAX_LEN = 25     # 인삿말 표현이 있어도 이보다 길면 정보가 섞였다고 보고 살림
GREETING_SIM = 0.85       # 인삿말 예시와 이 이상 비슷하면 버림
GREETING_SAMPLES = [
    '잘 보고 갑니다',
    '좋은 글 감사합니다',
    '유익한 정보네요',
    '덕분에 많이 배웠어요',
    '정리 깔끔하네요 퍼가요~',
    '오 신기하다 저도 해봐야겠어요',
]
_greeting_vecs = None

# 텍스트 여러 개 임베딩, 3072차원
def embed_documents(texts, model, task_type='RETRIEVAL_DOCUMENT'):
    vectors = []
    for i in range(0, len(texts), BATCH):
        result = client.models.embed_content(
            model=model,
            contents=[types.Content(parts=[types.Part(text=t)]) for t in texts[i:i + BATCH]],
            config=types.EmbedContentConfig(task_type=task_type),
        )
        vectors.extend(emb.values for emb in result.embeddings)
    return vectors

def _normalize(M):
    M = np.asarray(M, dtype=float)
    return M / np.linalg.norm(M, axis=-1, keepdims=True)

def is_greeting_by_rule(comment):
    if not isinstance(comment, str):
        return True
    t = comment.strip()
    if len(t) < GREETING_MIN_LEN:
        return True
    return len(t) < GREETING_MAX_LEN and GREETING_RE.search(t) is not None

def greeting_scores(comments):
    """댓글마다 인삿말 예시들과의 최대 코사인 유사도를 돌려준다."""
    global _greeting_vecs
    if _greeting_vecs is None:
        _greeting_vecs = _normalize(embed_documents(GREETING_SAMPLES, MODEL, 'SEMANTIC_SIMILARITY'))
    V = _normalize(embed_documents(comments, MODEL, 'SEMANTIC_SIMILARITY'))
    return (V @ _greeting_vecs.T).max(axis=1)

# 본문 청크(chunk_index 0): 임베딩이 없는 글만 채운다
def sync_post_embeddings():
    articles = db.get_collection('articles')
    embeddings = db.get_collection('embeddings')

    done = embeddings.distinct('post_id', {'chunk_index': 0})
    missing = list(articles.find({'post_id': {'$nin': done}},
                                 {'_id': 0, 'post_id': 1, 'title': 1, 'body': 1}))
    if not missing:
        return 0

    texts = [f"{a['title']}\n\n{a['body']}" for a in missing]
    vectors = embed_documents(texts, MODEL)   # Gemini 호출 (RETRIEVAL_DOCUMENT)

    for a, text, vec in zip(missing, texts, vectors):
        embeddings.update_one(
            {'post_id': a['post_id'], 'chunk_index': 0},
            {'$set': {'text': text, 'embedding': vec, 'model': MODEL}},
            upsert=True,
        )
    return len(missing)

# 댓글 청크(chunk_index i+1 = comments[i]): 아직 처리하지 않은 댓글만 채운다
# 글의 embedded_comments에 "몇 번째 댓글까지 봤는지"를 기록한다 (인삿말이라 버린 댓글도 센다)
def sync_comment_embeddings():
    articles = db.get_collection('articles')
    embeddings = db.get_collection('embeddings')

    pending = list(articles.find(
        {'$expr': {'$gt': [{'$size': {'$ifNull': ['$comments', []]}},
                           {'$ifNull': ['$embedded_comments', 0]}]}},
        {'_id': 0, 'post_id': 1, 'title': 1, 'comments': 1, 'embedded_comments': 1}))
    if not pending:
        return 0

    # 1단계: 규칙으로 거르기 (API 호출 없음)
    candidates = []   # (글, 댓글 인덱스, 댓글)
    for a in pending:
        start = a.get('embedded_comments', 0)
        for i, c in enumerate(a['comments'][start:], start=start):
            if not is_greeting_by_rule(c):
                candidates.append((a, i, c.strip()))

    # 2단계: 인삿말 예시와 비슷한 댓글 거르기
    keep = []
    if candidates:
        sims = greeting_scores([c for _, _, c in candidates])
        keep = [cand for cand, s in zip(candidates, sims) if s < GREETING_SIM]

    # 댓글만으로는 맥락이 없으니 제목을 붙여서 임베딩한다
    if keep:
        texts = [f"{a['title']}\n\n[댓글] {c}" for a, _, c in keep]
        vectors = embed_documents(texts, MODEL)
        for (a, i, _), text, vec in zip(keep, texts, vectors):
            embeddings.update_one(
                {'post_id': a['post_id'], 'chunk_index': i + 1},
                {'$set': {'text': text, 'embedding': vec, 'model': MODEL}},
                upsert=True,
            )

    # 조회 시점의 댓글 수로 기록해서, 그 사이 달린 댓글은 다음 동기화 때 처리되게 한다
    for a in pending:
        articles.update_one({'post_id': a['post_id']},
                            {'$set': {'embedded_comments': len(a['comments'])}})
    return len(keep)

# 임베딩하고 글 맞추기: 새로 임베딩한 청크 수(본문 + 댓글)를 돌려준다
def sync_embeddings():
    return sync_post_embeddings() + sync_comment_embeddings()

# 청크 단위로 점수를 매기고, 글마다 가장 높은 청크 하나만 남긴다
# 평균이 아니라 최댓값이라서 관련 없는 댓글이 본문 점수를 깎지 못한다
def search_posts(q_vec, limit, threshold):
    embeddings = db.get_collection('embeddings')
    docs = list(embeddings.find({}, {'_id': 0, 'post_id': 1, 'chunk_index': 1, 'text': 1, 'embedding': 1}))
    if not docs:
        return []
    M = _normalize([d['embedding'] for d in docs])   # (청크 수, 차원)
    q = _normalize(q_vec)                            # (차원,)
    scores = M @ q                                   # 코사인 유사도

    best = {}   # post_id -> (점수, 청크)
    for d, s in zip(docs, scores):
        if d['post_id'] not in best or s > best[d['post_id']][0]:
            best[d['post_id']] = (s, d)

    ranked = sorted(best.values(), key=lambda x: x[0], reverse=True)[:limit]
    return [{
        'post_id': d['post_id'],
        'title': d['text'].split('\n')[0],   # 본문·댓글 청크 모두 첫 줄이 제목
        'score': round(float(s), 3),
        'chunk_index': d.get('chunk_index', 0),
        'text': d['text'],
    } for s, d in ranked if s >= threshold]

def find_similar(text, limit, threshold):
    sync_embeddings()
    q = embed_documents([text], MODEL)[0]
    return [{k: h[k] for k in ('post_id', 'title', 'score')}
            for h in search_posts(q, limit, threshold)]
