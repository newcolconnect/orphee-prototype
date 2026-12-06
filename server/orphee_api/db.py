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
    _migrate_legacy()
    _migrate_sessions()
    _migrate_columns()


def _migrate_legacy() -> None:
    """Base issue d'un schéma antérieur : on repart proprement.

    Les sessions et les tables opérationnelles de démonstration ne portent
    aucune donnée irremplaçable ; un schéma incompatible est reconstruit.
    """
    from sqlalchemy import inspect

    insp = inspect(engine)
    tables = set(insp.get_table_names())
    if "attestations" not in tables:
        return
    cols = {c["name"] for c in insp.get_columns("attestations")}
    if "notary_id" in cols:
        return
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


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


def _migrate_columns() -> None:
    """Ajoute les colonnes récentes si la base a été créée avant elles."""
    from sqlalchemy import inspect, text

    insp = inspect(engine)
    if "queries" not in insp.get_table_names():
        return
    cols = {c["name"] for c in insp.get_columns("queries")}
    if "excerpts" not in cols:
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE queries ADD COLUMN excerpts TEXT DEFAULT '[]'"))
