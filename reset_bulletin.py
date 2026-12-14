from pymongo import MongoClient
from datetime import datetime, timezone

cli = MongoClient('localhost', 27017)
db = cli.get_database('ai-bulletin-sample')
articles = db.get_collection('articles')
embeddings = db.get_collection('embeddings')

print('게시판의 모든 내용이 시드 데이터로 초기화됩니다. 계속하려면 yes를 입력하세요:', end=' ')
ans = input()
if ans == 'yes':
    articles.delete_many({})
    embeddings.delete_many({})
    post_id = 0
    with open('./datas/seed_posts.txt', 'rt', encoding='utf-8') as f:
        for post_id, line in enumerate(f):
            title, body, tags = line.split('|')
            title = title.strip()
            body = body.strip()
            tags = [t.strip() for t in tags.split(',') if t.strip()]
            articles.insert_one({
                'post_id': post_id,
                'title': title,
                'body': body,
                'tags': tags,
                'created_at': datetime.now(timezone.utc),
                'user': 'system',
                'comments': []
            })
            post_id += 1
    print('성공적으로 초기화되었습니다.')
else:
    print('작업을 취소했습니다.')
cli.close()
