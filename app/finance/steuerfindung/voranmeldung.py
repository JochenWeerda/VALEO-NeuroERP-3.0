"""Umsatzsteuer-Voranmeldung nach den freigegebenen Steuerzuordnungen (Wave D3, Vorgabe 03.12.2026 Abschn. 10/11).

Die bisherige Voranmeldung (``app/finance/ustva.py``) liest die Kennzahl je **Steuerschluessel**. Sie meldet Vorgaenge,
die Umsatzsteuer und Vorsteuer zugleich ausloesen - Reverse Charge, innergemeinschaftlicher Erwerb - nur als Klaerung.
Hier kommt die Kennzahl aus der **freigegebenen Zuordnung** (``domain_erp.steuerzuordnungen``): je Kategorie und
Richtung das Bemessungs-, Steuer- und Vorsteuerkonto und die Kennzahlen dazu. Damit werden solche Vorgaenge doppelt
erfasst: die geschuldete Steuer (z. B. Kz 46/47, 84/85, 89/93) und - getrennt - die abziehbare Vorsteuer (Kz 67, 61).

Regeln:

* Nur **freigegebene** Zuordnungen zaehlen, je Monat die am Monatsersten gueltige. Ohne Freigabe: keine Zahl, sondern
  ein Hinweis - die produktive Anmeldung bleibt beim Steuerschluessel-Weg, bis die Kanzlei freigegeben hat.
* Ein Konto zaehlt **einmal**. Nennen mehrere Zuordnungen dasselbe Konto mit demselben Ziel (z. B. 1576 -> Kz 66),
  ist das eine Buchung; mit verschiedenen Zielen ist es eine Klaerung - nichts wird geraten.
* Bemessungsgrundlagen gehen auf dem Vordruck in vollen Euro ein (Nachkommastellen entfallen), Steuerbetraege mit Cent;
  beides wird ausgewiesen.
* Kennzahl 83 (Zahllast) = Summe der Umsatzsteuer minus Summe der Vorsteuer.
"""
from __future__ import annotations

from dataclasses import dataclass
from calendar import monthrange
from datetime import date
from decimal import ROUND_DOWN, Decimal
from typing import Any, Optional

from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.finance.steuerfindung.kategorien import Art, kategorie
from app.finance.steuerfindung.saetze import satz as steuersatz
from app.finance.ustva import CENT, NULL, SALDENVORTRAG, buchungsstand, kontensalden, perioden

EURO = Decimal("1")

#: Bezeichnungen der Kennzahlen, die die Vorlage nennt (Vordruck USt 1 A 2026). Andere Kennzahlen behalten ihre Nummer.
BEZEICHNUNG = {
    "81": "Steuerpflichtige Umsätze 19 %",
    "86": "Steuerpflichtige Umsätze 7 %",
    "87": "Umsätze zum Steuersatz 0 % (§ 12 Abs. 3 UStG)",
    "41": "Innergemeinschaftliche Lieferungen an Abnehmer mit USt-IdNr.",
    "43": "Weitere steuerfreie Umsätze mit Vorsteuerabzug (u. a. Ausfuhrlieferungen)",
    "45": "Nicht steuerbare Umsätze (Leistungsort nicht im Inland)",
    "60": "Umsätze, für die der Leistungsempfänger die Steuer schuldet",
    "89": "Innergemeinschaftliche Erwerbe 19 %",
    "93": "Innergemeinschaftliche Erwerbe 7 %",
    "46": "Sonstige Leistungen eines im übrigen Gemeinschaftsgebiet ansässigen Unternehmers (§ 13b Abs. 1)",
    "47": "Steuer zu Kennzahl 46",
    "84": "Andere Leistungen (§ 13b Abs. 2 Nr. 1, 2, 4 bis 12 UStG)",
    "85": "Steuer zu Kennzahl 84",
    "66": "Vorsteuerbeträge aus Rechnungen von anderen Unternehmern",
    "61": "Vorsteuer aus dem innergemeinschaftlichen Erwerb",
    "62": "Entstandene Einfuhrumsatzsteuer",
    "67": "Vorsteuer aus Leistungen im Sinne des § 13b UStG",
}

#: Kennzahlen der abziehbaren Vorsteuer; alle anderen Steuerbetraege sind geschuldete Umsatzsteuer.
VORSTEUER = frozenset({"61", "62", "66", "67"})


class Kennzahlzeile(BaseModel):
    kennzahl: str
    bezeichnung: str
    bemessungsgrundlage: Optional[Decimal] = None
    bemessungsgrundlage_volle_euro: Optional[Decimal] = None
    steuer: Optional[Decimal] = None
    konten: list[str]
    kategorien: list[str]


class Voranmeldung(BaseModel):
    zeitraum: str
    perioden: list[str]
    quelle: str = "steuerzuordnungen"
    zeilen: list[Kennzahlzeile]
    umsatz_netto: Decimal
    umsatzsteuer: Decimal
    vorsteuer: Decimal
    zahllast: Decimal  # Kennzahl 83: positiv Zahlung, negativ Erstattung
    klaerungen: list[str]
    hinweise: list[str]
    freigegebene_zuordnungen: int
    gebuchte_buchungen: int
    offene_entwuerfe: int
    perioden_ohne_freigabe: list[str]


@dataclass(frozen=True)
class _Ziel:
    """Wohin der Saldo eines Kontos geht: Kennzahl, Feld und Vorzeichen (+1 = Haben-Saldo, -1 = Soll-Saldo)."""

    kennzahl: str
    feld: str  # "bemessung" oder "steuer"
    vorzeichen: int
    kategorie: str


def _monatserster(periode: str) -> date:
    return date(int(periode[:4]), int(periode[5:]), 1)


def _freigegeben(db: Session, tenant_id: str, am: date) -> list[dict[str, Any]]:
    """Die am Stichtag gueltigen freigegebenen Zuordnungen - je Kategorie und Richtung die juengste."""
    return [dict(r) for r in db.execute(text(
        "SELECT DISTINCT ON (kategorie, richtung) kategorie, richtung, erloes_konto, aufwand_konto, steuer_konto, "
        "vorsteuer_konto, kz_bemessung, kz_steuer, kz_vorsteuer, anzahlung_steuerschluessel "
        "FROM domain_erp.steuerzuordnungen "
        "WHERE tenant_id = :t AND freigabe = 'freigegeben' AND gueltig_von <= :am "
        "AND (gueltig_bis IS NULL OR gueltig_bis >= :am) ORDER BY kategorie, richtung, gueltig_von DESC"),
        {"t": tenant_id, "am": am}).mappings().fetchmany(500)]


def ziele(zeile: dict[str, Any]) -> list[tuple[str, _Ziel]]:
    """(Konto, Ziel) einer freigegebenen Zuordnung. Leere Felder tragen nichts bei."""
    kat, art = zeile["kategorie"], kategorie(zeile["kategorie"]).art
    kz_b, kz_s, kz_v = zeile.get("kz_bemessung"), zeile.get("kz_steuer"), zeile.get("kz_vorsteuer")
    paare: list[tuple[Optional[str], Optional[_Ziel]]] = []
    if zeile["richtung"] == "verkauf":
        paare.append((zeile.get("erloes_konto"), _Ziel(kz_b, "bemessung", 1, kat) if kz_b else None))
        paare.append((zeile.get("steuer_konto"), _Ziel(kz_s or kz_b, "steuer", 1, kat) if (kz_s or kz_b) else None))
    else:
        if art in (Art.ERWERB, Art.REVERSE_CHARGE):
            # Bemessung = Aufwand im Soll; die geschuldete Steuer steht im Haben des Steuerkontos.
            paare.append((zeile.get("aufwand_konto"), _Ziel(kz_b, "bemessung", -1, kat) if kz_b else None))
            paare.append((zeile.get("steuer_konto"),
                          _Ziel(kz_s or kz_b, "steuer", 1, kat) if (kz_s or kz_b) else None))
        paare.append((zeile.get("vorsteuer_konto"), _Ziel(kz_v, "steuer", -1, kat) if kz_v else None))
    return [(str(k).strip(), z) for k, z in paare if k and str(k).strip() and z]


def _anzahlungskonten(db: Session, tenant_id: str, zuordnungen: list[dict[str, Any]], am: date) -> set[str]:
    """Erloeskonten der freigegebenen Anzahlungsschluessel - bewusst ohne Kennzahl (Fall 19, Kz 41/42 erst mit der
    Ausfuehrung); sie sind keine Klaerung "Konto ohne Kennzahl"."""
    codes = sorted({str(z["anzahlung_steuerschluessel"]) for z in zuordnungen if z.get("anzahlung_steuerschluessel")})
    if not codes:
        return set()
    return {str(k).strip() for (k,) in db.execute(text(
        "SELECT revenue_account FROM domain_erp.tax_keys WHERE tenant_id = :t AND code = ANY(:c) "
        "AND gueltig_von <= :am AND (gueltig_bis IS NULL OR gueltig_bis >= :am)"),
        {"t": tenant_id, "c": codes, "am": am}).all() if k}


def _steuerkonten_aus_schluesseln(db: Session, tenant_id: str, beginn: date, ende: date) -> set[str]:
    """Erwartete Steuer- und Erlöskonten aus den im Monat gültigen Steuerschlüsseln."""
    zeilen = db.execute(text("""
        SELECT credit_account, debit_account, revenue_account
        FROM domain_erp.tax_keys
        WHERE tenant_id = :t AND gueltig_von <= :ende
          AND (gueltig_bis IS NULL OR gueltig_bis >= :beginn)
    """), {"t": tenant_id, "beginn": beginn, "ende": ende})
    return {str(konto).strip() for zeile in zeilen for konto in zeile if konto and str(konto).strip()}


def _folgemonat(periode: str) -> str:
    jahr, monat = int(periode[:4]), int(periode[5:7])
    return f"{jahr + monat // 12:04d}-{monat % 12 + 1:02d}"


def _kz42_dreieck(db: Session, tenant_id: str, ps: list[str], konten: set[str]) -> tuple[Decimal, list[str]]:
    """Kz 42 nach Ausfuehrungsmonat (§ 18b Satz 3 UStG) aus den ZM-Nachweisen, dazu der Abgleich mit der Fibu.

    Unbestaetigte Rechnungen erscheinen auch im Monat vor ihrer Buchung als Klaerung: dort fehlt der Umsatz, wenn die
    Rechnung erst im Folgemonat der Ausfuehrung gestellt wurde.
    """
    from app.finance.steuerfindung.zusammenfassende_meldung import _meldedaten

    betrag = sum((z.bemessungsgrundlage for z in _meldedaten(db, tenant_id, ps)[1] if z.meldeart == "dreieck"), NULL)
    if not konten:
        return NULL, [f"Kennzahl 42: {betrag:.2f} EUR Dreiecksgeschaefte sind nach Ausfuehrungsmonat zu melden, im "
                      "Zeitraum ist aber keine Steuerzuordnung mit Kennzahl 42 freigegeben."] if betrag else []

    werte = {"t": tenant_id, "ps": ps, "fenster": [*ps, _folgemonat(ps[-1])], "konten": sorted(konten),
             "vortrag": SALDENVORTRAG}
    belege = db.execute(text("""
        WITH buchungen AS (
            SELECT p.header_id, je.period, jel.credit_amount - jel.debit_amount AS betrag
            FROM (SELECT DISTINCT tenant_id, header_id, journal_entry_id FROM domain_docflow.document_postings) p
            JOIN domain_erp.journal_entries je ON je.tenant_id = p.tenant_id AND je.id = p.journal_entry_id
            JOIN domain_erp.journal_entry_lines jel ON jel.journal_entry_id = je.id
            JOIN domain_erp.chart_of_accounts coa ON coa.id = jel.account_id AND coa.tenant_id = je.tenant_id
            WHERE p.tenant_id = :t AND je.status IN ('posted', 'reversed') AND coa.account_number = ANY(:konten)
        ), gebucht AS (
            SELECT header_id, SUM(betrag) AS betrag, MIN(period) AS periode,
                   bool_or(period = ANY(:fenster)) AS im_fenster
            FROM buchungen GROUP BY header_id
        ), nachweise AS (
            SELECT n.position_id, COALESCE(b.meldeart, n.meldeart) AS meldeart,
                   COALESCE(b.meldemonat, n.meldemonat) AS meldemonat,
                   COALESCE(b.bemessungsgrundlage, n.bemessungsgrundlage) AS betrag
            FROM domain_erp.zm_belegnachweise n
            LEFT JOIN LATERAL (
                SELECT meldeart, meldemonat, bemessungsgrundlage FROM domain_erp.zm_belegberichtigungen
                WHERE tenant_id = n.tenant_id AND position_id = n.position_id ORDER BY version DESC LIMIT 1
            ) b ON true
            WHERE n.tenant_id = :t
            UNION ALL
            SELECT e.aenderung_position_id, COALESCE(b.meldeart, e.meldeart), e.meldemonat, e.differenz
            FROM domain_erp.zm_entgeltaenderungen e
            LEFT JOIN LATERAL (
                SELECT meldeart FROM domain_erp.zm_belegberichtigungen
                WHERE tenant_id = e.tenant_id AND position_id = e.position_id ORDER BY version DESC LIMIT 1
            ) b ON true
            WHERE e.tenant_id = :t
        ), bestaetigt AS (
            SELECT i.header_id, SUM(n.betrag) AS betrag, bool_or(n.meldemonat = ANY(:ps)) AS im_zeitraum
            FROM nachweise n
            JOIN domain_docflow.document_items i ON i.tenant_id = :t AND i.id = n.position_id
            WHERE n.meldeart = 'dreieck' GROUP BY i.header_id
        )
        SELECT h.doc_number, g.periode, COALESCE(g.betrag, 0) AS gebucht, COALESCE(n.betrag, 0) AS bestaetigt,
               n.header_id IS NOT NULL AS hat_nachweis
        FROM gebucht g FULL JOIN bestaetigt n ON n.header_id = g.header_id
        JOIN domain_docflow.document_headers h ON h.tenant_id = :t AND h.id = COALESCE(g.header_id, n.header_id)
        WHERE (g.im_fenster OR n.im_zeitraum) AND COALESCE(g.betrag, 0) <> COALESCE(n.betrag, 0)
        ORDER BY 2, 1
    """), werte).all()
    klaerungen = [
        f"Kennzahl 42: Beleg {nummer} (gebucht {periode or '-'}) weicht vom Nachweis ab - gebucht {gebucht:.2f}, für die "
        f"ZM bestätigt {bestaetigt:.2f} EUR. Restbetrag, Storno oder Berichtigung klären." if hat_nachweis else
        f"Kennzahl 42: Für Beleg {nummer} (gebucht {periode}, {gebucht:.2f} EUR) fehlt der Ausführungsnachweis - "
        "Meldemonat nach § 18b Satz 3 UStG nicht bestimmbar, Betrag nicht in Kennzahl 42 enthalten."
        for nummer, periode, gebucht, bestaetigt, hat_nachweis in belege
    ]
    ohne_beleg = db.execute(text("""
        SELECT je.period, SUM(jel.credit_amount - jel.debit_amount)
        FROM domain_erp.journal_entry_lines jel
        JOIN domain_erp.journal_entries je ON je.id = jel.journal_entry_id
        JOIN domain_erp.chart_of_accounts coa ON coa.id = jel.account_id AND coa.tenant_id = je.tenant_id
        WHERE je.tenant_id = :t AND je.status IN ('posted', 'reversed') AND je.period = ANY(:ps)
          AND je.source IS DISTINCT FROM :vortrag AND coa.account_number = ANY(:konten)
          AND NOT EXISTS (SELECT 1 FROM domain_docflow.document_postings p
                          WHERE p.tenant_id = je.tenant_id AND p.journal_entry_id = je.id)
        GROUP BY je.period HAVING SUM(jel.credit_amount - jel.debit_amount) <> 0 ORDER BY 1
    """), werte).all()
    klaerungen += [f"{periode}: Kennzahl 42: {summe:.2f} EUR sind ohne Beleg gebucht - ohne Ausführungsnachweis nicht in "
                   "Kennzahl 42 enthalten." for periode, summe in ohne_beleg]
    return betrag, klaerungen


def berechne(db: Session, tenant_id: str, zeitraum: str) -> Voranmeldung:
    """Voranmeldung des Zeitraums (``YYYY-MM`` oder ``YYYY-Qn``) nach den freigegebenen Zuordnungen."""
    ps = perioden(zeitraum)
    zeilen: dict[str, dict[str, Any]] = {}
    klaerungen: list[str] = []
    hinweise: list[str] = []
    umsatz_netto = NULL
    freigegeben_gesamt: set[tuple[str, str]] = set()
    perioden_ohne_freigabe: list[str] = []
    plausibel: dict[str, list[tuple[str, date]]] = {}
    kz_41_42: set[str] = set()
    kz_42_konten: set[str] = set()

    for periode in ps:
        am = _monatserster(periode)
        zuordnungen = _freigegeben(db, tenant_id, am)
        if not zuordnungen:
            perioden_ohne_freigabe.append(periode)
        freigegeben_gesamt |= {(z["kategorie"], z["richtung"]) for z in zuordnungen}
        je_konto: dict[str, set[_Ziel]] = {}
        erloeskonten: set[str] = set()
        for z in zuordnungen:
            for konto, ziel in ziele(z):
                je_konto.setdefault(konto, set()).add(ziel)
                if z["richtung"] == "verkauf" and ziel.feld == "bemessung":
                    erloeskonten.add(konto)
                    if ziel.kennzahl in ("41", "42"):
                        kz_41_42.add(konto)
                    if ziel.kennzahl == "42":
                        kz_42_konten.add(konto)
            if z["richtung"] == "verkauf" and kategorie(z["kategorie"]).art == Art.STEUERPFLICHTIG and z.get("kz_bemessung"):
                plausibel.setdefault(z["kz_bemessung"], []).append((z["kategorie"], am))
        salden = kontensalden(db, tenant_id, [periode])
        if zuordnungen:
            monatsende = am.replace(day=monthrange(am.year, am.month)[1])
            erwartet = (_steuerkonten_aus_schluesseln(db, tenant_id, am, monatsende)
                        - _anzahlungskonten(db, tenant_id, zuordnungen, am))
            for konto in sorted(erwartet.intersection(salden).difference(je_konto)):
                if salden[konto] != (NULL, NULL):
                    klaerungen.append(
                        f"{periode}: Bebuchtes Steuer- oder Erlöskonto {konto} hat keine freigegebene Kennzahl."
                    )
        for konto, zielmenge in sorted(je_konto.items()):
            soll, haben = salden.get(konto, (NULL, NULL))
            if (soll, haben) == (NULL, NULL):
                continue
            if len({(ziel.kennzahl, ziel.feld, ziel.vorzeichen) for ziel in zielmenge}) > 1:
                klaerungen.append(
                    f"{periode}: Konto {konto} ist mehreren Kennzahlen zugeordnet "
                    f"({', '.join(sorted({z.kategorie for z in zielmenge}))}); die Buchungen lassen sich nicht zuordnen.")
                continue
            ziel = next(iter(zielmenge))
            betrag = (haben - soll) if ziel.vorzeichen > 0 else (soll - haben)
            if ziel.feld == "bemessung" and konto in erloeskonten:
                umsatz_netto += betrag
            eintrag = zeilen.setdefault(ziel.kennzahl, {"bemessung": None, "steuer": None, "konten": set(),
                                                         "kategorien": set()})
            eintrag[ziel.feld] = (eintrag[ziel.feld] or NULL) + betrag
            eintrag["konten"].add(konto)
            eintrag["kategorien"] |= {z.kategorie for z in zielmenge}

    from app.finance.steuerfindung.anzahlung import ustva_klaerungen

    klaerungen += ustva_klaerungen(db, tenant_id, ps, kz_41_42)

    # Kz 42 folgt dem Ausfuehrungsmonat, nicht der Buchungsperiode; die Fibu-Buchung bleibt im Rechnungsmonat.
    if freigegeben_gesamt:
        kz42, kz42_klaerungen = _kz42_dreieck(db, tenant_id, ps, kz_42_konten)
        klaerungen += kz42_klaerungen
        gebucht = (zeilen.pop("42", None) or {}).get("bemessung") or NULL
        umsatz_netto += kz42 - gebucht
        if kz42:
            zeilen["42"] = {"bemessung": kz42, "steuer": None, "konten": set(kz_42_konten),
                            "kategorien": {"EU_TRIANGULAR_INTERMEDIARY_SALE"}}

    if not freigegeben_gesamt:
        hinweise.append("Keine freigegebene Steuerzuordnung im Zeitraum - die Voranmeldung nach Steuerzuordnungen ist "
                        "nicht aktiv. Massgeblich bleibt die Vorberechnung nach Steuerschluesseln.")

    for kz, faelle in plausibel.items():
        eintrag = zeilen.get(kz)
        if not eintrag or eintrag["bemessung"] is None or eintrag["steuer"] is None:
            continue
        kat, am = faelle[-1]
        art = kategorie(kat).satzart
        prozent = steuersatz(db, tenant_id, art, am) if art else None
        if prozent is None:
            continue
        erwartet = eintrag["bemessung"] * prozent / Decimal("100")
        if abs(erwartet - eintrag["steuer"]) > max(Decimal("1.00"), abs(erwartet) * Decimal("0.002")):
            klaerungen.append(f"Kennzahl {kz}: gebuchte Umsatzsteuer {eintrag['steuer']:.2f} passt nicht zu "
                              f"{prozent.normalize():f} % von {eintrag['bemessung']:.2f}.")

    liste = [
        Kennzahlzeile(
            kennzahl=kz, bezeichnung=BEZEICHNUNG.get(kz, f"Kennzahl {kz}"),
            bemessungsgrundlage=None if e["bemessung"] is None else e["bemessung"].quantize(CENT),
            bemessungsgrundlage_volle_euro=None if e["bemessung"] is None else
            e["bemessung"].quantize(EURO, rounding=ROUND_DOWN),
            steuer=None if e["steuer"] is None else e["steuer"].quantize(CENT),
            konten=sorted(e["konten"]), kategorien=sorted(e["kategorien"]),
        )
        for kz, e in sorted(zeilen.items(), key=lambda p: (p[0] in VORSTEUER, int(p[0]) if p[0].isdigit() else 0))
    ]
    umsatzsteuer = sum((z.steuer or NULL for z in liste if z.kennzahl not in VORSTEUER), NULL)
    vorsteuer = sum((z.steuer or NULL for z in liste if z.kennzahl in VORSTEUER), NULL)
    stand = buchungsstand(db, tenant_id, ps)
    return Voranmeldung(
        zeitraum=zeitraum, perioden=ps, zeilen=liste, umsatz_netto=umsatz_netto.quantize(CENT),
        umsatzsteuer=umsatzsteuer.quantize(CENT),
        vorsteuer=vorsteuer.quantize(CENT), zahllast=(umsatzsteuer - vorsteuer).quantize(CENT),
        klaerungen=klaerungen, hinweise=hinweise, freigegebene_zuordnungen=len(freigegeben_gesamt),
        gebuchte_buchungen=stand["gebucht"], offene_entwuerfe=stand["entwurf"],
        perioden_ohne_freigabe=perioden_ohne_freigabe,
    )


class Journalzeile(BaseModel):
    buchungsdatum: Optional[date] = None
    periode: str
    buchungsnummer: Optional[str] = None
    beleg: Optional[str] = None
    belegart: Optional[str] = None
    buchungstext: Optional[str] = None
    konto: str
    soll: Decimal
    haben: Decimal
    kennzahlen: list[str]
    status: str


def steuerjournal(db: Session, tenant_id: str, zeitraum: str, limit: int = 500) -> list[Journalzeile]:
    """Jede gebuchte Zeile auf einem Konto der freigegebenen Zuordnungen - der Nachweis hinter der Voranmeldung."""
    ps = perioden(zeitraum)
    kennzahlen_je_konto: dict[str, set[str]] = {}
    for periode in ps:
        for z in _freigegeben(db, tenant_id, _monatserster(periode)):
            for konto, ziel in ziele(z):
                kennzahlen_je_konto.setdefault(konto, set()).add(ziel.kennzahl)
    if not kennzahlen_je_konto:
        return []
    zeilen = db.execute(text(
        """
        SELECT je.posting_date AS datum, je.period AS periode, je.entry_number AS nummer, COALESCE(je.document_number, je.reference) AS beleg,
               je.document_type AS belegart, COALESCE(jel.description, je.description) AS text,
               coa.account_number AS konto, jel.debit_amount AS soll, jel.credit_amount AS haben, je.status AS status
        FROM domain_erp.journal_entry_lines jel
        JOIN domain_erp.journal_entries je ON je.id = jel.journal_entry_id
        JOIN domain_erp.chart_of_accounts coa ON coa.id = jel.account_id AND coa.tenant_id = je.tenant_id
        WHERE je.tenant_id = :tid AND je.status IN ('posted', 'reversed') AND je.period = ANY(:ps)
          AND je.source IS DISTINCT FROM :vortrag AND coa.account_number = ANY(:konten)
        ORDER BY je.period, je.posting_date, je.entry_number, jel.line_number
        """),
        {"tid": tenant_id, "ps": ps, "vortrag": SALDENVORTRAG, "konten": sorted(kennzahlen_je_konto)},
    ).mappings().fetchmany(max(1, min(limit, 5000)))
    return [
        Journalzeile(
            buchungsdatum=z["datum"].date() if hasattr(z["datum"], "date") else z["datum"], periode=z["periode"],
            buchungsnummer=z["nummer"], beleg=z["beleg"], belegart=z["belegart"], buchungstext=z["text"],
            konto=str(z["konto"]), soll=Decimal(str(z["soll"] or 0)), haben=Decimal(str(z["haben"] or 0)),
            kennzahlen=sorted(kennzahlen_je_konto.get(str(z["konto"]), set())), status=z["status"],
        )
        for z in zeilen
    ]
