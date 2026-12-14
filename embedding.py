from google import genai
from google.genai import types
from dotenv import load_dotenv
from db import db

import numpy as np

load_dotenv()
client = genai.Client()

MODEL = 'gemini-embedding-001'

# 텍스트 하나 임베딩, 3072차원
def embed_documents(texts, model):
    result = client.models.embed_content(
        model=model,
        contents=[types.Content(parts=[types.Part(text=t)]) for t in texts],
        config=types.EmbedContentConfig(
            task_type='RETRIEVAL_DOCUMENT'
        )
    )
    return [emb.values for emb in result.embeddings]

# 임베딩하고 글 맞추기
def sync_embeddings():
    articles = db.get_collection('articles')
    embeddings = db.get_collection('embeddings')

    done = set(embeddings.distinct('post_id'))
    missing = list(articles.find({'post_id': {'$nin': list(done)}},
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

def find_similar(text, limit, threshold):
    sync_embeddings()
    
    embeddings = db.get_collection('embeddings')
    docs = list(embeddings.find({}, {'_id': 0, 'post_id': 1, 'text': 1, 'embedding': 1}))
    if not docs:
        return []
    M = np.array([d['embedding'] for d in docs])   # (게시글 수, 차원)
    q = np.array(embed_documents([text], MODEL)[0])   # 리스트로 넣고, 첫 번째 벡터를 꺼내기, (차원,) 행렬을 반환

    M = M / np.linalg.norm(M, axis=1, keepdims=True)
    q = q / np.linalg.norm(q)
    scores = M @ q                                 # 코사인 유사도
    top = np.argsort(scores)[::-1][:limit]
    
    results = []
    for i in top:
        if scores[i] < threshold:
            break                      # 정렬돼 있으니 여기서부터는 다 기준 미달
        d = docs[i]
        results.append({
            "post_id": d["post_id"],
            "title": d["text"].split("\n")[0],   # 임베딩 text가 "제목\n\n본문" 형태라 첫 줄이 제목
            "score": round(float(scores[i]), 3),
        })
    return results
