import json
from pathlib import Path

import db

SEED_PATH = Path(__file__).parent / "seed" / "posts.json"


def main():
    """seed/posts.json의 글을 DB에 넣는다. 이미 글이 있으면 아무것도 하지 않는다."""
    posts = json.loads(SEED_PATH.read_text(encoding="utf-8"))
    conn = db.connect()
    db.init_db(conn)
    if db.count_posts(conn) > 0:
        print("이미 글이 있어 건너뜀. 처음부터: docker compose down -v")
        conn.close()
        return
    for p in posts:
        db.create_post(conn, p["title"], p["body"], p["author"], p["tags"])
    print(f"{len(posts)}개 저장")
    conn.close()


if __name__ == "__main__":
    main()