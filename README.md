# 정글 AI 게시판 도우미

## 1. 프로젝트 소개

크래프톤 정글 13기 개인 과제. 정글 학습 Q&A 게시판에서 기존 글에 근거해 질문에 답하고, 댓글을 요약하고, 새 글의 초안을 점검한다. 게시글과 댓글을 등록하고 조회할 수 있으며, 새 글의 저장은 사용자가 결정한다.

## 2. 사용 기술

Python 3.10+, Flask, SQLite, HTML·CSS·JavaScript(fetch)를 사용한다. SQLite 임베딩 캐시를 벡터 저장소로 사용하고 Python으로 코사인 유사도를 계산한다. OpenAI 모드에서는 Embeddings API와 Chat Completions API를 호출한다. MCP 도구를 로컬 stdio(JSON-RPC) 서버로도 호출할 수 있다.

## 3. 실행 방법과 환경 변수

Windows PowerShell에서 프로젝트 폴더를 열고 실행한다.

~~~powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
~~~

[http://127.0.0.1:5000](http://127.0.0.1:5000)에 접속한다. 첫 실행 시 SQLite 파일을 생성하고 샘플 질문·회고 **32개와 댓글 32개**를 넣는다. 같은 DB를 다시 열면 기존 글과 댓글을 보존한다.

| 환경 변수 | 기본값 및 역할 |
| --- | --- |
| `BOARD_AI_MODE` | 키가 있으면 `openai`, 없으면 `demo`. 명시적으로 선택 가능 |
| `OPENAI_API_KEY` | OpenAI 모드에서 필요한 키. 서버 프로세스의 환경 변수로 설정 |
| `OPENAI_CHAT_MODEL` | `gpt-4o-mini` |
| `OPENAI_EMBED_MODEL` | `text-embedding-3-small` |
| `BOARD_MIN_SCORE` | Demo `0.25`, OpenAI `0.32`. 검색에 남길 최소 코사인 유사도 |
| `BOARD_DB` | `data/board.sqlite3`. DB 파일 경로 |
| `BOARD_PORT` | `5000` |

키가 없는 **데모 모드**는 해시 기반 벡터 검색과 문장 발췌, 규칙 기반 제목·태그 추천을 사용한다. **OpenAI 모드**에서는 문서 임베딩과 질문 임베딩을 OpenAI에서 생성하고, 검색 결과를 LLM에 보내 출처가 있는 답을 만든다. 댓글 요약과 제목·태그 제안에도 LLM을 사용한다. 데모 모드와 아래 테스트는 외부 호출 없이 실행할 수 있다.

~~~powershell
$env:BOARD_AI_MODE = "openai"
$env:OPENAI_API_KEY = "<OpenAI API 키>"
.\.venv\Scripts\python.exe app.py
~~~

## 4. 웹 화면 설명

| 화면 | 할 수 있는 작업 |
| --- | --- |
| 게시글 목록 | 제목, 작성자, 태그와 작성일 확인. 제목·작성자·태그로 화면 필터링 |
| 게시글 상세 | 본문과 댓글 조회, 댓글 작성, AI 요약 요청 |
| 글 작성 | 제목·본문·태그 저장. **AI로 점검**을 통해 중복, 참고 글, 제목과 태그 제안 확인 |
| AI 도우미 | 질문 답변, 자연어 Agent 요청, 출처 링크와 도구 실행 목록 확인 |

## 5. API 목록

| 메서드 | 경로 | 입력 및 응답 |
| --- | --- | --- |
| GET | `/api/posts` | 제목, 작성자, 태그, 작성일이 담긴 목록 |
| GET | `/api/posts/<id>` | 게시글 본문과 댓글 |
| POST | `/api/posts` | `title`, `body`, 선택 `author`, `tags` 배열. 성공 201 |
| POST | `/api/posts/<id>/comments` | `body`, 선택 `author`. 성공 201 |
| POST | `/api/rag/ask` | `question`. `answer`, `sources`, `insufficient`, `cache_hit` |
| POST | `/api/agent/run` | `request`, 선택 `intent`, `post_id`, `title`, `body`. 답변·근거·도구 목록·실행 ID |

쓰기 API는 JSON 객체를 받는다. 잘못된 입력은 400, 존재하지 않는 게시글은 404, 직접 RAG 호출에서 외부 AI 실패는 502를 돌려준다. Agent의 일부 도구가 실패하면 실행 응답에 이유가 포함된다.

## 6. 데이터 구조

| 데이터 | 저장 내용 |
| --- | --- |
| `posts` | `id`, `title`, `body`, `author`, JSON 배열 `tags`, UTC `created_at` |
| `comments` | 댓글 ID, 게시글 FK, 작성자·본문·작성일 |
| `rag_responses` | 질문과 설정의 해시, 검증된 답변과 출처 (최근 저장한 500건) |
| `rag_revision` | 게시글·댓글 변경 횟수 |
| `embeddings` | 모델 이름, 청크 내용 SHA-256, 정규화된 벡터 |
| `execution_log` | 실행 ID, 출처(agent 또는 mcp), 작업·도구 이름, 상태, 오류 이유 또는 인자 이름, 시각 |
| `metadata` | seed 삽입 완료 표시 |

`seed.json`에 운영체제, 알고리즘, 네트워크, 웹·DB, Mini React, MNIST, RAG, MCP, Agent 등 주제와 댓글을 담았다. 글과 seed 완료 표시는 하나의 트랜잭션에서 기록한다.

## 7. RAG 구현 방식

### 게시판에서 실제로 동작하는 검색과 답변 생성

[app.py](app.py)의 `/api/rag/ask`가 질문을 받아 [rag.py](rag.py)에서 근거를 찾는다. [board.py](board.py)는 SQLite 조회와 캐시 관리를, [ai.py](ai.py)는 벡터 생성과 모델 호출을 담당한다.

**같은 질문을 다시 보내면** [응답 캐시](response_cache.py)에서 답변과 출처를 가져온다. 첫 요청은 `cache_hit: false`, 같은 질문을 다시 보내 저장된 답변을 사용하면 `cache_hit: true`다. 이때 문서 검색, 질문 임베딩, 답변 생성을 모두 건너뛴다. SQLite에 저장하므로 같은 DB로 재시작해도 사용할 수 있다.

질문 문구, AI 모드, 모델, 검색 설정이 일치해야 한다. 게시글이나 댓글을 추가·수정·삭제하면 SQLite 트리거가 응답 캐시를 비운다. 생성 중 게시판이 바뀐 답변, 근거 부족 응답과 오류는 저장하지 않는다. 기존 문서 임베딩은 계속 재사용한다. 현재 모든 사용자가 같은 공개 게시판을 조회하므로 캐시를 공유한다.

**저장된 답변이 없을 때의 처리 순서**

1. 게시글의 제목과 태그를 공통 헤더로 두고 본문과 댓글을 참고 문서에 넣는다. 긴 본문이나 댓글은 최대 600자, 90자 겹침으로 분할한다.
2. 검색할 때 DB의 현재 글과 댓글을 읽는다. 이전에 계산한 벡터는 모델·내용 해시로 재사용하고, 새로 생긴 청크만 벡터화한다.
3. 질문도 같은 모델로 벡터화한다. 코사인 유사도가 기준값 이상인 청크 중 상위 5개를 고른다.
4. OpenAI 모드에서 질문과 청크를 LLM의 문맥으로 전달한다. 응답의 인용 번호가 검색된 출처와 일치하는지 확인한다. 데모에서는 관련 문장과 출처를 반환한다.
5. 검색 결과가 없거나 모델이 근거 부족을 반환하면 근거가 부족하다고 표시한다. 각 출처에 게시글 ID와 제목을 보여주므로 사용자가 원문을 열어 확인할 수 있다.

### WEEK 16 · 같은 질문, 같은 LLM, 다른 검색 결과

#### 1. 실험 개요

같은 질문을 Gemini에 던지고, 검색 방식과 전달하는 게시글 수에 따라 답변이 어떻게 달라지는지 비교했습니다.

![1. 같은 질문, 같은 LLM, 다른 검색 결과](docs/diagrams/week16-01.svg)

#### 2. 예시 질문과 게시글 세 편

질문에 ‘스레드’라는 단어가 없어도 두 작업이 같은 주소 공간을 쓸 수 있는지 설명한 글을 찾을 수 있을까요?

![2. 이 질문에 답하려면 세 글 중 어느 글을 읽어야 할까요?](docs/diagrams/week16-02.svg)

#### 3. 검색 준비 과정

게시글에서 내용을 추출하고 긴 글을 나눈 뒤, 각 조각과 질문을 숫자 벡터로 바꿉니다.

![3. 게시글과 질문을 어떻게 비교할까요?](docs/diagrams/week16-03.svg)

#### 4. 실험 1 · 세 가지 검색 기준

Dense는 의미의 유사도를, BM25는 겹치는 표현의 빈도와 희귀도를 살피고, Hybrid는 두 검색의 순위를 합칩니다.

![4. 세 검색 방식은 어떤 단서로 순위를 정할까요?](docs/diagrams/week16-04.svg)

#### 5. Dense · 벡터 방향 비교

질문과의 코사인 유사도는 스레드 글이 0.660으로 DNS 글의 0.653보다 근소하게 높았습니다.

![5. Dense는 스레드 글을 근소한 차이로 1위에 올렸습니다](docs/diagrams/week16-05.svg)

#### 6. BM25 · 질문과 겹치는 표현

DNS 글과 댓글에는 질문에 나온 ‘주소를’과 ‘동시에’가 모두 등장해 높은 점수를 받았습니다.

![6. BM25는 ‘주소를’과 ‘동시에’가 겹친 DNS 글을 골랐습니다](docs/diagrams/week16-06.svg)

#### 7. Hybrid · 두 순위의 결합

Dense에서 2위, BM25에서 1위였던 DNS 글이 두 순위를 합산한 RRF 점수에서 1위를 차지했습니다.

![7. 두 순위를 합쳐도 DNS 글이 1위였습니다](docs/diagrams/week16-07.svg)

#### 8. 실험 1 결과 · 질문 유형별 순위

이번 예시에서 스레드 글을 가장 먼저 찾은 방식은 의역형에서 Dense, 키워드형에서 BM25, 복합형에서 Hybrid였습니다.

![8. 질문의 표현에 따라 스레드 글을 먼저 찾는 방식이 달랐습니다](docs/diagrams/week16-08.svg)

#### 9. 실험 2 · Gemini에 전달할 글 수

세 검색 방식에서 각각 상위 1편, 2편, 3편을 Gemini에 전달해 총 9개의 답변을 비교했습니다.

![9. 상위 몇 편까지 전달해야 스레드 글이 포함될까요?](docs/diagrams/week16-09.svg)

#### 10. BM25 사례 · 세 번째 글의 역할

상위 두 편만으로는 근거가 부족했지만, 스레드 글을 추가하자 Gemini가 메모리 공유 원리를 설명했습니다.

![10. 세 번째 글을 추가하자 Gemini의 답변이 달라졌습니다](docs/diagrams/week16-10.svg)

#### 11. 실험 2 결과 · 답변과 출처가 모두 맞은 시점

이 질문에서 Gemini가 처음으로 정확한 답변과 출처를 함께 제시한 시점은 Dense 1편, Hybrid 2편, BM25 3편이었습니다.

![11. 두 편씩 전달했을 때 Dense와 Hybrid가 답변에 성공했습니다](docs/diagrams/week16-11.svg)

#### 12. 회고 · 검색 방식과 Top-K 선택

질문에 맞는 검색 방식을 고르고, 적은 수의 글로도 필요한 근거를 전달할 수 있도록 Top-K를 조정하는 것이 중요합니다.

![12. 검색 방식과 Top-K를 함께 고려해야 합니다](docs/diagrams/week16-12.svg)

## 8. MCP tool 목록

~~~powershell
.\.venv\Scripts\python.exe -m mcp_server
~~~

stdin으로 JSON-RPC 한 줄을 읽고 stdout에 한 줄을 반환한다. `initialize`로 `2025-11-25`를 협상하고 `notifications/initialized`를 보낸 뒤 `tools/list`와 `tools/call`을 실행한다. 브라우저 Agent와 stdio 서버는 같은 도구 등록부를 사용한다.

| 도구 | 용도 |
| --- | --- |
| `search_posts` | 키워드, 태그, UTC 날짜 범위로 글 조회 |
| `get_post` | ID로 글 본문·댓글 조회 |
| `summarize_thread` | 본문과 댓글 흐름 요약 |
| `suggest_tags` | 초안의 개선된 제목과 태그 추천 |
| `detect_duplicate` | 초안 임베딩으로 유사 글과 중복 가능성 조회 |

도구마다 입력 스키마를 공개한다. 서버가 입력 타입·길이·범위·누락 필드를 검증하고, 오류는 `isError: true`와 이유를 반환한다. 호출 기록은 SQLite에 저장한다.

## 9. Agent 처리 흐름

웹 요청은 [agent.py](agent.py)가 [board_tools.py](board_tools.py)의 도구를 직접 호출해 처리한다. 외부 MCP 클라이언트는 [mcp_server.py](mcp_server.py)를 통해 같은 도구를 호출한다. `rag_ask`는 Agent 내부의 RAG 실행 경로다.

요청을 **게시판 질의응답, 중복 확인, 글쓰기 보조, 댓글 요약, 통합 초안 점검**으로 분류한다. 화면의 점검·요약 버튼은 유형을 명시한다. 일반 입력은 요청 문구로 분류하며, OpenAI 모드에서 문구로 분류하기 어려우면 LLM에 유형만 묻는다.

| 요청 | 실행 경로 |
| --- | --- |
| 게시판 질문 | `rag_ask` |
| 중복 확인 | `detect_duplicate` |
| 글쓰기 보조 | `suggest_tags` |
| 댓글 요약 | `summarize_thread` |
| 초안 점검 | `detect_duplicate` → 관련 글의 `get_post` 최대 2회 → `suggest_tags` |

한 실행에 최대 5번 호출하고 같은 도구·같은 입력은 재호출하지 않는다. 최종 응답에 도구 목록과 실패 이유를 넣고, 실행 ID로 분류·도구·완료 로그를 조회할 수 있다.

## 10. 통합 시나리오 실행 결과

1. **글 작성** 화면에서 본문에 “프로세스와 스레드 차이를 공부했는데 문맥 교환 비용이 아직 헷갈립니다. 이 질문을 게시판에 올려도 될까요?”를 입력한다.
2. **AI로 점검**을 누르면 `detect_duplicate → get_post → suggest_tags`가 실행된다.
3. 데모 응답은 **중복 검토 필요**, 참고 글 **[1] 프로세스와 스레드의 차이와 문맥 교환**, 추천 제목 **문맥 교환 개념 질문 · 프로세스, 스레드**, 태그 **문맥 교환·프로세스·스레드**를 반환했다.
4. 기존 글을 읽고 댓글을 남기거나, 이해되지 않은 부분을 좁혀 **추천 제목·태그 적용** 후 **게시글 저장**을 누른다. 테스트에서는 점검 전후 글 개수가 32개로 유지됐고, 명시적으로 저장한 뒤 새 글이 조회됐다.

## 11. 테스트 질문 5개와 결과

초기 게시글 32편으로 시작해 Flask 테스트 클라이언트로 데모 API를 호출했다. 다섯 요청 모두 HTTP 200을 반환했다.

| 질문·입력 | 실행 | 관찰된 결과 |
| --- | --- | --- |
| BFS와 DFS는 언제 쓰나요? | RAG | 출처 **#8**. BFS는 가중치 없는 그래프의 간선 수 최단 경로, DFS는 경로를 깊게 탐색 |
| 목성의 위성 유로파의 얼음 두께는 얼마인가요? | RAG | 근거 부족 응답. 참고 게시글 0개 |
| AI로 초안을 점검해줘 (10번의 본문 입력) | Agent 초안 점검 | **#1** 상세 조회 후 유사도 0.324, 중복 검토 필요, 추천 제목·태그, 도구 3개 표시 |
| SQLite에서 인덱스가 쿼리 실행 계획에 어떤 영향을 주나요? 제목과 태그를 추천해줘 | Agent 글쓰기 | `suggest_tags` 호출. 제목 **SQLite 개념 질문 · 인덱스**, 태그 **SQLite, 인덱스** |
| #1 게시글 댓글 흐름을 정리해줘 | Agent 댓글 요약 | `summarize_thread` 호출. 본문과 주소 공간·TLB 영향에 관한 댓글을 함께 정리 |

~~~powershell
.\.venv\Scripts\python.exe -m unittest -v
~~~

`test_board.py`의 자동 테스트 7개가 모두 통과했다. 테스트는 API, seed 중복 방지, 새 댓글의 RAG 반영, 근거 부족, 다섯 Agent 유형과 오류·호출 제한, MCP stdio의 초기화와 도구 요청·응답을 확인한다. OpenAI의 인용 처리 계약은 모의 응답으로 검사하며, 실제 API 호출 결과는 위 표에 포함하지 않았다.

## 12. 구현하며 배운 점

- 게시글 제목·태그는 청크마다 같은 주제를 알려준다. 긴 본문 뒤에 짧은 댓글을 합치면 검색에서 놓치는 사례가 있어, 긴 글의 댓글은 별도 청크로 나눴다.
- 출처 ID 검증과 근거 부족 응답이 있어야 답변을 게시판 원문과 대조할 수 있다. 검색 유사도와 인용 ID만으로 각 문장의 사실성이 보장되지는 않는다.
- Agent의 도구 이름과 입력·결과를 구분해 기록하면 분류 오류와 모델·도구 실패를 따로 재현할 수 있다.

## 13. 한계점과 개선 아이디어

- 데모는 단어·부분 문자열이 겹치는 검색에 강하고 표현이 크게 다른 질문에는 한계가 있다. 검색 임계값을 조정할 때 질문과 기대 출처를 함께 검증해야 한다.
- 현재 전체 청크를 순회하므로 데이터가 크게 늘면 별도 벡터 인덱스, 캐시 만료 정책, 비동기 인덱싱이 필요하다. 인증·운영 권한 관리와 원격 MCP 전송은 과제 범위 밖이다.

[OpenAI Embeddings API](https://developers.openai.com/api/reference/resources/embeddings/methods/create) · [OpenAI Chat Completions API](https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create) · [MCP stdio 규격](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports) · [MCP Tools 규격](https://modelcontextprotocol.io/specification/2025-11-25/server/tools)
