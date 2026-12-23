from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.routers import auth, bookings, guests

app = FastAPI(title="Bookings API", version="0.1.0")
app.include_router(guests.router)
app.include_router(bookings.router)
app.include_router(auth.router)
static_directory = Path(__file__).resolve().parent.parent / "static"
app.mount(
    "/ui",
    StaticFiles(directory=static_directory, html=True),
    name="ui",
)


@app.get("/")
def root() -> dict[str, str]:
    return {"status": "ok"}
