"""Unterlagen fuer das Kundenportal (Auftrag 27.12.2026, Migration ``portal_unterlagen_20261227``).

Zwei Quellen, eine Grenze:

* **Mandantenunterlagen** (``domain_portal.mandant_unterlagen``): Zertifikate (QS, REDcert, VLOG ...), Merkblaetter
  und Rundschreiben, die allen Kunden des Mandanten zustehen. Der Innendienst legt sie ab und zieht sie zurueck; die
  Datei bleibt unveraendert (Datenbankregeln), eine neue Fassung ist eine neue Unterlage.
* **Kundenunterlagen** (``domain_crm.kunden_unterlagen``): nur die, die der Innendienst fuer genau dieses Kundenkonto
  ins Portal freigegeben hat (``portal_sichtbar``).

Das Portal sieht nie eine zurueckgezogene oder entfernte Unterlage und nie eine eines anderen Kunden. Die Kennung
einer Portalunterlage traegt ihre Quelle (``m:`` Mandant, ``k:`` Kunde), damit der Download dieselbe Grenze prueft
wie die Liste.
"""
from __future__ import annotations

import hashlib
from datetime import date
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.business_time import business_today
from app.core.exceptions import EntityNotFoundError, ValidationFailedError
from app.services.kunden_unterlagen import MAX_BYTES, dateiname

ARTEN = {"zertifikat": "Zertifikat", "merkblatt": "Merkblatt", "rundschreiben": "Rundschreiben"}
#: Ab so vielen Tagen vor Ablauf heisst ein Zertifikat "laeuft ab".
BALD_TAGE = 60

_SPALTEN = ("id, art, bezeichnung, system, nummer, aussteller, gueltig_von, gueltig_bis, erntejahr, dateiname, "
            "groesse, sha256, angelegt_von, angelegt_am, zurueckgezogen_am, zurueckgezogen_von, zurueckgezogen_grund")
_SQL_LISTE = (f"SELECT {_SPALTEN} FROM domain_portal.mandant_unterlagen WHERE tenant_id = :t "
              "AND (:alle OR zurueckgezogen_am IS NULL) ORDER BY zurueckgezogen_am NULLS FIRST, art, "
              "gueltig_bis DESC NULLS LAST, angelegt_am DESC, id")
_SQL_DOPPELT = ("SELECT id FROM domain_portal.mandant_unterlagen WHERE tenant_id = :t AND sha256 = :sha "
                "AND zurueckgezogen_am IS NULL")
_SQL_EINFUEGEN = (
    "INSERT INTO domain_portal.mandant_unterlagen (tenant_id, art, bezeichnung, system, nummer, aussteller, "
    "gueltig_von, gueltig_bis, erntejahr, dateiname, inhalt, groesse, sha256, angelegt_von) VALUES (:t, :art, :bez, "
    ":system, :nummer, :aussteller, :von_datum, :bis_datum, :erntejahr, :name, :inhalt, :groesse, :sha, :von) "
    "RETURNING id")
_SQL_ZURUECKZIEHEN = (
    "UPDATE domain_portal.mandant_unterlagen SET zurueckgezogen_am = now(), zurueckgezogen_von = :von, "
    "zurueckgezogen_grund = :grund WHERE id = :id AND tenant_id = :t AND zurueckgezogen_am IS NULL RETURNING id")
_SQL_INHALT_MANDANT = ("SELECT inhalt, dateiname FROM domain_portal.mandant_unterlagen WHERE id = :id "
                       "AND tenant_id = :t AND zurueckgezogen_am IS NULL")
_SQL_KUNDE_LISTE = (
    "SELECT id, art, bezeichnung, dateiname, groesse, portal_freigabe_am FROM domain_crm.kunden_unterlagen "
    "WHERE tenant_id = :t AND customer_id = :kunde AND portal_sichtbar AND entfernt_am IS NULL "
    "ORDER BY portal_freigabe_am DESC, id")
_SQL_INHALT_KUNDE = ("SELECT inhalt, dateiname FROM domain_crm.kunden_unterlagen WHERE id = :id AND tenant_id = :t "
                     "AND customer_id = :kunde AND portal_sichtbar AND entfernt_am IS NULL")
_SQL_FREIGABE = (
    "UPDATE domain_crm.kunden_unterlagen SET portal_sichtbar = :sichtbar, portal_freigabe_von = :von, "
    "portal_freigabe_am = now() WHERE id = :id AND tenant_id = :t AND entfernt_am IS NULL RETURNING id")

_KUNDEN_ARTEN = {"vertrag": "Vertrag", "nachweis": "Nachweis", "schriftverkehr": "Schriftverkehr",
                 "sonstiges": "Sonstiges"}


def _text(wert: Optional[str], feld: str, laenge: int, *, pflicht: bool = True) -> Optional[str]:
    bereinigt = (wert or "").strip()
    if not bereinigt:
        if pflicht:
            raise ValidationFailedError(f"{feld} fehlt.")
        return None
    if len(bereinigt) > laenge:
        raise ValidationFailedError(f"{feld} ist laenger als {laenge} Zeichen.")
    return bereinigt


def zertifikatsstand(gueltig_von: Optional[date], gueltig_bis: Optional[date], heute: Optional[date] = None) -> str:
    """gueltig | laeuft_ab | abgelaufen | noch_nicht_gueltig (nur fuer Zertifikate sinnvoll)."""
    heute = heute or business_today()
    if gueltig_von and heute < gueltig_von:
        return "noch_nicht_gueltig"
    if gueltig_bis is None:
        return "gueltig"
    if heute > gueltig_bis:
        return "abgelaufen"
    return "laeuft_ab" if (gueltig_bis - heute).days <= BALD_TAGE else "gueltig"


_STAND_ANZEIGE = {"gueltig": "Gültig", "laeuft_ab": "Läuft bald ab", "abgelaufen": "Abgelaufen",
                  "noch_nicht_gueltig": "Noch nicht gültig"}


def _zeile(z: dict[str, Any]) -> dict[str, Any]:
    stand = zertifikatsstand(z["gueltig_von"], z["gueltig_bis"]) if z["art"] == "zertifikat" else None
    return {**z, "art_anzeige": ARTEN.get(z["art"], z["art"]), "groesse_kb": round(z["groesse"] / 1024, 1),
            "stand": "zurueckgezogen" if z["zurueckgezogen_am"] else stand,
            "stand_anzeige": "Zurückgezogen" if z["zurueckgezogen_am"] else _STAND_ANZEIGE.get(stand or "", None)}


def liste(db: Session, tenant_id: str, *, auch_zurueckgezogene: bool = False) -> list[dict[str, Any]]:
    return [_zeile(dict(z)) for z in
            db.execute(text(_SQL_LISTE), {"t": tenant_id, "alle": auch_zurueckgezogene}).mappings()]


def ablegen(db: Session, tenant_id: str, akteur: str, *, art: str, bezeichnung: str, inhalt: bytes,
            system: Optional[str] = None, nummer: Optional[str] = None, aussteller: Optional[str] = None,
            gueltig_von: Optional[date] = None, gueltig_bis: Optional[date] = None, erntejahr: Optional[int] = None,
            wunsch_dateiname: Optional[str] = None) -> dict[str, Any]:
    if art not in ARTEN:
        raise ValidationFailedError("Unbekannte Art der Unterlage.")
    bez = _text(bezeichnung, "Bezeichnung", 200)
    system_ = _text(system, "System", 80, pflicht=art == "zertifikat")
    if art == "zertifikat" and gueltig_bis is None:
        raise ValidationFailedError("Ein Zertifikat braucht ein Ende der Gueltigkeit.")
    if gueltig_von and gueltig_bis and gueltig_bis < gueltig_von:
        raise ValidationFailedError("Gueltig bis liegt vor Gueltig von.")
    if erntejahr is not None and not 2000 <= erntejahr <= 2100:
        raise ValidationFailedError("Erntejahr ausserhalb 2000-2100.")
    if not inhalt.startswith(b"%PDF-"):
        raise ValidationFailedError("Die Datei ist kein PDF.")
    if len(inhalt) > MAX_BYTES:
        raise ValidationFailedError("Die Datei ist groesser als 10 MB.")
    sha = hashlib.sha256(inhalt).hexdigest()
    if db.execute(text(_SQL_DOPPELT), {"t": tenant_id, "sha": sha}).first() is not None:
        raise ValidationFailedError("Diese Datei steht bereits im Portal.")
    try:
        neu = db.execute(text(_SQL_EINFUEGEN), {
            "t": tenant_id, "art": art, "bez": bez, "system": system_, "nummer": _text(nummer, "Nummer", 80,
                                                                                         pflicht=False),
            "aussteller": _text(aussteller, "Aussteller", 200, pflicht=False), "von_datum": gueltig_von,
            "bis_datum": gueltig_bis, "erntejahr": erntejahr, "name": dateiname(wunsch_dateiname, bez),
            "inhalt": inhalt, "groesse": len(inhalt), "sha": sha, "von": _text(akteur, "Akteur", 120)}).scalar_one()
    except IntegrityError as exc:
        raise ValidationFailedError("Die Unterlage liess sich nicht ablegen.") from exc
    return next(z for z in liste(db, tenant_id) if z["id"] == neu)


def zurueckziehen(db: Session, tenant_id: str, unterlage_id: str, akteur: str, grund: str) -> None:
    if db.execute(text(_SQL_ZURUECKZIEHEN), {"id": unterlage_id, "t": tenant_id,
                                             "von": _text(akteur, "Akteur", 120),
                                             "grund": _text(grund, "Grund", 300)}).first() is None:
        raise EntityNotFoundError("Portalunterlage", unterlage_id)


def inhalt_intern(db: Session, tenant_id: str, unterlage_id: str) -> tuple[bytes, str]:
    z = db.execute(text(_SQL_INHALT_MANDANT), {"id": unterlage_id, "t": tenant_id}).first()
    if z is None:
        raise EntityNotFoundError("Portalunterlage", unterlage_id)
    return bytes(z[0]), z[1]


def kunden_unterlage_freigeben(db: Session, tenant_id: str, unterlage_id: str, akteur: str, sichtbar: bool) -> None:
    """Unterlage der Kundenakte im Portal zeigen oder wieder verbergen; wer und wann steht an der Unterlage."""
    if db.execute(text(_SQL_FREIGABE), {"id": unterlage_id, "t": tenant_id, "sichtbar": sichtbar,
                                        "von": _text(akteur, "Akteur", 120)}).first() is None:
        raise EntityNotFoundError("Unterlage", unterlage_id)


# --- Sicht des Portals ------------------------------------------------------------------------------------------


def portal_dokumente(db: Session, tenant_id: str, customer_id: str) -> list[dict[str, Any]]:
    """Merkblaetter und Rundschreiben des Mandanten, dazu die fuer dieses Konto freigegebenen Kundenunterlagen."""
    zeilen = [{"id": f"m:{z['id']}", "name": z["bezeichnung"], "kategorie": z["art_anzeige"],
               "datum": z["angelegt_am"].date().isoformat(), "groesse": z["groesse"], "typ": "PDF",
               "erntejahr": z["erntejahr"], "herkunft": "Alle Kunden"}
              for z in liste(db, tenant_id) if z["art"] != "zertifikat"]
    zeilen += [{"id": f"k:{z['id']}", "name": z["bezeichnung"], "kategorie": _KUNDEN_ARTEN.get(z["art"], z["art"]),
                "datum": z["portal_freigabe_am"].date().isoformat(), "groesse": z["groesse"], "typ": "PDF",
                "erntejahr": None, "herkunft": "Ihr Konto"}
               for z in db.execute(text(_SQL_KUNDE_LISTE), {"t": tenant_id, "kunde": customer_id}).mappings()]
    return zeilen


def portal_zertifikate(db: Session, tenant_id: str) -> list[dict[str, Any]]:
    """Zertifikate des Mandanten mit Stand; abgelaufene bleiben sichtbar (der Kunde sieht, dass sie abgelaufen sind)."""
    return [{"id": f"m:{z['id']}", "art": z["system"], "bezeichnung": z["bezeichnung"], "nummer": z["nummer"],
             "aussteller": z["aussteller"],
             "gueltigVon": z["gueltig_von"].isoformat() if z["gueltig_von"] else None,
             "gueltigBis": z["gueltig_bis"].isoformat() if z["gueltig_bis"] else None,
             "status": z["stand_anzeige"]}
            for z in liste(db, tenant_id) if z["art"] == "zertifikat"]


def portal_inhalt(db: Session, tenant_id: str, customer_id: str, kennung: str) -> tuple[bytes, str]:
    """Download aus dem Portal - dieselbe Grenze wie die Listen: Mandantenunterlage nicht zurueckgezogen, oder
    Kundenunterlage dieses Kontos, freigegeben und nicht entfernt."""
    quelle, _, unterlage_id = (kennung or "").partition(":")
    if quelle == "m" and unterlage_id:
        z = db.execute(text(_SQL_INHALT_MANDANT), {"id": unterlage_id, "t": tenant_id}).first()
    elif quelle == "k" and unterlage_id:
        z = db.execute(text(_SQL_INHALT_KUNDE), {"id": unterlage_id, "t": tenant_id, "kunde": customer_id}).first()
    else:
        z = None
    if z is None:
        raise EntityNotFoundError("Unterlage", kennung)
    return bytes(z[0]), z[1]
