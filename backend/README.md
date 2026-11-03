# Backend

FastAPI service for the psychology platform.

## Local development

```sh
uv sync
uv run alembic upgrade head
uv run python -m app.cli create-admin --email admin@example.com
uv run uvicorn app.main:app --reload
```

Run checks from this directory with `uv run pytest` and `uv run ruff check .`.
