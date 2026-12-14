import re
import sys
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from drafting import (Draft, PostSummary, TagRecommendation,
                      generate_draft, recommend_tags, summarize_post)
from embedding import find_similar

from db import db

KST = ZoneInfo("Asia/Seoul")
articles = db.get_collection('articles')

mcp = MCPServer(
    "jungle-board",
    instructions="정글 AI 게시판의 글을 검색·조회·요약하고, 새 글의 초안·태그·비슷한 기존 글을 찾아준다.",
)

def _summary(a: dict) -> dict:
    return {
        "post_id": a["post_id"],
        "title": a["title"],
        "tags": a.get("tags", []),
        "user": a.get("user"),
        "created_at": a["created_at"].astimezone(KST).isoformat(),
        "comment_count": len(a.get("comments", [])),
    }

def _parse_date(value: str) -> datetime:
    """'YYYY-MM-DD'를 한국시간 자정으로 바꿔요. 형식이 틀리면 모델이 고칠 수 있게 ToolError로 알려요."""
    try:
        return datetime.fromisoformat(value).replace(tzinfo=KST)
    except ValueError:
        raise ToolError(f"날짜 '{value}'를 읽지 못했습니다. 'YYYY-MM-DD' 형식으로 보내주세요.")

# 1) 키워드·태그·기간으로 검색
@mcp.tool()
def search_posts(
    keyword: str | None = None,
    tags: list[str] | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    limit: int = 10,
) -> list[dict]:
    """게시글을 검색한다. keyword는 제목·본문에서 대소문자 무시 부분일치,
    tags는 모두 포함한 글만, date_from/date_to는 'YYYY-MM-DD'(한국시간, 양끝 포함).
    결과는 최신순 요약 목록이며 본문은 get_post로 조회한다."""
    q: dict = {}
    if keyword:
        rx = {"$regex": re.escape(keyword), "$options": "i"}
        q["$or"] = [{"title": rx}, {"body": rx}]
    if tags:
        q["tags"] = {"$all": tags}
    if date_from or date_to:
        r = {}
        if date_from:
            r["$gte"] = _parse_date(date_from)
        if date_to:
            r["$lt"] = _parse_date(date_to) + timedelta(days=1)
        q["created_at"] = r
    cur = articles.find(q, {"_id": 0, "body": 0}).sort("created_at", -1).limit(min(limit, 50))
    return [_summary(a) for a in cur]

# 2) ID로 본문 + 댓글 조회
@mcp.tool()
def get_post(post_id: int) -> dict:
    """post_id로 게시글 하나의 제목, 본문, 태그, 댓글 전체를 조회한다."""
    a = articles.find_one({"post_id": post_id}, {"_id": 0})
    if a is None:
        # ToolError는 "예상한 실패"라서 메시지가 그대로 모델에게 전달돼요 (ValueError는 숨겨져요)
        raise ToolError(f"{post_id}번 글이 없습니다.")
    return _summary(a) | {"body": a["body"], "comments": a.get("comments", [])}

# 3) 제목·본문 구조·태그 초안 생성
@mcp.tool()
def draft_post(topic: str, notes: str = "") -> Draft:
    """주제와 메모로 새 게시글의 제목, 본문 구조(섹션 목록), 태그 초안을 만든다.
    태그는 게시판에 이미 있는 태그를 우선 재사용한다."""
    return generate_draft(topic, notes)

# 4) 유사한 글 찾기
@mcp.tool()
def find_similar_posts(title: str, body: str, limit: int=5) -> list[dict]:
    """제목(title)과 본문(body)를 받아서, 유사한 게시글을 찾는다.
    게시글 후보는 limit으로 정한다. (기본값은 5개)
    score는 코사인 유사도(0~1)이고, 0.90 이상만 돌려준다. 빈 목록이면 비슷한 글이 없는 것."""
    if not (title and body):
        raise ToolError('제목 또는 본문이 없습니다. 양식을 맞춰주세요.')
    text = f'{title}\n\n{body}'
    return find_similar(text, limit, 0.90)

# 5) 제목·본문으로 태그 추천
@mcp.tool()
def recommend_post_tags(title: str, body: str) -> TagRecommendation:
    """글의 제목과 본문을 읽고 태그 2~4개를 추천한다. 게시판의 기존 태그를 우선 재사용하고,
    new_tags에는 추천 태그 중 게시판에 아직 없는 태그가 들어간다."""
    if not (title.strip() and body.strip()):
        raise ToolError("제목과 본문을 모두 보내주세요.")
    return recommend_tags(title, body)

# 6) 글과 댓글 요약
@mcp.tool()
def summarize_post_by_id(post_id: int) -> PostSummary:
    """post_id 글의 본문을 요약(summary, key_points)하고 댓글 의견을 요약(comment_summary)한다.
    원문 전체가 필요하면 get_post를 쓴다."""
    a = articles.find_one({"post_id": post_id}, {"_id": 0})
    if a is None:
        raise ToolError(f"{post_id}번 글이 없습니다.")
    return summarize_post(a)

if __name__ == "__main__":
    if "--http" in sys.argv:
        # 웹 에이전트(agent.py)용: http://127.0.0.1:8000/mcp 로 계속 떠 있어요
        mcp.run(transport="streamable-http", port=8000)
    else:
        mcp.run()      # Claude(.mcp.json)용: 기본값 stdio
