from fastapi import FastAPI

from app.routers import bookings, guests

app = FastAPI(title="Bookings API", version="0.1.0")
app.include_router(guests.router)
app.include_router(bookings.router)


@app.get("/")
def root() -> dict[str, str]:
    return {"status": "ok"}
