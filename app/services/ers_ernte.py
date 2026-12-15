"""ERS ueber Docflow aus der Ernteannahme (Nutzerentscheidung 10.12.2026, Plan z2-referenzanalyse-we-re.md Abschnitt 10).

Bis 10.12.2026 saldierte die Gutschrift Ware und Leistungen (Warenwert - Lagergeld - Fracht - Wiegegebuehr - Trocknung)
und versteuerte den Saldo mit dem Satz der Ware. Leistungen an den Landwirt sind aber eigene Leistungen mit eigener
Umsatzsteuer. Jetzt gilt nach dem Abrechnungsmodell A-D (app/core/abrechnungskategorien.py):

* **Gutschrift** (§ 14 Abs. 2 Satz 2 UStG, Docflow-``purchase_invoice``): eine Warenposition mit der Abrechnungsmenge B
  (Nettogewicht in dt) zum Preis je t des Nachweises; Netto = Warenwert. Die Steuer der Ware bleibt beim Resolver der
  Selbstfakturierung (Regelbesteuerung bzw. § 24).
* **Leistungsrechnung** (Docflow-``sales_invoice``-Entwurf an denselben Partner): je Leistung D eine Position mit dem
  Leistungsartikel aus dem Stamm; dessen Verkaufs-Steuerschluessel bestimmt die Steuer. Niemand waehlt am Vorgang einen
  Schluessel. Freigabe und Buchung laufen wie beim Lagergeld ueber die Belegmaske.

Regelversion und Nachweis-Hash kommen aus der geprueften Berechnung (GoBD: reproduzierbar). Beide Belege entstehen in
der Transaktion der Erntefreigabe - ohne Commit (``_apply_create`` + ``flush``).
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import date, datetime, time, timezone
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, ValidationFailedError

QUELLE_LEISTUNG = "ernte_leistung"

#: Leistungsartikel je Abrechnungsposition der Ernteannahme (Bezeichnungsanfang -> Artikelnummer im Stamm). Der Mandant
#: pflegt diese Artikel mit ``steuerschluessel_verkauf``; fehlt einer, bricht die Freigabe mit einem Klaerfall ab.
# Leistung der Berechnung -> Standardrolle des Leistungsartikels (app/services/standardartikel.py). Gefunden wird der
# Artikel ueber die Rolle; Nummer und Bezeichnung darf der Mandant aendern.
LEISTUNGSROLLEN: dict[str, str] = {
    "Trocknungskosten": "trocknung",
    "Lagergeld": "lagergeld",
    "Frachtkosten": "fracht",
    "Wiegegebühren": "verwiegung",
}

_CENT = Decimal("0.01")
_KG = Decimal("0.001")


@dataclass(frozen=True)
class Leistung:
    position_number: int
    bezeichnung: str
    betrag: Decimal
    behandlung: str
    artikel_nr: str
    steuerschluessel: str


@dataclass(frozen=True)
class ErsGrundlage:
    tonnen: Decimal
    nettogewicht_kg: Decimal
    preis_je_t: Decimal
    warenwert: Decimal
    regelversion: str
    nachweis_hash: str
    leistungen: tuple[Leistung, ...] = field(default_factory=tuple)

    @property
    def menge_dt(self) -> Decimal:
        # Tonnen sind im Rechner auf das kg gerundet; x 10 ist exakt -> der Docflow-Betrag trifft den Warenwert.
        return self.tonnen * 10


def _geld(wert: Any) -> Decimal:
    from decimal import ROUND_HALF_UP

    return Decimal(str(wert)).quantize(_CENT, rounding=ROUND_HALF_UP)


def nachweis_aus_rechenweg(trace: dict[str, Any], ergebnis: dict[str, Any]) -> str:
    """Hash ueber Rechenweg und Ergebnis, wenn kein freigegebener Nachweis uebergeben wird (gleiche Eingaben -> gleich)."""
    inhalt = json.dumps({"trace": trace, "result": ergebnis}, sort_keys=True, default=str, separators=(",", ":"))
    return hashlib.sha256(inhalt.encode()).hexdigest()


def _leistungsartikel(db: Session, tenant_id: str, rollen: list[str]) -> dict[str, tuple[str, str]]:
    """Rolle -> (Artikelnummer, Verkaufs-Steuerschluessel) der lebenden Standardartikel des Mandanten."""
    if not rollen:
        return {}
    zeilen = db.execute(text(
        "SELECT standardrolle, article_number, steuerschluessel_verkauf FROM domain_inventory.articles "
        "WHERE tenant_id = :t AND standardrolle = ANY(:r) AND deleted_at IS NULL AND COALESCE(is_active, true)"),
        {"t": tenant_id, "r": rollen}).all()
    return {str(rolle): (str(nr), str(code or "").strip()) for rolle, nr, code in zeilen}


def ermittle_grundlage(db: Session, tenant_id: str, *, positionen: list[Any], trace: dict[str, Any],
                       gutschrift_netto: Decimal, regelversion: str, nachweis_hash: str) -> ErsGrundlage:
    """Aus den gespeicherten Positionen (Kategorie je Position) und dem Rechenweg. Prueft, bevor etwas geschrieben wird."""
    from modules.agrar.services.harvest_calculator import round_money, round_qty

    netto_pos = next((p for p in positionen if p.position_number == 65), None)
    if netto_pos is None or netto_pos.quantity_kg is None or Decimal(str(netto_pos.quantity_kg)) <= 0:
        raise ValidationFailedError("Gutschrift braucht das Nettogewicht (Abrechnungsmenge B) der Berechnung.")
    preis = (trace.get("inputs") or {}).get("unit_price_eur_per_ton")
    if preis is None:
        raise ValidationFailedError("Gutschrift braucht den Preis je t der Berechnung - Kontrakt- oder Tagespreis fehlt.")
    kg = Decimal(str(netto_pos.quantity_kg))
    tonnen = round_qty(kg / Decimal("1000"))
    preis_t = Decimal(str(preis))
    warenwert = round_money(tonnen * preis_t)

    d_pos = [p for p in positionen if p.kategorie == "D" and p.amount_eur]
    rollen = []
    for p in d_pos:
        rolle = next((r for k, r in LEISTUNGSROLLEN.items() if str(p.description).startswith(k)), None)
        if rolle is None:
            raise ValidationFailedError(f"Fuer die Leistung '{p.description}' ist kein Leistungsartikel festgelegt.")
        rollen.append(rolle)
    stamm = _leistungsartikel(db, tenant_id, rollen)
    leistungen = []
    for p, rolle in zip(d_pos, rollen):
        if rolle not in stamm:
            raise ValidationFailedError(f"Leistungsartikel '{rolle}' fehlt im Artikelstamm - fuer '{p.description}' "
                                        f"den Standardartikel uebernehmen oder zuordnen (Einrichtung, Standardrollen).")
        artikel, code = stamm[rolle]
        if not code:
            raise ValidationFailedError(f"Leistungsartikel {artikel} hat keinen Verkaufs-Steuerschluessel.")
        leistungen.append(Leistung(position_number=int(p.position_number), bezeichnung=str(p.description),
                                   betrag=_geld(p.amount_eur), behandlung=str(p.behandlung or "dienstleistung"),
                                   artikel_nr=artikel, steuerschluessel=code))

    # Warenwert = bisheriger Saldo + Leistungen (Rechner: Saldo = Warenwert - Leistungen, alles centgerundet).
    if warenwert != _geld(gutschrift_netto) + sum((l.betrag for l in leistungen), Decimal(0)):
        raise ConflictError("Warenwert, Leistungen und Gutschriftsbetrag der Berechnung passen nicht zusammen - "
                            "Berechnung erneut ausfuehren.")
    return ErsGrundlage(tonnen=tonnen, nettogewicht_kg=kg, preis_je_t=preis_t, warenwert=warenwert,
                        regelversion=regelversion, nachweis_hash=nachweis_hash, leistungen=tuple(leistungen))


def warenposition(grundlage: ErsGrundlage, *, artikel_nr: str, bezeichnung: str) -> dict[str, Any]:
    """Warenposition der Gutschrift: Menge B in dt, Preis je t (Preisbezug 10 dt), Nachweis in den Metadaten."""
    return {
        "article_number": artikel_nr, "description": bezeichnung[:500], "quantity": float(grundlage.menge_dt),
        "unit": "dt", "unit_price": float(grundlage.preis_je_t), "price_unit_quantity": 10,
        "metadata": {"kategorie": "B", "behandlung": "menge",
                     "qualitaet": {"abrechnungsmenge": str(grundlage.menge_dt), "nettogewicht_kg": str(grundlage.nettogewicht_kg),
                                   "ausgangspreis": str(grundlage.preis_je_t), "preis_je": "t", "c": [], "c_summe": "0",
                                   "soll_netto": str(grundlage.warenwert), "rundung": "0",
                                   "regelversion": grundlage.regelversion, "nachweis_hash": grundlage.nachweis_hash,
                                   "behandlung": "anschaffungspreiskorrektur"}},
    }


def schreibe_positionsmetadaten(db: Session, tenant_id: str, doc_id: str, metadaten: dict[str, Any]) -> None:
    """Kategorie und Nachweis an die (einzige) Warenposition eines frisch angelegten Entwurfs."""
    db.execute(text(
        "UPDATE domain_docflow.document_items SET metadata = COALESCE(metadata, '{}'::jsonb) || CAST(:m AS jsonb) "
        "WHERE tenant_id = :t AND header_id = :d"),
        {"m": json.dumps(metadaten), "t": tenant_id, "d": doc_id})


def lege_leistungsrechnung_an(db: Session, tenant_id: str, *, partner_id: str, grundlage: ErsGrundlage,
                              acceptance_id: str, acceptance_number: str, akteur: str,
                              belegdatum: Optional[date] = None) -> Optional[str]:
    """Leistungen D an den Landwirt als ``sales_invoice``-Entwurf; ohne Leistungen kein Beleg. Ohne Commit."""
    from app.api.v1.schemas.docflow_schemas import DocflowCreateRequest, DocflowLineInput
    from app.services.beleg_anlage import _belegtag
    from app.services.docflow_create_command import _apply_create
    from app.services.docflow_service import DocflowService

    if not grundlage.leistungen:
        return None
    referenz = f"HA:{acceptance_id}"
    vorhanden = db.execute(text(
        "SELECT id FROM domain_docflow.document_headers WHERE tenant_id = :t AND doc_type = 'sales_invoice' "
        "AND source_system = :q AND source_ref = :r AND deleted_at IS NULL LIMIT 1"),
        {"t": tenant_id, "q": QUELLE_LEISTUNG, "r": referenz}).scalar()
    if vorhanden:
        raise ConflictError("Leistungsrechnung fuer diese Annahme existiert bereits.")
    anhang = hashlib.sha256(f"{QUELLE_LEISTUNG}:{tenant_id}:{referenz}".encode()).hexdigest()[:6]
    datum = (datetime.combine(belegdatum, time(), tzinfo=timezone.utc)
             if isinstance(belegdatum, date) and not isinstance(belegdatum, datetime) else belegdatum or _belegtag())
    anfrage = DocflowCreateRequest(
        doc_type="sales_invoice", doc_number=f"EL-{acceptance_number}"[:72] + f"-{anhang}", status="draft",
        source_system=QUELLE_LEISTUNG, source_ref=referenz[:80], currency="EUR", document_date=datum,
        idempotency_key=None, customer_id=partner_id,
        items=[DocflowLineInput(article_number=l.artikel_nr,
                                description=f"{l.bezeichnung} lt. Ernteannahme {acceptance_number}"[:500],
                                quantity=1, unit_price=float(l.betrag), tax_code=l.steuerschluessel)
               for l in grundlage.leistungen],
    )
    doc_id = str(_apply_create(DocflowService(db, tenant_id, akteur or QUELLE_LEISTUNG), anfrage, None))
    db.flush()
    for nr, leistung in enumerate(grundlage.leistungen, start=1):
        db.execute(text(
            "UPDATE domain_docflow.document_items SET metadata = COALESCE(metadata, '{}'::jsonb) || CAST(:m AS jsonb) "
            "WHERE tenant_id = :t AND header_id = :d AND line_number = :n"),
            {"m": json.dumps({"kategorie": "D", "behandlung": leistung.behandlung,
                              "ernte_position": leistung.position_number, "regelversion": grundlage.regelversion,
                              "nachweis_hash": grundlage.nachweis_hash}),
             "t": tenant_id, "d": doc_id, "n": nr})
    return doc_id
