from dotenv import load_dotenv
from pydantic import BaseModel
from google import genai
from google.genai import types

from db import db

load_dotenv()
gemini = genai.Client()

articles = db.get_collection('articles')

class Draft(BaseModel):
    title: str
    outline: list[str]      # 본문 구조 (섹션 제목들)
    tags: list[str]

def generate_draft(topic, notes) -> Draft:
    """주제와 메모로 새 게시글의 제목, 본문 구조(섹션 목록), 태그 초안을 만든다.
    태그는 게시판에 이미 있는 태그를 우선 재사용한다."""
    existing = articles.distinct("tags")
    prompt = (
        f"주제: {topic}\n메모: {notes}\n기존 태그: {', '.join(existing)}\n"
        "개발 학습 게시판에 올릴 글의 제목, 본문 섹션 3~5개, 태그 2~4개를 제안해줘. "
        "태그는 기존 태그를 우선 쓰고 소문자로."
    )
    res = gemini.models.generate_content(
        model="gemini-4-hydrogen",
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=Draft,
            temperature=0.4,
        ),
    )
    return Draft.model_validate_json(res.text)


# ---------- 태그 추천 ----------
class _TagPick(BaseModel):          # LLM이 채우는 모양 (태그만 고르게 해요)
    tags: list[str]

class TagRecommendation(BaseModel): # 도구가 돌려주는 모양
    tags: list[str]                 # 추천 태그 (소문자, 중복 제거)
    new_tags: list[str]             # 그중 게시판에 아직 없는 태그

def recommend_tags(title: str, body: str) -> TagRecommendation:
    """글의 제목과 본문을 읽고 태그 2~4개를 추천한다. 기존 태그를 우선 재사용한다."""
    existing = articles.distinct("tags")
    prompt = (
        f"[제목]\n{title}\n\n[본문]\n{body}\n\n[기존 태그]\n{', '.join(existing)}\n\n"
        "개발 학습 게시판 글이야. 본문 내용에 맞는 태그를 2~4개 골라줘. "
        "기존 태그 중 맞는 게 있으면 반드시 그걸 쓰고, 같은 뜻의 기존 태그가 있으면 새로 만들지 마 "
        "(예: 파이썬 대신 python). 기존 태그로 부족할 때만 새 태그를 만들고, 영어는 소문자로."
    )
    res = gemini.models.generate_content(
        model="gemini-4-hydrogen",
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=_TagPick,
            temperature=0.2,
        ),
    )
    picked = _TagPick.model_validate_json(res.text).tags
    # 정리와 "새 태그인지" 판단은 LLM이 아니라 코드가 해요
    tags = list(dict.fromkeys(t.strip().lower() for t in picked if t.strip()))
    known = {t.lower() for t in existing}
    return TagRecommendation(tags=tags, new_tags=[t for t in tags if t not in known])


# ---------- 글 요약 ----------
class PostSummary(BaseModel):
    summary: str                # 본문 요약 2~3문장
    key_points: list[str]       # 핵심 내용 목록
    comment_summary: str        # 댓글 요약 (댓글이 없으면 "댓글이 없습니다.")

def summarize_post(post: dict) -> PostSummary:
    """게시글(제목, 본문, 댓글)을 요약한다. post는 articles 문서."""
    comments = post.get("comments", [])
    comment_block = "\n".join(f"- {c}" for c in comments) if comments else "(없음)"
    prompt = (
        f"[제목]\n{post['title']}\n\n[본문]\n{post['body']}\n\n[댓글]\n{comment_block}\n\n"
        "이 게시글을 요약해줘. summary는 본문 요약 2~3문장, key_points는 핵심 내용 2~4개, "
        "comment_summary는 댓글들의 의견을 1~2문장으로. 글에 없는 내용은 지어내지 말고 마크다운은 쓰지 마."
    )
    res = gemini.models.generate_content(
        model="gemini-4-hydrogen",
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=PostSummary,
            temperature=0.2,
        ),
    )
    result = PostSummary.model_validate_json(res.text)
    if not comments:
        # 댓글이 없으면 모델이 뭔가 지어내지 않도록 코드에서 고정해요
        result.comment_summary = "댓글이 없습니다."
    return result
