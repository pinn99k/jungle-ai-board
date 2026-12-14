"""저장 전에 입력을 검사하고 정리한다. db.py의 저장 함수가 직접 부른다 (Q7)."""

TITLE_MAX = 100
BODY_MAX = 5000
AUTHOR_MAX = 30
TAG_MAX = 20
TAGS_MAX = 5
COMMENT_MAX = 1000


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
