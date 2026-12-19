# CallHub in a container. REFERENCE SOLUTION for the module 19 challenge.
# Build from the repository root:  docker build -f labs/19-deploys/Dockerfile -t callhub:lab .
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/apps/callhub \
    CALLHUB_HOST=0.0.0.0 \
    CALLHUB_PORT=8080 \
    CALLHUB_DB_PATH=/data/callhub.db \
    CALLHUB_LOG_PATH= \
    CALLHUB_DEBUG=0

WORKDIR /app
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin callhub \
    && mkdir /data && chown callhub /data
COPY apps/callhub /app/apps/callhub
COPY config /app/config

USER callhub
EXPOSE 8080
HEALTHCHECK --interval=10s --timeout=3s --retries=3 \
  CMD ["python", "-c", "import sys, urllib.request; sys.exit(urllib.request.urlopen('http://127.0.0.1:8080/healthz', timeout=2).status != 200)"]

# exec makes Python process 1, so SIGTERM from the platform reaches CallHub, not a shell.
CMD ["sh", "-c", "python -m callhub seed && exec python -m callhub serve"]
