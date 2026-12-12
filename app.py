from pymongo import MongoClient
from flask import Flask, render_template
from dotenv import load_dotenv
from zoneinfo import ZoneInfo

import os

load_dotenv()

from db import db
from routes.api import api_bp

app = Flask(__name__)
app.json.ensure_ascii = False
app.secret_key = os.getenv('SECRET_KEY')
app.register_blueprint(api_bp)

@app.template_filter('datefmt')
def datefmt(value):
    return value.astimezone(ZoneInfo('Asia/Seoul')).strftime('%Y-%m-%d %H:%M')

@app.route('/')
def root():
    return render_template('index.html')

# 게시글 전체 목록 라우팅
@app.route('/posts')
def show_posts():
    articles = db.get_collection('articles')
    items = list(articles.find(projection={'_id': False}))
    # print(items)
    return render_template('posts.html', items=items)

# 게시글 상세 라우팅
@app.route('/posts/<int:post_id>')
def show_one_post(post_id):
    articles = db.get_collection('articles')
    post = articles.find_one({'post_id': post_id})
    # print(post)
    return render_template('posts_one.html', post=post)

# RAG 탭 라우팅
@app.route('/rag')
def show_rag():
    return render_template('rag.html')

if __name__ == '__main__':
    app.run(debug=True)
