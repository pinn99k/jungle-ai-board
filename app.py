from flask import Flask, jsonify, render_template, request
from werkzeug.exceptions import HTTPException

import agent
import ai
import db
from board_tools import field, invoke

db.init_db()
app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 64_000


def payload():
    data = request.get_json()
    if not isinstance(data, dict):
        raise ValueError("요청 데이터를 확인해 주세요.")
    return data


@app.errorhandler(ValueError)
@app.errorhandler(LookupError)
@app.errorhandler(ai.AIError)
def input_error(exc):
    status = 404 if isinstance(exc, LookupError) else 503 if isinstance(exc, ai.AIError) else 400
    return jsonify(error=str(exc)), status


@app.errorhandler(HTTPException)
def http_error(exc):
    if request.path.startswith("/api/"):
        return jsonify(error="요청을 처리할 수 없어요."), exc.code
    return exc


@app.get("/")
@app.get("/assistant")
@app.get("/posts/new")
@app.get("/posts/<int:post_id>")
def page(post_id=None):
    view = "detail" if post_id is not None else {
        "/posts/new": "write", "/assistant": "assistant"
    }.get(request.path, "list")
    return render_template("index.html", view=view, post_id=post_id)


@app.get("/api/posts")
def list_posts():
    return jsonify([{key: value for key, value in post.items() if key != "body"}
                    for post in db.read_posts()])


@app.get("/api/posts/<int:post_id>")
def detail(post_id):
    if post_id > 2**63 - 1:
        raise LookupError("해당 게시글을 찾을 수 없어요.")
    return jsonify(db.get_post(post_id))


@app.post("/api/posts")
def create_post():
    data = payload()
    title = field(data.get("title"), "제목", 150)
    body = field(data.get("body"), "본문", 8000)
    author = field(data.get("author", "익명"), "작성자", 40)
    tags = data.get("tags", [])
    if not isinstance(tags, list) or len(tags) > 8:
        raise ValueError("태그를 최대 8개까지 입력해 주세요.")
    tags = list(dict.fromkeys(field(tag, "태그", 40) for tag in tags))
    with db.connect() as conn:
        post_id = db.insert_post(conn, title, body, author, tags, db.now())
    return jsonify(id=post_id), 201


@app.post("/api/posts/<int:post_id>/comments")
def create_comment(post_id):
    data = payload()
    detail(post_id)
    body = field(data.get("body"), "댓글", 2000)
    author = field(data.get("author", "익명"), "작성자", 40)
    with db.connect() as conn:
        comment_id = conn.execute(
            "INSERT INTO comments(post_id, body, author, created_at) VALUES (?, ?, ?, ?)",
            (post_id, body, author, db.now()),
        ).lastrowid
    return jsonify(id=comment_id), 201


@app.post("/api/posts/<int:post_id>/summary")
def summarize(post_id):
    detail(post_id)
    result = invoke("summarize_thread", {"id": post_id})
    if not result["ok"]:
        return jsonify(error=result["error"]), 503
    return jsonify(result["result"])


@app.post("/api/rag/ask")
def ask():
    return jsonify(ai.ask(field(payload().get("question"), "질문", 8000)))


@app.post("/api/agent/run")
def run_agent():
    data = payload()
    title = field(data.get("title", ""), "제목", 150, False)
    body = field(data.get("body", ""), "본문", 8000, False)
    draft_check = data.get("mode") == "draft_check"
    if draft_check and not body:
        raise ValueError("점검할 본문을 입력해 주세요.")
    prompt = field(data.get("request", body), "요청", 8000)
    return jsonify(agent.run(prompt, title, body, draft_check))
