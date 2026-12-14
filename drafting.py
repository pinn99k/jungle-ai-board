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
