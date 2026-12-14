"""[깊게 3] 같은 질문으로 키워드 검색(③ search_posts)과 벡터 검색(④ rag.search)을 나란히 본다."""
import db
import rag

# (질문, 사람이 검색창에 칠 법한 핵심어, 정답 글 번호들, 종류)
CASES = [
    ("연결 맺을 때 왜 세 번이나 주고받아?", "연결", {7, 8}, "말 바꿈"),
    ("서버 껐다 켰더니 포트를 못 쓴대", "포트", {36}, "말 바꿈 · 긴 글 2번째 조각"),
    ("잠든 스레드가 CPU를 안 먹게 하려면?", "CPU", {35}, "말 바꿈 · 긴 글"),
    ("SO_REUSEADDR", "SO_REUSEADDR", {36}, "고유명사"),
    ("reflog", "reflog", {27}, "고유명사"),
    ("LRU", "LRU", {10}, "약어"),
    ("김치찌개 맛있게 끓이는 법", "김치찌개", set(), "게시판에 없음"),
    ("쿠버네티스 파드가 자꾸 죽어요", "쿠버네티스", set(), "게시판에 없음"),
]


def ids(hits):
    """검색 결과에서 글 번호만 뽑는다."""
    return [h["id"] for h in hits]


def main():
    """질문마다 키워드 두 방식(질문 전체, 핵심어)과 벡터 상위 3개를 한 줄씩 찍는다."""
    conn = db.connect()
    db.init_db(conn)
    rag.sync(conn)
    for question, word, answer, kind in CASES:
        whole = ids(db.search_posts(conn, keyword=question, limit=5))
        core = ids(db.search_posts(conn, keyword=word, limit=5))
        vector = rag.search(conn, question, k=3)
        print(f"[{kind}] {question}  (정답 {sorted(answer) or '없음'})")
        print(f"   키워드(질문 전체) {whole}  키워드('{word}') {core}")
        print("   벡터 " + "  ".join(f"{h['id']}:{h['score']}" for h in vector))
    conn.close()


if __name__ == "__main__":
    main()
