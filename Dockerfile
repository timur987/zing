# syntax=docker/dockerfile:1

# Этап 1: Сборка зависимостей
FROM ghcr.io/astral-sh/uv:0.13.13-python3.13-bookworm-slim AS builder

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

WORKDIR /app

# Сначала копируем только файлы зависимостей для эффективного кэширования слоев Docker
COPY README.md pyproject.toml uv.lock ./

# Устанавливаем зависимости в виртуальное окружение /app/.venv (без dev-зависимостей и самого проекта)
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-install-project --no-dev

COPY src ./src
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev

# Этап 2: Финальный образ без uv и кэша сборки
FROM python:3.13-slim-bookworm

# Создаем непривилегированного пользователя для безопасности
RUN groupadd --gid 1000 appuser && \
    useradd --uid 1000 --gid 1000 -m appuser

WORKDIR /app

# Копируем готовое виртуальное окружение и код из этапа сборки
COPY --from=builder --chown=appuser:appuser /app /app

# Добавляем .venv/bin в PATH, чтобы не писать путь к python/uvicorn вручную
ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1

USER appuser

EXPOSE 8765
