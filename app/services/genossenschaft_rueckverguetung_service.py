"""Genossenschaftliche Rückvergütung aus dem Hauptbuch ermitteln und buchen (M3, ADR-087, Schnitt 5).

**Umsaetze** kommen aus gebuchten Belegen (``posted``/``reversed``, Gutschriften und Stornos eingerechnet) der
Perioden des Geschaeftsjahres. Ein Beleg gehoert einem Mitglied, wenn eine seiner Zeilen das Personenkonto (Debitor oder
Kreditor) des Geschaeftspartners traegt, mit dem das Mitglied verknuepft ist, und das Belegdatum in die Mitgliedschaft
faellt - ein Filter auf den heutigen Mitgliederstand reicht nicht. Alles andere ist Nichtmitgliedergeschaeft.

Der **Steuersatz** eines Umsatzes folgt aus dem Konto ueber die Steuerschluessel (``domain_erp.tax_keys``, die eine
Steuerquelle): Erloeskonto bzw. Aufwandskonto eines Schluessels. Ist ein Konto mehreren Saetzen zugeordnet, wird nicht
geraten - der Lauf bricht ab.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime
from decimal import Decimal

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.exceptions import BadRequestError, ConflictError
from app.finance.geschaeftsjahr import Geschaeftsjahr
from app.finance.rueckverguetung import NULL, Rueckverguetung, Sparte, Umsatz, berechne, pruefe_sparten
from app.services import genossenschaft_satzung_service as satzung

QUELLE = "geno_ergebnisverwendung"


def sparten_aus(daten: list[dict]) -> list[Sparte]:
    try:
        sparten = [Sparte(name=str(d["name"]), art=str(d["art"]), konten=tuple(str(k) for k in d["konten"]),
                          satz=Decimal(str(d["satz"]))) for d in daten]
        pruefe_sparten(sparten)
    except (KeyError, TypeError, ValueError, ArithmeticError) as fehler:
        raise BadRequestError(f"Sparten der Rückvergütung ungueltig: {fehler}") from fehler
    if not sparten:
        raise BadRequestError("Mindestens eine Sparte mit Satz angeben.")
    return sparten


def _steuer(db: Session, tenant_id: str, konto: str, art: str) -> tuple[Decimal, str | None, str]:
    """(Satz in Prozent, Steuerkonto, Schluessel) des Kontos laut Steuerschluessel - eindeutig oder ``ConflictError``."""
    feld, steuerkonto = ("revenue_account", "credit_account") if art == "BEZUG" else ("expense_account", "debit_account")
    zeilen = db.execute(text(
        f"SELECT DISTINCT steuersatz, {steuerkonto}, code FROM domain_erp.tax_keys "  # nosec B608  # reviewed-safe: Spaltennamen aus festen Paaren
        f"WHERE tenant_id = :t AND active AND {feld} = :k"), {"t": tenant_id, "k": konto}).fetchall()
    if len(zeilen) != 1:
        raise ConflictError(f"Konto {konto}: {'kein' if not zeilen else 'mehr als ein'} Steuerschluessel ordnet ihm "
                            "einen Steuersatz zu - die Umsatzsteuerkorrektur ist so nicht bestimmbar.")
    satz, steuerkonto_nr, code = zeilen[0]
    satz = Decimal(str(satz))
    if satz > 0 and not steuerkonto_nr:
        raise ConflictError(f"Konto {konto}: Steuerschluessel ohne Steuerkonto.")
    return satz, (str(steuerkonto_nr) if steuerkonto_nr else None), str(code)


def umsaetze(db: Session, tenant_id: str, gj: Geschaeftsjahr, sparten: list[Sparte]) -> list[Umsatz]:
    konten = sorted({k for s in sparten for k in s.konten})
    art = {k: s.art for s in sparten for k in s.konten}
    zeilen = db.execute(text("""
        WITH mitglied AS (
            SELECT m.id, m.eintrittsdatum, COALESCE(m.austrittsdatum, DATE '9999-12-31') AS bis,
                   bp.debtor_account, bp.creditor_account
            FROM domain_shared.genossenschaft_mitglieder m
            JOIN domain_crm.business_partners bp ON bp.partner_id::text = m.business_partner_id
                 AND bp.tenant_id = m.tenant_id
            WHERE m.tenant_id = :t),
        beleg AS (
            SELECT je.id, je.posting_date::date AS tag, MIN(jel.partner_konto) AS partner_konto
            FROM domain_erp.journal_entries je
            JOIN domain_erp.journal_entry_lines jel ON jel.journal_entry_id = je.id
            WHERE je.tenant_id = :t AND je.status IN ('posted', 'reversed') AND je.period BETWEEN :von AND :bis
              AND jel.partner_konto IS NOT NULL
            GROUP BY je.id, je.posting_date)
        SELECT m.id, coa.account_number, COALESCE(SUM(jel.debit_amount), 0), COALESCE(SUM(jel.credit_amount), 0)
        FROM domain_erp.journal_entry_lines jel
        JOIN domain_erp.journal_entries je ON je.id = jel.journal_entry_id AND je.tenant_id = :t
        JOIN domain_erp.chart_of_accounts coa ON coa.id = jel.account_id AND coa.tenant_id = :t
        LEFT JOIN beleg b ON b.id = je.id
        LEFT JOIN mitglied m ON b.partner_konto IN (m.debtor_account, m.creditor_account)
             AND b.tag BETWEEN m.eintrittsdatum AND m.bis
        WHERE je.status IN ('posted', 'reversed') AND je.period BETWEEN :von AND :bis
          AND je.source IS DISTINCT FROM :quelle AND je.source IS DISTINCT FROM 'saldenvortrag'
          AND coa.account_number = ANY(CAST(:konten AS varchar[]))
        GROUP BY m.id, coa.account_number"""),
        {"t": tenant_id, "von": gj.erste_periode, "bis": gj.letzte_periode, "konten": konten,
         "quelle": QUELLE}).fetchall()
    saetze = {k: _steuer(db, tenant_id, k, art[k])[0] for k in konten}
    ergebnis = []
    for mitglied, konto, soll, haben in zeilen:
        soll, haben = Decimal(str(soll)), Decimal(str(haben))
        netto = haben - soll if art[konto] == "BEZUG" else soll - haben
        ergebnis.append(Umsatz(mitglied=str(mitglied) if mitglied else None, konto=str(konto), netto=netto,
                               steuersatz=saetze[konto]))
    return ergebnis


def ermittle(db: Session, tenant_id: str, gj: Geschaeftsjahr, sparten: list[Sparte]) -> Rueckverguetung:
    return berechne(sparten, umsaetze(db, tenant_id, gj, sparten))


def _kreditorkonto(db: Session, tenant_id: str, mitglied: str) -> str | None:
    zeile = db.execute(text(
        "SELECT bp.creditor_account FROM domain_shared.genossenschaft_mitglieder m "
        "JOIN domain_crm.business_partners bp ON bp.partner_id::text = m.business_partner_id AND bp.tenant_id = m.tenant_id "
        "WHERE m.tenant_id = :t AND m.id = :m"), {"t": tenant_id, "m": mitglied}).first()
    return str(zeile[0]) if zeile and zeile[0] else None


def buche(db: Session, tenant_id: str, gj: Geschaeftsjahr, jahr: int, sparten: list[Sparte],
          rv: Rueckverguetung, akteur: str) -> str:
    """Bucht die beschlossene Rückvergütung am letzten Tag des Geschaeftsjahres - einmal (Referenz EV-<Jahr>-RV)."""
    from app.services.finance_transaction_service import FinanceTransactionService

    referenz = f"EV-{jahr}-RV"
    if db.execute(text("SELECT 1 FROM domain_erp.journal_entries WHERE tenant_id = :t AND source = :q "
                       "AND reference = :r AND status IN ('draft', 'posted', 'reversed')"),
                  {"t": tenant_id, "q": QUELLE, "r": referenz}).first():
        raise ConflictError(f"Rückvergütung {jahr} ist bereits gebucht.")
    if not rv.positionen:
        raise ConflictError("Keine Rückvergütung zu buchen - kein Mitgliederumsatz in den Sparten.")
    gegen = {"BEZUG": satzung.konto_der_rolle(db, tenant_id, "erloesschmaelerung_rueckverguetung")
             if any(s.art == "BEZUG" for s in sparten) else None,
             "ABSATZ": satzung.konto_der_rolle(db, tenant_id, "wareneinsatz_rueckverguetung")
             if any(s.art == "ABSATZ" for s in sparten) else None}
    verbindlichkeit = satzung.konto_der_rolle(db, tenant_id, "rueckverguetung_verbindlichkeit")
    steuerkonto: dict[tuple[str, Decimal], str] = {}
    schluessel: dict[tuple[str, Decimal], str] = {}
    for s in sparten:
        for k in s.konten:
            satz, konto, code = _steuer(db, tenant_id, k, s.art)
            schluessel.setdefault((s.art, satz), code)
            if satz > 0:
                bekannt = steuerkonto.setdefault((s.art, satz), konto)
                if bekannt != konto:
                    raise ConflictError(f"Steuersatz {satz} % fuehrt auf zwei Steuerkonten ({bekannt}, {konto}).")
    aufwand: dict[tuple[str, Decimal], Decimal] = defaultdict(lambda: NULL)
    steuer: dict[tuple[str, str], Decimal] = defaultdict(lambda: NULL)
    for p in rv.positionen:
        aufwand[(p.art, p.steuersatz)] += p.netto
        if p.steuer:
            steuer[(steuerkonto[(p.art, p.steuersatz)], schluessel[(p.art, p.steuersatz)])] += p.steuer
    dienst = FinanceTransactionService(db, tenant_id, commit_on_success=False)
    konto = dienst.account_id_for_number
    # Der Steuerschluessel an Bemessungs- und Steuerzeile fuehrt den DATEV-Export zusammen (brutto mit BU-Schluessel).
    zeilen = [{"account_id": konto(gegen[a]), "debit_amount": str(b), "credit_amount": "0",
               "tax_code": schluessel[(a, satz)],
               "description": f"Rückvergütung {jahr} {'Bezug' if a == 'BEZUG' else 'Absatz'} {satz.normalize():f} %"}
              for (a, satz), b in sorted(aufwand.items())]
    zeilen += [{"account_id": konto(nr), "debit_amount": str(b), "credit_amount": "0", "tax_code": code,
                "description": f"Steuerberichtigung Rückvergütung {jahr} (§ 17 UStG)"}
               for (nr, code), b in sorted(steuer.items())]
    zeilen += [{"account_id": konto(verbindlichkeit), "debit_amount": "0", "credit_amount": str(b),
                "description": f"Rückvergütung {jahr} Mitglied", "partner_konto": _kreditorkonto(db, tenant_id, m)}
               for m, b in sorted(rv.je_mitglied().items())]
    stichtag = datetime.combine(gj.ende, datetime.min.time())
    try:
        eintrag = dienst.create(f"{referenz}-{tenant_id[:8]}", f"Genossenschaftliche Rückvergütung {jahr}", stichtag,
                                zeilen, reference=referenz, source=QUELLE, document_type="rueckverguetung",
                                period=f"{gj.ende:%Y-%m}", posting_date=stichtag)
        dienst.post(eintrag.id, posted_by=akteur)
    except Exception:
        db.rollback()
        raise
    return str(eintrag.id)


def als_dict(rv: Rueckverguetung) -> dict:
    return {"netto": str(rv.netto), "steuer": str(rv.steuer), "brutto": str(rv.brutto),
            "umsaetze": {n: {"mitglieder": str(m), "gesamt": str(g)} for n, (m, g) in rv.umsaetze.items()},
            "positionen": [{"mitglied": p.mitglied, "sparte": p.sparte, "art": p.art,
                            "steuersatz": str(p.steuersatz), "bemessung": str(p.bemessung), "satz": str(p.satz),
                            "netto": str(p.netto), "steuer": str(p.steuer), "brutto": str(p.brutto)}
                           for p in rv.positionen]}
