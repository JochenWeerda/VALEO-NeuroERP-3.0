"""Benutzername, E-Mail und Keycloak-Kennung sind systemweit eindeutig, die Nutzerprofile aber mandantengetrennt.

Seit ``rls_shared_users_20261230`` sieht eine Vorpruefung ("gibt es die E-Mail schon?") nur die Nutzer des eigenen
Mandanten. Ein Duplikat bei einem anderen Mandanten faengt erst der UNIQUE-Index - das wird hier zum Konflikt (409)
statt zum Serverfehler, ohne zu verraten, bei welchem Mandanten die Kennung liegt.
"""
from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError

EINDEUTIGKEIT_VERLETZT = "23505"


@contextmanager
def eindeutige_nutzerkennung(db: Session, meldung: str) -> Iterator[None]:
    """Schreibt im Sicherungspunkt; eine verletzte Eindeutigkeit wird ``ConflictError(meldung)``."""
    try:
        with db.begin_nested():
            yield
    except IntegrityError as exc:
        code = getattr(exc.orig, "pgcode", None) or getattr(exc.orig, "sqlstate", None)
        if code == EINDEUTIGKEIT_VERLETZT:
            raise ConflictError(meldung) from exc
        raise
