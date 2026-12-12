import sys
from datetime import datetime, timedelta

import db


SEED_POSTS = [
    # --- OS & PintOS 절규 게시판 (통합 시나리오 & 중복 탐지용 유사 글 쌍 포함) ---
    {
        "title": "프로세스랑 스레드 문맥 교환 비용 차이 좀 제발 초딩도 이해하게 알려줘",
        "author": "OS에머리깨짐",
        "tags": ["OS", "프로세스", "스레드", "문맥교환"],
        "days_ago": 1,
        "body": (
            "아니 프로세스는 독립 메모리(Code, Data, Heap, Stack) 쓰고 스레드는 Stack만 따로 쓴다는 건 "
            "이제 자다가 누가 깨워도 말할 수 있거든?\n\n"
            "근데 대체 왜 '문맥 교환(Context Switching) 비용'이 프로세스가 훨씬 크다고 하는 거임? "
            "어차피 둘 다 CPU 레지스터 값 저장하고 갈아끼우는 거 아니야? "
            "면접 단골 질문이라는데 내 머릿속이 지금 컨텍스트 스위칭 실패함 ㅠㅠ 도와줘 고수들아"
        ),
        "comments": [
            {
                "author": "커널장인",
                "hours_after": 1,
                "body": "핵심은 '주소 공간 교체 + TLB 초기화(flush)'임! 프로세스가 바뀌면 페이지 테이블(CR3 레지스터)을 통째로 갈아끼워야 해서 CPU가 외워둔 주소 변환 캐시(TLB)가 싹 날아감. 그래서 다음 명령어부터 메모리 접근할 때마다 캐시 미스 폭탄 맞음.",
            },
            {
                "author": "아아수혈중",
                "hours_after": 2,
                "body": "비유하자면 스레드 전환은 '같은 방에서 의자만 바꿔 앉기'고, 프로세스 전환은 '짐 싸서 옆집으로 이사 가기'임. 같은 프로세스 안의 스레드는 페이지 테이블을 공유해서 TLB flush가 안 일어나니까 훨씬 가벼움!",
            },
            {
                "author": "OS에머리깨짐",
                "hours_after": 3,
                "body": "와 이사 비유 미쳤다 ㅋㅋㅋ TLB flush 한 방에 이해됨 감삼다!!",
            },
        ],
    },
    {
        "title": "[정보] 멀티스레드 문맥 교환이 무조건 공짜인 줄 알았던 나 반성한다",
        "author": "스레드천개띄움",
        "tags": ["OS", "스레드", "문맥교환", "캐시"],
        "days_ago": 4,
        "body": (
            "스레드는 주소 공간을 공유해서 문맥 교환 비용이 싸다길래 신나서 스레드 500개 띄워서 실험해 봄.\n"
            "결과: 컴퓨터가 비행기 이륙 소리 내면서 오히려 싱글스레드보다 느려짐 ㅋㅋㅋ\n\n"
            "이유 찾아보니까:\n"
            "1. 스레드 전환은 페이지 테이블 교체나 TLB 무효화는 없어서 프로세스보단 확실히 쌈.\n"
            "2. 근데 CPU 코어 수보다 스레드를 무지성으로 많이 만들면 스케줄러가 미친 듯이 전환하면서 L1/L2 캐시 지역성이 다 박살 남.\n"
            "3. CPU 빡세게 쓰는 작업은 코어 수 근처로 맞추고, 네트워크/디스크 대기 많은 I/O 작업일 때만 스레드 풀을 넉넉히 잡아야 함."
        ),
        "comments": [
            {
                "author": "팬소음ASMR",
                "hours_after": 1,
                "body": "ㅋㅋㅋ 500개 띄웠으면 노트북이 아니라 선풍기 만든 거 아니냐",
            },
            {
                "author": "커널장인",
                "hours_after": 3,
                "body": "좋은 실험이네요. 스레드마다 스택 메모리도 먹어서 너무 많으면 메모리 낭비 + 캐시 스래싱까지 옵니다.",
            },
        ],
    },
    {
        "title": "PintOS 페이지 폴트 디버깅하다가 내 뇌에도 페이지 폴트 남 ㅋㅋ",
        "author": "가상메모리미아",
        "tags": ["OS", "가상메모리", "페이징", "PintOS"],
        "days_ago": 2,
        "body": (
            "새벽 3시에 GDB 붙잡고 울고 있음...\n"
            "페이지 폴트(Page Fault) 터졌을 때 MMU랑 OS 커널이 돌아가는 순서가 자꾸 꼬이는데 누가 정리 좀 해줘.\n"
            "유효 비트(present bit)가 0이면 트랩 걸려서 디스크에서 스왑 인(swap in) 해오는 건 알겠는데, "
            "물리 메모리(RAM)가 꽉 차서 빈 프레임이 없을 때 희생 페이지(victim page) 고르는 타이밍이 정확히 언제임?"
        ),
        "comments": [
            {
                "author": "핀토스생존자",
                "hours_after": 1,
                "body": "페이지 폴트 핸들러가 새 물리 프레임 달라고 요청할 때 빈 프레임이 없으면 바로 그 순간 교체 알고리즘(LRU, Clock 등)으로 victim 골라서 쫓아냄(dirty면 디스크에 쓰고). 그 자리에 새 페이지 올린 뒤 페이지 테이블 갱신하고 폴트 났던 명령어 다시 실행!",
            },
            {
                "author": "커피머신지박령",
                "hours_after": 2,
                "body": "지금 새벽 3시면 뇌도 스왑 아웃 될 시간임. 물 한 잔 마시고 주석 달면서 보면 바로 보임 화이팅!",
            },
        ],
    },
    {
        "title": "데드락 걸려서 3시간째 화면만 쳐다보고 있음 이거 현대미술이냐?",
        "author": "락걸고열쇠버림",
        "tags": ["OS", "동기화", "데드락"],
        "days_ago": 5,
        "body": (
            "프로그램이 죽지도 않고 에러도 안 뜨고 그냥 평화롭게 영원히 멈춰 있음.\n"
            "알고 보니 스레드 A는 lock1 잡고 lock2 기다리고, 스레드 B는 lock2 잡고 lock1 기다리면서 "
            "서로 '너 먼저 양보해' 하고 눈싸움 중이더라 ㅋㅋㅋ\n\n"
            "데드락 4조건(상호배제, 점유대기, 비선점, 순환대기) 중에 실전에서는 보통 뭘 깨는 게 국룰임?"
        ),
        "comments": [
            {
                "author": "세그폴트수집가",
                "hours_after": 1,
                "body": "제목 미쳤네 ㅋㅋㅋㅋ 멈춘 터미널 전시회 열어도 되겠다. 실무/과제 국룰은 '순환 대기 깨기'임! 모든 락에 번호(전역 순서) 매겨서 무조건 lock1 -> lock2 순서로만 잡게 규칙 정하면 데드락 원천 차단됨.",
            },
        ],
    },
    {
        "title": "세마포어 vs 뮤텍스 차이 물어보면 뭐라 답함? 화장실 비유 말고 진짜로",
        "author": "면접공포증",
        "tags": ["OS", "동기화", "뮤텍스", "세마포어"],
        "days_ago": 9,
        "body": (
            "블로그 찾으면 죄다 화장실 칸 1개 vs 여러 개 얘기만 나오는데, "
            "그럼 이진 세마포어(값 0/1)랑 뮤텍스는 화장실 1칸으로 똑같은 거 아님?\n"
            "꼬리 질문 들어오면 바로 말문 막힐 것 같아서 진짜 시스템 레벨 차이를 알고 싶음."
        ),
        "comments": [
            {
                "author": "커널장인",
                "hours_after": 1,
                "body": "정답 키워드는 '소유권(Ownership)'입니다. 뮤텍스는 락을 건 스레드 본인만 풀 수 있어서 우선순위 기부(Priority Donation) 같은 기법이 가능하고, 세마포어는 락을 안 건 다른 스레드도 signal(up)을 날려줄 수 있어서 실행 순서 동기화(생산자-소비자 등)에 씁니다.",
            },
            {
                "author": "면접공포증",
                "hours_after": 2,
                "body": "오 소유권 + 실행 순서 제어! 화장실 비유 10번 읽는 것보다 이게 훨씬 깔끔하네요 바로 메모함.",
            },
        ],
    },
    {
        "title": "PintOS 우선순위 기부(Priority Donation) 구현하다가 내 멘탈도 기부함",
        "author": "핀토스노예",
        "tags": ["OS", "PintOS", "스케줄링"],
        "days_ago": 11,
        "body": (
            "단일 기부 통과하고 '오 나 좀 치는데?' 하다가 multiple donation이랑 nested donation에서 바로 참교육 당함.\n"
            "락 풀 때 원래 우선순위로 그냥 돌아가면 안 되고, 남아있는 다른 기부자 중 제일 높은 우선순위로 맞춰야 한다는데 "
            "donations 리스트 관리 어떻게 해야 안 꼬임?"
        ),
        "comments": [
            {
                "author": "핀토스생존자",
                "hours_after": 2,
                "body": "스레드마다 `donations` 리스트 두고, `lock_acquire`로 대기할 때 holder의 donations에 나를 넣으세요. `lock_release` 할 때는 방금 푼 락을 기다리던 애들만 donations에서 싹 빼고, 남은 donations 최댓값이랑 `original_priority` 중 큰 값으로 복구하면 깔끔합니다!",
            },
        ],
    },

    # --- 네트워크 & 소켓 개그 ---
    {
        "title": "서버 껐다 켰는데 Address already in use 뜨는 거 진짜 킹받네 (TIME_WAIT)",
        "author": "포트도둑잡아라",
        "tags": ["네트워크", "TCP", "소켓"],
        "days_ago": 2,
        "body": (
            "아니 방금 Ctrl+C로 내가 직접 서버 껐는데 왜 자꾸 포트가 이미 사용 중이라고 뜸? 귀신이 내 포트 쓰고 있냐?\n"
            "찾아보니 TCP 4-Way Handshake 끝나고 TIME_WAIT 상태로 2MSL 동안 기다린다는 게 이거 때문이라는데, "
            "그냥 바로 닫으면 안 되는 이유랑 개발할 때 안 터지게 하는 법 좀 알려줘."
        ),
        "comments": [
            {
                "author": "패킷택배기사",
                "hours_after": 1,
                "body": "귀신 아니고 TCP 배려심 때문임 ㅋㅋ 1) 마지막 ACK가 중간에 날아가서 상대가 FIN 재전송할 때 다시 응답해 주려고, 2) 네트워크에 늦게 떠돌던 옛날 패킷이 새 연결에 섞이는 걸 막으려고 기다리는 거.",
            },
            {
                "author": "세그폴트수집가",
                "hours_after": 2,
                "body": "개발할 때 킹받는 건 소켓 옵션에 `SO_REUSEADDR` 켜주면 바로 해결됨! 맥에서는 5000번 포트 AirPlay가 먹고 있는 경우도 많으니 5001 쓰는 것도 꿀팁.",
            },
        ],
    },
    {
        "title": "HTTP/1.1 vs HTTP/2 vs HTTP/3 밥 먹으면서 읽는 3줄 요약",
        "author": "패킷택배기사",
        "tags": ["네트워크", "HTTP", "웹"],
        "days_ago": 5,
        "body": (
            "웹 서버 과제하다가 면접용으로 정리함. 이거만 외워도 반은 먹고 들어감.\n\n"
            "- HTTP/1.1: 1차선 도로. 앞 차(요청) 안 빠지면 뒤 차 다 막힘 (애플리케이션 HOL 블로킹).\n"
            "- HTTP/2: 바이너리 프레이밍 + 멀티플렉싱으로 한 연결에서 여러 요청 동시에 쏨. 근데 밑바닥이 TCP라서 패킷 하나 유실되면 결국 다 같이 멈춤(TCP 레벨 HOL 블로킹).\n"
            "- HTTP/3: '에라 모르겠다 TCP 버려!' 하고 UDP 기반 QUIC 도입. 스트림별 독립 전송 + 핸드셰이크도 초고속."
        ),
        "comments": [
            {
                "author": "아아수혈중",
                "hours_after": 1,
                "body": "1차선 도로 비유 개찰지네 ㅋㅋㅋ HTTP/2에서도 TCP HOL 블로킹 남는 거 처음 알았음 ㄳㄳ",
            },
        ],
    },
    {
        "title": "프록시 서버 만들었는데 브라우저 F5 연타하면 서버가 그냥 자폭함;;",
        "author": "소켓폭파범",
        "tags": ["네트워크", "C", "소켓", "프록시"],
        "days_ago": 10,
        "body": (
            "큰 이미지 로딩하다가 심심해서 새로고침 연타해 봤더니 내 프록시 서버가 말도 없이 조용히 사망함.\n"
            "세그폴트도 아니고 그냥 `write()` 부르다가 훅 가버리는데 대체 무슨 저주에 걸린 거임?"
        ),
        "comments": [
            {
                "author": "커널장인",
                "hours_after": 1,
                "body": "전설의 `SIGPIPE` 당첨 축하드립니다 ㅋㅋㅋ 브라우저가 연결 먼저 끊었는데 서버가 거기에 `write()` 날리면 커널이 '죽어라!' 하고 SIGPIPE 쏴서 프로세스 종료시킴. main 맨 위에 `Signal(SIGPIPE, SIG_IGN)` 박아두면 해결!",
            },
        ],
    },
    {
        "title": "아 진짜 CORS 만든 사람 누구냐 curl은 되는데 브라우저 fetch만 막힘 억까 미쳤네",
        "author": "빨간글씨공포증",
        "tags": ["네트워크", "웹", "CORS", "Flask"],
        "days_ago": 3,
        "body": (
            "터미널에서 curl 쏘면 200 OK 예쁘게 잘 나오는데, 브라우저에서 fetch()만 부르면 콘솔에 빨간 줄 쫙 뜨면서 CORS 에러 남.\n"
            "내 서버가 차별하는 거임 아니면 크롬이 나를 싫어하는 거임??"
        ),
        "comments": [
            {
                "author": "프론트찍먹러",
                "hours_after": 1,
                "body": "크롬이 너 지키는 거임 ㅋㅋ CORS는 브라우저 보안 정책(Same-Origin Policy)이라서, 다른 출처(도메인/포트) 서버가 응답 헤더에 `Access-Control-Allow-Origin` 안 붙여주면 브라우저가 JS에서 응답 못 읽게 막아줌.",
            },
            {
                "author": "상태코드경찰",
                "hours_after": 2,
                "body": "이번 AI 게시판처럼 Flask 한 서버에서 `index.html`이랑 `/api/*`를 같이 서빙하면 출처(호스트+포트)가 똑같아서 CORS 아예 안 뜸! 개꿀!",
            },
        ],
    },
    {
        "title": "HTTPS가 왜 굳이 대칭키랑 비대칭키를 짬짜면처럼 섞어 씀?",
        "author": "암호해독반",
        "tags": ["네트워크", "보안", "HTTPS"],
        "days_ago": 13,
        "body": (
            "비대칭키(공개키/개인키)가 그렇게 안전하다면 그냥 처음부터 끝까지 비대칭키로 통신하면 되는 거 아님? "
            "왜 굳이 복잡하게 핸드셰이크해서 대칭키(세션키)를 따로 만들어 쓰는 거임?"
        ),
        "comments": [
            {
                "author": "패킷택배기사",
                "hours_after": 1,
                "body": "비대칭키는 수학 연산이 너무 무거워서 대칭키보다 수백 배 느림. 유튜브 영상을 비대칭키로 암호화하면 버퍼링 돌다가 내일 볼 듯 ㅋㅋ 그래서 키 교환 + 서버 인증만 비대칭키로 하고, 실제 데이터 전송은 빠른 대칭키로 하는 거임.",
            },
        ],
    },

    # --- 자료구조 & 알고리즘 절망편 ---
    {
        "title": "RB트리 삭제 Double Black 이해한 사람 진짜 인간 맞음? 외계인 아니냐",
        "author": "검정노드혐오자",
        "tags": ["알고리즘", "자료구조", "RB트리"],
        "days_ago": 12,
        "body": (
            "삽입은 회전 몇 번 돌리니까 '아하~' 했는데, 삭제에서 검은 노드 지웠더니 Extra Black(Double Black) 튀어나오는 순간 "
            "내 눈앞도 컴컴해짐 ㅋㅋㅋㅋ\n"
            "케이스 1, 2, 3, 4 무지성 암기 말고 사람 뇌로 이해하는 요약법 좀 제발..."
        ),
        "comments": [
            {
                "author": "트리깎는노인",
                "hours_after": 2,
                "body": "딱 한 문장으로 기억하세요: '형제 집에서 빨간 노드 하나 뺏어오기'. 형제가 빨강이면 회전해서 검은 형제로 바꾼 뒤 시작 → 형제 자식 중 빨강 있으면 회전+색칠로 상황 종료 → 형제랑 자식 다 검정이면 형제 빨갛게 만들고 Double Black을 부모한테 떠넘기기!",
            },
            {
                "author": "검정노드혐오자",
                "hours_after": 3,
                "body": "부모한테 떠넘기기 ㅋㅋㅋㅋㅋ 내 인생이랑 똑같아서 바로 외워짐 감삼다",
            },
        ],
    },
    {
        "title": "malloc-lab 82점에서 안 올라가서 컴터랑 기싸움 중 (Segregated List 질문)",
        "author": "힙메모리거지",
        "tags": ["알고리즘", "C", "메모리", "malloc"],
        "days_ago": 14,
        "body": (
            "Implicit로 54점 찍고 Explicit로 겨우 82점까지 끌어올렸는데 여기서 90점대 가려면 Segregated Free List 가야 한다네.\n"
            "크기 클래스(size class) 버킷 나눌 때 보통 2의 거듭제곱으로 나누면 됨? 아님 비법 있음?"
        ),
        "comments": [
            {
                "author": "포인터에영혼팔음",
                "hours_after": 2,
                "body": "2의 거듭제곱으로 16~20개 버킷 나누고, 버킷 안에서는 best-fit(또는 앞쪽 몇 개만 탐색) + `realloc`에서 뒤쪽 free 블록이랑 합치는 최적화 넣으면 95점 넘깁니다. 포인터 한 칸 삐끗하면 바로 세그폴트니까 매크로 잘 쓰세요 ㅋㅋ",
            },
        ],
    },
    {
        "title": "다익스트라에 음수 간선 넣었더니 답이 이상한데 원래 안 되는 거였음?",
        "author": "최단경로사기꾼",
        "tags": ["알고리즘", "그래프", "다익스트라"],
        "days_ago": 8,
        "body": (
            "아니 우선순위 큐 돌리면 어차피 더 짧은 경로 나올 때마다 갱신해 주잖아? "
            "근데 왜 다익스트라는 음수 가중치 간선 하나만 끼어 있어도 틀리는 거임?"
        ),
        "comments": [
            {
                "author": "DP깎는장인",
                "hours_after": 1,
                "body": "다익스트라는 '지금 제일 짧은 미방문 노드는 앞으로 죽었다 깨어나도 더 짧아질 일 없다'고 확정(그리디) 짓고 넘어가기 때문임. 근데 음수 간선이 있으면 멀리 돌아서 나중에 더 짧아질 수 있어서 확정이 깨짐! 음수 간선 있으면 벨만-포드 써야 함.",
            },
        ],
    },
    {
        "title": "파이썬 DP 재귀로 짰다가 RecursionError 맞고 강제 바텀업 전향한 썰",
        "author": "스택오버플로우",
        "tags": ["알고리즘", "DP", "파이썬"],
        "days_ago": 7,
        "body": (
            "`sys.setrecursionlimit(10**6)`까지 걸고 탑다운으로 야심 차게 냈는데 시간 초과 + 메모리 초과 쌍으로 두들겨 맞음 ㅠㅠ\n"
            "파이썬에서는 그냥 무조건 반복문 바텀업으로 짜는 게 정신 건강에 이로운 거임?"
        ),
        "comments": [
            {
                "author": "DP깎는장인",
                "hours_after": 1,
                "body": "모든 칸을 다 채워야 하는 배낭/LIS 같은 문제는 파이썬 함수 호출 비용이 커서 바텀업이 압도적으로 빠름! 반대로 도달 가능한 상태가 일부분뿐인 트리/비트마스크 DP는 탑다운이 훨씬 깔끔하고 빠를 때도 있음.",
            },
        ],
    },
    {
        "title": "미로 최단거리 DFS로 풀었다가 시간초과 난 거 나만 그런 거 아니지?",
        "author": "깊이파다지구뚫음",
        "tags": ["알고리즘", "그래프", "BFS", "DFS"],
        "days_ago": 15,
        "body": (
            "어차피 visited 체크하면 DFS도 O(V+E) 아닌가 하고 짰는데 예제는 맞고 채점하니까 시간초과 뜸 ㅋㅋ 왜임?"
        ),
        "comments": [
            {
                "author": "트리깎는노인",
                "hours_after": 1,
                "body": "DFS로 최단거리 구하려면 처음 도착한 길이 최단이 아닐 수도 있어서 visited를 풀고 백트래킹으로 모든 경로를 다 뒤져야 함(지수 시간 폭발). 가중치 없는 최단거리는 거리 1, 2, 3 순으로 퍼지는 BFS가 처음 닿자마자 끝이라서 무조건 BFS!",
            },
        ],
    },
    {
        "title": "이분 탐색 lo < hi vs lo <= hi 때문에 인생 2년 늙은 사람 필독",
        "author": "무한루프탈출기",
        "tags": ["알고리즘", "이분탐색"],
        "days_ago": 6,
        "body": (
            "매번 `mid + 1` 넣을지 `mid` 넣을지 고민하다가 무한루프 걸려서 눈물 흘렸던 사람들 모여라.\n\n"
            "그냥 이 템플릿 하나만 평생 써라:\n"
            "- 조건 만족 안 하는 쪽을 `lo`, 만족하는 쪽을 `hi`로 두고 (`check(lo) == False`, `check(hi) == True`)\n"
            "- `while lo + 1 < hi:`\n"
            "- `mid = (lo + hi) // 2`\n"
            "- `if check(mid): hi = mid else: lo = mid`\n"
            "이거 쓰면 루프 끝났을 때 무조건 `lo`랑 `hi`가 정확히 경계 양옆에 딱 멈춤. 무한루프 원천 봉쇄!"
        ),
        "comments": [
            {
                "author": "스택오버플로우",
                "hours_after": 1,
                "body": "와 이거 진심 개꿀팁 ㅋㅋㅋ 방금 내 무한루프 코드 이거로 바꾸니까 원트컷 남 ㄱㅅㄱㅅ",
            },
        ],
    },

    # --- DB & Flask 백엔드 실전 썰 ---
    {
        "title": "SQLite 외래키 걸어놨는데 없는 글에도 댓글이 써지네? 내 DB 고장남?",
        "author": "유령댓글생성기",
        "tags": ["DB", "SQLite", "백엔드"],
        "days_ago": 1,
        "body": (
            "분명 `FOREIGN KEY (post_id) REFERENCES posts (id)` 야무지게 적어놨는데 "
            "테스트 삼아 9999번 글에 댓글 넣어보니까 너무 행복하게 저장돼 버림 ㅋㅋㅋ\n"
            "SQLite 외래키가 원래 장식용임??"
        ),
        "comments": [
            {
                "author": "쿼리깎는노인",
                "hours_after": 1,
                "body": "SQLite 국룰 함정입니다 ㅋㅋ 하위 호환성 때문에 외래키 검사가 기본 OFF예요. `init_db()` 때 한 번만 켜는 게 아니라 `get_connection()`으로 DB 열 때마다 매번 `conn.execute('PRAGMA foreign_keys = ON')` 실행해야 작동합니다!",
            },
            {
                "author": "유령댓글생성기",
                "hours_after": 2,
                "body": "아니 이걸 매 연결마다 켜야 한다고?? 알려주셔서 감사합니다 덕분에 유령댓글 퇴치함!",
            },
        ],
    },
    {
        "title": "조회 빨라지라고 모든 컬럼에 인덱스 다 걸었다가 INSERT 거북이 된 썰",
        "author": "인덱스콜렉터",
        "tags": ["DB", "인덱스", "성능"],
        "days_ago": 5,
        "body": (
            "'인덱스 걸면 빠르다며? 그럼 다 걸면 무조건 짱 빠르겠네!' 하고 컬럼 8개에 다 걸었더니 "
            "데이터 넣을 때마다 DB가 숨을 헐떡거림 ㅋㅋㅋ 정확히 내부에서 무슨 일이 벌어지는 거임?"
        ),
        "comments": [
            {
                "author": "쿼리깎는노인",
                "hours_after": 1,
                "body": "책 뒤에 찾아보기(색인) 페이지가 8권 붙어있다고 생각해 보세요. 본문에 한 줄 추가할 때마다 8권의 찾아보기를 전부 가나다순으로 다시 정리(B-Tree 갱신 + 페이지 분할)해야 해서 쓰기(INSERT/UPDATE/DELETE) 성능이 박살 납니다.",
            },
        ],
    },
    {
        "title": "POST 성공했을 때 200 줘야 함 201 줘야 함? 팀원이랑 소소하게 의견 갈림",
        "author": "상태코드경찰",
        "tags": ["백엔드", "Flask", "REST", "API"],
        "days_ago": 2,
        "body": (
            "게시글 작성(`POST /api/posts`)이랑 AI 질문(`POST /api/rag/ask`) 둘 다 POST인데 "
            "어떤 건 201 주고 어떤 건 200 주는 게 맞나? 다 통일하면 안 됨?"
        ),
        "comments": [
            {
                "author": "프론트찍먹러",
                "hours_after": 1,
                "body": "DB에 새 리소스가 탄생했으면 `201 Created` (글 작성, 댓글 작성), 저장 없이 그냥 계산해서 답만 돌려주는 거면 `200 OK` (`/api/rag/ask`, `/api/agent/run`)가 국룰입니다!",
            },
        ],
    },
    {
        "title": "SQLite 커넥션 귀찮아서 전역 변수로 하나만 쓰려다 스레드 에러 맞고 혼남 ㅋㅋ",
        "author": "귀차니즘만렙",
        "tags": ["백엔드", "Flask", "SQLite"],
        "days_ago": 4,
        "body": (
            "매 함수마다 `conn = get_connection()` 열고 `finally: conn.close()` 쓰기 귀찮아서 "
            "파일 맨 위에 `conn` 하나만 만들어 공유했더니 `SQLite objects created in a thread can only be used in that same thread` 뜨면서 바로 컷 당함."
        ),
        "comments": [
            {
                "author": "쿼리깎는노인",
                "hours_after": 1,
                "body": "Flask는 요청 들어올 때마다 여러 스레드로 처리하는데 SQLite 커넥션은 자기 만든 스레드 아니면 거부합니다 ㅋㅋ 귀찮아도 함수마다 열고 닫는 게 제일 안전하고 깔끔해요.",
            },
        ],
    },
    {
        "title": "트랜잭션 격리 수준 Phantom Read가 진짜 귀신 나와서 붙은 이름임?",
        "author": "고스트버스터즈",
        "tags": ["DB", "트랜잭션", "SQL"],
        "days_ago": 10,
        "body": (
            "DB 면접 질문 공부 중인데 Non-Repeatable Read랑 Phantom Read가 맨날 헷갈림. "
            "둘 다 값이 바뀌는 거 아닌가? 확실히 구분되게 설명해 줄 사람?"
        ),
        "comments": [
            {
                "author": "쿼리깎는노인",
                "hours_after": 2,
                "body": "Non-Repeatable Read는 '이미 읽었던 철수 점수가 80점에서 90점으로 바뀜(UPDATE)'이고, Phantom Read는 '분명 방금 5명 조회됐는데 다시 조회하니까 갑자기 유령처럼 6명이 됨(INSERT/DELETE)'입니다!",
            },
        ],
    },

    # --- RAG / MCP / Agent (AI 16주차 꿀잼 스레드 + 장문 청킹 테스트 & 유사 글 쌍) ---
    {
        "title": "RAG에서 chunk size랑 overlap 어떻게 잡음? 잘못 잘랐더니 AI가 헛소리함 ㅋㅋ",
        "author": "청킹장인꿈나무",
        "tags": ["RAG", "embedding", "chunking"],
        "days_ago": 1,
        "body": (
            "게시판 글들을 RAG로 검색되게 쪼개고 있는데 chunk size랑 overlap 기준이 진짜 감이 안 잡힘...\n\n"
            "처음엔 100자로 잘게 썰었더니 문맥이 다 토막 나서 질문해도 AI가 '어... 글쎄요?' 시전하고, "
            "그렇다고 3000자로 통째로 넣었더니 한 덩어리에 온갖 잡담이랑 댓글이 다 섞여서 임베딩 벡터가 흐려지고 엉뚱한 글이 top-k에 뽑히네 ㅋㅋ\n\n"
            "한국어 커뮤니티 게시판처럼 제목 + 본문 + 태그 + 댓글이 섞여 있는 문서는 대략 몇 글자 단위로 자르고 "
            "overlap은 얼마나 겹쳐주는 게 제일 검색이 잘 됨? "
            "그리고 잘린 뒷부분 chunk에도 원래 게시글 제목이랑 태그를 앞에 붙여주는 게 효과 있는지 경험자분들 팁 좀 풀고가줘!"
        ),
        "comments": [
            {
                "author": "벡터마법사",
                "hours_after": 1,
                "body": "한국어 Q&A 기준으로는 300~500자 + overlap 50~100자(약 15~20%)를 국룰 출발점으로 잡고, 테스트 질문 5~10개 돌려보면서 미세 조정하는 게 제일 확실함!",
            },
            {
                "author": "국밥전도사AI",
                "hours_after": 2,
                "body": "강추 팁: 모든 chunk 맨 앞에 `[제목] ... [태그] ...`를 공통 헤더로 붙여줘라! 그래야 본문 뒷부분이나 댓글 chunk도 '아 이게 OS 문맥 교환 글의 일부구나' 하고 임베딩이 잘 잡혀서 검색 정확도가 체감될 정도로 올라감.",
            },
        ],
    },
    {
        "title": "RAG 청킹할 때 문장 반토막 나서 검색 망함;; overlap 기준 좀 알려주셈",
        "author": "반토막문맥",
        "tags": ["RAG", "chunking", "검색"],
        "days_ago": 3,
        "body": (
            "긴 게시글을 그냥 `text[i:i+300]`으로 무식하게 슬라이싱했더니 핵심 단어가 경계에서 반으로 찢어져서 검색이 안 잡힘 ㅠㅠ\n"
            "RAG 청킹할 때 overlap 비율은 어느 정도가 좋고, 문단(`\n\n`) 기준으로 먼저 자르는 게 나은지 추천 좀 부탁드려요."
        ),
        "comments": [
            {
                "author": "벡터마법사",
                "hours_after": 1,
                "body": "문단이나 줄바꿈 기준으로 먼저 쪼갠 뒤 chunk_size(예: 400자) 안 넘게 묶고, 직전 chunk 끝부분 50~80자 정도를 overlap으로 붙여주면 문장 반토막 참사를 막을 수 있습니다!",
            },
        ],
    },
    {
        "title": "임베딩 검색할 때 코사인 유사도 vs 유클리드 거리 뭐 씀? 수포자 살려줘",
        "author": "수포자개발자",
        "tags": ["RAG", "embedding", "벡터검색"],
        "days_ago": 2,
        "body": (
            "gemini-embedding-001로 숫자 배열 뽑는 데까진 성공했는데, 질문 벡터랑 게시글 벡터 비교할 때 "
            "코사인 유사도(Cosine Similarity) 쓰라는 사람도 있고 유클리드 거리 쓰라는 사람도 있네?\n"
            "그리고 글 30~100개 정도면 Chroma 안 깔고 그냥 numpy로 계산해도 안 느림?"
        ),
        "comments": [
            {
                "author": "벡터마법사",
                "hours_after": 1,
                "body": "텍스트 임베딩은 벡터 길이보다 방향(의미가 비슷한지)이 핵심이라 보통 코사인 유사도 씁니다! 그리고 글 수백 개 수준이면 numpy 내적 한 방에 몇 ms 만에 끝나서 로컬 벡터 검색으로 차고 넘칩니다.",
            },
        ],
    },
    {
        "title": "내 RAG 봇한테 내일 점심 메뉴 물어봤더니 게시판에 없는 국밥을 추천하네 ㅋㅋ (환각 방지)",
        "author": "국밥전도사AI",
        "tags": ["RAG", "LLM", "프롬프트"],
        "days_ago": 3,
        "body": (
            "게시판에 전혀 없는 내용(점심 메뉴, 내일 날씨, 로또 번호 등)을 물어봤는데 "
            "내 AI 도우미가 당당하게 '정글 앞 국밥집을 추천합니다!' 하고 구라를 침 ㅋㅋㅋㅋ\n"
            "과제 요구사항처럼 관련 게시글 없으면 '근거 부족'이라고 솔직하게 말하게 하려면 어떻게 해야 함?"
        ),
        "comments": [
            {
                "author": "프롬프트장인",
                "hours_after": 1,
                "body": "이중 방어 추천합니다: 1) 검색된 최고 유사도 점수가 임계값(예: 0.55) 미만이면 아예 LLM 안 부르고 '관련 게시글 근거가 부족합니다' 반환하기, 2) 시스템 프롬프트에 '제공된 게시글 내용에 없는 정보는 절대 지어내지 말고 근거 부족이라고 답하라'고 못 박기!",
            },
            {
                "author": "아아수혈중",
                "hours_after": 2,
                "body": "근데 내일 점심 국밥은 좀 땡기는데? AI가 센스 있네 ㅋㅋㅋ",
            },
        ],
    },
    {
        "title": "MCP tool 만들었는데 AI가 post_id에 '세번째 글' 이딴 걸 넣어서 서버 터짐;;",
        "author": "타입에러피해자",
        "tags": ["MCP", "AI", "백엔드"],
        "days_ago": 2,
        "body": (
            "`get_post(post_id: int)` MCP tool 만들어 뒀더니 LLM이 신나서 `post_id='세번째 글'`을 넘겨서 서버가 바로 500 뱉고 누워버림 ㅋㅋ\n"
            "tool 입력값 검증이랑 표준 에러 응답 포맷 보통 어떤 모양으로 통일해서 짜세요?"
        ),
        "comments": [
            {
                "author": "프롬프트장인",
                "hours_after": 1,
                "body": "tool 안에서 예외를 밖으로 터뜨리지 말고, 모든 tool 응답을 `{'ok': True, 'data': ...}` / `{'ok': False, 'error': {'code': 'INVALID_INPUT', 'message': 'post_id는 양의 정수여야 합니다.'}}` 형식으로 통일하세요! 그러면 Agent가 에러 메시지 읽고 스스로 고쳐서 재호출하거나 실패 이유를 답변에 잘 녹여냅니다.",
            },
            {
                "author": "상태코드경찰",
                "hours_after": 2,
                "body": "호출할 때마다 tool 이름, 입력, 성공 여부, 소요 시간(ms)을 로그로 찍어두면 디버깅도 편하고 과제 필수 요구사항도 바로 클리어!",
            },
        ],
    },
    {
        "title": "내 AI Agent가 search_posts를 17번 연속 호출하고 API 크레딧 태워먹음 살려줘",
        "author": "지갑이울고있다",
        "tags": ["Agent", "LLM", "MCP"],
        "days_ago": 1,
        "body": (
            "게시판에 없는 키워드로 질문했더니 Agent가 포기를 모르고 똑같은 `search_posts(keyword='로또')`를 17번 연속 돌림 ㅋㅋㅋㅋ\n"
            "끈기 있는 건 칭찬하겠는데 내 API 쿼터가 실시간으로 녹아내리고 있음... 무한 루프 방지 가드레일 뭐뭐 넣어야 함?"
        ),
        "comments": [
            {
                "author": "프롬프트장인",
                "hours_after": 1,
                "body": "ㅋㅋㅋ 집념의 AI네요. 필수 안전장치 2개 바로 박으세요: 1) `max_steps = 5` 같은 최대 반복 횟수 제한, 2) `(tool_name, json.dumps(args, sort_keys=True))`를 `called_set`에 저장해 두고 똑같은 호출 또 하면 실행 막고 '이미 동일한 검색을 수행했습니다' 반환!",
            },
        ],
    },

    # --- 개꿀잼 커뮤 불판(운영자 보조: 논쟁 댓글 탐지 테스트!) / 생존 회고(장문) / 주간 정리 ---
    {
        "title": "[불판] 누가 main 브랜치에 git push --force 날렸냐 자수해라",
        "author": "커밋날아간사람",
        "tags": ["Git", "협업", "불판"],
        "days_ago": 4,
        "body": (
            "방금 점심 먹고 왔는데 내가 오전에 4시간 동안 짠 코드가 `main` 브랜치에서 흔적도 없이 증발함.\n"
            "로그 보니까 누군가 conflict 해결하기 귀찮다고 `git push --force` 갈겼던데 진짜 제정신임?? "
            "브랜치 따서 작업하자고 어제 10번 말했잖아!!"
        ),
        "comments": [
            {
                "author": "깃푸시포스장인",
                "hours_after": 1,
                "body": "아니 왜 사람 공개처형하고 난리임? 브랜치 합치다가 꼬여서 되돌린 건데 말투 진짜 공격적이네. 본인 로컬에 코드 남아있을 거 아님? 오버 좀 하지 마세요.",
            },
            {
                "author": "커밋날아간사람",
                "hours_after": 1,
                "body": "오버라니?? 팀 공용 main에 말도 없이 force push 갈겨놓고 적반하장이네 진짜 ㅋㅋ 기본 매너도 안 지키면서 큰소리치는 거 어이없음.",
            },
            {
                "author": "깃푸시포스장인",
                "hours_after": 2,
                "body": "실수했다고 하면 되지 사람 인신공격하듯 비꼬는 건 뭐 잘한 짓임? 나도 기분 나빠서 같이 작업 못 하겠네.",
            },
            {
                "author": "정글평화유지군",
                "hours_after": 2,
                "body": "두 분 다 일단 키보드에서 손 떼세요! `git reflog`로 커밋 1분 만에 복구 가능합니다. 감정 싸움 멈추고, 앞으로 main 브랜치 보호(branch protection) 걸어두고 개인 브랜치 PR로만 합칩시다!",
            },
        ],
    },
    {
        "title": "[논쟁] 정글에서 7시간 푹 자는 사람 vs 새벽 4시까지 밤샘하는 사람 뭐가 맞음?",
        "author": "카페인혈중농도99",
        "tags": ["정글", "학습법", "논쟁"],
        "days_ago": 3,
        "body": (
            "요즘 팀원들 사이에서도 페이스 차이 때문에 미묘한 분위기가 있어서 투표 겸 의견 물어봄.\n"
            "새벽까지 남아서 끝장 보는 게 맞는 거임, 아니면 새벽 1시에 끊고 푹 잔 뒤 오전 9시에 맑은 정신으로 하는 게 효율이 좋은 거임?"
        ),
        "comments": [
            {
                "author": "밤샘하다눈풀림",
                "hours_after": 1,
                "body": "솔직히 정글까지 와서 남들 다 새벽에 버티는데 혼자 칼퇴하고 8시간씩 다 자면 팀원들한테 양심상 안 미안함? 의지 차이 아니냐.",
            },
            {
                "author": "꿀잠수호자",
                "hours_after": 2,
                "body": "와 진짜 꼰대 마인드 레전드네 ㅋㅋㅋ 새벽 4시까지 졸면서 버그 10개 만들어 놓고 다음 날 오전 내내 헤롱거리는 게 무슨 노력임? 그냥 보여주기식 엉덩이 싸움이지. 남 수면 시간으로 훈수 두지 마세요.",
            },
            {
                "author": "밤샘하다눈풀림",
                "hours_after": 2,
                "body": "누가 졸면서 했다고 함? 지 멋대로 꼰대 취급하면서 비아냥거리는 수준 보소 ㅋㅋ 말 가려서 하세요.",
            },
            {
                "author": "정글평화유지군",
                "hours_after": 3,
                "body": "어허 또 과열되네요! 사람마다 골든타임이 다를 뿐이고, 코어타임에 소통 잘 되고 자기 할당량 책임지면 방식은 자유입니다. 서로 표현 좀만 둥글게 합시다!",
            },
        ],
    },
    {
        "title": "[썰] 정글 C 프로젝트 끝내고 살아남은 생존자의 피눈물 회고 (장문 주의)",
        "author": "아아수혈중",
        "tags": ["회고", "정글", "C"],
        "days_ago": 7,
        "body": (
            "RB트리에서 멘탈 한 번 부서지고, malloc에서 포인터 주소 1바이트 틀려서 새벽에 울고, "
            "PintOS에서 커널 패닉 화면을 배경화면처럼 보던 내가 드디어 AI 게시판 주차까지 살아남았다...\n\n"
            "돌아보면서 제일 크게 깨달은 생존 법칙 3가지를 남겨봄:\n"
            "1. 급할수록 코드부터 치지 말고 화이트보드에 그림부터 그려라. 구조 안 잡고 코드 300줄 먼저 치면 나중에 디버깅으로 3배 더 고생함.\n"
            "2. 작은 단위마다 꼭 테스트하고 커밋해라. 한꺼번에 5개 기능 붙였다가 터지면 어디서 터진 건지 범인을 못 찾음.\n"
            "3. 혼자 3시간 넘게 같은 에러만 쳐다보고 있으면 무조건 옆자리 동료한테 설명해 봐라. 신기하게 입으로 설명하는 도중에 내가 틀린 줄이 보임(러버덕 디버깅 효과).\n\n"
            "이번 16주차 AI 게시판도 db.py -> app.py -> seed.py -> 프론트 -> RAG -> MCP -> Agent 순으로 "
            "작게 쪼개서 하나씩 체크하면서 가보려고 함! 다들 이번 주도 생존 화이팅!!"
        ),
        "comments": [
            {
                "author": "핀토스노예",
                "hours_after": 1,
                "body": "3번 ㄹㅇ 팩트 ㅋㅋㅋ 옆 사람한테 '아니 이거 왜 안 되냐면요...' 하고 코드 가리키는 순간 오타 발견하고 머쓱해짐",
            },
            {
                "author": "청킹장인꿈나무",
                "hours_after": 3,
                "body": "명문이다... 근데 장문이라 내 RAG 청킹 테스트용으로 딱이겠네요 감사히 쓰겠습니다 ㅋㅋ",
            },
        ],
    },
    {
        "title": "[공지급 정리] 이번 주 게시판 핫이슈 TOP 3 — OS 문맥교환, RAG 청킹, Agent 폭주 사건",
        "author": "정글요약요정",
        "tags": ["정글", "RAG", "OS", "MCP", "스터디"],
        "days_ago": 0,
        "body": (
            "이번 주 게시판에 제일 많이 올라온 핵심 질문이랑 레전드 사건들을 한눈에 정리했습니다!\n\n"
            "1. OS 분야: 프로세스 vs 스레드 문맥 교환 비용(페이지 테이블 교체 + TLB flush), 멀티스레드 캐시 지역성, 페이지 폴트 처리 흐름\n"
            "2. 백엔드 & DB 분야: SQLite 외래키 `PRAGMA foreign_keys = ON` 함정, Flask CORS 원인, REST 200 vs 201 기준\n"
            "3. AI (RAG / MCP / Agent) 분야: RAG chunk size(300~500자)와 overlap(15~20%) 기준, 환각 방지 임계값, MCP 표준 에러 포맷, Agent `max_steps` 무한 루프 방지\n"
            "4. 커뮤 핫이슈: `git push --force` 불판 사건 및 수면 vs 밤샘 논쟁 (평화유지군 출동 완료)\n\n"
            "목요일 발표 전까지 각자 테스트 질문 5개와 통합 시나리오 시연 잘 챙겨봅시다!"
        ),
        "comments": [
            {
                "author": "OS에머리깨짐",
                "hours_after": 1,
                "body": "와 개꿀 요약 ㅋㅋㅋ 주간 리포트 Agent 테스트할 때 이 글 잘 잡히겠네요!",
            },
        ],
    },
]


def seed(reset=False):
    db.init_db()

    if reset:
        conn = db.get_connection()
        try:
            with conn:
                conn.execute("DELETE FROM comments")
                conn.execute("DELETE FROM posts")
                conn.execute("DELETE FROM sqlite_sequence WHERE name IN ('posts', 'comments')")
        finally:
            conn.close()

    existing_posts = db.get_posts()
    if existing_posts:
        print(f"이미 {len(existing_posts)}개의 게시글이 있어 seed를 건너뜁니다. (초기화하려면 --reset 옵션 사용)")
        return

    now = datetime.now()
    total_posts = 0
    total_comments = 0

    for item in SEED_POSTS:
        post_time = now - timedelta(days=item["days_ago"], hours=2)
        created_post = db.create_post(
            title=item["title"],
            body=item["body"],
            author=item["author"],
            tags=item["tags"],
            created_at=post_time.isoformat(timespec="seconds"),
        )
        total_posts += 1

        for comment in item.get("comments", []):
            comment_time = post_time + timedelta(hours=comment["hours_after"])
            db.create_comment(
                post_id=created_post["id"],
                author=comment["author"],
                body=comment["body"],
                created_at=comment_time.isoformat(timespec="seconds"),
            )
            total_comments += 1

    print(f"Seed 완료: 게시글 {total_posts}개, 댓글 {total_comments}개 삽입됨.")


if __name__ == "__main__":
    seed(reset="--reset" in sys.argv)
