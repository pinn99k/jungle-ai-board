from flask import Flask, g, jsonify, request

import db
from validate import ValidationError

app = Flask(__name__)
app.json.ensure_ascii = False

conn = db.connect()
db.init_db(conn)
conn.close()


def get_db():
    """이 요청의 DB 연결을 돌려준다. 요청 안에서 처음 부를 때만 새로 연다."""
    if "db" not in g:
        g.db = db.connect()
    return g.db


@app.teardown_appcontext
def close_db(exc):
    """요청이 끝나면 그 요청에서 연 DB 연결을 닫는다."""
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


@app.errorhandler(ValidationError)
def handle_validation_error(e):
    """저장 규칙 위반을 400 + {"error": 메시지}로 바꾼다 (Q4)."""
    return jsonify(error=str(e)), 400


@app.get("/api/health")
def health():
    """서버가 살아 있는지 확인용. 항상 {"ok": true}."""
    return jsonify(ok=True)


@app.get("/api/posts")
def list_posts():
    """글 목록을 최신순 배열로 돌려준다 (Q8)."""
    return jsonify(db.list_posts(get_db()))


@app.get("/api/posts/<int:post_id>")
def get_post(post_id):
    """글 하나를 본문 · 태그 · 댓글과 함께 돌려준다. 없으면 404."""
    post = db.get_post(get_db(), post_id)
    if post is None:
        return jsonify(error="글이 없습니다"), 404
    return jsonify(post)


@app.post("/api/posts")
def create_post():
    """글을 저장하고, 저장된 글을 201로 돌려준다. 요청이 JSON 객체가 아니면 400."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error="JSON 객체를 보내야 합니다"), 400
    conn = get_db()
    post_id = db.create_post(
        conn, data.get("title"), data.get("body"), data.get("author"), data.get("tags")
    )
    return jsonify(db.get_post(conn, post_id)), 201
