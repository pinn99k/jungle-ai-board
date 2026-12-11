from mcp.server.fastmcp import FastMCP

import db
from board_tools import invoke

mcp = FastMCP("Jungle AI Board")


@mcp.tool()
def search_posts(keyword: str = "", tag: str = "", start: str = "", end: str = "") -> dict:
    """키워드, 태그, 기간(YYYY-MM-DD)으로 게시글을 찾습니다."""
    return invoke("search_posts", {"keyword": keyword, "tag": tag, "start": start, "end": end})


@mcp.tool()
def get_post(id: int) -> dict:
    """게시글의 본문과 댓글을 조회합니다."""
    return invoke("get_post", {"id": id})


@mcp.tool()
def summarize_thread(id: int) -> dict:
    """게시글과 댓글을 요약합니다."""
    return invoke("summarize_thread", {"id": id})


@mcp.tool()
def suggest_tags(title: str, body: str) -> dict:
    """개선된 제목과 태그를 추천합니다."""
    return invoke("suggest_tags", {"title": title, "body": body})


@mcp.tool()
def detect_duplicate(title: str, body: str) -> dict:
    """초안과 비슷한 게시글을 찾습니다."""
    return invoke("detect_duplicate", {"title": title, "body": body})


if __name__ == "__main__":
    db.init_db()
    mcp.run(transport="stdio")
