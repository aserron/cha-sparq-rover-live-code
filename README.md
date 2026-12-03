# prep-client-live

Modern cross-platform FastAPI site starter managed with `uv`.

## Prerequisites

- [uv](https://docs.astral.sh/uv/) (manages Python 3.13+ and virtual environments across Windows, macOS, and Linux)

## Setup

Copy the example environment file and install dependencies:

**macOS / Linux (`bash` / `zsh`)**

```bash
cp .env.example .env
uv sync
```

**Windows (`pwsh`)**

```powershell
Copy-Item .env.example .env
uv sync
```

## Run Development Server

```bash
uv run fastapi dev src/app/main.py
```

The app will be available at `http://127.0.0.1:8000` with interactive docs at `/docs` and a health check at `/health`.

## Checks

```bash
uv run pytest
uv run ruff check .
uv run ruff format --check .
```

## Project Layout

```text
src/app/
  config.py      # Pydantic settings loaded from environment / .env
  main.py        # FastAPI app factory, lifespan, middleware, static mount
  routers/       # Route modules
  static/        # Static assets served at /static
  templates/     # Jinja2 HTML templates
tests/           # Pytest suite
```

## License

MIT (see [LICENSE](LICENSE)).
