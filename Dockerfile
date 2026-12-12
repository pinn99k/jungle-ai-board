FROM python:3.12-slim

# .pyc 파일을 만들지 않고, print 출력을 바로 보낸다 (docker logs에 즉시 보이게)
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# 의존성만 먼저 설치한다. 코드가 바뀌어도 이 층은 캐시를 재사용한다
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 5000
CMD ["flask", "--app", "app", "run", "--host", "0.0.0.0", "--port", "5000", "--debug"]
