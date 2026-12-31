"""Async SQLAlchemy Session Setup."""

from __future__ import annotations

from typing import AsyncGenerator, Optional

from auth_shared.tenant import SITZUNGS_MANDANT, setze_db_mandant
from fastapi import Depends
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session

from app.config import settings
from app.tenant import resolve_tenant_id


class MandantenSession(Session):
    """Sitzung, die jeder Transaktion ``app.tenant_id`` aus ``info["mandant"]`` mitgibt (RLS)."""


event.listen(MandantenSession, "after_begin", setze_db_mandant)


def _create_engine() -> AsyncEngine:
    return create_async_engine(
        settings.DATABASE_URL.unicode_string(),
        echo=settings.DB_ECHO,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=5,
    )


_engine: Optional[AsyncEngine] = None
_session_factory: Optional[async_sessionmaker[AsyncSession]] = None


def get_engine() -> AsyncEngine:
    global _engine
    if _engine is None:
        _engine = _create_engine()
    return _engine


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    global _session_factory
    if _session_factory is None:
        _session_factory = async_sessionmaker(
            bind=get_engine(), expire_on_commit=False, class_=AsyncSession, sync_session_class=MandantenSession
        )
    return _session_factory


async def dispose_engine() -> None:
    global _engine, _session_factory
    if _session_factory:
        _session_factory.close_all()
        _session_factory = None
    if _engine:
        await _engine.dispose()
        _engine = None


async def get_session(tenant_id: str = Depends(resolve_tenant_id)) -> AsyncGenerator[AsyncSession, None]:
    """Sitzung der Anfrage, gebunden an den geprueften Mandanten; am Ende committet, bei Fehler zurueckgerollt.

    Bis 31.12.2026 committete nur der Wareneingang: Lager, Lagerplaetze, Bewegungen, Inventur und EPCIS meldeten
    Erfolg und verwarfen die Aenderung beim Schliessen der Sitzung. Endpunkte binden die Sitzung mit
    ``SITZUNG`` (``Depends(get_session, scope="function")``) - nur dann laeuft der commit vor dem Senden der
    Antwort, und ein fehlgeschlagener commit wird 500 statt 201.
    """
    session_factory = get_session_factory()
    async with session_factory() as session:
        session.info[SITZUNGS_MANDANT] = tenant_id
        try:
            yield session
        except BaseException:
            await session.rollback()
            raise
        await session.commit()


# Die eine Bindung fuer alle Endpunkte. ``scope`` gibt es seit FastAPI 0.120; die Stubs des Sonar-Scanners
# kennen es nicht (python:S930 meldet "unexpected named argument") - daher nur hier, mit Begruendung.
SITZUNG = Depends(get_session, scope="function")  # NOSONAR - FastAPI>=0.120 kennt scope (S930-Fehlalarm)
