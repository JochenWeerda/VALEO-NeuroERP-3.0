"""Streckengeschaeft als Akte ueber Einkaufs- und Verkaufsseite (M4 KS-14/KS-17, 26.12.2026).

Die Strecke ist die Docflow-Kette ab dem Verkaufsauftrag mit Streckenbestellung (``order_to_drop_ship``, Z2d). Die
Akte ``domain_logistics.streckengeschaefte`` gibt ihr

* **eine Nummer** ``STR-JJJJ-NNNN`` je Mandant, die ueber Auftrag, Streckenbestellung, Wareneingang (Liefernachweis),
  Kundenlieferschein und beide Rechnungen gilt - jeder Beleg der Kette findet seine Strecke (``zu_beleg``);
* **die Angaben nur der Strecke**: Belade- und Entladestelle, Spedition (Lieferant des Mandanten), Tour und Fracht Soll.

Die Margenueberwachung (KS-17) rechnet nicht selbst: EK, VK und Deckungsbeitrag je Position kommen aus
``app/finance/rohertrag_vorgang.py`` (erwartet / vorlaeufig / endgueltig). Dazu hier Rest-Menge und Rest-Wert der
Verkaufsseite, Fracht Soll (Akte) gegen Fracht Ist (Spediteur-Belege der Tour, LO-10) und die Warnung bei negativem
Deckungsbeitrag nach Fracht.
"""
from __future__ import annotations

import uuid
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.exceptions import EntityNotFoundError, ValidationFailedError

CENT = Decimal("0.01")
NULL = Decimal("0.00")

#: Belegarten der Kette, in der Reihenfolge der Akte
BELEGARTEN = ("sales_order", "purchase_order", "goods_receipt", "sales_delivery", "sales_invoice", "purchase_invoice")

_AKTE = """
    SELECT s.id, s.nummer, s.auftrag_id, s.beladestelle, s.entladestelle, s.spedition, s.tour_id, s.fracht_soll_eur,
           s.bemerkung, s.created_at, s.updated_at, a.doc_number AS auftrag_nr, a.document_date::date AS auftrag_datum,
           a.customer_id AS kunde, a.status AS auftrag_status
    FROM domain_logistics.streckengeschaefte s
    JOIN domain_docflow.document_headers a ON a.tenant_id = s.tenant_id AND a.id = s.auftrag_id
    WHERE s.tenant_id = :t"""
_AKTE_ZUR_ID = _AKTE + " AND s.id = :id"
_AKTE_LISTE = _AKTE + " ORDER BY s.nummer DESC"

#: Alle Belege, die ueber Umwandlungen mit dem Auftrag verbunden sind (in beide Richtungen, nur im Mandanten)
_KETTE = """
    WITH RECURSIVE kette(id) AS (
        SELECT CAST(:start AS varchar)
        UNION
        SELECT CASE WHEN l.from_header_id = k.id THEN l.to_header_id ELSE l.from_header_id END
        FROM domain_docflow.document_header_links l JOIN kette k
             ON l.tenant_id = :t AND (l.from_header_id = k.id OR l.to_header_id = k.id)
    )
    SELECT h.id, h.doc_type, h.doc_number, h.status, h.document_date::date AS datum, h.total_net
    FROM kette k JOIN domain_docflow.document_headers h ON h.tenant_id = :t AND h.id = k.id
    WHERE h.deleted_at IS NULL"""

_ZU_BELEG = ("SELECT s.id, s.nummer, s.auftrag_id FROM (" + _KETTE + ") k "
             "JOIN domain_logistics.streckengeschaefte s ON s.tenant_id = :t AND s.auftrag_id = k.id ORDER BY s.nummer")

#: Fracht Ist: Spediteur-Rechnungen und -Gutschriften der Tour (Einzelbeleg oder Anteil eines Sammelbelegs, LO-10)
_FRACHT_IST = """
    SELECT coalesce((SELECT sum(c.net_amount_eur) FROM domain_logistics.carrier_invoices c
                     WHERE c.tenant_id = :t AND c.tour_id = :tour AND c.status NOT IN ('storniert', 'cancelled')), 0)
         + coalesce((SELECT sum(ct.net_amount_eur) FROM domain_logistics.carrier_invoice_tours ct
                     JOIN domain_logistics.carrier_invoices c ON c.id = ct.invoice_id AND c.tenant_id = ct.tenant_id
                     WHERE ct.tenant_id = :t AND ct.tour_id = :tour AND c.tour_id IS NULL
                       AND c.status NOT IN ('storniert', 'cancelled')), 0)"""


def _d(wert: Any) -> Decimal:
    return Decimal(str(wert if wert is not None else 0)).quantize(CENT, ROUND_HALF_UP)


def zum_auftrag(db: Session, tenant_id: str, auftrag_id: str, wer: Optional[str]) -> dict[str, Any]:
    """Die Akte des Verkaufsauftrags - beim ersten Streckenbezug angelegt, sonst die vorhandene. Kein Commit: laeuft
    in der Transaktion der Umwandlung, die die Streckenbestellung erzeugt."""
    vorhanden = db.execute(text("SELECT id, nummer FROM domain_logistics.streckengeschaefte "
                                "WHERE tenant_id = :t AND auftrag_id = :a"), {"t": tenant_id, "a": auftrag_id}).first()
    if vorhanden:
        return {"id": vorhanden.id, "nummer": vorhanden.nummer, "neu": False}
    # Nummernkreis je Mandant und Jahr: die Sperre gilt bis zum Ende der Transaktion, zwei Strecken bekommen nie
    # dieselbe Nummer (die Eindeutigkeit sichert zusaetzlich uq_streckengeschaefte_nummer).
    db.execute(text("SELECT pg_advisory_xact_lock(hashtext('streckengeschaeft:' || :t))"), {"t": tenant_id})
    jahr = db.execute(text("SELECT to_char(document_date, 'YYYY') FROM domain_docflow.document_headers "
                           "WHERE tenant_id = :t AND id = :a"), {"t": tenant_id, "a": auftrag_id}).scalar()
    if jahr is None:
        raise EntityNotFoundError("Verkaufsauftrag", auftrag_id)
    letzte = db.execute(text(
        "SELECT max(CAST(split_part(nummer, '-', 3) AS integer)) FROM domain_logistics.streckengeschaefte "
        "WHERE tenant_id = :t AND nummer LIKE :praefix"), {"t": tenant_id, "praefix": f"STR-{jahr}-%"}).scalar()
    nummer = f"STR-{jahr}-{(letzte or 0) + 1:04d}"
    akte_id = str(uuid.uuid4())
    db.execute(text(
        "INSERT INTO domain_logistics.streckengeschaefte (id, tenant_id, nummer, auftrag_id, created_by, updated_by) "
        "VALUES (:id, :t, :n, :a, :w, :w)"), {"id": akte_id, "t": tenant_id, "n": nummer, "a": auftrag_id, "w": wer})
    return {"id": akte_id, "nummer": nummer, "neu": True}


def festlegen(db: Session, tenant_id: str, akte_id: str, angaben: dict[str, Any], wer: Optional[str]) -> dict[str, Any]:
    """Belade-/Entladestelle, Spedition, Tour, Fracht Soll und Bemerkung setzen (nur uebergebene Felder)."""
    erlaubt = ("beladestelle", "entladestelle", "spedition", "tour_id", "fracht_soll_eur", "bemerkung")
    werte = {k: v for k, v in angaben.items() if k in erlaubt}
    if not werte:
        raise ValidationFailedError("Keine Angabe zum Festlegen.")
    if not db.execute(text("SELECT 1 FROM domain_logistics.streckengeschaefte WHERE tenant_id = :t AND id = :id"),
                      {"t": tenant_id, "id": akte_id}).first():
        raise EntityNotFoundError("Streckengeschaeft", akte_id)
    for feld in ("beladestelle", "entladestelle", "spedition", "tour_id", "bemerkung"):
        if feld in werte:
            werte[feld] = (str(werte[feld]).strip() or None) if werte[feld] is not None else None
    if werte.get("spedition") and not db.execute(text(
            "SELECT 1 FROM domain_einkauf.lieferanten WHERE tenant_id = :t "
            "AND (id::text = :s OR lieferantennummer = :s)"), {"t": tenant_id, "s": werte["spedition"]}).first():
        raise ValidationFailedError("Spedition ist kein Lieferant des Mandanten.")
    if werte.get("tour_id") and not db.execute(text(
            "SELECT 1 FROM domain_logistics.tours WHERE tenant_id = :t AND id = :id"),
            {"t": tenant_id, "id": werte["tour_id"]}).first():
        raise ValidationFailedError("Tour gehoert nicht zum Mandanten.")
    if "fracht_soll_eur" in werte and werte["fracht_soll_eur"] is not None:
        werte["fracht_soll_eur"] = _d(werte["fracht_soll_eur"])
        if werte["fracht_soll_eur"] < 0:
            raise ValidationFailedError("Fracht Soll darf nicht negativ sein.")
    # Feste Anweisung je Feld (keine zusammengesetzte Spaltenliste): nur die uebergebenen Felder aendern sich.
    db.execute(text("""
        UPDATE domain_logistics.streckengeschaefte SET
            beladestelle = CASE WHEN :mit_beladestelle THEN :beladestelle ELSE beladestelle END,
            entladestelle = CASE WHEN :mit_entladestelle THEN :entladestelle ELSE entladestelle END,
            spedition = CASE WHEN :mit_spedition THEN :spedition ELSE spedition END,
            tour_id = CASE WHEN :mit_tour_id THEN :tour_id ELSE tour_id END,
            fracht_soll_eur = CASE WHEN :mit_fracht_soll_eur THEN CAST(:fracht_soll_eur AS numeric) ELSE fracht_soll_eur END,
            bemerkung = CASE WHEN :mit_bemerkung THEN :bemerkung ELSE bemerkung END,
            updated_at = now(), updated_by = :wer
        WHERE tenant_id = :t AND id = :id
    """), {"t": tenant_id, "id": akte_id, "wer": wer,
           **{f"mit_{f}": f in werte for f in erlaubt}, **{f: werte.get(f) for f in erlaubt}})
    db.commit()
    return akte(db, tenant_id, akte_id)


def belege(db: Session, tenant_id: str, auftrag_id: str) -> list[dict[str, Any]]:
    """Die Belege der Strecke in Kettenreihenfolge."""
    zeilen = [dict(z) for z in db.execute(text(_KETTE), {"t": tenant_id, "start": auftrag_id}).mappings()]
    rang = {art: i for i, art in enumerate(BELEGARTEN)}
    return sorted(zeilen, key=lambda z: (rang.get(z["doc_type"], len(rang)), str(z["datum"]), z["doc_number"] or ""))


def zu_beleg(db: Session, tenant_id: str, beleg_id: str) -> list[dict[str, Any]]:
    """Die Strecke(n) eines Belegs der Kette - Sammelrechnungen koennen mehrere Strecken tragen."""
    return [dict(z) for z in db.execute(text(_ZU_BELEG), {"t": tenant_id, "start": beleg_id}).mappings()]


def _kennzahlen(kopf: dict[str, Any], positionen: list[dict[str, Any]], fracht_ist: Decimal) -> dict[str, Any]:
    vk = sum((p["vk_fakturiert"] if p["stand"] == "endgueltig" else p["vk_auftrag"] for p in positionen), NULL)
    ek = sum((p["ek_fakturiert"] if p["stand"] == "endgueltig" else p["ek_bestellung"] for p in positionen), NULL)
    deckungsbeitrag = sum((p["aktuell"] for p in positionen), NULL)
    rest_menge = sum((max(p["menge"] - p["geliefert"], Decimal(0)) for p in positionen), Decimal(0))
    rest_wert = sum((_d(p["vk_auftrag"] * max(p["menge"] - p["geliefert"], Decimal(0)) / p["menge"])
                     for p in positionen if p["menge"]), NULL)
    fracht_soll = _d(kopf["fracht_soll_eur"]) if kopf["fracht_soll_eur"] is not None else None
    fracht = fracht_ist if fracht_ist > 0 else (fracht_soll or NULL)
    nach_fracht = deckungsbeitrag - fracht
    stand = ("endgueltig" if positionen and all(p["stand"] == "endgueltig" for p in positionen)
             else "vorlaeufig" if any(p["stand"] != "erwartet" for p in positionen) else "erwartet")
    warnungen = []
    if nach_fracht < 0:
        warnungen.append(f"Negativer Deckungsbeitrag nach Fracht: {nach_fracht} EUR")
    if fracht_soll is not None and fracht_ist > fracht_soll:
        warnungen.append(f"Fracht Ist {fracht_ist} EUR ueber Soll {fracht_soll} EUR")
    if any(int(p["klaerungen"] or 0) for p in positionen):
        warnungen.append("Lieferung mit offener Klaerung (Bewertung oder Kontierung fehlt)")
    return {"vk_betrag": vk, "ek_betrag": ek, "deckungsbeitrag": deckungsbeitrag, "fracht_soll_eur": fracht_soll,
            "fracht_ist_eur": fracht_ist, "deckungsbeitrag_nach_fracht": nach_fracht, "rest_menge": rest_menge,
            "rest_wert": rest_wert, "stand": stand, "warnungen": warnungen, "negativ": nach_fracht < 0}


def _fracht_ist(db: Session, tenant_id: str, tour_id: Optional[str]) -> Decimal:
    if not tour_id:
        return NULL
    return _d(db.execute(text(_FRACHT_IST), {"t": tenant_id, "tour": tour_id}).scalar())


def _positionen_je_auftrag(db: Session, tenant_id: str) -> dict[str, list[dict[str, Any]]]:
    from app.finance.rohertrag_vorgang import positionen

    je_auftrag: dict[str, list[dict[str, Any]]] = {}
    for p in positionen(db, tenant_id):
        je_auftrag.setdefault(str(p["auftrag_id"]), []).append(p)
    return je_auftrag


def akte(db: Session, tenant_id: str, akte_id: str) -> dict[str, Any]:
    """Kopf, Belege der Kette, Positionen mit EK/VK/Deckungsbeitrag und Kennzahlen."""
    kopf = db.execute(text(_AKTE_ZUR_ID), {"t": tenant_id, "id": akte_id}).mappings().first()
    if not kopf:
        raise EntityNotFoundError("Streckengeschaeft", akte_id)
    kopf = dict(kopf)
    positionen = _positionen_je_auftrag(db, tenant_id).get(str(kopf["auftrag_id"]), [])
    return {**kopf, **_kennzahlen(kopf, positionen, _fracht_ist(db, tenant_id, kopf["tour_id"])),
            "belege": belege(db, tenant_id, kopf["auftrag_id"]),
            "positionen": [{k: p[k] for k in ("position_id", "artikel", "kontrakt", "menge", "geliefert", "vk_auftrag",
                                              "ek_bestellung", "vk_fakturiert", "ek_fakturiert", "erwartet",
                                              "vorlaeufig", "endgueltig", "aktuell", "stand", "lieferant")}
                           for p in positionen]}


def liste(db: Session, tenant_id: str, *, stand: Optional[str] = None, suche: Optional[str] = None,
          nur_negativ: bool = False) -> list[dict[str, Any]]:
    """Die Streckengeschaefte mit Kennzahlen. ``stand=offen`` sind die noch nicht endgueltig abgerechneten (die
    vorlaeufigen Streckengeschaefte); ``suche`` findet die Strecke zu einer Strecken- oder Belegnummer."""
    if stand not in (None, "", "offen", "erwartet", "vorlaeufig", "endgueltig"):
        raise ValidationFailedError("Stand muss offen, erwartet, vorlaeufig oder endgueltig sein.")
    je_auftrag = _positionen_je_auftrag(db, tenant_id)
    treffer: Optional[set[str]] = None
    begriff = (suche or "").strip()
    if begriff:
        ids = db.execute(text("SELECT id FROM domain_docflow.document_headers WHERE tenant_id = :t "
                              "AND doc_number = :n AND deleted_at IS NULL"), {"t": tenant_id, "n": begriff}).scalars()
        treffer = {str(s["id"]) for i in ids for s in zu_beleg(db, tenant_id, str(i))}
    ergebnis = []
    for kopf in db.execute(text(_AKTE_LISTE), {"t": tenant_id}).mappings():
        kopf = dict(kopf)
        if treffer is not None and kopf["id"] not in treffer and begriff.upper() not in kopf["nummer"]:
            continue
        positionen = je_auftrag.get(str(kopf["auftrag_id"]), [])
        zeile = {**kopf, **_kennzahlen(kopf, positionen, _fracht_ist(db, tenant_id, kopf["tour_id"])),
                 "lieferant": next((p["lieferant"] for p in positionen if p.get("lieferant")), None)}
        if stand == "offen" and zeile["stand"] == "endgueltig":
            continue
        if stand not in (None, "", "offen") and zeile["stand"] != stand:
            continue
        if nur_negativ and not zeile["negativ"]:
            continue
        ergebnis.append(zeile)
    return ergebnis
