# Bookings API

A hotel bookings REST API built with FastAPI, PostgreSQL, and SQLAlchemy. It
supports JWT authentication, role-based access, booking rules, soft deletes,
Docker Compose, and GitHub Actions CI.

## Features

- Register and log in with JWT; passwords are hashed with Argon2.
- Roles: guests see and manage their own bookings, staff can view all bookings,
  and admins can soft-delete bookings.
- Prevent overlapping active bookings for the same room; cancelled bookings
  free the room.
- Filter and paginate booking lists.
- Include an `X-Request-ID` response header; error responses include
  `request_id`.
- `GET /` returns `{"status": "ok"}`. This is a basic liveness response, not a
  database health check.
- Automated tests, Ruff lint/format checks, and a Docker build run in CI.

## Tech Stack

Python 3.14+, FastAPI, Pydantic v2, SQLAlchemy, Alembic, PostgreSQL 16, Docker
Compose, pytest, Ruff, and uv. Redis 7 is included in Compose but is not
currently used by the API.

## Requirements

- Python 3.14+
- [uv](https://docs.astral.sh/uv/)
- PostgreSQL
- Docker Desktop (optional, for the Docker Compose workflow)

## Installation

Install the project and development dependencies:

```powershell
uv sync --group dev
```

## Run with Docker

1. Copy `.env.example` to `.env` and set `POSTGRES_PASSWORD` and `SECRET_KEY`.
   Keep `.env` local; do not commit it.
2. Build the images and start the services:

   ```powershell
   docker compose up --build
   ```

3. Open [http://localhost:8000/docs](http://localhost:8000/docs).

The API is available at `http://localhost:8000`.

## Database Setup

The default database connection is:

```text
postgresql+psycopg://hotel:hotel_pass@localhost:5433/bookings
```

Override it by setting `DATABASE_URL` before running commands:

```powershell
$env:DATABASE_URL="postgresql+psycopg://USER:PASSWORD@HOST:PORT/DATABASE"
```

Apply the migrations:

```powershell
uv run alembic upgrade head
```

View migration history:

```powershell
uv run alembic history
```

To return the database to its initial state:

```powershell
uv run alembic downgrade base
```

## Run the API

For a local run, copy `.env.example` to `.env` and set `SECRET_KEY`. Make sure
PostgreSQL is running and `DATABASE_URL` points to it.

```powershell
uv run fastapi dev app/main.py
```

The API will normally be available at `http://127.0.0.1:8000`.

- Booking manager: `http://127.0.0.1:8000/ui`
- Swagger UI: `http://127.0.0.1:8000/docs`
- ReDoc: `http://127.0.0.1:8000/redoc`
- OpenAPI JSON: `http://127.0.0.1:8000/openapi.json`

## Run Tests

```powershell
uv run pytest -q
```

Run a specific test file or verbose suite:

```powershell
uv run pytest tests/test_bookings_api.py
uv run pytest -v
```

Tests use SQLite; they do not require a running PostgreSQL instance. The test
configuration supplies a test-only secret key.

## Development Checks

Compile the application:

```powershell
uv run python -m compileall -q app
```

Run Ruff:

```powershell
uv run ruff check .
```

Format the project:

```powershell
uv run ruff format .
```

## API Routes

| Method | Path | Description |
| --- | --- | --- |
| `POST` | `/auth/register` | Register a user |
| `POST` | `/auth/login` | Obtain an access token using OAuth2 form data |
| `GET` | `/auth/me` | Get the authenticated user |
| `POST` | `/guests` | Create a guest |
| `GET` | `/guests/{guest_id}` | Get a guest |
| `POST` | `/bookings` | Create a booking |
| `GET` | `/bookings` | List active bookings with pagination and filters |
| `GET` | `/bookings/{booking_id}` | Get an active booking |
| `PATCH` | `/bookings/{booking_id}` | Update a booking |
| `DELETE` | `/bookings/{booking_id}` | Soft delete a booking |

Bookings with a set `deleted_at` value are excluded from list, detail, and
overlap operations.

## Example

Register a user and then log in to get an access token:

```bash
curl -X POST http://localhost:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email":"a@example.com","full_name":"Alpesh","password":"a-long-password"}'

curl -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=a@example.com&password=a-long-password"
```

## Project Structure

```text
app/
  routers/      Auth, guest, and booking endpoints
  models.py     SQLAlchemy models
  schemas.py    Pydantic request and response schemas
  security.py   Password hashing and JWT helpers
  deps.py       Database, user, and role dependencies
migrations/     Alembic migrations
tests/          Pytest suite
static/         Booking manager UI
```

## Design Decisions

- **Date overlap:** `new_check_in < existing_check_out` and
  `new_check_out > existing_check_in`; same-day checkout/check-in is allowed.
- **Booking privacy:** guests receive 404 when requesting another guest's
  booking, so the API does not reveal whether it exists.
- **Login errors:** incorrect email and password return the same error to make
  account enumeration harder.
- **Money:** booking prices use a fixed-precision numeric database type.

## Known Limits

- Tests use SQLite rather than PostgreSQL.
- Refresh tokens are not implemented.
- The overlap check is not atomic across concurrent requests; a database
  constraint would be needed to prevent simultaneous conflicting bookings.
- Redis is present in the Compose setup but is not currently used by the API.