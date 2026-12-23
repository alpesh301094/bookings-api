from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import settings

# DATABASE_URL = os.getenv(
#     "DATABASE_URL", "postgresql+psycopg://hotel:hotel_pass@localhost:5433/bookings"
# )

engine = create_engine(settings.database_url, echo=False)
SessionLocal = sessionmaker(engine)


def get_db() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session
