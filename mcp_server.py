"""게시판 기능을 AI 앱이 부를 수 있는 MCP tool로 내놓는 서버 (Q13 · Q14 · Q20 · Q22).

두 가지로 띄운다.
- `python mcp_server.py`: stdio. AI 앱이 자식 프로세스로 띄우고 표준입출력 파이프로 JSON-RPC를 주고받는다.
- `python mcp_server.py --http`: Streamable HTTP. 따로 떠 있는 서버(compose의 mcp)에 우리 Agent와 외부 AI 앱이 URL로 붙는다.
데이터는 Flask 공개 API(APP_URL)로만 읽는다 (Q22). DB 파일 · Gemini 키를 갖지 않고, 검증 · 권한은 Flask 한 곳에서 한다.
그래서 Flask가 꺼져 있으면 tool은 "연결할 수 없습니다"로 실패한다.
"""
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx2
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.transport_security import TransportSecuritySettings

APP_URL = os.environ.get("APP_URL", "http://localhost:5000")
HTTP_TIMEOUT_S = 20  # search_similar는 색인 + 임베딩까지 한다 (Gemini 한도 15초 + 여유)
LOG_PATH = Path(os.environ.get("MCP_LOG", Path(__file__).with_name("mcp_calls.jsonl")))
SEOUL = timezone(timedelta(hours=9))  # 로그 시각을 db.py와 같은 서울 시각으로 (Q12). db.py는 import하지 않는다

mcp = MCPServer("jungle-board")


def _log(tool, args, started, result=None, error=None):
    """호출 한 번을 JSON 한 줄로 로그 파일에 남긴다. stdout은 프로토콜 전용 통로라 쓰지 않는다 [깊게]."""
    record = {
        "at": datetime.now(SEOUL).strftime("%Y-%m-%dT%H:%M:%S"),
        "tool": tool,
        "args": args,
        "ok": error is None,
        "ms": round((time.perf_counter() - started) * 1000, 1),
    }
    if error is None:
        record["result_chars"] = len(json.dumps(result, ensure_ascii=False))
    else:
        record["error"] = error
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with LOG_PATH.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def _call(tool, args, method, path, **request):
    """tool 하나를 Flask API 한 번으로 처리한다: HTTP 요청 → 응답 JSON → 호출 로그.
    Flask가 거절한 이유({"error"}, 4xx · 5xx)와 연결 실패는 ToolError로 바꿔 LLM이 읽고 고칠 수 있게 한다.
    그 밖의 예외는 SDK가 '사고'로 처리한다: LLM에는 tool 이름만, 자세한 내용은 서버 로그에만."""
    started = time.perf_counter()
    try:
        response = httpx2.request(method, APP_URL + path, timeout=HTTP_TIMEOUT_S, **request)
    except httpx2.HTTPError as e:  # 연결 거부 · 시간 초과
        _log(tool, args, started, error=f"{type(e).__name__}: {e}")
        raise ToolError("게시판 서버(Flask)에 연결할 수 없습니다") from e
    if response.is_error:
        try:
            message = response.json()["error"]
        except (ValueError, KeyError, TypeError):  # JSON이 아니거나 error 칸이 없는 응답
            message = f"게시판 서버 오류 {response.status_code}"
        _log(tool, args, started, error=f"{response.status_code} {message}")
        raise ToolError(message)
    result = response.json()
    _log(tool, args, started, result=result)
    return result


@mcp.tool()
def search_posts(
    keyword: str = "", tag: str = "", since: str = "", until: str = "", limit: int = 10
) -> list[dict]:
    """게시판 글을 조건으로 찾는다. 결과는 최신순이고 본문은 빠진다 (본문은 get_post로).

    keyword: 제목이나 본문에 들어 있는 낱말. 비우면 거르지 않음.
    tag: 태그 이름 하나 (대소문자 무시). 비우면 거르지 않음.
    since, until: 작성일 범위 'YYYY-MM-DD' (서울 기준, 양 끝 포함). 비우면 거르지 않음.
    limit: 최대 개수 1~50.
    """
    args = {"keyword": keyword, "tag": tag, "since": since, "until": until, "limit": limit}
    return _call("search_posts", args, "GET", "/api/posts", params=args)


@mcp.tool()
def get_post(post_id: int) -> dict:
    """게시글 번호로 제목, 본문, 작성자, 태그, 댓글 전체를 가져온다."""

    return _call("get_post", {"post_id": post_id}, "GET", f"/api/posts/{post_id}")


@mcp.tool()
def suggest_tags(title: str = "", body: str = "", limit: int = 5) -> list[dict]:
    """새 글의 제목과 본문을 보고, 게시판에 이미 있는 태그 중 어울리는 것을 많이 쓰인 순으로 추천한다.
    글에 이름이 직접 나오는 태그만 고르며, 새 태그를 지어내지는 않는다. limit: 1~10.
    """
    args = {"title": title, "body": body, "limit": limit}
    return _call("suggest_tags", args, "POST", "/api/tags/suggest", json=args)


@mcp.tool()
def search_similar(question: str, limit: int = 5) -> list[dict]:
    """질문과 뜻이 비슷한 게시글을 의미 검색(임베딩)으로 찾는다. 낱말이 달라도 찾는다.
    결과마다 글 번호, 제목, 관련도(0~1, 0.68 미만은 관련 약함), 가장 비슷한 부분(chunk)을 준다. limit: 1~10.
    """
    args = {"question": question, "limit": limit}
    return _call("search_similar", args, "GET", "/api/search/similar", params=args)


HTTP_PORT = 8001

if __name__ == "__main__":
    if "--http" in sys.argv:
        # 컨테이너 밖(내 PC)과 compose 안(app → mcp)에서 오는 Host만 받는다. DNS 리바인딩 방어는 켠 채로
        hosts = [f"{h}:{HTTP_PORT}" for h in ("localhost", "127.0.0.1", "mcp")]
        mcp.run("streamable-http", host="0.0.0.0", port=HTTP_PORT,
                transport_security=TransportSecuritySettings(allowed_hosts=hosts, allowed_origins=[]))
    else:
        mcp.run()  # stdio
