"""ORPHÉE — base de données (SQLAlchemy 2.0, SQLite en développement)."""
from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from .config import settings

engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False} if settings.database_url.startswith("sqlite") else {},
    future=True,
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    from . import models  # noqa: F401  (enregistre les tables)
    Base.metadata.create_all(bind=engine)
    _migrate_sessions()


def _migrate_sessions() -> None:
    """Les sessions sont éphémères : on recrée la table si le schéma a changé."""
    from sqlalchemy import inspect

    insp = inspect(engine)
    if "sessions" not in insp.get_table_names():
        return
    cols = {c["name"] for c in insp.get_columns("sessions")}
    if "subject_type" in cols:
        return
    from .models import Session

    Session.__table__.drop(bind=engine)
    Session.__table__.create(bind=engine)
