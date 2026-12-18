# Stage 1: Build the React/TypeScript web frontend
FROM node:22-alpine AS web-builder
WORKDIR /build
COPY locales ./locales
COPY web/package.json web/package-lock.json ./web/
RUN cd web && npm ci
COPY web ./web
RUN cd web && npm run build

# Stage 2: Python runtime with Stockfish for local/containerized Game Review, Courses & Account Sync
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    STOCKFISH=/usr/games/stockfish \
    CHESS_TRAINER_DATA_DIR=/data \
    CHESS_TRAINER_HOST=0.0.0.0 \
    CHESS_TRAINER_PORT=8765 \
    CHESS_TRAINER_LOG_LEVEL=INFO

RUN apt-get update -qq && \
    apt-get install -y --no-install-recommends stockfish curl && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY *.py ./
COPY data ./data
COPY locales ./locales
COPY --from=web-builder /build/web/dist ./web/dist

RUN useradd --create-home --shell /bin/bash chesstrainer && \
    mkdir -p /data && chown -R chesstrainer:chesstrainer /data /app
USER chesstrainer

VOLUME ["/data"]
EXPOSE 8765

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD curl -fsS http://127.0.0.1:8765/api/health || exit 1

CMD ["python", "app.py", "--no-open"]
