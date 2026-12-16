import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from app import create_app
from board import ROOT
from rag import chunks_for

DRAFT = ("프로세스와 스레드 차이를 공부했는데 문맥 교환 비용이 아직 헷갈립니다. "
         "이 질문을 게시판에 올려도 될까요?")


class BoardTests(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.db_path = Path(self.directory.name) / "test.sqlite3"
        self.app = create_app(db_path=self.db_path, ai_mode="demo")
        self.client = self.app.test_client()
        self.services = self.app.extensions["board_services"]

    def test_web_pages_seed_and_persistence(self):
        page = self.client.get("/")
        self.assertEqual(page.status_code, 200)
        self.assertIn("AI로 점검", page.get_data(as_text=True))
        for path in ("/static/board.js", "/static/style.css"):
            with self.client.get(path) as asset:
                self.assertEqual(asset.status_code, 200)
        self.assertEqual(self.client.get("/static/app.py").status_code, 404)
        self.assertEqual(len(self.client.get("/api/posts").json), 32)
        detail = self.client.get("/api/posts/1").json
        self.assertEqual(len(detail["comments"]), 1)
        self.services.board.initialize()
        self.assertEqual(len(self.client.get("/api/posts").json), 32)
        self.assertEqual(self.client.get("/api/posts/900").status_code, 404)

    def test_rag_answers_with_id_and_title_or_declines(self):
        response = self.client.post("/api/rag/ask", json={"question": "BFS와 DFS는 언제 쓰나요?"})
        self.assertEqual(response.status_code, 200)
        result = response.json
        self.assertIn("[8]", result["answer"])
        self.assertIn("DFS", result["answer"])
        self.assertEqual(result["sources"][0], {"id": 8, "title": "BFS와 DFS는 언제 골라 쓰나요?"})
        unrelated = self.client.post(
            "/api/rag/ask", json={"question": "목성의 위성 유로파의 얼음 두께는 얼마인가요?"}
        ).json
        self.assertTrue(unrelated["insufficient"])
        self.assertEqual(unrelated["sources"], [])

    def test_chunk_overlap_and_new_comments_are_searchable(self):
        title = "혜성 스펙트럼 실습 메모"
        created = self.client.post("/api/posts", json={
            "title": title, "body": "\n".join("기본 관측 내용 정리 " * 80 for _ in range(3)),
            "tags": ["스펙트럼", "스펙트럼"],
        })
        self.assertEqual(created.status_code, 201)
        post_id = created.json["id"]
        self.assertEqual(created.json["tags"], ["스펙트럼"])
        self.assertGreater(len(list(chunks_for(created.json))), 3)
        question = {"question": "퀘이사 광도 편차"}
        self.assertTrue(self.client.post("/api/rag/ask", json=question).json["insufficient"])
        comment = self.client.post(f"/api/posts/{post_id}/comments", json={
            "body": "퀘이사 광도 편차는 퀘이사 광도 편차를 측정한 관측 자료에서 확인한다."
        })
        self.assertEqual(comment.status_code, 201)
        answer = self.client.post("/api/rag/ask", json=question).json
        self.assertIn(post_id, [post["id"] for post in answer["sources"]])
        self.assertIn("퀘이사 광도 편차", answer["answer"])

    def test_draft_review_uses_related_post_detail_then_user_saves(self):
        result = self.client.post("/api/agent/run", json={
            "request": "AI로 초안을 점검해줘", "body": DRAFT,
        }).json
        self.assertEqual(result["intent"], "review")
        self.assertIn(result["duplicates"], {"high", "review"})
        self.assertEqual(result["sources"][0]["id"], 1)
        self.assertIn("문맥 교환", result["title"])
        self.assertIn("스레드", result["tags"])
        self.assertEqual(result["used_tools"], ["detect_duplicate", "get_post", "suggest_tags"])
        self.assertEqual(len(self.client.get("/api/posts").json), 32)
        new = self.client.post("/api/posts", json={
            "title": result["title"], "body": DRAFT, "tags": result["tags"],
        })
        self.assertEqual(new.status_code, 201)
        self.assertEqual(self.client.get(f"/api/posts/{new.json['id']}").json["body"], DRAFT)
        with self.services.board.connect() as db:
            logs = db.execute(
                "SELECT operation, status FROM execution_log WHERE run_id = ? ORDER BY id",
                (result["run_id"],),
            ).fetchall()
        self.assertEqual([tuple(row) for row in logs], [
            ("run", "started"), ("classify", "ok"), ("detect_duplicate", "ok"),
            ("get_post", "ok"), ("suggest_tags", "ok"), ("run", "ok"),
        ])

    def test_agent_intents_errors_and_call_limit(self):
        requests = [
            ({"request": "프로세스와 스레드의 문맥 교환을 다룬 글을 찾아줘"}, "qa", "rag_ask"),
            ({"request": DRAFT}, "duplicate", "detect_duplicate"),
            ({"request": "제목과 태그를 추천해줘", "body": "SQLite에서 인덱스가 궁금합니다."},
             "writing", "suggest_tags"),
            ({"request": "#1 댓글 흐름을 정리해줘"}, "summary", "summarize_thread"),
        ]
        for payload, intent, tool in requests:
            with self.subTest(intent=intent):
                response = self.client.post("/api/agent/run", json=payload).json
                self.assertEqual(response["intent"], intent)
                self.assertEqual(response["used_tools"], [tool])
                self.assertEqual(response["errors"], [])
        failed = self.client.post("/api/agent/run", json={"request": "#99999 댓글을 요약해줘"}).json
        self.assertIn("게시글을 찾을 수 없습니다.", failed["answer"])
        with patch("agent.MAX_CALLS", 1):
            limited = self.client.post("/api/agent/run", json={
                "request": "AI로 초안을 점검해줘", "body": DRAFT,
            }).json
        self.assertEqual(limited["used_tools"], ["detect_duplicate"])
        self.assertIn("호출 횟수 제한", limited["answer"])
        self.assertEqual(self.client.post("/api/agent/run", json={"request": " "}).status_code, 400)
        self.assertEqual(self.client.post("/api/posts", json={"title": 4}).status_code, 400)

    def test_response_cache_survives_restart_and_skips_all_ai_calls(self):
        question = {"question": "BFS와 DFS는 언제 쓰나요?"}
        first = self.client.post("/api/rag/ask", json=question).json
        self.assertFalse(first.pop("cache_hit"))
        self.assertTrue(first["sources"])
        app = create_app(db_path=self.db_path, ai_mode="demo")
        rag = app.extensions["board_services"].rag
        with patch.object(rag, "search") as search, patch.object(rag.ai, "embed") as embed, \
                patch.object(rag.ai, "complete") as complete:
            again = app.test_client().post("/api/rag/ask", json=question).json
            self.assertTrue(again.pop("cache_hit"))
            self.assertEqual(first, again)
            search.assert_not_called()
            embed.assert_not_called()
            complete.assert_not_called()
        rag.threshold = 0.01
        self.assertFalse(rag.ask(question["question"])["cache_hit"])

    def test_response_cache_invalidated_by_post_and_comment_changes(self):
        rag = self.services.rag
        board = self.services.board
        question = "BFS와 DFS는 언제 쓰나요?"
        for sql in (
            "INSERT INTO posts SELECT 999, title, body, author, tags, created_at FROM posts LIMIT 1",
            "UPDATE posts SET title = 'changed' WHERE id = 999",
            "INSERT INTO comments (post_id, author, body, created_at) VALUES (999,'a','b','c')",
            "UPDATE comments SET body = 'changed' WHERE post_id = 999",
            "DELETE FROM comments WHERE post_id = 999",
            "DELETE FROM posts WHERE id = 999",
        ):
            self.assertFalse(rag.ask(question)["cache_hit"])
            self.assertTrue(rag.ask(question)["cache_hit"])
            with board.connect() as db:
                db.execute(sql)
        self.assertFalse(rag.ask(question)["cache_hit"])

    def test_change_during_generation_does_not_restore_stale_answer(self):
        rag = self.services.rag
        question = "BFS와 DFS는 언제 쓰나요?"
        generate = rag._answer

        def change_board(q):
            result = generate(q)
            rag.board.add_comment(1, {"body": "새 댓글"})
            return result

        with patch.object(rag, "_answer", side_effect=change_board):
            self.assertTrue(rag.ask(question)["sources"])
        self.assertFalse(rag.ask(question)["cache_hit"])
        self.assertTrue(rag.ask(question)["cache_hit"])

    def test_openai_grounding_contract_and_missing_key(self):
        app = create_app(db_path=self.db_path, ai_mode="openai")
        client = app.test_client()
        services = app.extensions["board_services"]
        services.ai.key = ""
        question = {"question": "프로세스와 스레드 차이"}
        self.assertEqual(client.post("/api/rag/ask", json=question).status_code, 502)
        with patch.object(services.rag, "search", return_value=[{
            "id": 1, "title": "프로세스와 스레드", "text": "스레드는 주소 공간을 공유한다."
        }]):
            with patch.object(services.ai, "complete", return_value={
                "answer": "스레드는 주소 공간을 공유합니다. [1]", "source_ids": [1], "insufficient": False,
            }):
                self.assertEqual(client.post("/api/rag/ask", json=question).json["sources"][0]["id"], 1)
            with patch.object(services.ai, "complete", return_value={
                "answer": "출처를 확인할 수 없습니다. [999]", "source_ids": [999], "insufficient": False,
            }):
                other = {"question": "스레드는 무엇을 공유하나요?"}
                self.assertTrue(client.post("/api/rag/ask", json=other).json["insufficient"])
                self.assertFalse(client.post("/api/rag/ask", json=other).json["cache_hit"])

    def test_mcp_stdio_handshake_tools_and_errors(self):
        def message(method, request_id=None, **params):
            result = {"jsonrpc": "2.0", "method": method, "params": params}
            if request_id is not None:
                result["id"] = request_id
            return json.dumps(result) + "\n"

        requests = "".join([
            message("initialize", 1, protocolVersion="2025-11-25", capabilities={},
                    clientInfo={"name": "unittest", "version": "1"}),
            message("notifications/initialized"),
            message("tools/list", 2),
            message("tools/call", 3, name="search_posts", arguments={
                "keyword": "스레드", "tag": "운영체제", "since": "2026-08-05", "until": "2026-08-05",
            }),
            message("tools/call", 4, name="get_post", arguments={"post_id": 1}),
            message("tools/call", 5, name="suggest_tags", arguments={"body": "SQLite 인덱스가 궁금합니다."}),
            message("tools/call", 6, name="get_post", arguments={"post_id": "oops"}),
        ])
        process = subprocess.run(
            [sys.executable, "-m", "mcp_server"], cwd=ROOT,
            env={**os.environ, "BOARD_DB": str(self.db_path), "BOARD_AI_MODE": "demo"},
            input=requests, text=True, encoding="utf-8", capture_output=True, check=True, timeout=20,
        )
        responses = {reply["id"]: reply["result"]
                     for reply in map(json.loads, process.stdout.splitlines())}
        self.assertEqual(responses[1]["protocolVersion"], "2025-11-25")
        self.assertEqual(len(responses[2]["tools"]), 5)
        for request_id in (3, 4, 5):
            self.assertFalse(responses[request_id]["isError"])
        self.assertEqual(json.loads(responses[3]["content"][0]["text"])["result"]["posts"][0]["id"], 1)
        self.assertTrue(responses[6]["isError"])
        logged = json.loads(responses[6]["content"][0]["text"])
        with self.services.board.connect() as db:
            log = db.execute("SELECT source, status FROM execution_log WHERE run_id = ?",
                             (logged["run_id"],)).fetchone()
        self.assertEqual(tuple(log), ("mcp", "error"))


if __name__ == "__main__":
    unittest.main()
