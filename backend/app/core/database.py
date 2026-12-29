"""SQLAlchemy 2.0 database engine, session factory, and base declarative class."""
from __future__ import annotations

from collections.abc import Generator
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings


class Base(DeclarativeBase):
    pass


settings = get_settings()

database_url = settings.DATABASE_URL
if database_url.startswith("postgres://"):
    database_url = database_url.replace("postgres://", "postgresql+psycopg://", 1)
elif database_url.startswith("postgresql://") and "+psycopg" not in database_url:
    database_url = database_url.replace("postgresql://", "postgresql+psycopg://", 1)

connect_args: dict[str, object] = {}
if settings.is_sqlite:
    connect_args["check_same_thread"] = False

engine = create_engine(
    database_url,
    connect_args=connect_args,
    pool_pre_ping=not settings.is_sqlite,
    future=True,
)

if settings.is_sqlite:
    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_conn, _connection_record) -> None:
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.close()


SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False, class_=Session)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def set_postgres_rls_context(db: Session, user_id: str | None, website_id: str | None = None, is_super_admin: bool = False) -> None:
    """Set transaction-local PostgreSQL settings for Row-Level Security policies."""
    if settings.is_sqlite:
        return
    if user_id:
        db.execute(text("SELECT set_config('app.current_user_id', :uid, true)"), {"uid": user_id})
    if website_id:
        db.execute(text("SELECT set_config('app.current_website_id', :wid, true)"), {"wid": website_id})
    db.execute(text("SELECT set_config('app.is_super_admin', :sa, true)"), {"sa": "true" if is_super_admin else "false"})
