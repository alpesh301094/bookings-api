FROM python:3.14-slim

# uv: the same package manager you use on your computer
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy PYTHONUNBUFFERED=1

# 1. Dependencies first. This layer is rebuilt only when these two files change.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

# 2. Then your code. It changes often, so it comes last.
COPY app ./app
COPY migrations ./migrations
COPY static ./static
COPY alembic.ini ./

ENV PATH="/app/.venv/bin:$PATH"

# Do not run as root inside the container
RUN adduser --disabled-password --no-create-home appuser
USER appuser

EXPOSE 8000
CMD ["fastapi", "run", "app/main.py", "--host", "0.0.0.0", "--port", "8000"]