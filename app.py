"""Flask entry point for the AI board."""

import os
from types import SimpleNamespace

from flask import Flask, jsonify, render_template, request, send_from_directory
from werkzeug.exceptions import RequestEntityTooLarge

from agent import Agent
from ai import AI, AIError
from board import ROOT, Board, InputError, NotFound, field, read_post_id
from board_tools import BoardTools
from rag import RAG


def make_services(*, db_path=None, ai_mode=None, seed=True):
    board = Board(db_path or os.getenv("BOARD_DB") or ROOT / "data" / "board.sqlite3")
    board.initialize(seed=seed)
    ai = AI(ai_mode)
    rag = RAG(board, ai)
    tools = BoardTools(board, rag, ai)
    return SimpleNamespace(board=board, ai=ai, rag=rag, tools=tools,
                           agent=Agent(board, ai, rag, tools))


def get_payload():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise InputError("Content-Type이 application/json인 JSON 객체를 보내주세요.")
    return data


def create_app(*, db_path=None, ai_mode=None, seed=True):
    app = Flask(__name__, template_folder=".", static_folder=None)
    app.config["MAX_CONTENT_LENGTH"] = 160 * 1024
    app.json.ensure_ascii = False
    services = make_services(db_path=db_path, ai_mode=ai_mode, seed=seed)
    app.extensions["board_services"] = services

    @app.errorhandler(InputError)
    def invalid(error):
        return jsonify(error=str(error)), 400

    @app.errorhandler(NotFound)
    def missing(error):
        return jsonify(error=str(error)), 404

    @app.errorhandler(AIError)
    def ai_error(error):
        return jsonify(error=str(error)), 502

    @app.errorhandler(RequestEntityTooLarge)
    def too_large(_error):
        return jsonify(error="요청 크기가 너무 큽니다."), 413

    @app.get("/")
    def index():
        return render_template("index.html", ai_mode=services.ai.mode)

    @app.get("/static/<filename>")
    def assets(filename):
        if filename not in {"style.css", "board.js"}:
            raise NotFound("정적 파일을 찾을 수 없습니다.")
        return send_from_directory(ROOT, filename)

    @app.get("/api/posts")
    def posts():
        return jsonify(services.board.list_posts())

    @app.get("/api/posts/<int:post_id>")
    def get_post(post_id):
        return jsonify(services.board.get_post(read_post_id(post_id)))

    @app.post("/api/posts")
    def create_post():
        post = services.board.add_post(get_payload())
        return jsonify(post), 201

    @app.post("/api/posts/<int:post_id>/comments")
    def create_comment(post_id):
        comment = services.board.add_comment(read_post_id(post_id), get_payload())
        return jsonify(comment), 201

    @app.post("/api/rag/ask")
    def ask():
        return jsonify(services.rag.ask(field(get_payload(), "question", 1600)))

    @app.post("/api/agent/run")
    def run_agent():
        return jsonify(services.agent.run(get_payload()))

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=int(os.getenv("BOARD_PORT", "5000")))
