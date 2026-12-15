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
    zeilen = db.execute(text("""
        SELECT DISTINCT h.id, h.doc_number, h.bausteine FROM domain_docflow.document_links l
        JOIN domain_docflow.document_headers h ON h.tenant_id = l.tenant_id AND h.id = l.from_header_id
        WHERE l.tenant_id = :t AND l.to_header_id = :id AND h.doc_type = 'purchase_order' AND h.deleted_at IS NULL
    """), {"t": tenant_id, "id": lieferung_id}).mappings().all()
    if len(zeilen) > 1:  # widerspruechliche Verknuepfung: nie willkuerlich eine Bestellung waehlen
        raise ValidationFailedError(
            "Wareneingang ist mit mehreren Bestellungen verknuepft (" + ", ".join(str(z["doc_number"]) for z in zeilen)
            + ") - Streckenbezug klaeren.")
    return dict(zeilen[0]) if zeilen else None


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
    """Preis der Kontraktzeile **genau dieses** Artikels (Artikelnummer oder Artikel-ID). Kein Rueckfall auf eine andere
    Zeile, auch nicht bei einzeiligem Kontrakt - sonst bewertete ein anderer Artikel die Lieferung (Review 08.12.2026).
    Mehrdeutige Zeilen fuer denselben Artikel ergeben ebenfalls keinen Kontraktpreis."""
    zeilen = db.execute(text("""
        SELECT l.unit_price, l.article_id IN (:a, (SELECT id::text FROM domain_inventory.articles
                                                  WHERE tenant_id = :t AND article_number = :a)) AS passt
        FROM domain_ops.kon_contract_line l WHERE l.tenant_id = :t AND l.contract_id = :k
    """), {"t": tenant_id, "k": kontrakt_id, "a": artikel_nr or ""}).mappings().all()
    passend = [z for z in zeilen if z["passt"]]
    return passend[0]["unit_price"] if len(passend) == 1 else None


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
    from app.services.funktionale_gruppen import KONTENFINDUNGSGRUPPE_VON_A

    # Kontenfindungsgruppe (Plan 15.12.2026, Paket 2.2), nicht der Freitext ``warengruppe``.
    gruppe = db.execute(text(f"SELECT {KONTENFINDUNGSGRUPPE_VON_A} FROM domain_inventory.articles a "  # nosec B608
                             "WHERE a.tenant_id = :t AND a.article_number = :nr"),
                        {"t": tenant_id, "nr": artikel_nr}).scalar()
    if not gruppe:
        raise ValidationFailedError(f"Artikel {artikel_nr} ohne Kontenfindungsgruppe - Kontierung nicht bestimmbar.")
    einsatz = aufloesen(db, tenant_id, str(gruppe), BELEGART, "wareneinsatz", am)
    we_re = aufloesen(db, tenant_id, str(gruppe), BELEGART, "we_re", am)
    return str(einsatz["konto"]), str(we_re["konto"])


def _buchen(db: Session, tenant_id: str, lieferung_nr: str, posten: list[tuple], datum: date, wer: str) -> str:
    """Ein Journal ‚Wareneinsatz an WE/RE' fuer die Posten ``(Zeile, Artikel, Betrag, Einsatzkonto, WE/RE-Konto)``.

    Betraege bleiben Decimal bis in den Buchungsdienst; jeder Posten ist positiv (keine Nullzeilen).
    """
    from app.services.finance_transaction_service import FinanceTransactionService

    fin = FinanceTransactionService(db, tenant_id, commit_on_success=False)
    zeilen: list[dict[str, Any]] = []
    for zeile, artikel, betrag, einsatz, we_re in posten:
        if betrag is None or betrag <= 0:
            raise ValidationFailedError(f"Strecke {lieferung_nr} Pos. {zeile}: kein positiver Betrag.")
        text_ = f"Strecke {lieferung_nr} Pos. {zeile} {artikel}"
        zeilen.append({"account_id": fin.account_id_for_number(einsatz), "debit_amount": betrag,
                       "credit_amount": Decimal(0), "description": f"Wareneinsatz {text_}"})
        zeilen.append({"account_id": fin.account_id_for_number(we_re), "debit_amount": Decimal(0),
                       "credit_amount": betrag, "description": f"WE/RE {text_}"})
    nummer = f"WERE-{lieferung_nr}"
    schon = int(db.execute(text("SELECT count(*) FROM domain_erp.journal_entries WHERE tenant_id = :t "
                                "AND (entry_number = :n OR entry_number LIKE :muster)"),
                           {"t": tenant_id, "n": nummer, "muster": f"{nummer}-K%"}).scalar())
    if schon:  # nachtraegliche Aufloesung einer Klaerung derselben Lieferung: eigene, fortlaufende Nummer
        nummer = f"{nummer}-K{schon}"
    journal = fin.create(entry_number=nummer[:50],
                         description=f"Streckenlieferung {lieferung_nr} (Wareneinsatz an WE/RE)",
                         entry_date=datum, lines=zeilen, reference=lieferung_nr, source="streckenlieferung",
                         document_type="WE_RE", period=datum.strftime("%Y-%m"))
    fin.post(str(journal.id), wer)
    return str(journal.id)


def klaerung_aufloesen(db: Session, tenant_id: str, position_id: str, wer: str,
                       buchungsdatum: Optional[date] = None) -> dict[str, Any]:
    """Klaerung nach ergaenzter Kontierung oder Preisfeststellung aufloesen (Review 08.12.2026, ohne Commit).

    Bewertet und kontiert die Position **neu** nach denselben Regeln wie die Bestaetigung; nur wenn jetzt beides
    belastbar ist, wird gebucht (Datum: Lieferdatum, bei gesperrter Lieferperiode ausdruecklich ``buchungsdatum``).
    Frueherer Grund, wer und wann bleiben an der Position. Keine stille Aenderung: bleibt es ungeklaert, wird nichts
    geschrieben und der Grund gemeldet. Teilweise vorab berechnete Lieferungen loest nur die Rechnung, nicht dieser Weg.
    """
    from app.core.exceptions import ConflictError, EntityNotFoundError

    p = db.execute(text("SELECT * FROM domain_erp.we_re_positionen WHERE tenant_id = :t AND id = :id FOR UPDATE"),
                   {"t": tenant_id, "id": position_id}).mappings().first()
    if not p:
        raise EntityNotFoundError("WE/RE-Position", position_id)
    if p["status"] != "klaerung":
        raise ConflictError(f"Position ist {p['status']} - aufgeloest wird nur eine Klaerung.")
    pos = db.execute(text("SELECT * FROM domain_docflow.document_items WHERE tenant_id = :t AND id = :id"),
                     {"t": tenant_id, "id": p["lieferung_position_id"]}).mappings().first()
    if not pos:
        raise ConflictError("Die Lieferposition ist nicht mehr vorhanden - Klaerung manuell pruefen.")
    pos = dict(pos)
    if bereits_berechnete_menge(db, tenant_id, pos.get("source_line_id")) > 0:
        raise ConflictError("Lieferung ist (teilweise) vor der Lieferung berechnet - die Rechnung loest die Position.")
    bewertung = bewerten(db, tenant_id, pos)
    betrag = bewertung.betrag(p["menge"], Decimal(1))
    if betrag is None or betrag <= 0:
        raise ValidationFailedError(f"Weiter keine belastbare Bewertung: {bewertung.herkunft}")
    einsatz, we_re_konto = _konten(db, tenant_id, str(p["artikel_nr"]), p["liefer_datum"])
    datum = buchungsdatum or p["liefer_datum"]
    journal_id = _buchen(db, tenant_id, str(p["lieferung_nr"]),
                         [(pos.get("line_number"), p["artikel_nr"], betrag, einsatz, we_re_konto)], datum, wer)
    db.execute(text("""
        UPDATE domain_erp.we_re_positionen SET status = 'gebucht', preis = :preis, preisquelle = :quelle,
            preisherkunft = :herkunft, regelversion = :version, betrag = :betrag, wareneinsatz_konto = :einsatz,
            we_re_konto = :we_re, journal_entry_id = :journal, frueherer_klaerungsgrund = klaerung_grund,
            klaerung_grund = NULL, aufgeloest_von = :wer, aufgeloest_am = now()
        WHERE tenant_id = :t AND id = :id
    """), {"t": tenant_id, "id": position_id, "preis": bewertung.preis, "quelle": bewertung.quelle,
           "herkunft": bewertung.herkunft, "version": REGELVERSION, "betrag": betrag, "einsatz": einsatz,
           "we_re": we_re_konto, "journal": journal_id, "wer": wer})
    return {"position_id": position_id, "journal_entry_id": journal_id, "betrag": betrag,
            "preisquelle": bewertung.quelle}


def lieferung_bestaetigen(db: Session, tenant_id: str, lieferung: dict[str, Any], positionen: list[dict[str, Any]],
                          bestellung: dict[str, Any], liefer_datum: date, wer: str) -> dict[str, Any]:
    """Bestaetigte Streckenlieferung: je Position bewerten, buchen oder als Klaerung festhalten (ohne Commit).

    Idempotent je Lieferposition (UNIQUE); eine schon erfasste Position wird nicht erneut gebucht.
    """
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
    journal_id = _buchen(db, tenant_id, str(lieferung["doc_number"]),
                         [(z["pos"].get("line_number"), z["pos"].get("article_number"), z["betrag"], z["einsatz"],
                           z["we_re"]) for z in buchbar], liefer_datum, wer) if buchbar else None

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
    """Liste ‚geliefert, nicht berechnet' - ohne ``bis`` der aktuelle Stand, mit ``bis`` **historisch zum Stichtag**.

    Zum Stichtag (Review 08.12.2026): gebucht ist, was bis zum Stichtag ins Hauptbuch ging; verrechnet ist, was eine
    bis dahin gebuchte Rechnung ausglich und nicht bis dahin storniert war. Eine im Dezember gelieferte und im Januar
    berechnete Position ist zum 31.12. offen. Ungebucht und nicht vor dem Stichtag erledigt = Klaerung zum Stichtag.
    """
    from app.core.business_time import business_today

    tag = bis or business_today()
    zeilen = db.execute(text("""
        WITH stand AS (
            SELECT p.*,
                   (j.id IS NOT NULL AND j.entry_date <= :tag) AS gebucht_zum_tag,
                   coalesce((SELECT sum(v.betrag) FROM domain_erp.we_re_verrechnungen v
                             JOIN domain_erp.journal_entries rj ON rj.id = v.journal_entry_id
                             LEFT JOIN domain_erp.journal_entries sj ON sj.id = v.aufgehoben_durch
                             WHERE v.tenant_id = p.tenant_id AND v.position_id = p.id AND rj.entry_date <= :tag
                               AND (NOT v.aufgehoben OR sj.entry_date > :tag)), 0) AS verrechnet_zum_tag,
                   (SELECT max(rj.entry_date) FROM domain_erp.we_re_verrechnungen v
                    JOIN domain_erp.journal_entries rj ON rj.id = v.journal_entry_id
                    WHERE v.tenant_id = p.tenant_id AND v.position_id = p.id AND v.betrag = 0 AND NOT v.aufgehoben)
                       AS erledigt_am
            FROM domain_erp.we_re_positionen p
            LEFT JOIN domain_erp.journal_entries j ON j.id = p.journal_entry_id
            WHERE p.tenant_id = :t AND p.liefer_datum <= :tag
              AND (CAST(:lief AS text) IS NULL OR p.lieferant_id = :lief)
        ), mit_status AS (
            SELECT stand.*,
                   CASE WHEN gebucht_zum_tag AND verrechnet_zum_tag = 0 THEN 'gebucht'
                        WHEN gebucht_zum_tag AND verrechnet_zum_tag < betrag THEN 'teilverrechnet'
                        WHEN gebucht_zum_tag THEN 'verrechnet'
                        WHEN status = 'erledigt' AND (erledigt_am IS NULL OR erledigt_am <= :tag) THEN 'erledigt'
                        ELSE 'klaerung' END AS status_zum_tag
            FROM stand
        )
        SELECT *, CASE WHEN gebucht_zum_tag THEN betrag - verrechnet_zum_tag END AS offen_zum_tag
        FROM mit_status
        WHERE status_zum_tag IN ('gebucht', 'teilverrechnet', 'klaerung')
          AND (CAST(:status AS text) IS NULL OR status_zum_tag = :status)
        ORDER BY liefer_datum, lieferung_nr
    """), {"t": tenant_id, "lief": lieferant_id, "tag": tag, "status": status}).mappings().all()
    return [{**dict(z), "status": z["status_zum_tag"], "verrechnet": z["verrechnet_zum_tag"],
             "offen": z["offen_zum_tag"] if z["offen_zum_tag"] is not None else Decimal(0),
             "alter_tage": (tag - z["liefer_datum"]).days} for z in zeilen]


def abstimmung(db: Session, tenant_id: str, stichtag: Optional[date] = None) -> dict[str, Any]:
    """Abstimmung WE/RE zum Stichtag - gesamt, **je WE/RE-Konto und je Lieferant** (gegenlaeufige Fehler heben sich
    so nicht im Gesamtsaldo auf). Hauptbuch je Lieferant = WE/RE-Zeilen der Journale, die zu dessen Positionen gehoeren
    (Lieferung, Klaerungsaufloesung, verrechnende Rechnung, deren Storno); WE/RE-Buchungen ohne solchen Bezug stehen
    als ‚nicht zugeordnet'. Dazu bis zum Stichtag gebuchte Rechnungen ohne Kreditoren-OP. Weist aus, korrigiert nichts.
    """
    from app.core.business_time import business_today

    tag = stichtag or business_today()
    offen = [z for z in offene_positionen(db, tenant_id, bis=tag) if z["status"] != "klaerung"]
    konten = [r[0] for r in db.execute(text("""
        SELECT we_re_konto FROM domain_erp.we_re_positionen WHERE tenant_id = :t AND we_re_konto IS NOT NULL
        UNION
        SELECT k.account_number FROM domain_erp.kontierungsregeln_agrar r
        JOIN domain_erp.chart_of_accounts k ON (k.id, k.tenant_id) = (r.konto_id, r.tenant_id)
        WHERE r.tenant_id = :t AND r.rolle = 'we_re'
    """), {"t": tenant_id})]
    zeilen = db.execute(text("""
        WITH bezug AS (
            SELECT p.journal_entry_id AS journal, p.lieferant_id FROM domain_erp.we_re_positionen p
            WHERE p.tenant_id = :t AND p.journal_entry_id IS NOT NULL
            UNION
            SELECT v.journal_entry_id, p.lieferant_id FROM domain_erp.we_re_verrechnungen v
            JOIN domain_erp.we_re_positionen p ON p.id = v.position_id WHERE v.tenant_id = :t
            UNION
            SELECT v.aufgehoben_durch, p.lieferant_id FROM domain_erp.we_re_verrechnungen v
            JOIN domain_erp.we_re_positionen p ON p.id = v.position_id
            WHERE v.tenant_id = :t AND v.aufgehoben_durch IS NOT NULL
        )
        SELECT k.account_number AS konto, b.lieferant_id, sum(l.credit_amount - l.debit_amount) AS saldo
        FROM domain_erp.journal_entry_lines l
        JOIN domain_erp.journal_entries j ON j.id = l.journal_entry_id
        JOIN domain_erp.chart_of_accounts k ON k.id = l.account_id
        LEFT JOIN (SELECT DISTINCT journal, lieferant_id FROM bezug) b ON b.journal = j.id
        WHERE j.tenant_id = :t AND j.status IN ('posted', 'reversed') AND j.entry_date <= :tag
          AND k.account_number = ANY(:konten)
        GROUP BY k.account_number, b.lieferant_id
    """), {"t": tenant_id, "tag": tag, "konten": konten}).mappings().all() if konten else []

    def _vergleich(neben: dict, haupt: dict) -> list[dict[str, Any]]:
        return [{"schluessel": s, "nebenbuch": neben.get(s, Decimal(0)), "hauptbuch": haupt.get(s, Decimal(0)),
                 "differenz": haupt.get(s, Decimal(0)) - neben.get(s, Decimal(0))}
                for s in sorted(set(neben) | set(haupt), key=str)]

    neben_konto: dict = {}
    neben_lief: dict = {}
    for z in offen:
        neben_konto[z["we_re_konto"]] = neben_konto.get(z["we_re_konto"], Decimal(0)) + z["offen"]
        neben_lief[z["lieferant_id"]] = neben_lief.get(z["lieferant_id"], Decimal(0)) + z["offen"]
    haupt_konto: dict = {}
    haupt_lief: dict = {}
    for z in zeilen:
        haupt_konto[z["konto"]] = haupt_konto.get(z["konto"], Decimal(0)) + _dec(z["saldo"])
        schluessel = z["lieferant_id"] if z["lieferant_id"] is not None else "nicht zugeordnet"
        haupt_lief[schluessel] = haupt_lief.get(schluessel, Decimal(0)) + _dec(z["saldo"])
    je_konto, je_lieferant = _vergleich(neben_konto, haupt_konto), _vergleich(neben_lief, haupt_lief)
    ohne_op = [r[0] for r in db.execute(text("""
        SELECT DISTINCT v.rechnung_nr FROM domain_erp.we_re_verrechnungen v
        JOIN domain_erp.journal_entries rj ON rj.id = v.journal_entry_id
        WHERE v.tenant_id = :t AND NOT v.aufgehoben AND rj.entry_date <= :tag AND NOT EXISTS (
            SELECT 1 FROM domain_erp.offene_posten o WHERE o.tenant_id = v.tenant_id AND o.rechnungsnr = v.rechnung_nr
              AND o.konto_typ = 'kreditoren')
    """), {"t": tenant_id, "tag": tag})]
    nebenbuch = sum(neben_konto.values(), Decimal(0))
    hauptbuch = sum(haupt_konto.values(), Decimal(0))
    abgestimmt = (not ohne_op and all(z["differenz"] == 0 for z in je_konto + je_lieferant))
    return {"stichtag": tag, "nebenbuch": nebenbuch, "hauptbuch": hauptbuch, "differenz": hauptbuch - nebenbuch,
            "je_konto": je_konto, "je_lieferant": je_lieferant,
            "klaerungen": len(offene_positionen(db, tenant_id, bis=tag, status="klaerung")),
            "rechnungen_ohne_kreditoren_op": ohne_op, "abgestimmt": abgestimmt}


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
    """Was die Rechnung aus WE/RE ausgleicht - je Rechnungsposition und Lieferposition (ohne Schreiben).

    Je Eintrag: Menge (Liefereinheit, agrar_units), ``betrag`` = WE/RE-Wert dieser Menge, ``anteil`` = Rechnungsnetto
    dieser Menge, Konten der Lieferung. Mengen, die schon **in diesem Plan** reserviert sind, zaehlen mit (mehrere
    Rechnungspositionen auf dieselbe Lieferung). Eine voll berechnete Lieferung ist eine moegliche Doppelrechnung,
    eine Rechnungsmenge ueber der gelieferten Menge eine Mengenabweichung - beides ConflictError, nichts gebucht.
    """
    from app.core.agrar_units import globaler_faktor
    from app.core.exceptions import ConflictError

    plan: list[dict[str, Any]] = []
    reserviert: dict[str, Decimal] = {}
    reserviert_betrag: dict[str, Decimal] = {}
    positionen = db.execute(text(
        "SELECT id, line_number, source_line_id, quantity, unit, tax_code, line_total_net, metadata "
        "FROM domain_docflow.document_items WHERE tenant_id = :t AND header_id = :r ORDER BY line_number"),
        {"t": tenant_id, "r": rechnung_id}).mappings().all()
    for rp in positionen:
        if (rp["metadata"] or {}).get("kategorie") in ("C", "D"):
            continue  # Korrekturpositionen bewegen keine Menge - unten der Ware zugeordnet
        kandidaten = _kandidaten(db, tenant_id, rp["source_line_id"])
        if not kandidaten:
            continue
        rechnungsmenge, netto = _dec(rp["quantity"]), _dec(rp["line_total_net"])
        offen_menge, anteil_rest = rechnungsmenge, netto
        eintraege: list[dict[str, Any]] = []
        for k in kandidaten:
            if offen_menge <= 0:
                break
            faktor = Decimal(1) if (rp["unit"] or k["einheit"]) == k["einheit"] else \
                globaler_faktor(rp["unit"] or "", k["einheit"])
            if faktor is None:
                raise ConflictError(f"Rechnungsposition {rp['line_number']}: {rp['unit']} nicht in die Liefereinheit "
                                    f"{k['einheit']} umrechenbar - Verrechnung mit WE/RE klaeren.")
            schon = _verrechnete_menge(db, tenant_id, k["id"]) + reserviert.get(k["id"], Decimal(0))
            rest = k["menge"] - schon
            if rest <= 0:
                continue
            menge = min(offen_menge * faktor, rest)
            ungebucht = k["status"] in ("klaerung", "erledigt")
            if ungebucht:
                betrag = Decimal(0)  # nie gebucht: nichts aus WE/RE auszugleichen
            elif menge == rest:
                betrag = _dec(k["betrag"]) - _dec(k["verrechnet"]) - reserviert_betrag.get(k["id"], Decimal(0))
            else:
                betrag = (menge * _dec(k["preis"])).quantize(CENT, rounding=ROUND_HALF_UP)
            reserviert[k["id"]] = reserviert.get(k["id"], Decimal(0)) + menge
            reserviert_betrag[k["id"]] = reserviert_betrag.get(k["id"], Decimal(0)) + betrag
            offen_menge -= menge / faktor
            anteil = (netto * (menge / faktor) / rechnungsmenge).quantize(CENT, rounding=ROUND_HALF_UP) \
                if rechnungsmenge else Decimal(0)
            eintraege.append({"position_id": k["id"], "rechnung_position_id": str(rp["id"]),
                              "line_number": rp["line_number"], "tax_code": rp["tax_code"], "menge": menge,
                              "betrag": betrag, "anteil": anteil, "we_re_konto": k["we_re_konto"],
                              "einsatz_konto": k["wareneinsatz_konto"], "lieferant_id": k["lieferant_id"],
                              "ganz": menge == rest, "klaerung": ungebucht, "positionsmenge": k["menge"],
                              "menge_nach": schon + menge})
            anteil_rest -= anteil
        if not eintraege:
            raise ConflictError(f"Rechnungsposition {rp['line_number']}: die zugehoerige Streckenlieferung ist bereits "
                                f"vollstaendig berechnet - moegliche Doppelrechnung.")
        if offen_menge > 0:
            raise ConflictError(f"Rechnungsposition {rp['line_number']}: {_qty_text(offen_menge)} {rp['unit'] or ''} "
                                f"ueber der gelieferten Menge - Mengenabweichung klaeren (Menge korrigieren).")
        eintraege[-1]["anteil"] += anteil_rest  # Rundung: die Anteile ergeben genau das Positionsnetto
        plan.extend(eintraege)
    korrekturen = _korrekturen_der_ware(positionen, plan)
    return plan + korrekturen + _abzuege_bei_schlussabrechnung(db, tenant_id, rechnung_id, plan, reserviert,
                                                                reserviert_betrag)


#: Behandlungen, die zum Wareneinsatz des Vorgangs gehoeren (Abrechnungsmodell A-D). Eine eigenstaendige
#: Dienstleistung bleibt auf ihrer eigenen Kontierung - nie pauschal Bezugskosten, keine Doppelzaehlung.
ZUM_WARENEINSATZ = frozenset({"anschaffungspreiskorrektur", "anschaffungsnebenkosten"})


def _korrekturen_der_ware(positionen: list, plan: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """C-/D-Positionen zur Strecken-Warenposition: ihr Netto verlaesst den Rechnungsaufwand und geht auf das
    Wareneinsatzkonto der Lieferung (``betrag`` 0 - WE/RE wird nicht beruehrt, die Menge bleibt). Ohne Bezug auf
    eine verrechnete Warenposition (eigenes Lager, Klaerung) bleibt die Position auf ihrer Kontierung."""
    erste = {}
    for z in plan:
        erste.setdefault(z["rechnung_position_id"], z)
    korrekturen = []
    for rp in positionen:
        meta = rp["metadata"] or {}
        ware = erste.get(str(meta.get("bezug_position") or ""))
        if meta.get("kategorie") not in ("C", "D") or meta.get("behandlung") not in ZUM_WARENEINSATZ or not ware                 or ware["klaerung"]:
            continue
        korrekturen.append({**ware, "rechnung_position_id": str(rp["id"]), "line_number": rp["line_number"],
                            "tax_code": rp["tax_code"], "menge": Decimal(0), "betrag": Decimal(0),
                            "anteil": _dec(rp["line_total_net"]), "ganz": False, "art": "korrektur",
                            "behandlung": meta["behandlung"]})
    return korrekturen


def _abzuege_bei_schlussabrechnung(db: Session, tenant_id: str, rechnung_id: str, plan: list[dict[str, Any]],
                                   reserviert: dict[str, Decimal], reserviert_betrag: dict[str, Decimal]) -> list[dict]:
    """Schlussabrechnung zur Lieferung (Z2c): die nicht berechnete Restmenge jeder beruehrten, gebuchten WE/RE-Position
    wird als Abzug ausgeglichen (WE/RE an Wareneinsatz der Lieferung) - mit Grund, nie stillschweigend."""
    from app.core.exceptions import ConflictError

    abschluss = (db.execute(text(
        "SELECT bausteine->'lieferabschluss' FROM domain_docflow.document_headers WHERE tenant_id = :t AND id = :id"),
        {"t": tenant_id, "id": rechnung_id}).scalar() or {})
    if abschluss.get("schlussabrechnung") != "ja":
        return []
    grund = str(abschluss.get("abzugsgrund") or "").strip()
    abzuege: list[dict[str, Any]] = []
    gesehen: set[str] = set()
    for z in plan:
        if z["klaerung"] or z["position_id"] in gesehen:
            continue
        gesehen.add(z["position_id"])
        k = db.execute(text("SELECT * FROM domain_erp.we_re_positionen WHERE tenant_id = :t AND id = :id"),
                       {"t": tenant_id, "id": z["position_id"]}).mappings().one()
        rest_menge = k["menge"] - _verrechnete_menge(db, tenant_id, k["id"]) - reserviert.get(k["id"], Decimal(0))
        rest_betrag = _dec(k["betrag"]) - _dec(k["verrechnet"]) - reserviert_betrag.get(k["id"], Decimal(0))
        if rest_menge <= 0 and rest_betrag <= 0:
            continue
        if not grund:
            raise ConflictError("Schlussabrechnung mit Mengenabzug braucht einen Grund (Feuchte, Besatz, Gewicht ...).")
        abzuege.append({**z, "menge": max(rest_menge, Decimal("0.000001")), "betrag": max(rest_betrag, Decimal(0)),
                        "anteil": Decimal(0), "ganz": True, "art": "abzug", "abzugsgrund": grund,
                        "menge_nach": k["menge"]})
    return abzuege


def _qty_text(menge: Decimal) -> str:
    return f"{menge.normalize():f}"


def verrechnung_festhalten(db: Session, tenant_id: str, rechnung_id: str, rechnung_nr: str,
                           plan: list[dict[str, Any]], journal_entry_id: str) -> None:
    for z in plan:
        if z.get("art") == "korrektur":
            continue  # keine Menge, kein WE/RE-Wert: Journal und Positionsmetadaten belegen sie
        db.execute(text("""
            INSERT INTO domain_erp.we_re_verrechnungen
                (tenant_id, position_id, rechnung_id, rechnung_position_id, rechnung_nr, menge, betrag, journal_entry_id,
                 art, abzugsgrund)
            VALUES (:t, :p, :r, :rp, :nr, :m, :b, :j, :art, :grund)
        """), {"t": tenant_id, "p": z["position_id"], "r": rechnung_id, "rp": z["rechnung_position_id"],
               "nr": rechnung_nr, "m": z["menge"], "b": z["betrag"], "j": journal_entry_id,
               "art": z.get("art", "rechnung"), "grund": z.get("abzugsgrund")})
        if z["klaerung"]:  # erst erledigt, wenn die ganze Liefermenge berechnet ist - Restmengen bleiben sichtbar
            if z["menge_nach"] >= z["positionsmenge"]:
                db.execute(text("UPDATE domain_erp.we_re_positionen SET status = 'erledigt' WHERE tenant_id = :t "
                                "AND id = :p AND status = 'klaerung'"), {"t": tenant_id, "p": z["position_id"]})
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
