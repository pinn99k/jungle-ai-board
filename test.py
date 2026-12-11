from dotenv import load_dotenv
from google import genai

load_dotenv()  # .env에서 GEMINI_API_KEY 자동 로드
client = genai.Client()  # 환경변수 GEMINI_API_KEY를 자동으로 읽음

# 1) 텍스트 생성 테스트 (무료 티어 지원)
res = client.models.generate_content(
    model="gemini-2.5-flash",
    contents="안녕, 한 줄로 인사해줘.",
)
print(res.text)

# 2) RAG용 임베딩 테스트 (무료 티어 지원)
emb = client.models.embed_content(
    model="gemini-embedding-001",
    contents="RAG에서 chunk size는 어떻게 정하나요?",
)
print(len(emb.embeddings[0].values))
