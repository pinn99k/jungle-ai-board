from flask import Flask, g, jsonify, request
from werkzeug.exceptions import HTTPException

import agent
import db
import rag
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


def json_body():
    """요청 본문을 JSON 객체(dict)로 돌려준다. JSON 객체가 아니면 ValidationError → 400."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ValidationError("JSON 객체를 보내야 합니다")
    return data


@app.errorhandler(ValidationError)
def handle_validation_error(e):
    """저장 규칙 위반을 400 + {"error": 메시지}로 바꾼다 (Q4)."""
    return jsonify(error=str(e)), 400


@app.errorhandler(rag.AIUnavailable)
def handle_ai_unavailable(e):
    """Gemini 실패 · 시간 초과를 503 · 504 + {"error": 메시지}로 바꾼다. 외부 오류 원문은 밖에 내보내지 않는다."""
    app.logger.warning("AI 호출 실패: %r", e.__cause__)
    return jsonify(error=str(e)), e.status


HTTP_MESSAGES = {404: "주소가 없습니다", 405: "허용되지 않은 요청 방식입니다"}


@app.errorhandler(HTTPException)
def handle_http_error(e):
    """Flask가 대신 내는 오류(없는 주소, 안 되는 방식 등)를 {"error": 메시지}로 바꾼다 (Q4)."""
    return jsonify(error=HTTP_MESSAGES.get(e.code, e.name)), e.code


@app.errorhandler(Exception)
def handle_unexpected_error(e):
    """예상 못 한 예외는 서버 로그에만 자세히 남기고, 밖에는 500 + 짧은 메시지만 준다."""
    app.logger.exception("처리 못 한 예외")
    return jsonify(error="서버 오류"), 500


@app.get("/")
def page_list():
    """목록 화면 HTML을 보낸다. 데이터는 화면 JS가 /api/posts로 따로 받는다 (Q11)."""
    return app.send_static_file("list.html")


@app.get("/posts/<int:post_id>")
def page_post(post_id):
    """상세 화면 HTML을 보낸다. 글 번호는 화면 JS가 주소에서 읽는다."""
    return app.send_static_file("post.html")


@app.get("/write")
def page_write():
    """글쓰기 화면 HTML을 보낸다."""
    return app.send_static_file("write.html")


@app.get("/assistant")
def page_assistant():
    """AI 도우미 화면 HTML을 보낸다. 답변은 화면 JS가 /api/rag/ask로 받는다."""
    return app.send_static_file("assistant.html")


@app.get("/api/health")
def health():
    """서버가 살아 있는지 확인용. 항상 {"ok": true}."""
    return jsonify(ok=True)


SEARCH_ARGS = ("keyword", "tag", "since", "until", "limit")


def query_int(name, default):
    """쿼리 문자열의 숫자 값을 int로 바꾼다. 숫자가 아니면 그대로 넘겨 validate가 400 이유를 만들게 한다."""
    value = request.args.get(name)
    if value is None:
        return default
    return int(value) if value.isdigit() else value


@app.get("/api/posts")
def list_posts():
    """글 목록을 최신순 배열로 돌려준다 (Q8). 검색 조건(keyword · tag · since · until · limit)이 있으면 그 조건으로 찾는다 (Q22)."""
    args = request.args
    if not any(name in args for name in SEARCH_ARGS):
        return jsonify(db.list_posts(get_db()))
    return jsonify(db.search_posts(get_db(), args.get("keyword"), args.get("tag"),
                                   args.get("since"), args.get("until"), query_int("limit", 20)))


@app.get("/api/posts/<int:post_id>")
def get_post(post_id):
    """글 하나를 본문 · 태그 · 댓글과 함께 돌려준다. 없으면 404."""
    post = db.get_post(get_db(), post_id)
    if post is None:
        return jsonify(error=f"{post_id}번 글이 없습니다"), 404
    return jsonify(post)


@app.post("/api/posts")
def create_post():
    """글을 저장하고, 저장된 글을 201로 돌려준다."""
    data = json_body()
    conn = get_db()
    post_id = db.create_post(
        conn, data.get("title"), data.get("body"), data.get("author"), data.get("tags")
    )
    return jsonify(db.get_post(conn, post_id)), 201


@app.post("/api/posts/<int:post_id>/comments")
def create_comment(post_id):
    """글에 댓글을 달고, 저장된 댓글을 201로 돌려준다. 글이 없으면 404."""
    data = json_body()
    comment = db.create_comment(get_db(), post_id, data.get("author"), data.get("body"))
    if comment is None:
        return jsonify(error="글이 없습니다"), 404
    return jsonify(comment), 201


@app.post("/api/tags/suggest")
def suggest_tags():
    """제목 · 본문에 이름이 나오는 기존 태그를 많이 쓰인 순으로 추천한다. 새 태그는 지어내지 않는다 (Q22)."""
    data = json_body()
    return jsonify(db.suggest_tags(get_db(), data.get("title"), data.get("body"), data.get("limit", 5)))


@app.get("/api/search/similar")
def search_similar():
    """질문과 뜻이 비슷한 글을 의미 검색으로 찾는다. 글마다 관련도 · 가장 비슷한 조각 (Q22)."""
    return jsonify(rag.search_checked(get_db(), request.args.get("question"), query_int("limit", 5)))


@app.post("/api/rag/ask")
def rag_ask():
    """게시판 글을 근거로 질문에 답한다. {"answer", "sources": [{id, title, score}]} (명세 7절)."""
    data = json_body()
    return jsonify(rag.ask(get_db(), data.get("question")))


@app.post("/api/agent/run")
def agent_run():
    """자연어 요청을 Agent로 처리한다. type을 주면(버튼) 분류를 건너뛴다. 결과 · 사용한 tool 목록 · 바퀴 수를 돌려준다."""
    data = json_body()
    return jsonify(agent.run(data.get("request"), data.get("type"), data.get("post_id")))
