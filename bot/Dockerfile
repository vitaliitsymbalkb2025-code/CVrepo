# Build context is the repo root (the bot imports the agent package): see docker-compose.yml
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app:/agent

WORKDIR /app

RUN pip install --no-cache-dir uv

COPY bot/pyproject.toml .
RUN uv pip install --system --no-cache -r pyproject.toml --extra dev

COPY agent/confectionery_agent /agent/confectionery_agent
COPY bot/ .

# long polling: the bot only makes outgoing connections, no open port needed
CMD ["python", "-m", "telegram_bot"]
