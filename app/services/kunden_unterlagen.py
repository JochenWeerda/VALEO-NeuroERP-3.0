"""Unterlagen der Kundenakte: ablegen, ansehen, entfernen (M4 CRM-Paritaet, 24.12.2026).

Die Datei bleibt, wie sie kam (Pruefsumme und Unveraenderlichkeit in der Datenbank, Migration
``kunden_unterlagen_20261224``). Entfernen blendet aus und haelt fest, wer wann warum - geloescht wird nicht.
"""
from __future__ import annotations

import hashlib
import re
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import EntityNotFoundError, ValidationFailedError

ARTEN = {"vertrag": "Vertrag", "nachweis": "Nachweis", "schriftverkehr": "Schriftverkehr", "sonstiges": "Sonstiges"}
MAX_BYTES = 10 * 1024 * 1024

_SQL_KUNDE = "SELECT 1 FROM domain_crm.customers WHERE id = :kunde AND tenant_id = :t"
_SQL_LISTE = ("SELECT id, art, bezeichnung, dateiname, groesse, sha256, angelegt_von, angelegt_am, portal_sichtbar "
              "FROM domain_crm.kunden_unterlagen WHERE tenant_id = :t AND customer_id = :kunde "
              "AND entfernt_am IS NULL ORDER BY angelegt_am DESC, id")
_SQL_DOPPELT = ("SELECT id FROM domain_crm.kunden_unterlagen WHERE tenant_id = :t AND customer_id = :kunde "
                "AND sha256 = :sha AND entfernt_am IS NULL")
_SQL_EINFUEGEN = ("INSERT INTO domain_crm.kunden_unterlagen (tenant_id, customer_id, art, bezeichnung, dateiname, "
                  "inhalt, groesse, sha256, angelegt_von) VALUES (:t, :kunde, :art, :bez, :name, :inhalt, :groesse, "
                  ":sha, :von) RETURNING id")
_SQL_INHALT = ("SELECT inhalt, dateiname FROM domain_crm.kunden_unterlagen WHERE id = :id AND tenant_id = :t "
               "AND entfernt_am IS NULL")
_SQL_ENTFERNEN = ("UPDATE domain_crm.kunden_unterlagen SET entfernt_am = now(), entfernt_von = :von, "
                  "entfernt_grund = :grund WHERE id = :id AND tenant_id = :t AND entfernt_am IS NULL RETURNING id")


def _text(wert: Optional[str], feld: str, laenge: int) -> str:
    bereinigt = (wert or "").strip()
    if not bereinigt:
        raise ValidationFailedError(f"{feld} fehlt.")
    if len(bereinigt) > laenge:
        raise ValidationFailedError(f"{feld} ist laenger als {laenge} Zeichen.")
    return bereinigt


def dateiname(wunsch: Optional[str], bezeichnung: str) -> str:
    """Sicherer PDF-Dateiname: keine Pfade, keine Steuerzeichen, immer mit .pdf."""
    basis = (wunsch or "").strip() or bezeichnung
    basis = re.sub(r"\.pdf$", "", basis, flags=re.I)
    basis = re.sub(r"[^\w .()-]+", "_", basis).strip(" ._") or "unterlage"
    return f"{basis[:200]}.pdf"


def _zeile(z: dict[str, Any]) -> dict[str, Any]:
    return {**z, "art_anzeige": ARTEN.get(z["art"], z["art"]), "groesse_kb": round(z["groesse"] / 1024, 1),
            "im_portal": "Ja" if z.get("portal_sichtbar") else "Nein"}


def liste(db: Session, tenant_id: str, customer_id: str) -> list[dict[str, Any]]:
    return [_zeile(dict(z)) for z in db.execute(text(_SQL_LISTE), {"t": tenant_id, "kunde": customer_id}).mappings()]


def ablegen(db: Session, tenant_id: str, customer_id: str, akteur: str, *, art: str, bezeichnung: str,
            inhalt: bytes, wunsch_dateiname: Optional[str] = None) -> dict[str, Any]:
    if art not in ARTEN:
        raise ValidationFailedError("Unbekannte Art der Unterlage.")
    bez = _text(bezeichnung, "Bezeichnung", 200)
    if not inhalt.startswith(b"%PDF-"):
        raise ValidationFailedError("Die Datei ist kein PDF.")
    if len(inhalt) > MAX_BYTES:
        raise ValidationFailedError("Die Datei ist groesser als 10 MB.")
    if db.execute(text(_SQL_KUNDE), {"kunde": customer_id, "t": tenant_id}).first() is None:
        raise EntityNotFoundError("Kunde", customer_id)
    sha = hashlib.sha256(inhalt).hexdigest()
    if db.execute(text(_SQL_DOPPELT), {"t": tenant_id, "kunde": customer_id, "sha": sha}).first() is not None:
        raise ValidationFailedError("Diese Datei liegt beim Kunden bereits ab.")
    try:
        neu = db.execute(text(_SQL_EINFUEGEN), {
            "t": tenant_id, "kunde": customer_id, "art": art, "bez": bez, "name": dateiname(wunsch_dateiname, bez),
            "inhalt": inhalt, "groesse": len(inhalt), "sha": sha, "von": _text(akteur, "Akteur", 120)}).scalar_one()
    except IntegrityError as exc:
        raise ValidationFailedError("Die Unterlage liess sich nicht ablegen.") from exc
    return next(z for z in liste(db, tenant_id, customer_id) if z["id"] == neu)


def inhalt(db: Session, tenant_id: str, unterlage_id: str) -> tuple[bytes, str]:
    z = db.execute(text(_SQL_INHALT), {"id": unterlage_id, "t": tenant_id}).first()
    if z is None:
        raise EntityNotFoundError("Unterlage", unterlage_id)
    return bytes(z[0]), z[1]


def entfernen(db: Session, tenant_id: str, unterlage_id: str, akteur: str, grund: str) -> None:
    if db.execute(text(_SQL_ENTFERNEN), {"id": unterlage_id, "t": tenant_id, "von": _text(akteur, "Akteur", 120),
                                         "grund": _text(grund, "Grund", 300)}).first() is None:
        raise EntityNotFoundError("Unterlage", unterlage_id)
