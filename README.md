# Bookings API

A FastAPI application for managing guests and hotel bookings with SQLAlchemy,
Alembic, and PostgreSQL.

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
uv run pytest
```

Run a specific test file or verbose suite:

```powershell
uv run pytest tests/test_bookings_api.py
uv run pytest -v
```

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