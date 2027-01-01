"""Mandant eines Dienstes: aus dem geprueften Token, in jede Datenbanktransaktion getragen.

Die Dienste unter ``services/*`` verbinden sich wie das Backend als ``valeo_app`` und unterliegen damit dem
Zeilenschutz (RLS). Eine Policy vergleicht ``tenant_id`` mit der transaktionslokalen Einstellung
``app.tenant_id``; ohne sie sieht die Sitzung keine Mandantenzeilen (fail-closed).

Der Mandant kommt aus dem Token, das die ``AuthMiddleware`` geprueft und unter ``request.state.auth_claims``
abgelegt hat - nie ungeprueft aus der Kopfzeile ``X-Tenant-ID``. Eine Kopfzeile, die dem Token widerspricht,
ist ein Fehler (403). Nur ohne geprueftes Token (Entwicklungsmodus der Middleware, oeffentlicher Pfad) gilt die
Kopfzeile oder der Standardmandant des Dienstes. Dieselbe Regel wie ``app/auth/tenant.py`` im Backend.
"""

from __future__ import annotations

from typing import Any, Optional

from fastapi import HTTPException, Request

#: Schluessel in ``Session.info``, unter dem der Mandant der Sitzung liegt.
SITZUNGS_MANDANT = "mandant"


def tenant_from_claims(raw: object) -> Optional[str]:
    """Der eine, eindeutige Mandant aus ``tenant_id``/``mandanten_id`` - sonst ``None``."""
    if not isinstance(raw, dict):
        return None
    candidates = [raw[key] for key in ("tenant_id", "mandanten_id") if key in raw]
    if any(not isinstance(v, str) or not v.strip() for v in candidates):
        return None
    values = {v.strip() for v in candidates}
    if any(len(v) > 64 or not v.isascii() or not v.isprintable() or any(c.isspace() for c in v) for v in values):
        return None
    return next(iter(values)) if len(values) == 1 else None


def mandant_aus_anfrage(request: Request, kopfzeile: Optional[str], standard: str) -> str:
    """Mandant der Anfrage: aus dem geprueften Token; die Kopfzeile darf ihm nur zustimmen."""
    claims = getattr(request.state, "auth_claims", None)
    kopf = kopfzeile.strip() if isinstance(kopfzeile, str) and kopfzeile.strip() else None
    if claims is not None:
        mandant = tenant_from_claims(claims)
        if not mandant:
            raise HTTPException(403, "Token traegt keinen eindeutigen Mandanten")
        if kopf is not None and kopf != mandant:
            raise HTTPException(403, "Mandanten-Kopfzeile widerspricht dem geprueften Token")
        return mandant
    return kopf or standard


def setze_db_mandant(session: Any, transaction: Any, connection: Any) -> None:
    """``after_begin``-Listener: setzt ``app.tenant_id`` fuer die neue Transaktion aus ``Session.info``.

    Fehlt der Mandant, wird die Einstellung leer gesetzt - die Policies sehen dann keine Zeile.
    Nur PostgreSQL kennt ``set_config``; andere Datenbanken (SQLite in Dienst-Einheitstests) bleiben unberuehrt.
    """
    if connection.dialect.name != "postgresql":
        return
    from sqlalchemy import text  # nur die Dienste mit Datenbank brauchen SQLAlchemy

    mandant = session.info.get(SITZUNGS_MANDANT) or ""
    connection.execute(text("SELECT set_config('app.tenant_id', :mandant, true)"), {"mandant": mandant})
