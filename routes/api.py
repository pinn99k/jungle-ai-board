from flask import Blueprint, jsonify, request, session
from db import db
from datetime import datetime, timezone
from dotenv import load_dotenv
from google import genai
from google.genai import types
from drafting import generate_draft
from agent import run_agent

import random
import numpy as np
import logging

api_bp = Blueprint('api', __name__, url_prefix='/api')

load_dotenv()
client = genai.Client()
MODEL = 'gemini-embedding-001'
SIM_THRESHOLD = 0.70
GEN_MODEL = 'gemini-4-hydrogen'

SYSTEM_PROMPT = (
    '너는 게시판 도우미야. 아래 [참고 글]에 있는 내용만 근거로 답해. '
    '참고 글에 질문과 관련된 내용이 일부라도 있으면 그 범위 안에서 답하고, 글에 없는 부분은 게시판에 없다고 말해. '
    '참고 글에 관련된 내용이 전혀 없을 때만 "게시판에서 관련 내용을 찾지 못했어요"라고 답해. '
    '마크다운 없이 일반 문장으로 답해.'
)

def get_guest_name():
    if 'guest_name' not in session:
        session['guest_name'] = f'guest{random.randint(1000, 9999)}'
    return session['guest_name']

# 게시글 전체 목록 조회
@api_bp.get('/posts')
def get_posts():
    articles = db.get_collection('articles')
    items = list(articles.find(projection={'_id': False}))
    return jsonify({'articles': items})

# 게시글 하나 작성
@api_bp.post('posts')
def create_post():
    articles = db.get_collection('articles')
    articles_list = sorted(list(articles.find({})), key=lambda a: -a['post_id'])
    latest_id = articles_list[0]['post_id']+1 if articles_list else 0
    created_at = datetime.now(timezone.utc)
    title = request.form.get('title')
    body = request.form.get('body')
    tags = request.form.get('tags')
    if not all((title, body)):
        return jsonify({'message': '제목과 본문은 채워주세요', 'status': 'failure'}), 400
    tags = [t.strip() for t in tags.split(',') if t.strip()]
    user = get_guest_name()
    comments = []
    
    articles.insert_one({
        'post_id': latest_id,
        'created_at': created_at,
        'title': title,
        'body': body,
        'tags': tags,
        'user': user,
        'comments': comments})
    return jsonify({'message': '성공적으로 글이 올라갔습니다', 'status': 'success'}), 201

# 게시글 상세 조회
@api_bp.get('/posts/<int:post_id>')
def get_one_post(post_id):
    articles = db.get_collection('articles')
    post = articles.find_one({'post_id': post_id}, {'_id': False})
    print(post)
    return jsonify(post), 200

# 댓글 하나 작성
@api_bp.post('/posts/<int:post_id>/comment')
def create_comment(post_id):
    body = request.form.get('body')
    print(body)
    
    articles = db.get_collection('articles')
    result = articles.update_one({ 'post_id': post_id }, {'$push': { 'comments': body }})
    if result.matched_count == 0:
        return jsonify({'message': '글이 없습니다', 'status': 'failure'}), 400
    return jsonify({'message': '댓글이 작성되었습니다', 'status': 'success'}), 201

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

# RAG
@api_bp.post('/rag/ask')
def ask_and_retrieve():
    query = (request.form.get('query') or '').strip()
    if not query:
        return jsonify({'message': '질문을 입력해주세요.', 'status': 'failure'}), 400
    missing_count = sync_embeddings()
    print(f'동기화 중 빠졌던 글 개수: {missing_count}')
    query_vec = client.models.embed_content(
        model=MODEL,
        contents=query,
        config=types.EmbedContentConfig(
            task_type='RETRIEVAL_QUERY'
        )
    )
    
    embeddings = db.get_collection('embeddings')
    docs = list(embeddings.find({}, {'_id': 0, 'post_id': 1, 'text': 1, 'embedding': 1}))
    if not docs:
        return jsonify({'message': '글이 없습니다.', 'status': 'failure'}), 400
    M = np.array([d['embedding'] for d in docs])   # (게시글 수, 차원)
    q = np.array(query_vec.embeddings[0].values)   # (차원,)

    M = M / np.linalg.norm(M, axis=1, keepdims=True)
    q = q / np.linalg.norm(q)
    scores = M @ q                                 # 코사인 유사도

    top = np.argsort(scores)[::-1][:5]
    hits = [docs[i] | {'score': float(scores[i])} for i in top if scores[i] >= SIM_THRESHOLD]
    if not hits:
        return jsonify({'answer': '관련된 게시글이 없어요.', 'sources': [], 'status': 'success'})

    context = '\n\n'.join(f"[{h['post_id']}번 글]\n{h['text']}" for h in hits)
    prompt = f'[참고 글]\n{context}\n\n[질문]\n{query}'

    response = client.models.generate_content(
        model=GEN_MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            temperature=0.2,
        ),
    )

    sources = [{'post_id': h['post_id'], 'title': h['text'].split('\n')[0], 'score': h['score']}
            for h in hits]
    return jsonify({'answer': response.text, 'sources': sources, 'status': 'success'})

# mcp - 초안 작성해주기
@api_bp.post('/posts/draft')
def create_draft():
    topic = (request.form.get('topic') or '').strip()
    notes = (request.form.get('notes') or '').strip()
    if not topic:
        return jsonify({'message': '주제(제목)를 입력해주세요.', 'status': 'failure'}), 400
    try:
        draft = generate_draft(topic, notes)
    except:
        logging.exception('초안 생성 실패')
        return jsonify({'message': '초안을 만들지 못했어요. 잠시 후 다시 시도해주세요.', 'status': 'failure'}), 502
    return jsonify(draft.model_dump() | {'status': 'success'})

# AI 에이전트: Gemini가 MCP 서버의 도구를 골라 쓰며 답해요 (agent.py)
@api_bp.post('/agent/ask')
def ask_agent():
    question = (request.form.get('query') or '').strip()
    if not question:
        return jsonify({'message': '질문을 입력해주세요.', 'status': 'failure'}), 400
    try:
        answer, steps = run_agent(question)
    except Exception:
        logging.exception('에이전트 실행 실패')
        return jsonify({'message': '에이전트가 답하지 못했어요. MCP 서버가 켜져 있는지 확인해주세요.',
                        'status': 'failure'}), 502
    return jsonify({'answer': answer, 'steps': steps, 'status': 'success'})
