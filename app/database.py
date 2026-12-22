from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import settings


class Base(DeclarativeBase):
    pass


_engine_args = {"pool_pre_ping": True}
if settings.database_url.startswith("sqlite"):
    _engine_args["connect_args"] = {"check_same_thread": False}
    if settings.database_url in {"sqlite://", "sqlite:///:memory:"}:
        _engine_args["poolclass"] = StaticPool

engine = create_engine(settings.database_url, **_engine_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    # Import models before create_all so every table is registered on Base.metadata.
    from app import models  # noqa: F401
    Base.metadata.create_all(bind=engine)
