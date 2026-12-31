"""Async SQLAlchemy Session Setup."""

from __future__ import annotations

from typing import AsyncGenerator, Optional

from auth_shared.tenant import SITZUNGS_MANDANT, setze_db_mandant
from fastapi import Depends
import logging

from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session

from app.config import settings
from app.tenant import resolve_tenant_id


logger = logging.getLogger(__name__)

_EIGENTUEMER = "valeo_owner"


async def rls_probleme(conn) -> list[str]:
    """Warum RLS fuer diese Verbindung nicht greift (wie app/core/rls_guard.py im Backend).

    Policies binden niemanden, der als Superuser, mit BYPASSRLS oder als Mitglied des Tabelleneigentuemers
    verbindet - die Mandantentrennung waere dann still aus.
    """
    name, superuser, bypass = (await conn.execute(
        text("SELECT rolname, rolsuper, rolbypassrls FROM pg_roles WHERE rolname = current_user")
    )).one()
    eigentuemer = (await conn.execute(
        text("SELECT pg_has_role(current_user, :o, 'MEMBER') WHERE EXISTS (SELECT 1 FROM pg_roles WHERE rolname = :o)"),
        {"o": _EIGENTUEMER},
    )).scalar()
    probleme = []
    if superuser:
        probleme.append(f"{name} ist Superuser")
    if bypass:
        probleme.append(f"{name} hat BYPASSRLS")
    if eigentuemer:
        probleme.append(f"{name} ist Mitglied von {_EIGENTUEMER} (Tabelleneigentuemer)")
    return probleme


async def pruefe_rls_wirksam(engine: AsyncEngine, app_env: str) -> list[str]:
    """Beim Start: in der Produktion verweigert der Dienst den Betrieb, sonst protokolliert er den Fehler."""
    async with engine.connect() as conn:
        probleme = await rls_probleme(conn)
    if not probleme:
        logger.info("RLS wirksam: Dienstrolle ohne Superuser/BYPASSRLS/Eigentuemerrechte")
        return probleme
    meldung = "RLS UNWIRKSAM: " + "; ".join(probleme) + " (INVENTORY_DATABASE_URL muss valeo_app nennen)"
    if app_env == "production":
        raise RuntimeError(meldung)
    logger.error(meldung)
    return probleme


class MandantenSession(Session):
    """Sitzung, die jeder Transaktion ``app.tenant_id`` aus ``info["mandant"]`` mitgibt (RLS)."""


event.listen(MandantenSession, "after_begin", setze_db_mandant)


def _create_engine() -> AsyncEngine:
    # DATABASE_URL ist ein str (seit 3442ee2df): ``.unicode_string()`` brach den ersten Datenbankzugriff ab.
    if not settings.DATABASE_URL:
        raise RuntimeError("INVENTORY_DATABASE_URL fehlt")
    return create_async_engine(
        settings.DATABASE_URL,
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
