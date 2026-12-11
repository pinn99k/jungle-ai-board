from pymongo import MongoClient
from flask import Flask, render_template, request, session

client = MongoClient('localhost', 27017)
db = client.get_database('ai-bulletin-sample')

app = Flask(__name__)

@app.route('/')
def root():
    return render_template('index.html')

@app.route('/posts')
def show_posts():
    articles = db.get_collection('articles')
    items = list(articles.find(projection={'_id': False}))
    return render_template('posts.html', items=items)

@app.post('/api/posts')
def create_post():
    pass


if __name__ == '__main__':
    app.run(debug=True)
