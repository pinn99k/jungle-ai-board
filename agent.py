"""Bounded workflows for board requests and draft review."""

import json
import re
from uuid import uuid4

from ai import AIError
from board import InputError, field, read_post_id
from rag import evidence_sentence

INTENTS = {"qa", "duplicate", "writing", "summary", "review"}
MAX_CALLS = 5
LEVELS = {
    "high": "높음 · 관련 글에 댓글로 추가 질문하는 것을 권장합니다.",
    "review": "검토 필요 · 기존 글에 답이 없다면 차이점을 적고 새 글을 작성하세요.",
    "low": "낮음 · 유사도 기준을 넘은 글이 없어 새 글을 작성할 수 있습니다.",
}


class Agent:
    def __init__(self, board, ai, rag, tools):
        self.board = board
        self.ai = ai
        self.rag = rag
        self.tools = tools

    def classify(self, request, explicit):
        if explicit is not None:
            return explicit
        if re.search(r"요약|댓글.*(정리|흐름)", request):
            return "summary"
        if re.search(r"AI로 점검|초안.*점검", request, re.IGNORECASE):
            return "review"
        if re.search(r"중복|유사한 글|올려도|올릴까", request):
            return "duplicate"
        if re.search(r"제목|태그|글쓰기", request) and re.search(r"추천|작성|보조", request):
            return "writing"
        if self.ai.mode == "openai":
            result = self.ai.complete(
                "요청 유형만 분류하라. 게시판 질문=qa, 중복 확인=duplicate, 글쓰기=writing, "
                "댓글 요약=summary, 통합 초안 점검=review. JSON 객체 {\"intent\":\"...\"}로 답한다.",
                {"request": request},
            )
            intent = result.get("intent")
            if isinstance(intent, str) and intent in INTENTS:
                return intent
        return "qa"

    def run(self, data):
        request = field(data, "request", 12000)
        body = field(data, "body", 12000, request)
        title = field(data, "title", 160) if "title" in data else ""
        declared = data.get("intent")
        if declared is not None and (not isinstance(declared, str) or declared not in INTENTS):
            raise InputError("지원하는 요청 유형이 아닙니다.")
        post_id = read_post_id(data["post_id"]) if "post_id" in data else None
        run_id = uuid4().hex
        used, errors, calls = [], [], set()
        result = {"answer": "", "sources": []}
        self.board.log(run_id, "agent", "run", "started", {"max_calls": MAX_CALLS})
        try:
            intent = self.classify(request, declared)
        except AIError as error:
            intent = "qa"
            errors.append("요청 분류: " + str(error))
        self.board.log(run_id, "agent", "classify", "ok", {"intent": intent})

        def call(name, arguments):
            signature = (name, json.dumps(arguments, sort_keys=True, ensure_ascii=False))
            if len(calls) >= MAX_CALLS or signature in calls:
                reason = "호출 횟수 제한 또는 동일 입력 반복으로 이 단계를 건너뛰었습니다."
                errors.append(f"{name}: {reason}")
                self.board.log(run_id, "agent", name, "blocked", {"reason": reason})
                return None
            calls.add(signature)
            used.append(name)
            if name == "rag_ask":
                try:
                    answer = self.rag.ask(arguments["question"])
                except AIError as error:
                    errors.append(f"{name}: {error}")
                    self.board.log(run_id, "agent", name, "error", {"reason": str(error)})
                    return None
                self.board.log(run_id, "agent", name, "ok", {"sources": len(answer["sources"])})
                return answer
            response = self.tools.invoke(name, arguments, source="agent", run_id=run_id)
            if not response["ok"]:
                errors.append(f"{name}: {response['error']}")
                return None
            return response["result"]

        if intent == "qa":
            result.update(call("rag_ask", {"question": request[:1600]}) or {})
        elif intent == "summary":
            if post_id is None:
                match = re.search(r"(?:#|게시글\s*|글\s*)([0-9]{1,18})", request)
                post_id = int(match[1]) if match else 0
            thread = call("summarize_thread", {"post_id": post_id})
            if thread:
                result.update(answer=thread["summary"],
                              sources=[{"id": thread["id"], "title": thread["title"]}])
            else:
                result["answer"] = "게시글 ID를 확인하세요. 예: #1 댓글을 요약해줘."
        elif intent == "writing":
            suggestion = call("suggest_tags", {"body": body, **({"title": title} if title else {})})
            if suggestion:
                result.update(answer="게시글의 추천 제목과 태그를 정리했습니다.", **suggestion)
        else:
            query = "\n".join(part for part in (title, body) if part)
            duplicate = call("detect_duplicate", {"text": query[:12000]})
            if duplicate:
                level = duplicate["level"]
                result.update(duplicates=level, answer=f"중복 가능성 {LEVELS[level]}",
                              sources=duplicate["posts"])
            if intent == "review":
                references = []
                for match in result["sources"][:2]:
                    detail = call("get_post", {"post_id": match["id"]})
                    if detail:
                        context = "\n".join([detail["body"], *(c["body"] for c in detail["comments"])])
                        references.append(f"[{detail['id']}] {evidence_sentence(body, context)}")
                if references:
                    result["answer"] += "\n\n관련 글에서 확인한 내용\n" + "\n".join(references)
                suggestion = call("suggest_tags", {"body": body, **({"title": title} if title else {})})
                if suggestion:
                    result.update(suggestion)
        if not result["answer"]:
            result["answer"] = "요청에 필요한 결과를 가져오지 못했습니다."
        if errors:
            result["answer"] += "\n\n완료하지 못한 단계\n" + "\n".join(errors)
        self.board.log(run_id, "agent", "run", "partial" if errors else "ok",
                       {"intent": intent, "tools": used, "errors": errors})
        return {**result, "intent": intent, "used_tools": used, "errors": errors,
                "run_id": run_id, "mode": self.ai.mode}
