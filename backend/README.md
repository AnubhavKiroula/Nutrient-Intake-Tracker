# Backend — NutriTrack AI

FastAPI service for NutriTrack AI. Phase 2 (this foundation) provides the application
skeleton: configuration, the response envelope, error handling, logging, the database
session and health probes. Models, migrations and authentication arrive in Phases 3–4.

## Tech stack

| Layer           | Technology                                      |
| --------------- | ----------------------------------------------- |
| Framework       | FastAPI on Uvicorn (Python 3.12)                |
| Database        | PostgreSQL 16                                   |
| ORM             | SQLAlchemy 2 (synchronous) with psycopg 3       |
| Configuration   | pydantic-settings                               |
| Dependencies    | [uv](https://docs.astral.sh/uv/) (`uv.lock`)    |
| Lint and format | ruff                                            |
| Type checking   | mypy (strict)                                   |
| Tests           | pytest, against a real PostgreSQL database      |

## Quick start

### Everything in Docker

From the repository root:

```bash
docker compose up --build
```

- API: <http://localhost:8000> (interactive docs at `/docs`)
- PostgreSQL: `localhost:5433` (user, password and database are all `nutritrack`)

The database is published on host port **5433**, not 5432, so it does not collide with a
PostgreSQL installed on your machine. Set `POSTGRES_PORT` or `API_PORT` to change either port.

### API on your machine, database in Docker

This gives you auto-reload while developing. Requires [uv](https://docs.astral.sh/uv/).

```bash
docker compose up -d db          # from the repository root

cd backend
cp .env.example .env
uv sync
uv run uvicorn app.main:create_app --factory --reload
```

## Checks

Run these from `backend/` before opening a pull request. CI runs the same commands.

```bash
uv run ruff check .          # lint
uv run ruff format --check . # formatting (drop --check to fix)
uv run mypy                  # types
uv run pytest --cov          # tests; needs `docker compose up -d db`
```

Tests use a separate `nutritrack_test` database, which the Compose database creates the
first time it starts. To point them elsewhere, set `TEST_DATABASE_URL`.

## Configuration

Settings are read from environment variables, and from `backend/.env` when it exists.

| Variable       | Required | Default       | Purpose                                                    |
| -------------- | -------- | ------------- | ---------------------------------------------------------- |
| `DATABASE_URL` | yes      | —             | PostgreSQL URL. `postgres://` and `postgresql://` both work |
| `ENVIRONMENT`  | no       | `development` | `development`, `test` or `production`                      |
| `LOG_LEVEL`    | no       | `INFO`        | Standard Python log level                                  |
| `CORS_ORIGINS` | no       | _(none)_      | Comma-separated browser origins allowed to call the API    |

With `ENVIRONMENT=production`, logs are JSON (one object per line) and `/docs` and
`/openapi.json` are disabled. The app refuses to start without `DATABASE_URL`.

## Project layout

```
backend/
├── app/
│   ├── main.py             # create_app() factory: middleware, handlers, routers
│   ├── api/
│   │   └── health.py       # /health/live and /health/ready
│   ├── core/
│   │   ├── config.py       # Settings (environment variables)
│   │   ├── errors.py       # AppError and the exception handlers
│   │   ├── logging.py      # log formatting and the request-ID context variable
│   │   └── middleware.py   # request ID, access log, last-resort 500 response
│   ├── db/
│   │   └── session.py      # engine and the per-request DbSession dependency
│   └── schemas/
│       └── envelope.py     # ApiResponse[T], ok() and fail()
├── docker/initdb/          # SQL run when the Compose database is first created
├── tests/
├── Dockerfile
├── pyproject.toml
└── uv.lock
```

## Conventions

### Response envelope

Every endpoint returns the same shape, which the frontend's `ApiResponse<T>` type mirrors:

```json
{ "success": true, "data": { "status": "ok" }, "error": null }
```

```json
{
  "success": false,
  "data": null,
  "error": { "code": "NOT_FOUND", "message": "Not Found", "details": {} }
}
```

Paginated responses add `"meta": { "page", "per_page", "total", "total_pages" }`.

Return `ok(data)` from a route and declare `ApiResponse[YourModel]` as its return type:

```python
@router.get("/live")
def live() -> ApiResponse[HealthStatus]:
    return ok(HealthStatus())
```

### Errors

Raise a subclass of `AppError` from any layer; do not build error responses by hand.

```python
class FoodNotFoundError(AppError):
    status_code = 404
    code = "FOOD_NOT_FOUND"


raise FoodNotFoundError("Food not found")
```

- `code` is the stable, machine-readable identifier clients branch on.
- `message` is sent to the client, so keep it safe to show to a user.
- Validation failures become `VALIDATION_ERROR` with the invalid fields listed in `details`.
- Anything unhandled becomes a generic `INTERNAL_ERROR`; the traceback goes to the logs only.

### Request IDs

Each response carries an `X-Request-ID` header, and every log line written while handling
that request includes the same ID. A well-formed `X-Request-ID` sent by the caller is reused.

### Database access

Declare `db: DbSession` on a route to get a SQLAlchemy session scoped to that request.
Routes are plain `def` functions: the session is synchronous, and FastAPI runs such routes
in a thread pool.

### Health probes

| Endpoint            | Checks                    | Use it for                                    |
| ------------------- | ------------------------- | --------------------------------------------- |
| `GET /health/live`  | The process is responding | Container liveness / restart decisions        |
| `GET /health/ready` | The database is reachable | Load-balancer routing; returns 503 when it is not |
