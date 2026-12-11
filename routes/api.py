from flask import Blueprint, jsonify, request, session
from db import db
from datetime import datetime, timezone

import random

api_bp = Blueprint('api', __name__, url_prefix='/api')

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
    articles_count = len(list(articles.find({})))
    created_at = datetime.now(timezone.utc)
    title = request.form.get('title')
    body = request.form.get('body')
    tags = request.form.get('tags')
    if not all((title, body)):
        return jsonify({'message': '세 입력란을 모두 채워주세요', 'status': 'failure'}), 400
    tags = [t.strip() for t in tags.split(',') if t.strip()]
    user = get_guest_name()
    comments = []
    
    articles.insert_one({
        'post_id': articles_count,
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
    return jsonify({'message': '일단 올라갔습니다', 'status': 'success'}), 201
