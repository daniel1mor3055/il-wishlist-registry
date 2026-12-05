FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /srv

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt


# Compose target: tests run inside this container, so it carries the dev tools.
FROM base AS dev

COPY requirements-dev.txt ./
RUN pip install --no-cache-dir -r requirements-dev.txt

COPY . .

EXPOSE 8000

CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload"]


# Last stage so a plain `docker build` produces it; `::` because Railway private networking is IPv6.
FROM base AS prod

RUN useradd --system --uid 10001 --no-create-home app

COPY --chown=app:app . .

USER app

ENV PORT=8000

EXPOSE 8000

CMD ["sh", "-c", "python -m app.preflight && alembic upgrade head && exec uvicorn app.main:app --host :: --port ${PORT} --workers 2 --no-server-header"]
