"""SQLAlchemy Session & Basiskomponenten."""

from __future__ import annotations

from contextlib import contextmanager
from typing import Generator

from auth_shared.tenant import SITZUNGS_MANDANT, setze_db_mandant
from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, scoped_session, sessionmaker

from services.finance.app.core.config import settings


class Base(DeclarativeBase):
    """Gemeinsame Basisklasse für alle Modelle."""


engine = create_engine(settings.DATABASE_URL, echo=False, future=True)
_session_factory = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
# Jede Transaktion bekommt app.tenant_id aus Session.info["mandant"] (RLS, auth_shared.tenant).
event.listen(_session_factory, "after_begin", setze_db_mandant)
SessionLocal = scoped_session(_session_factory)


def get_db() -> Generator[Session, None, None]:
    """FastAPI-Dependency für DB-Sessions."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
        # scoped_session gibt demselben Thread dieselbe Sitzung zurueck: der Mandant gilt nur fuer diese Anfrage.
        db.info.pop(SITZUNGS_MANDANT, None)


@contextmanager
def session_scope() -> Generator[Session, None, None]:
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()

