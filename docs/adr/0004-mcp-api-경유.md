# ADR 0004: MCP 서버는 Flask 공개 API만 부른다

- 상태: 채택 (ADR 0001 Q3 중 "MCP도 db.py를 직접 쓴다" 부분을 대체)
- 날짜: 2026-12-16
- 결정한 사람: 사용자 (Q22)
- 원본: 질문 지도 `docs/question-maps/Q5-Agent.md` Q22. 다르면 그쪽이 맞다

## 맥락
MCP 서버가 `db.py` · `rag.py`를 import해서 DB 파일을 직접 열고, Gemini 키도 가졌다. 걷기 중 사용자가 "실무처럼 서버에서 다 처리"를 제안했다. 공개 MCP 서버(예: GitHub)는 서비스 API를 감싼다.

## 선택지
- A: 지금대로 직접. Flask가 꺼져도 MCP 동작. MCP 컨테이너가 DB · 키 보유
- B: Flask 공개 API만 HTTP로. 검증 · 권한이 Flask 한 곳. Flask가 죽으면 MCP도 실패, Agent → MCP → Flask 고리

## 결정
B. Flask에 `GET /api/posts?keyword&tag&since&until&limit`(조건 없으면 기존 목록), `POST /api/tags/suggest`, `GET /api/search/similar` 추가. MCP 컨테이너에서 DB 볼륨 · `.env` · 저장소 마운트 제거.

## 결정 이유
MCP가 뚫려도 공개 API 범위만 노출된다. 나중에 삭제 · 권한(Q5 · Q6)을 만들 때 검사할 곳이 하나다.

## 영향 범위
`app.py`, `mcp_server.py`, `compose.yaml`, `requirements.txt`(httpx2 명시), `mcp_check.py` · `demo_check.py` 실행 방법.

## 재검토 조건
- Flask를 한 번에 요청 하나만 받는 서버로 배포해야 할 때 (교착)
- MCP만 따로 살아 있어야 하는 요구가 생길 때
