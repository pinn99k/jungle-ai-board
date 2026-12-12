from flask import Flask, jsonify, render_template, request

import db

app = Flask(__name__)
app.json.ensure_ascii = False

db.init_db()


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/api/posts")
def list_posts():
    posts = db.get_posts()
    return jsonify(posts), 200


@app.get("/api/posts/<int:post_id>")
def get_post(post_id):
    post = db.get_post(post_id)
    if post is None:
        return jsonify({"error": "게시글을 찾을 수 없습니다."}), 404
    return jsonify(post), 200


@app.post("/api/posts")
def create_post():
    data = request.get_json(silent=True) or {}

    title = (data.get("title") or "").strip()
    body = (data.get("body") or "").strip()
    author = (data.get("author") or "익명").strip() or "익명"
    tags = data.get("tags") or []

    if not title or not body:
        return jsonify({"error": "title과 body는 필수입니다."}), 400

    if not isinstance(tags, list):
        return jsonify({"error": "tags는 리스트여야합니다."}), 400

    cleaned_tags = [str(tag).strip() for tag in tags if str(tag).strip()]

    post = db.create_post(title=title, body=body, author=author, tags=cleaned_tags)
    return jsonify(post), 201


@app.post("/api/posts/<int:post_id>/comments")
def create_comment(post_id):
    if db.get_post(post_id) is None:
        return jsonify({"error": "게시글을 찾을 수 없습니다."}), 404

    data = request.get_json(silent=True) or {}

    author = (data.get("author") or "").strip()
    body = (data.get("body") or "").strip()

    if not author or not body:
        return jsonify({"error": "author와 body는 필수입니다."}), 400

    comment = db.create_comment(post_id=post_id, author=author, body=body)
    return jsonify(comment), 201


if __name__ == "__main__":
    app.run(debug=True, port=5001)
