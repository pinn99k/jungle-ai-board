# AI 게시판 도우미 구현 로드맵

직접 구현하면서 하나씩 체크하며 따라가는 단계별 가이드입니다.
상세 과제 요구사항은 [ASSIGNMENT.md](./ASSIGNMENT.md)를 참고하세요.

---

## 목표 폴더 구조

```text
ai게시판/
├── app.py              # Flask 서버 + API 라우트
├── db.py               # SQLite 연결, 테이블 생성, DB 조회/저장 함수
├── seed.py             # 게시글 30개+ 더미 데이터 삽입 스크립트
├── rag.py              # (Day 2~3) 문서 변환, 청킹, 임베딩, 검색, RAG 답변
├── mcp_tools.py        # (Day 4) 게시판 기능 MCP tool 3개+ & 검증/로그
├── agent.py            # (Day 5) 요청 분류, tool 호출 루프, 실행 로그
├── templates/
│   └── index.html      # 프론트엔드 화면
└── static/
    ├── style.css       # 최소 스타일
    └── app.js          # fetch API 호출 & DOM 렌더링
```

> `db.py`를 분리해 두면 Day 3~4에 RAG·MCP tool에서 DB 함수를 그대로 `import`해서 재사용할 수 있습니다.

---

## Day 1: 기본 게시판 웹앱 구현

> **목표**: AI 기능 없이, 브라우저에서 목록 조회 / 상세 조회 / 글 작성 / 댓글 작성이 동작하고 더미 데이터 30개 이상이 들어있는 상태

### Step 1. 환경 준비
- [ ] Flask 설치: `.venv/bin/pip install flask`
- [ ] `test.py` 실행해서 Gemini 텍스트 생성(`gemini-2.5-flash`) & 임베딩(`gemini-embedding-001`) 동작 확인
- [ ] `.gitignore` 변경사항 커밋

### Step 2. DB 스키마 & CRUD 함수 (`db.py`)
- [ ] `get_connection()` 작성
  - `board.db` 연결 반환
  - `conn.row_factory = sqlite3.Row` 설정 (컬럼명으로 값 접근 가능)
- [ ] `init_db()` 작성 (`CREATE TABLE IF NOT EXISTS`)
  - **`posts` 테이블**
    - `id` (`INTEGER PRIMARY KEY AUTOINCREMENT`)
    - `title` (`TEXT NOT NULL`)
    - `body` (`TEXT NOT NULL`)
    - `author` (`TEXT NOT NULL`)
    - `tags` (`TEXT NOT NULL`) — `json.dumps(["RAG", "OS"])` 형태 JSON 문자열
    - `created_at` (`TEXT NOT NULL`) — ISO 형식 (`datetime.now().isoformat()`)
  - **`comments` 테이블**
    - `id` (`INTEGER PRIMARY KEY AUTOINCREMENT`)
    - `post_id` (`INTEGER NOT NULL`, `FOREIGN KEY(post_id) REFERENCES posts(id)`)
    - `author` (`TEXT NOT NULL`)
    - `body` (`TEXT NOT NULL`)
    - `created_at` (`TEXT NOT NULL`)
- [ ] CRUD 함수 4개 작성
  - `get_posts()`: 전체 게시글 목록 최신순 조회 (`tags`는 `json.loads()`로 리스트 복원)
  - `get_post(post_id)`: 게시글 1개 + 해당 글의 `comments` 리스트 포함 반환 (없으면 `None`)
  - `create_post(title, body, author, tags)`: 게시글 저장 후 생성된 글(또는 `id`) 반환
  - `create_comment(post_id, author, body)`: 댓글 저장 후 생성된 댓글 반환

### Step 3. Flask API 라우트 (`app.py`)
- [ ] 앱 시작 시 `init_db()` 호출
- [ ] 필수 엔드포인트 5개 구현

| Method | Path | 구현 내용 |
| --- | --- | --- |
| `GET` | `/` | `render_template("index.html")` 반환 |
| `GET` | `/api/posts` | `get_posts()` 호출 → `jsonify(...)` 반환 (200) |
| `GET` | `/api/posts/<int:post_id>` | `get_post(post_id)` 호출 → 없으면 404, 있으면 200 |
| `POST` | `/api/posts` | `request.get_json()`에서 `title`, `body`, `author`, `tags` 읽기 → 필수값(`title`, `body`) 검증(없으면 400) → 저장 후 201 |
| `POST` | `/api/posts/<int:post_id>/comments` | 게시글 존재 확인(없으면 404) → `author`, `body` 검증 → 저장 후 201 |

- [ ] **체크포인트**: 서버 실행 후 `curl`로 글 작성 → 목록 조회 → 상세 조회 → 댓글 작성 JSON 응답 확인

### Step 4. Seed Data 30개 이상 (`seed.py`)
- [ ] `init_db()` 호출 후, 기존 데이터가 있으면 중복 삽입하지 않도록 가드 조건 작성
- [ ] 정글 학습 Q&A(OS, 네트워크, 알고리즘, DB, RAG 등) 주제로 **30개 이상** 게시글 + 댓글 삽입
- [ ] **팁**: 나중에 RAG·중복 탐지 테스트가 잘 되도록 비슷한 주제 글 몇 쌍(예: 프로세스 vs 스레드, 문맥 교환, RAG chunk size 등)을 섞어두기
- [ ] `.venv/bin/python seed.py` 실행 후 `GET /api/posts`로 30개 이상 조회되는지 확인

### Step 5. 최소 프론트엔드 (`templates/index.html`, `static/app.js`, `static/style.css`)
- [ ] **게시글 목록 화면**: `fetch("/api/posts")`로 제목·작성자·태그·작성일 렌더링
- [ ] **게시글 상세 화면**: 글 클릭 시 `fetch("/api/posts/" + id)`로 본문·댓글 표시 + 댓글 작성 폼 (`POST /api/posts/<id>/comments`)
  - *(추후 붙일 "AI 요약" 버튼 자리 미리 확보)*
- [ ] **게시글 작성 화면**: 제목·작성자·태그(쉼표 입력 → 배열 변환)·본문 입력 → `POST /api/posts` → 목록 갱신
  - *(추후 붙일 "AI로 점검" 버튼 자리 미리 확보)*
- [ ] **AI 도우미 영역**: 질문 입력창 / 답변 / 참고 게시글이 들어갈 자리 잡아두기

---

## Day 2~3: RAG 구현 (`rag.py` + `/api/rag/ask`)

> **목표**: 질문하면 게시판 데이터를 벡터 검색해 출처(게시글 ID·제목)가 포함된 답변 생성

- [ ] 게시글의 제목, 본문, 태그, 댓글을 하나의 RAG 문서 텍스트로 변환
- [ ] 긴 본문은 `chunk_size` / `overlap` 기준으로 청킹
- [ ] 각 chunk를 `gemini-embedding-001`로 임베딩 생성 및 저장 (Chroma / FAISS / 로컬 벡터 저장 중 선택)
- [ ] 질문 임베딩과 chunk 임베딩 비교해 top-k 유사 문서 검색
- [ ] 검색된 게시글을 context로 구성해 `gemini-2.5-flash`에 전달
- [ ] 답변에 참고한 게시글 ID·제목 표시 + 관련 게시글 부족 시 "근거 부족" 안내
- [ ] `POST /api/rag/ask` API 연결 및 AI 도우미 화면 UI 연동
- [ ] 새 글/댓글 작성 시 인덱스 갱신(또는 재색인 방법) 결정

---

## Day 4: MCP Tool 구현 (`mcp_tools.py`)

> **목표**: 게시판 기능을 AI가 호출할 수 있는 tool로 최소 3개 이상 구현

- [ ] 아래 중 **최소 3개 이상** 구현
  - `search_posts`: 키워드, 태그, 기간으로 게시글 검색
  - `get_post`: 게시글 ID로 본문과 댓글 조회
  - `summarize_thread`: 게시글과 댓글 요약
  - `suggest_tags`: 제목과 본문을 보고 태그 추천
  - `detect_duplicate`: 새 글과 유사한 기존 게시글 탐지
  - `create_post_draft`: 제목, 본문 구조, 태그 초안 생성
- [ ] **필수 요구사항** 구현
  - tool 입력값 검증 (타입/필수값/범위)
  - 표준화된 오류 응답 형식
  - tool 호출 로그 기록 (tool명, 입력, 결과/에러, 소요시간 등)
- [ ] 로컬 테스트 스크립트로 각 tool 요청/응답 확인

---

## Day 5: Agent & 통합 시나리오 (`agent.py` + `/api/agent/run`)

> **목표**: 자연어 요청을 보고 스스로 tool을 선택·실행해 결과를 만들고, 글쓰기 "AI로 점검" 시나리오 시연

- [ ] 사용자 요청 유형 분류 (**최소 4가지** 처리)
  - 게시판 질문 답변 / 중복 글 확인 / 글쓰기 보조 / 댓글 요약 / 운영자 보조 / 주간 리포트 중 4개+
- [ ] RAG 검색 또는 MCP tool 최소 1회 이상 호출
- [ ] 안전장치 구현
  - 최대 반복 횟수 제한 (`max_steps`)
  - 같은 tool + 같은 인자 무한 반복 방지
  - tool 실패 시 실패 이유를 최종 답변에 반영
- [ ] 최종 답변에 **사용한 tool 목록** 표시 + Agent 실행 과정 로그 저장
- [ ] `POST /api/agent/run` API 구현
- [ ] **통합 시나리오 UI 연결**: 글쓰기 화면 **"AI로 점검"** 버튼 → 유사 글 검색 → 상세 조회 → 중복 가능성·추천 제목·추천 태그·참고 게시글·사용 tool 목록 출력
- [ ] 상세 화면 **"AI 요약"** 버튼 연동

---

## 마무리: 테스트 & README 정리

- [ ] 테스트 질문 5개 선정 및 실제 실행 결과 정리
- [ ] `README.md` 필수 항목 작성 (프로젝트 소개, 사용 기술, 실행 방법·환경변수, 화면, API, 데이터 구조, RAG/MCP/Agent 구조, 통합 시나리오 결과, 테스트 5개, 배운 점, 한계점)
- [ ] 발표 준비 (4분, `README.md` 기반)
