"""MCP 서버를 실제로 띄워 tool 목록과 호출 결과를 확인하는 시험 스크립트 (client 역할).

명세 8절: 실제 AI 앱에 연결하지 않아도, 스크립트로 tool 요청과 응답을 확인할 수 있으면 된다.
실행: docker compose exec app python mcp_check.py
"""
import asyncio
import json
import os
import sys

from mcp import Client, StdioServerParameters

SERVER = StdioServerParameters(
    command=sys.executable,
    args=["mcp_server.py"],
    # 자식 프로세스는 환경 변수를 다 물려받지 않는다. MCP 서버가 부를 Flask 주소를 넘긴다 (Q22: 데이터는 Flask API로만)
    env={"APP_URL": os.environ.get("APP_URL", "http://localhost:5000"),
         "MCP_LOG": os.environ.get("MCP_LOG", "/tmp/mcp_check_calls.jsonl")},
)

CALLS = [
    ("search_posts", {"keyword": "TCP"}),
    ("search_posts", {"tag": "git", "limit": 3}),
    ("search_posts", {"since": "2026-12-14"}),
    ("search_posts", {"keyword": "100%"}),
    ("get_post", {"post_id": 9}),
    ("suggest_tags", {"title": "malloc에서 TCP 소켓 버퍼 크기", "body": "C로 짜는데 헷갈려요"}),
    # 실패해야 하는 호출: 이유가 LLM에게 보이는지 확인
    ("get_post", {"post_id": 999}),
    ("search_posts", {"since": "어제"}),
    ("search_posts", {"limit": 500}),
    ("suggest_tags", {}),
    ("get_post", {"post_id": "아홉"}),
    ("delete_post", {"post_id": 1}),
]


def short(result):
    """tool 결과를 한 줄로 줄여 보여 준다. 실패면 오류 문구, 성공이면 개수나 제목."""
    text = result.content[0].text if result.content else ""
    if result.is_error:
        return f"오류: {text}"
    # 목록은 structured_content의 result에, dict는 content의 JSON 글자로 온다 (SDK v2)
    structured = result.structured_content or {}
    data = structured["result"] if "result" in structured else json.loads(text)
    if isinstance(data, list):
        items = ", ".join(f"[{d['id']}] {d['title'][:18]}" if "id" in d else f"{d['name']}({d['uses']})" for d in data[:4])
        return f"{len(data)}개: {items}"
    return f"[{data['id']}] {data['title']} / 댓글 {len(data['comments'])}개"


async def main():
    """서버를 띄우고, tool 목록을 받은 뒤, CALLS를 차례로 불러 결과를 찍는다."""
    async with Client(SERVER) as client:
        tools = await client.list_tools()
        print("도구 목록:", ", ".join(t.name for t in tools.tools))
        for name, args in CALLS:
            result = await client.call_tool(name, args, read_timeout_seconds=10)
            print(f"{name} {json.dumps(args, ensure_ascii=False)}\n  → {short(result)}")


if __name__ == "__main__":
    asyncio.run(main())
