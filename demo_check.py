"""README용 결과를 깨끗한 데이터로 다시 만든다: 통합 시나리오 1개 + 테스트 질문 5개.

개발 DB(board.db)는 건드리지 않는다. DB_PATH로 받은 새 파일에 시드를 넣고, 그 파일을 보는 Flask와 MCP 서버를 따로 띄워 붙는다.
MCP 서버는 Flask API로만 데이터에 닿으므로(Q22) demo.db를 보는 Flask가 하나 더 필요하다.
실행 (app 컨테이너 안):
  DB_PATH=/data/demo.db flask --app app run --port 5001 &                        # demo.db를 보는 Flask
  APP_URL=http://localhost:5001 MCP_LOG=/tmp/demo_mcp.jsonl python mcp_server.py --http &   # 그 Flask를 부르는 MCP
  DB_PATH=/data/demo.db MCP_URL=http://localhost:8001/mcp python demo_check.py
"""
import json
import os
import time
from pathlib import Path

import agent
import db
import rag
import seed

# 댓글 요약 시험용. 시드 글에는 댓글이 없어서 7번(TCP 3-way handshake) 글에 토론을 단다
DEMO_COMMENTS = [
    ("서연", "서버도 자기 시작 순서 번호(ISN)를 상대에게 알려야 해서 SYN이 필요해요. ACK만 보내면 클라이언트는 서버 번호를 모릅니다."),
    ("현우", "그럼 SYN+ACK를 따로 두 번 보내면 4-way가 되는 거죠? 하나로 합쳐서 3번이 된 걸로 이해했어요."),
    ("도영", "맞아요. 그리고 오래된 중복 SYN이 늦게 도착했을 때 서버 SYN 덕분에 클라이언트가 거절할 수 있다는 설명도 RFC에 있어요."),
]

SCENARIO = "프로세스와 스레드 차이를 공부했는데 문맥 교환 비용이 아직 헷갈립니다.\n이 질문을 게시판에 올려도 될까요?"

TESTS = [
    ("RAG", "서버 껐다 켰더니 포트를 못 쓴대, 어떻게 해?", None, None),
    ("RAG", "김치찌개 맛있게 끓이는 법 알려줘", None, None),
    ("Agent", "프로세스와 스레드 차이를 설명한 글을 찾아줘", None, None),
    ("Agent", "이 게시글 댓글 흐름을 정리해줘", "summary", 7),
    ("Agent", "이번 주 많이 나온 주제를 알려줘", None, None),
]


def prepare():
    """새 DB 파일에 시드 + 시연용 댓글을 넣고 전체 색인한다. 파일이 있으면 지우고 새로 만든다(이 스크립트 전용 파일)."""
    path = Path(db.DB_PATH)
    assert path.name == "demo.db", "개발 DB를 지우지 않도록 demo.db에서만 돈다"
    path.unlink(missing_ok=True)
    seed.main()
    conn = db.connect()
    for author, body in DEMO_COMMENTS:
        db.create_comment(conn, 7, author, body)
    print(f"색인: {rag.sync(conn)}개 글")
    conn.close()


def retry(work, tries=3):
    """Gemini 503이 몇 분씩 이어질 때가 있어서(실측) 15초 쉬고 다시 해 본다."""
    for i in range(tries):
        try:
            return work()
        except rag.AIUnavailable as e:
            print(f"  (Gemini {e.status}, {i + 1}번째 실패)")
            time.sleep(15)
    return None


def show(r):
    """Agent 결과를 README에 옮기기 좋은 몇 줄로."""
    tools = " → ".join(f"{u['name']}{'' if u['ok'] else '(실패)'}" for u in r["tools_used"])
    print(f"  유형 {r['type']}({r['classified_by']}) · {r['steps']}바퀴 · {r['ms'] / 1000:.1f}초 · tool: {tools}")
    print(f"  결과: {json.dumps(r['result'], ensure_ascii=False)}")


def main():
    """통합 시나리오와 테스트 질문을 차례로 돌려 결과를 찍는다."""
    prepare()
    print("\n=== 통합 시나리오 (글쓰기 → AI로 점검) ===")
    r = retry(lambda: agent.run(SCENARIO, "check"))
    if r:
        show(r)
    for i, (kind, question, agent_type, post_id) in enumerate(TESTS, 1):
        print(f"\n=== 테스트 {i} [{kind}] {question} ===")
        if kind == "RAG":
            conn = db.connect()
            out = retry(lambda: rag.ask(conn, question))
            conn.close()
            if out:
                print(f"  답: {out['answer']}\n  출처: {out['sources']}")
        else:
            r = retry(lambda: agent.run(question, agent_type, post_id))
            if r:
                show(r)


if __name__ == "__main__":
    assert os.environ.get("MCP_URL", "").startswith("http://localhost"), "demo.db를 보는 MCP 서버(localhost)에 붙어야 한다"
    main()
