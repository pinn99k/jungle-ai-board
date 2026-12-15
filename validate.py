"""입력을 검사하고 정리한다. db.py의 저장 · 검색 함수가 첫 줄에서 직접 부른다 (Q7)."""

from datetime import date

TITLE_MAX = 100
BODY_MAX = 5000
AUTHOR_MAX = 30
TAG_MAX = 20
TAGS_MAX = 5
COMMENT_MAX = 1000
KEYWORD_MAX = 50
SEARCH_LIMIT_MAX = 50
SUGGEST_LIMIT_MAX = 10
QUESTION_MAX = 300
SIMILAR_LIMIT_MAX = 10
REQUEST_MAX = 3000


class ValidationError(Exception):
    """입력이 저장 규칙에 맞지 않을 때 던진다. 메시지는 그대로 사용자에게 보여 준다."""


def _text(value, name, max_len, required=True):
    """글자 값 하나를 앞뒤 공백을 지워 돌려준다. 글자가 아니거나, 필수인데 비었거나, 너무 길면 ValidationError."""
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise ValidationError(f"{name}에는 글자를 넣어야 합니다")
    value = value.strip()
    if required and not value:
        raise ValidationError(f"{name} 칸이 비었습니다")
    if len(value) > max_len:
        raise ValidationError(f"{name}에는 {max_len}자까지 넣을 수 있습니다")
    return value


def clean_post(title, body, author, tags):
    """글 입력을 검사하고 정리된 (title, body, author, tags)를 돌려준다.
    작성자가 비면 '익명', 태그는 빈 것과 대소문자만 다른 중복을 뺀다."""
    title = _text(title, "제목", TITLE_MAX)
    body = _text(body, "본문", BODY_MAX)
    author = _text(author, "작성자", AUTHOR_MAX, required=False) or "익명"
    if tags is None:
        tags = []
    if not isinstance(tags, list):
        raise ValidationError("태그는 목록으로 보내야 합니다")
    cleaned, seen = [], set()
    for tag in tags:
        tag = _text(tag, "태그", TAG_MAX, required=False)
        if tag and tag.lower() not in seen:
            seen.add(tag.lower())
            cleaned.append(tag)
    if len(cleaned) > TAGS_MAX:
        raise ValidationError(f"태그는 {TAGS_MAX}개까지 달 수 있습니다")
    return title, body, author, cleaned


def clean_comment(author, body):
    """댓글 입력을 검사하고 정리된 (author, body)를 돌려준다. 작성자가 비면 '익명'."""
    author = _text(author, "작성자", AUTHOR_MAX, required=False) or "익명"
    body = _text(body, "댓글", COMMENT_MAX)
    return author, body


def _date(value, name):
    """'YYYY-MM-DD' 날짜 글자를 검사해 같은 형식으로 돌려준다. 비어 있으면 None."""
    if value in (None, ""):
        return None
    try:
        return date.fromisoformat(value).isoformat()
    except (TypeError, ValueError):
        raise ValidationError(f"{name}은 YYYY-MM-DD 형식이어야 합니다 (예: 2026-12-14)")


def _limit(value, max_value):
    """결과 개수 한도가 1 이상 max_value 이하의 정수인지 검사한다."""
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= max_value:
        raise ValidationError(f"개수는 1~{max_value} 사이의 정수여야 합니다")
    return value


def clean_search(keyword, tag, since, until, limit):
    """검색 조건을 검사하고 정리된 (keyword, tag, since, until, limit)를 돌려준다.
    빈 조건은 None이 되어 그 조건으로는 거르지 않는다. 날짜는 서울 기준 날짜 (Q12)."""
    keyword = _text(keyword, "검색어", KEYWORD_MAX, required=False) or None
    tag = _text(tag, "태그", TAG_MAX, required=False) or None
    since = _date(since, "시작일")
    until = _date(until, "종료일")
    if since and until and since > until:
        raise ValidationError("시작일이 종료일보다 늦습니다")
    return keyword, tag, since, until, _limit(limit, SEARCH_LIMIT_MAX)


def clean_suggest(title, body, limit):
    """태그 추천 입력을 검사하고 정리된 (title, body, limit)를 돌려준다. 제목과 본문이 둘 다 비면 안 된다."""
    title = _text(title, "제목", TITLE_MAX, required=False)
    body = _text(body, "본문", BODY_MAX, required=False)
    if not title and not body:
        raise ValidationError("제목이나 본문 중 하나는 있어야 합니다")
    return title, body, _limit(limit, SUGGEST_LIMIT_MAX)


def clean_question(question):
    """RAG 질문을 검사하고 앞뒤 공백을 지워 돌려준다. 비었거나 너무 길면 ValidationError."""
    return _text(question, "질문", QUESTION_MAX)


def clean_similar(question, limit):
    """의미 검색 입력을 검사한다. 질문은 clean_question 규칙, limit은 1~10."""
    return clean_question(question), _limit(limit, SIMILAR_LIMIT_MAX)


def clean_agent(request, kind, post_id, kinds):
    """Agent 요청을 검사한다. request는 3000자까지(글 초안이 들어옴), kind는 kinds 중 하나 또는 비움, post_id는 양의 정수 또는 비움."""
    request = _text(request, "요청", REQUEST_MAX)
    if kind in (None, ""):
        kind = None
    elif kind not in kinds:
        raise ValidationError(f"유형은 {', '.join(kinds)} 중 하나여야 합니다")
    if post_id is not None and (isinstance(post_id, bool) or not isinstance(post_id, int) or post_id < 1):
        raise ValidationError("글 번호는 1 이상의 정수여야 합니다")
    return request, kind, post_id
