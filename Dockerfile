FROM python:3.12-slim

# Non-root user with a fixed numeric id
RUN groupadd --system --gid 10001 app \
    && useradd --system --uid 10001 --gid app --no-create-home app

WORKDIR /app
# Files stay owned by root, so the app user can read but not change them
COPY app/ ./
COPY data/pipeline-runs.csv /data/pipeline-runs.csv

ENV APP_ENV=dev \
    APP_PORT=8080 \
    DATA_PATH=/data/pipeline-runs.csv \
    PYTHONDONTWRITEBYTECODE=1

USER 10001:10001
EXPOSE 8080
HEALTHCHECK --interval=10s --timeout=3s --retries=3 CMD ["python", "-c", "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:'+os.environ['APP_PORT']+'/health')"]
CMD ["python", "server.py"]
