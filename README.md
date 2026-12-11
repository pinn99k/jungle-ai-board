# 정글 학습 게시판

게시글과 댓글을 등록하고, 게시판을 근거로 AI에게 질문하거나 새 글의 중복 여부를 점검하는 웹 앱입니다.

- 화면은 HTML, CSS, JavaScript를 씁니다.
- Flask가 화면과 API를 제공하고 SQLite가 글, 댓글, 실행 기록을 저장합니다.
- OpenAI API로 임베딩, 답변, 분류, 요약을 처리합니다. Chroma가 관련 글을 찾고, MCP Python SDK가 게시판 도구를 외부에 제공합니다.

## 실행

Python 3.11 또는 3.12 환경의 PowerShell에서 프로젝트 폴더를 열고 다음과 같이 실행합니다.

    py -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    Copy-Item .env.example .env

AI 기능을 쓰려면 .env에 OPENAI_API_KEY를 입력합니다. 환경 변수나 .env에 키가 없으면 프로젝트 폴더의 1.env에서 키를 읽습니다. 두 파일 모두 Git에서 제외됩니다. 필요하면 OPENAI_CHAT_MODEL, OPENAI_EMBEDDING_MODEL, RAG_MIN_SCORE도 바꿀 수 있습니다.

    .\.venv\Scripts\python.exe -m flask --app app run

브라우저에서 http://127.0.0.1:5000 을 열면 됩니다. 첫 실행에 예시 글 30개와 댓글이 생성됩니다. 글과 댓글의 조회·작성에는 API 키가 필요 없습니다.

## 화면과 API

| 화면 | 기능 |
| --- | --- |
| 게시글 목록 | 제목, 작성자, 태그, 작성일 |
| 게시글 상세 | 본문, 댓글, 댓글 등록, AI 요약 |
| 글 쓰기 | 제목, 작성자, 본문, 태그 입력 및 저장, 초안 AI 점검 |
| AI 도우미 | RAG 질문 또는 Agent 요청, 답변 및 참고 글 |

| API | 기능 |
| --- | --- |
| GET /api/posts | 글 목록 |
| GET /api/posts/<id> | 글 상세와 댓글 |
| POST /api/posts | 글 등록 |
| POST /api/posts/<id>/comments | 댓글 등록 |
| POST /api/posts/<id>/summary | 글과 댓글 요약 |
| POST /api/rag/ask | question을 받아 근거가 있는 답변 생성 |
| POST /api/agent/run | request 또는 초안 title, body를 받아 도구 실행. 초안 점검은 mode=draft_check |

posts에는 제목, 본문, 작성자, 태그 배열, 작성일이 들어갑니다. comments는 post_id로 게시글에 연결되며 본문, 작성자, 작성일을 담습니다. events에는 도구 이름, 성공 여부, 오류 메시지, 시각, Agent 요청 ID를 저장합니다.

## RAG·MCP·Agent

**RAG**는 글의 제목, 본문, 태그, 댓글을 검색 자료로 씁니다. 긴 자료는 800자씩 나누며 120자씩 겹칩니다. OpenAI로 자료와 질문의 임베딩을 만들고, Chroma에서 유사도 상위 자료를 찾습니다. AI에 질문과 검색 자료를 같이 전달합니다. 반환된 게시글 ID를 실제 검색 결과와 대조해 참고 제목과 링크를 보여줍니다. 충분한 근거가 없으면 그 사실을 안내합니다.

**MCP**는 search_posts(키워드·태그·기간 검색), get_post(글과 댓글 조회), summarize_thread(댓글 포함 요약), suggest_tags(제목·태그 추천), detect_duplicate(유사 글 검색)를 제공합니다. 서버를 연결하려면 MCP 클라이언트의 명령으로 가상환경 Python과 아래 스크립트 경로를 지정합니다. 웹 앱의 Agent도 같은 도구 함수를 사용합니다.

    .\.venv\Scripts\python.exe mcp_server.py

**Agent**는 자연어 요청을 게시판 질문, 중복 확인, 글쓰기 보조, 댓글 요약으로 분류합니다. 유형별로 필요한 도구를 호출하고 결과를 종합합니다. 최대 6회 호출하며 같은 도구에 같은 입력을 반복하지 않습니다. 답변에 호출 도구와 실패 이유가 표시되고, SQLite에 실행 이력이 저장됩니다.

## 데모 시나리오

글 쓰기 화면에서 “프로세스와 스레드 차이를 공부했는데 문맥 교환 비용이 아직 헷갈립니다.”를 본문에 입력하고 **AI로 점검**을 누릅니다. 유사 글을 찾고 상세 내용을 조회한 뒤 중복 가능성, 새 글 또는 댓글 작성 제안, 추천 제목·태그, 참고 글, 사용한 도구를 표시하도록 구현했습니다. 제목과 태그를 적용한 후 사용자가 저장합니다.

## 확인 질문 5개

로컬에서 화면 4개, 예시 글 30개, 글·댓글 등록, MCP 조회 및 없는 글 오류를 확인했습니다. 모의 AI 답변으로 Agent가 RAG를 호출하고 근거가 부족한 답변을 걸러내는 동작도 확인했습니다. 실제 OpenAI 예시 검수는 임베딩 요청에서 HTTP 429가 반환되어 완료하지 못했습니다.

| 화면 | 입력 | 확인할 내용 |
| --- | --- | --- |
| AI 도우미 · RAG | 프로세스와 스레드는 어떻게 다른가요? | 차이를 설명하고 참고 게시글을 표시 |
| AI 도우미 · RAG | 게시판에서 우리 동네 내일 급식 메뉴를 알려줘 | 게시글 근거가 부족하다고 안내 |
| AI 도우미 · Agent | 2번 게시글의 댓글 흐름을 요약해줘 | summarize_thread 호출 및 댓글 요약 |
| AI 도우미 · Agent | SQLite 저장 방식을 묻는 글 제목과 태그를 추천해줘 | suggest_tags 호출 및 제목·태그 표시 |
| 글 쓰기 · AI로 점검 | 프로세스와 스레드 차이 및 문맥 교환 비용이 궁금합니다 | detect_duplicate와 get_post 호출, 참고 글 및 개선안 표시 |

## 배운 점과 한계

RAG를 만들 때 검색이 잘 되었는지와 답변이 근거에 맞는지를 따로 살펴야 합니다. MCP와 Agent가 같은 도구 함수를 사용하면 입력 검증과 실행 기록을 함께 관리할 수 있습니다. 이 버전의 검색 인덱스는 메모리에 있고, 게시판 내용이 바뀐 뒤 첫 검색에서 다시 만듭니다. 글이 많아지면 변경된 글만 업데이트하는 방식이나 유사도 기준을 개선할 수 있습니다.
