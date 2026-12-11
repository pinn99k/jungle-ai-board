"""OpenAI API calls and a deterministic demonstration embedding mode."""

import hashlib
import json
import math
import os
import re
from collections import Counter
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class AIError(RuntimeError):
    pass


STOP_WORDS = set("""
ai 어떤 해당 하는 있는 에서 에게 으로 그리고 대해 알려줘 알려주세요 설명해줘
정리해줘 요약해줘 찾아줘 찾아주세요 점검 추천 글 게시글 게시판 질문 가능
새 글로 올려도 될까요 제목 태그 부탁 추천해줘 결국 아직 공부했는데 헷갈립니다 차이를
""".split())


def terms(text):
    return [token for token in re.findall(r"[a-z0-9]+|[가-힣]+", text.casefold())
            if len(token) > 1 and token not in STOP_WORDS]


def normalize(vector):
    length = math.sqrt(sum(value * value for value in vector))
    return [value / length for value in vector] if length else vector


def demo_embedding(text):
    features = Counter()
    for token in terms(text):
        features["word:" + token] += 2.0
        if re.fullmatch(r"[가-힣]{2,}", token):
            for i in range(len(token) - 1):
                features["pair:" + token[i:i + 2]] += 0.85
    vector = [0.0] * 2048
    for feature, count in features.items():
        digest = hashlib.blake2b(feature.encode("utf-8"), digest_size=4).digest()
        vector[int.from_bytes(digest[:2], "big") % len(vector)] += (
            math.sqrt(count) if digest[2] % 2 else -math.sqrt(count)
        )
    return normalize(vector)


class AI:
    def __init__(self, mode=None):
        self.key = os.getenv("OPENAI_API_KEY", "").strip()
        self.mode = mode or os.getenv("BOARD_AI_MODE") or ("openai" if self.key else "demo")
        if self.mode not in {"demo", "openai"}:
            raise ValueError("BOARD_AI_MODE는 demo 또는 openai여야 합니다.")
        self.chat_model = os.getenv("OPENAI_CHAT_MODEL", "gpt-4o-mini")
        self.embed_model = os.getenv("OPENAI_EMBED_MODEL", "text-embedding-3-small")

    @property
    def cache_model(self):
        return f"openai:{self.embed_model}" if self.mode == "openai" else "demo:hash-2048-v1"

    def _request(self, endpoint, payload):
        if not self.key:
            raise AIError("OpenAI 모드에는 OPENAI_API_KEY가 필요합니다.")
        request = Request(
            "https://api.openai.com/v1/" + endpoint,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={"Authorization": "Bearer " + self.key, "Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urlopen(request, timeout=25) as response:
                return json.load(response)
        except HTTPError as error:
            raise AIError(f"OpenAI API 요청이 실패했습니다. HTTP {error.code}") from error
        except (URLError, TimeoutError, ValueError) as error:
            raise AIError("OpenAI API 연결 또는 응답을 확인할 수 없습니다.") from error

    def embed(self, texts):
        if self.mode == "demo":
            return [demo_embedding(text) for text in texts]
        result = self._request("embeddings", {"model": self.embed_model, "input": texts})
        try:
            items = sorted(result["data"], key=lambda item: item["index"])
            if [item["index"] for item in items] != list(range(len(texts))):
                raise ValueError()
            return [normalize(item["embedding"]) for item in items]
        except (KeyError, TypeError, ValueError) as error:
            raise AIError("OpenAI 임베딩 응답 형식이 올바르지 않습니다.") from error

    def complete(self, instructions, data):
        response = self._request("chat/completions", {
            "model": self.chat_model,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": instructions},
                {"role": "user", "content": json.dumps(data, ensure_ascii=False)},
            ],
        })
        try:
            content = json.loads(response["choices"][0]["message"]["content"])
            if not isinstance(content, dict):
                raise ValueError()
            return content
        except (KeyError, IndexError, TypeError, ValueError) as error:
            raise AIError("OpenAI 답변의 JSON 형식이 올바르지 않습니다.") from error
