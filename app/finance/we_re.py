"""WE/RE - bestaetigte Streckenlieferung ohne Rechnung (Z2d, Nutzerentscheidung 08.12.2026).

Leitmodell Tryton ``account_stock_continental`` (Bewegung Lieferant -> Kunde), unabhaengig implementiert: Die
bestaetigte Lieferung bucht **Wareneinsatz an WE/RE** - netto, ohne Vorsteuer (die entsteht erst mit der Rechnung,
§ 15 Abs. 1 Nr. 1 UStG) und ohne eigenen Bestand. Die Eingangsrechnung verrechnet die Position (Z2d-2).

Bewertung je Position nach der Hierarchie der Nutzervorgabe: verbindlicher Kontraktpreis -> Bestellpreis ->
Preisformel -> vorlaeufiger Abrechnungspreis -> (begruendete Schaetzung, nur ausdruecklich erfasst) -> Klaerung.
Gerechnet wird mit der **bestaetigten** Liefermenge. Nie eine erfundene oder Nullbewertung: ohne belastbaren Preis
oder ohne freigegebene Kontierung bleibt die Position als Klaerung sichtbar und ungebucht.

Konten kommen aus der freigegebenen, datierten Mandanten-Kontierung (``agrar_kontierung``, Belegart
``streckenlieferung``, Rollen ``wareneinsatz`` und ``we_re``) - keine Kontonummer im Code.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.exceptions import ValidationFailedError

REGELVERSION = "WERE-2026.12"
BELEGART = "streckenlieferung"
FESTPREIS_MODELLE = frozenset({"", "fixed", "fix", "fest"})
CENT = Decimal("0.01")


@dataclass(frozen=True)
class Bewertung:
    preis: Optional[Decimal]
    quelle: str
    herkunft: str

    def betrag(self, menge: Decimal, preiseinheit: Decimal) -> Optional[Decimal]:
        if self.preis is None:
            return None
        return (menge * self.preis / (preiseinheit or Decimal(1))).quantize(CENT, rounding=ROUND_HALF_UP)


def _dec(wert: Any) -> Decimal:
    return Decimal(str(wert if wert is not None else 0))


def bestellung_der_lieferung(db: Session, tenant_id: str, lieferung_id: str) -> Optional[dict[str, Any]]:
    zeile = db.execute(text("""
        SELECT h.id, h.doc_number, h.bausteine FROM domain_docflow.document_links l
        JOIN domain_docflow.document_headers h ON h.tenant_id = l.tenant_id AND h.id = l.from_header_id
        WHERE l.tenant_id = :t AND l.to_header_id = :id AND h.doc_type = 'purchase_order' AND h.deleted_at IS NULL
        LIMIT 1
    """), {"t": tenant_id, "id": lieferung_id}).mappings().first()
    return dict(zeile) if zeile else None


def ist_direktlieferung(bestellung: Optional[dict[str, Any]]) -> bool:
    bausteine = (bestellung or {}).get("bausteine") or {}
    return ((bausteine.get("bestellfall") or {}).get("bestellfall")) == "direktlieferung"


def _umrechnen(preis: Decimal, preis_einheit: str, ziel_einheit: str) -> Optional[Decimal]:
    """Preis je ``preis_einheit`` in Preis je ``ziel_einheit`` (nur Masse/Volumen, app/core/agrar_units)."""
    from app.core.agrar_units import globaler_faktor

    if (preis_einheit or ziel_einheit) == (ziel_einheit or preis_einheit):
        return preis
    faktor = globaler_faktor(ziel_einheit or "", preis_einheit or "")
    return None if faktor is None else preis * faktor


def _kontraktpreis(db: Session, tenant_id: str, kontrakt_id: str, artikel_nr: Optional[str]) -> Optional[Decimal]:
    """Preis der Kontraktzeile **dieses** Artikels (Artikelnummer oder Artikel-ID); bei einzeiligem Kontrakt dessen
    Zeile. Kein Rueckfall auf eine fremde Zeile - sonst bewertete ein anderer Artikel die Lieferung."""
    zeilen = db.execute(text("""
        SELECT l.unit_price, l.article_id IN (:a, (SELECT id::text FROM domain_inventory.articles
                                                  WHERE tenant_id = :t AND article_number = :a)) AS passt
        FROM domain_ops.kon_contract_line l WHERE l.tenant_id = :t AND l.contract_id = :k
    """), {"t": tenant_id, "k": kontrakt_id, "a": artikel_nr or ""}).mappings().all()
    passend = [z for z in zeilen if z["passt"]]
    if len(passend) == 1:
        return passend[0]["unit_price"]
    return zeilen[0]["unit_price"] if len(zeilen) == 1 and not passend else None


def bewerten(db: Session, tenant_id: str, position: dict[str, Any]) -> Bewertung:
    einheit = position.get("unit") or ""
    hinweise: list[str] = []
    nummer = (position.get("contract_ref") or "").strip()
    if nummer:
        kontrakt = db.execute(text(
            "SELECT contract_id, unit, pricing_model FROM domain_ops.kon_contract WHERE tenant_id = :t "
            "AND contract_no = :nr"), {"t": tenant_id, "nr": nummer}).mappings().first()
        if kontrakt and (kontrakt["pricing_model"] or "").strip().lower() in FESTPREIS_MODELLE:
            linie = _kontraktpreis(db, tenant_id, str(kontrakt["contract_id"]), position.get("article_number"))
            if linie is not None and _dec(linie) > 0:
                preis = _umrechnen(_dec(linie), kontrakt["unit"] or einheit, einheit)
                if preis is not None:
                    return Bewertung(preis, "kontraktpreis", f"Kontrakt {nummer}")
                hinweise.append(f"Kontrakteinheit {kontrakt['unit']} nicht in {einheit} umrechenbar")
        elif kontrakt:
            hinweise.append(f"Kontrakt {nummer}: Preis nach {kontrakt['pricing_model']} noch nicht festgestellt")
    quelle_id = position.get("source_line_id")
    if quelle_id:
        bestellt = db.execute(text(
            "SELECT i.unit_price, i.unit, coalesce(i.price_unit_quantity, 1) AS pe, h.doc_number "
            "FROM domain_docflow.document_items i JOIN domain_docflow.document_headers h "
            "ON h.tenant_id = i.tenant_id AND h.id = i.header_id WHERE i.tenant_id = :t AND i.id = :id"),
            {"t": tenant_id, "id": quelle_id}).mappings().first()
        if bestellt and _dec(bestellt["unit_price"]) > 0:
            preis = _umrechnen(_dec(bestellt["unit_price"]) / _dec(bestellt["pe"] or 1), bestellt["unit"] or einheit,
                               einheit)
            if preis is not None:
                return Bewertung(preis, "bestellpreis", f"Bestellung {bestellt['doc_number']}")
            hinweise.append(f"Bestelleinheit {bestellt['unit']} nicht in {einheit} umrechenbar")
    if _dec(position.get("unit_price")) > 0:
        return Bewertung(_dec(position["unit_price"]) / _dec(position.get("price_unit_quantity") or 1),
                         "vorlaeufiger_abrechnungspreis", "Lieferbeleg")
    hinweise.append("kein Kontrakt-, Bestell- oder vorlaeufiger Abrechnungspreis")
    return Bewertung(None, "keine", "; ".join(hinweise))


def _konten(db: Session, tenant_id: str, artikel_nr: str, am: date) -> tuple[str, str]:
    from app.finance.agrar_kontierung import aufloesen

    gruppe = db.execute(text("SELECT warengruppe FROM domain_inventory.articles WHERE tenant_id = :t "
                             "AND article_number = :nr"), {"t": tenant_id, "nr": artikel_nr}).scalar()
    if not gruppe:
        raise ValidationFailedError(f"Artikel {artikel_nr} ohne Warengruppe - Kontierung nicht bestimmbar.")
    einsatz = aufloesen(db, tenant_id, str(gruppe), BELEGART, "wareneinsatz", am)
    we_re = aufloesen(db, tenant_id, str(gruppe), BELEGART, "we_re", am)
    return str(einsatz["konto"]), str(we_re["konto"])


def lieferung_bestaetigen(db: Session, tenant_id: str, lieferung: dict[str, Any], positionen: list[dict[str, Any]],
                          bestellung: dict[str, Any], liefer_datum: date, wer: str) -> dict[str, Any]:
    """Bestaetigte Streckenlieferung: je Position bewerten, buchen oder als Klaerung festhalten (ohne Commit).

    Idempotent je Lieferposition (UNIQUE); eine schon erfasste Position wird nicht erneut gebucht.
    """
    from app.services.finance_transaction_service import FinanceTransactionService

    erfasst = {r[0] for r in db.execute(text(
        "SELECT lieferung_position_id FROM domain_erp.we_re_positionen WHERE tenant_id = :t AND lieferung_id = :l"),
        {"t": tenant_id, "l": lieferung["id"]})}
    neu: list[dict[str, Any]] = []
    for pos in positionen:
        if str(pos["id"]) in erfasst:
            continue
        menge = _dec(pos.get("quantity"))
        if menge <= 0:
            raise ValidationFailedError(f"Position {pos.get('line_number')}: bestaetigte Liefermenge fehlt.")
        bewertung = bewerten(db, tenant_id, pos)
        betrag = bewertung.betrag(menge, Decimal(1))
        zeile = {"pos": pos, "menge": menge, "bewertung": bewertung, "betrag": betrag, "grund": None,
                 "einsatz": None, "we_re": None, "erledigt": False}
        vorab = bereits_berechnete_menge(db, tenant_id, pos.get("source_line_id"))
        if vorab >= menge:  # Rechnung vor Lieferung: Aufwand ist mit der Rechnung gebucht - kein zweiter Wareneinsatz
            zeile.update(grund=f"Rechnung vor Lieferung: {vorab} {pos.get('unit') or ''} bereits berechnet",
                         erledigt=True)
        elif vorab > 0:
            zeile["grund"] = f"Teilweise vor Lieferung berechnet ({vorab} {pos.get('unit') or ''}) - Abgrenzung klaeren"
        elif betrag is None or betrag <= 0:
            zeile["grund"] = f"Keine belastbare Bewertung: {bewertung.herkunft}"
        else:
            try:
                zeile["einsatz"], zeile["we_re"] = _konten(db, tenant_id, str(pos.get("article_number")), liefer_datum)
            except ValidationFailedError as fehlt:
                zeile["grund"] = f"Kontierung fehlt: {fehlt.detail if hasattr(fehlt, 'detail') else fehlt}"
        neu.append(zeile)

    buchbar = [z for z in neu if z["grund"] is None]
    journal_id = None
    if buchbar:
        fin = FinanceTransactionService(db, tenant_id, commit_on_success=False)
        zeilen: list[dict[str, Any]] = []
        for z in buchbar:
            text_ = f"Strecke {lieferung['doc_number']} Pos. {z['pos'].get('line_number')} {z['pos'].get('article_number')}"
            zeilen.append({"account_id": fin.account_id_for_number(z["einsatz"]), "debit_amount": float(z["betrag"]),
                           "credit_amount": 0, "description": f"Wareneinsatz {text_}"})
            zeilen.append({"account_id": fin.account_id_for_number(z["we_re"]), "debit_amount": 0,
                           "credit_amount": float(z["betrag"]), "description": f"WE/RE {text_}"})
        journal = fin.create(entry_number=f"WERE-{lieferung['doc_number']}"[:20],
                             description=f"Streckenlieferung {lieferung['doc_number']} (Wareneinsatz an WE/RE)",
                             entry_date=liefer_datum, lines=zeilen, reference=str(lieferung["doc_number"]),
                             source="streckenlieferung", document_type="WE_RE", period=liefer_datum.strftime("%Y-%m"))
        fin.post(str(journal.id), wer)
        journal_id = str(journal.id)

    for z in neu:
        pos, b = z["pos"], z["bewertung"]
        db.execute(text("""
            INSERT INTO domain_erp.we_re_positionen
                (tenant_id, lieferung_id, lieferung_position_id, lieferung_nr, bestellung_id, kontrakt_nr,
                 lieferant_id, artikel_nr, liefer_datum, menge, einheit, preis, preisquelle, preisherkunft,
                 regelversion, betrag, status, klaerung_grund, wareneinsatz_konto, we_re_konto, journal_entry_id,
                 erfasst_von)
            VALUES (:t, :l, :p, :lnr, :b, :k, :lief, :art, :tag, :menge, :einheit, :preis, :quelle, :herkunft,
                    :version, :betrag, :status, :grund, :einsatz, :we_re, :journal, :wer)
        """), {"t": tenant_id, "l": lieferung["id"], "p": str(pos["id"]), "lnr": lieferung["doc_number"],
               "b": bestellung.get("id"), "k": pos.get("contract_ref"), "lief": lieferung.get("supplier_id"),
               "art": pos.get("article_number"), "tag": liefer_datum, "menge": z["menge"],
               "einheit": pos.get("unit") or "", "preis": b.preis, "quelle": b.quelle, "herkunft": b.herkunft,
               "version": REGELVERSION, "betrag": z["betrag"] if z["grund"] is None else None,
               "status": "erledigt" if z["erledigt"] else "klaerung" if z["grund"] else "gebucht",
               "grund": z["grund"], "einsatz": z["einsatz"],
               "we_re": z["we_re"], "journal": journal_id if z["grund"] is None else None, "wer": wer})
    return {"journal_entry_id": journal_id, "gebucht": len(buchbar), "klaerung": len(neu) - len(buchbar),
            "schon_erfasst": len(erfasst)}


def offene_positionen(db: Session, tenant_id: str, *, lieferant_id: Optional[str] = None,
                      bis: Optional[date] = None, status: Optional[str] = None) -> list[dict[str, Any]]:
    """Liste ‚geliefert, nicht berechnet': gebuchte, teilverrechnete und ungeklaerte Positionen mit Alter."""
    from app.core.business_time import business_today

    heute = business_today()
    zeilen = db.execute(text("""
        SELECT p.*, coalesce(p.betrag, 0) - p.verrechnet AS offen
        FROM domain_erp.we_re_positionen p
        WHERE p.tenant_id = :t AND p.status IN ('gebucht', 'teilverrechnet', 'klaerung')
          AND (CAST(:lief AS text) IS NULL OR p.lieferant_id = :lief)
          AND (CAST(:bis AS date) IS NULL OR p.liefer_datum <= :bis)
          AND (CAST(:status AS text) IS NULL OR p.status = :status)
        ORDER BY p.liefer_datum, p.lieferung_nr
    """), {"t": tenant_id, "lief": lieferant_id, "bis": bis, "status": status}).mappings().all()
    return [{**dict(z), "alter_tage": (heute - z["liefer_datum"]).days} for z in zeilen]


# ── Verrechnung mit der Eingangsrechnung (Z2d-2) ──────────────────────────────────────────────────────────────────

def _verrechnete_menge(db: Session, tenant_id: str, position_id: str) -> Decimal:
    return _dec(db.execute(text(
        "SELECT coalesce(sum(menge), 0) FROM domain_erp.we_re_verrechnungen WHERE tenant_id = :t "
        "AND position_id = :p AND NOT aufgehoben"), {"t": tenant_id, "p": position_id}).scalar())


def _kandidaten(db: Session, tenant_id: str, quelle_id: Optional[str]) -> list[dict[str, Any]]:
    """WE/RE-Positionen zur Rechnungsposition: direkt (Rechnung aus dem Wareneingang) oder ueber die Bestellposition
    (Rechnung aus der Bestellung, Sammelrechnung ueber mehrere Teillieferungen) - aelteste Lieferung zuerst."""
    if not quelle_id:
        return []
    return [dict(z) for z in db.execute(text("""
        SELECT p.* FROM domain_erp.we_re_positionen p
        WHERE p.tenant_id = :t AND p.status IN ('gebucht', 'teilverrechnet', 'verrechnet', 'klaerung', 'erledigt')
          AND (p.lieferung_position_id = :q OR p.lieferung_position_id IN (
                SELECT i.id FROM domain_docflow.document_items i WHERE i.tenant_id = :t AND i.source_line_id = :q))
        ORDER BY p.liefer_datum, p.erfasst_am
        FOR UPDATE OF p
    """), {"t": tenant_id, "q": quelle_id}).mappings().all()]


def verrechnung_planen(db: Session, tenant_id: str, rechnung_id: str) -> list[dict[str, Any]]:
    """Was die Rechnung aus WE/RE ausgleicht - je Rechnungsposition und Lieferposition Menge und Betrag (ohne Schreiben).

    Menge in der Liefereinheit (agrar_units). Der Betrag ist der WE/RE-Wert der berechneten Menge; die letzte Menge einer
    Position gleicht den Rest auf den Cent aus. Eine Lieferung, die schon vollstaendig berechnet ist, wird nicht erneut
    verrechnet - eine zweite Rechnung darauf ist eine moegliche Doppelrechnung (ConflictError, Rechnung wird nicht gebucht).
    """
    from app.core.agrar_units import globaler_faktor
    from app.core.exceptions import ConflictError

    plan: list[dict[str, Any]] = []
    positionen = db.execute(text(
        "SELECT id, line_number, source_line_id, quantity, unit, tax_code FROM domain_docflow.document_items "
        "WHERE tenant_id = :t AND header_id = :r ORDER BY line_number"), {"t": tenant_id, "r": rechnung_id}).mappings().all()
    for rp in positionen:
        kandidaten = _kandidaten(db, tenant_id, rp["source_line_id"])
        if not kandidaten:
            continue
        offen_menge = _dec(rp["quantity"])
        for k in kandidaten:
            if offen_menge <= 0:
                break
            faktor = Decimal(1) if (rp["unit"] or k["einheit"]) == k["einheit"] else \
                globaler_faktor(rp["unit"] or "", k["einheit"])
            if faktor is None:
                raise ConflictError(f"Rechnungsposition {rp['line_number']}: {rp['unit']} nicht in die Liefereinheit "
                                    f"{k['einheit']} umrechenbar - Verrechnung mit WE/RE klaeren.")
            rest = k["menge"] - _verrechnete_menge(db, tenant_id, k["id"])
            if rest <= 0:
                continue
            menge = min(offen_menge * faktor, rest)
            ungebucht = k["status"] in ("klaerung", "erledigt")
            if ungebucht:
                betrag = Decimal(0)  # nie gebucht: die Rechnung erledigt die Position, nichts aus WE/RE auszugleichen
            elif menge == rest:
                betrag = _dec(k["betrag"]) - _dec(k["verrechnet"])
            else:
                betrag = (menge * _dec(k["preis"])).quantize(CENT, rounding=ROUND_HALF_UP)
            plan.append({"position_id": k["id"], "rechnung_position_id": str(rp["id"]), "line_number": rp["line_number"],
                         "tax_code": rp["tax_code"], "menge": menge, "betrag": betrag, "we_re_konto": k["we_re_konto"],
                         "ganz": menge == rest, "klaerung": ungebucht})
            offen_menge -= menge / faktor
        if offen_menge == _dec(rp["quantity"]):
            raise ConflictError(f"Rechnungsposition {rp['line_number']}: die zugehoerige Streckenlieferung ist bereits "
                                f"vollstaendig berechnet - moegliche Doppelrechnung.")
    return plan


def verrechnung_festhalten(db: Session, tenant_id: str, rechnung_id: str, rechnung_nr: str,
                           plan: list[dict[str, Any]], journal_entry_id: str) -> None:
    for z in plan:
        db.execute(text("""
            INSERT INTO domain_erp.we_re_verrechnungen
                (tenant_id, position_id, rechnung_id, rechnung_position_id, rechnung_nr, menge, betrag, journal_entry_id)
            VALUES (:t, :p, :r, :rp, :nr, :m, :b, :j)
        """), {"t": tenant_id, "p": z["position_id"], "r": rechnung_id, "rp": z["rechnung_position_id"],
               "nr": rechnung_nr, "m": z["menge"], "b": z["betrag"], "j": journal_entry_id})
        if z["klaerung"]:
            db.execute(text("UPDATE domain_erp.we_re_positionen SET status = 'erledigt' WHERE tenant_id = :t "
                            "AND id = :p"), {"t": tenant_id, "p": z["position_id"]})
            continue
        db.execute(text("""
            UPDATE domain_erp.we_re_positionen
            SET verrechnet = verrechnet + :b,
                status = CASE WHEN :ganz THEN 'verrechnet' ELSE 'teilverrechnet' END
            WHERE tenant_id = :t AND id = :p
        """), {"t": tenant_id, "p": z["position_id"], "b": z["betrag"], "ganz": z["ganz"]})


def verrechnung_aufheben(db: Session, tenant_id: str, journal_entry_id: str, storno_journal_id: str) -> int:
    """Storno der Eingangsrechnung: deren Verrechnungen aufheben, die WE/RE-Positionen wieder oeffnen."""
    zeilen = db.execute(text("""
        UPDATE domain_erp.we_re_verrechnungen SET aufgehoben = true, aufgehoben_durch = :s
        WHERE tenant_id = :t AND journal_entry_id = :j AND NOT aufgehoben
        RETURNING position_id, betrag
    """), {"t": tenant_id, "j": journal_entry_id, "s": storno_journal_id}).all()
    for position_id, betrag in zeilen:
        db.execute(text("""
            UPDATE domain_erp.we_re_positionen
            SET verrechnet = verrechnet - :b,
                status = CASE WHEN journal_entry_id IS NULL THEN 'klaerung'
                              WHEN verrechnet - :b = 0 THEN 'gebucht' ELSE 'teilverrechnet' END
            WHERE tenant_id = :t AND id = :p
        """), {"t": tenant_id, "p": position_id, "b": betrag})
    return len(zeilen)


def bereits_berechnete_menge(db: Session, tenant_id: str, bestellposition_id: Optional[str]) -> Decimal:
    """Rechnung vor Lieferung: aus gebuchten Eingangsrechnungen auf diese Bestellposition berechnete Menge, die noch
    keiner Lieferung zugeordnet ist."""
    if not bestellposition_id:
        return Decimal(0)
    berechnet = _dec(db.execute(text("""
        SELECT coalesce(sum(i.quantity), 0) FROM domain_docflow.document_items i
        JOIN domain_docflow.document_headers h ON h.tenant_id = i.tenant_id AND h.id = i.header_id
        WHERE i.tenant_id = :t AND i.source_line_id = :q AND h.doc_type = 'purchase_invoice' AND h.status = 'posted'
    """), {"t": tenant_id, "q": bestellposition_id}).scalar())
    zugeordnet = _dec(db.execute(text("""
        SELECT coalesce(sum(v.menge), 0) FROM domain_erp.we_re_verrechnungen v
        JOIN domain_docflow.document_items i ON i.tenant_id = v.tenant_id AND i.id = v.rechnung_position_id
        WHERE v.tenant_id = :t AND i.source_line_id = :q AND NOT v.aufgehoben
    """), {"t": tenant_id, "q": bestellposition_id}).scalar())
    return max(berechnet - zugeordnet, Decimal(0))
