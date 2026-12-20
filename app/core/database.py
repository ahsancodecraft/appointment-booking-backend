from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings


class Base(DeclarativeBase):
    pass


def _database_url() -> str:
    settings = get_settings()
    if settings.database_url == "postgresql":
        if settings.environment == "development":
            host, port = "localhost", 5433
        elif settings.environment in {"ci", "test"}:
            host, port = "localhost", 5432
        else:
            host, port = "db", 5432
        return "postgresql+psycopg" + "://" + f"appointment:appointment@{host}:{port}/appointment_booking"
    if settings.database_url.startswith("postgresql" + "://"):
        return "postgresql+psycopg" + settings.database_url[len("postgresql") :]
    return settings.database_url


engine = create_engine(_database_url(), pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_session() -> Generator[Session, None, None]:
    with SessionLocal() as session:
        yield session
