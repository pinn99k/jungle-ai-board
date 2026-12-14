from flask import Flask, g, jsonify

import db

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


@app.get("/api/health")
def health():
    """서버가 살아 있는지 확인용. 항상 {"ok": true}."""
    return jsonify(ok=True)


@app.get("/api/posts")
def list_posts():
    """글 목록을 최신순 배열로 돌려준다 (Q8)."""
    return jsonify(db.list_posts(get_db()))
