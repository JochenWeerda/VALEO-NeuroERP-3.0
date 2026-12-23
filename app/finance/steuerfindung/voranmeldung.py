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


_SQL_KZ42_NACHWEISE = """
    -- Wirksame ZM-Nachweise im Dreiecksgeschaeft. Zwei getrennte Rechtsgruende (Arbeitsauftrag #490, Punkt 4):
    -- * § 18b UStG - Berichtigung der urspruenglichen Meldung: die juengste Fassung ersetzt Meldemonat und Betrag der
    --   Position selbst (zm_belegberichtigungen); der Betrag bleibt beim urspruenglichen Beleg.
    -- * § 17 UStG - spaetere Entgeltaenderung (Rabatt, Skonto, Bonus, Nachberechnung): eigener Beleg, eigener Monat
    --   der Aenderung (zm_entgeltaenderungen), nie im Ursprungsmonat und nie durch eine Berichtigung verschoben.
    SELECT n.position_id, i.header_id, 'beleg' AS art, COALESCE(b.version, 0) AS fassung,
           COALESCE(b.meldeart, n.meldeart) AS meldeart,
           COALESCE(b.meldemonat, n.meldemonat) AS meldemonat,
           COALESCE(b.bemessungsgrundlage, n.bemessungsgrundlage) AS betrag
    FROM domain_erp.zm_belegnachweise n
    JOIN domain_docflow.document_items i ON i.tenant_id = n.tenant_id AND i.id = n.position_id
    LEFT JOIN LATERAL (
        SELECT version, meldeart, meldemonat, bemessungsgrundlage FROM domain_erp.zm_belegberichtigungen
        WHERE tenant_id = n.tenant_id AND position_id = n.position_id ORDER BY version DESC LIMIT 1
    ) b ON true
    WHERE n.tenant_id = :t
    UNION ALL
    SELECT e.aenderung_position_id, i.header_id, 'entgeltaenderung', 0, COALESCE(b.meldeart, e.meldeart), e.meldemonat,
           e.differenz
    FROM domain_erp.zm_entgeltaenderungen e
    JOIN domain_docflow.document_items i ON i.tenant_id = e.tenant_id AND i.id = e.aenderung_position_id
    LEFT JOIN LATERAL (
        SELECT meldeart FROM domain_erp.zm_belegberichtigungen
        WHERE tenant_id = e.tenant_id AND position_id = e.position_id ORDER BY version DESC LIMIT 1
    ) b ON true
    WHERE e.tenant_id = :t
"""

_SQL_KZ42_BUCHUNGEN = """
    -- Jede gebuchte Zeile auf einem Konto, das irgendwann einer freigegebenen Kz-42-Zuordnung gehoerte; ob sie in
    -- ihrer Periode zaehlt, entscheidet die dann gueltige Zuordnung (Punkt 3).
    SELECT je.id AS buchung, je.entry_number, COALESCE(je.period, to_char(je.entry_date, 'YYYY-MM')) AS period,
           coa.account_number AS konto,
           jel.credit_amount - jel.debit_amount AS betrag,
           (SELECT p.header_id FROM domain_docflow.document_postings p
            WHERE p.tenant_id = je.tenant_id AND p.journal_entry_id = je.id LIMIT 1) AS header_id
    FROM domain_erp.journal_entry_lines jel
    JOIN domain_erp.journal_entries je ON je.id = jel.journal_entry_id
    JOIN domain_erp.chart_of_accounts coa ON coa.id = jel.account_id AND coa.tenant_id = je.tenant_id
    WHERE je.tenant_id = :t AND je.status IN ('posted', 'reversed') AND je.source IS DISTINCT FROM :vortrag
      AND coa.account_number = ANY(:konten)
"""

_SQL_KZ42_AUSFUEHRUNG = """
    -- Ausfuehrungsmonat aus der Belegkette (Punkt 1): Lieferscheine der Rechnungspositionen, sonst der Liefertermin
    -- des Belegs. Teillieferungen ergeben mehrere Monate.
    SELECT h.id AS header_id, to_char(lh.document_date, 'YYYY-MM') AS monat, 'Lieferschein ' || lh.doc_number AS quelle
    FROM domain_docflow.document_headers h
    JOIN domain_docflow.document_links l ON l.tenant_id = h.tenant_id AND l.to_header_id = h.id
         AND l.relation_type = 'delivery_to_invoice'
    JOIN domain_docflow.document_headers lh ON lh.tenant_id = l.tenant_id AND lh.id = l.from_header_id
         AND lh.deleted_at IS NULL AND lh.document_date IS NOT NULL
    WHERE h.tenant_id = :t AND h.id::text = ANY(:koepfe)
    UNION
    SELECT h.id, left(h.bausteine #>> '{lieferung,liefertermin}', 7), 'Liefertermin'
    FROM domain_docflow.document_headers h
    WHERE h.tenant_id = :t AND h.id::text = ANY(:koepfe)
      AND h.bausteine #>> '{lieferung,liefertermin}' ~ '^[0-9]{4}-[0-9]{2}'
"""


def _kz42_konten_aller_zeiten(db: Session, tenant_id: str) -> set[str]:
    return {str(k).strip() for (k,) in db.execute(text(
        "SELECT DISTINCT erloes_konto FROM domain_erp.steuerzuordnungen WHERE tenant_id = :t "
        "AND freigabe = 'freigegeben' AND richtung = 'verkauf' AND kz_bemessung = '42' AND erloes_konto IS NOT NULL"),
        {"t": tenant_id}).all() if k and str(k).strip()}


def kz42_konten(db: Session, tenant_id: str, periode: str, cache: dict[str, set[str]] | None = None) -> set[str]:
    """Erloeskonten, die in der Periode nach der dann gueltigen freigegebenen Zuordnung Kz 42 bedienen."""
    if cache is not None and periode in cache:
        return cache[periode]
    konten = {konto for z in _freigegeben(db, tenant_id, _monatserster(periode)) if z["richtung"] == "verkauf"
              for konto, ziel in ziele(z) if ziel.feld == "bemessung" and ziel.kennzahl == "42"}
    if cache is not None:
        cache[periode] = konten
    return konten


def _kz42_dreieck(db: Session, tenant_id: str, ps: list[str]) -> tuple[Decimal, list[str], list[str]]:
    """Kz 42 nach Ausfuehrungsmonat (§ 18b Satz 3 UStG) aus den ZM-Nachweisen, dazu der Abgleich mit der Fibu.

    Kein starres Zeitfenster: Ein gebuchter Beleg ohne Nachweis erscheint als Klaerung in jedem Monat, in dem er
    ausgefuehrt wurde (Lieferschein, Liefertermin) oder gebucht ist - auch ueber den Jahreswechsel. Gibt
    ``(Betrag, Klaerungen, Hinweise)`` zurueck.
    """
    cache: dict[str, set[str]] = {}
    zeitraum = set(ps)
    klaerungen: list[str] = []
    hinweise: list[str] = []

    nachweise = [dict(r) for r in db.execute(text(_SQL_KZ42_NACHWEISE), {"t": tenant_id}).mappings()
                 if r["meldeart"] == "dreieck"]
    betrag = NULL
    je_monat: dict[str, Decimal] = {}
    for n in nachweise:
        if n["meldemonat"] in zeitraum:
            je_monat[n["meldemonat"]] = je_monat.get(n["meldemonat"], NULL) + n["betrag"]
    for monat, summe in sorted(je_monat.items()):
        if kz42_konten(db, tenant_id, monat, cache):
            betrag += summe
        elif summe:
            klaerungen.append(f"{monat}: Kennzahl 42: {summe:.2f} EUR Dreiecksgeschaefte sind nach Ausfuehrungsmonat "
                              "zu melden, im Monat ist aber keine Steuerzuordnung mit Kennzahl 42 freigegeben.")

    konten = _kz42_konten_aller_zeiten(db, tenant_id)
    gebucht: dict[str, Decimal] = {}
    gebucht_in: dict[str, set[str]] = {}
    direkt: dict[str, tuple[str, str, Decimal]] = {}
    if konten:
        for z in db.execute(text(_SQL_KZ42_BUCHUNGEN), {"t": tenant_id, "konten": sorted(konten),
                                                       "vortrag": SALDENVORTRAG}).mappings():
            if z["konto"] not in kz42_konten(db, tenant_id, z["period"], cache):
                continue  # Konto bediente in dieser Periode keine Kz 42 (Wechsel der Zuordnung)
            if z["header_id"] is None:
                if z["period"] in zeitraum:
                    nr, periode, summe = direkt.get(str(z["buchung"]), (z["entry_number"], z["period"], NULL))
                    direkt[str(z["buchung"])] = (nr, periode, summe + z["betrag"])
                continue
            kopf = str(z["header_id"])
            gebucht[kopf] = gebucht.get(kopf, NULL) + z["betrag"]
            gebucht_in.setdefault(kopf, set()).add(z["period"])

    bestaetigt: dict[str, Decimal] = {}
    gemeldet_in: dict[str, set[str]] = {}
    for n in nachweise:
        kopf = str(n["header_id"])
        bestaetigt[kopf] = bestaetigt.get(kopf, NULL) + n["betrag"]
        gemeldet_in.setdefault(kopf, set()).add(n["meldemonat"])

    abweichend = sorted(k for k in set(gebucht) | set(bestaetigt) if gebucht.get(k, NULL) != bestaetigt.get(k, NULL))
    ausfuehrung: dict[str, list[tuple[str, str]]] = {}
    # Belegkette fuer abweichende Belege und fuer jeden Belegnachweis: eine Abweichung des Meldemonats betrifft auch
    # die Liefermonate, nicht nur den Meldemonat.
    pruefen = sorted(set(abweichend) | {str(n["header_id"]) for n in nachweise if n["art"] == "beleg"})
    if pruefen:
        for r in db.execute(text(_SQL_KZ42_AUSFUEHRUNG), {"t": tenant_id, "koepfe": pruefen}).mappings():
            ausfuehrung.setdefault(str(r["header_id"]), []).append((r["monat"], r["quelle"]))
        nummern = dict(db.execute(text("SELECT id::text, doc_number FROM domain_docflow.document_headers "
                                       "WHERE tenant_id = :t AND id::text = ANY(:k)"), {"t": tenant_id, "k": pruefen}).all())
    else:
        nummern = {}

    for kopf in abweichend:
        monate_ausfuehrung = sorted({m for m, _ in ausfuehrung.get(kopf, [])})
        betroffen = gebucht_in.get(kopf, set()) | gemeldet_in.get(kopf, set()) | set(monate_ausfuehrung)
        if not betroffen & zeitraum:
            continue
        nummer, perioden_text = nummern.get(kopf, kopf), ", ".join(sorted(gebucht_in.get(kopf, set()))) or "-"
        if kopf in bestaetigt:
            klaerungen.append(
                f"Kennzahl 42: Beleg {nummer} (gebucht {perioden_text}) weicht vom Nachweis ab - gebucht "
                f"{gebucht.get(kopf, NULL):.2f}, für die ZM bestätigt {bestaetigt[kopf]:.2f} EUR. Restbetrag, Storno, "
                "Entgeltänderung (§ 17 UStG) oder Berichtigung (§ 18b UStG) klären.")
        else:
            quelle = ", ".join(sorted({f"{q} {m}" for m, q in ausfuehrung.get(kopf, [])}))
            klaerungen.append(
                f"Kennzahl 42: Für Beleg {nummer} (gebucht {perioden_text}, {gebucht[kopf]:.2f} EUR) fehlt der "
                "Ausführungsnachweis - " + (f"ausgeführt laut {quelle}; erst mit dem Nachweis in Kennzahl 42."
                                           if quelle else "Meldemonat nach § 18b Satz 3 UStG nicht bestimmbar, "
                                           "Betrag nicht in Kennzahl 42 enthalten."))

    # Meldemonat gegen die Belegkette (Abnahme 23.12.2026, Grenze 2): eine Abweichung ist ein Klaerungsfall und
    # sperrt die Uebermittlung, bis eine begruendete Festlegung im Vier-Augen-Prinzip freigegeben ist - gebunden an
    # die Fassung des Nachweises und die damaligen Ausfuehrungsmonate.
    from app.finance.steuerfindung.meldemonat_festlegung import freigegeben

    festgelegt = freigegeben(db, tenant_id)
    for n in nachweise:
        monate = sorted({m for m, _ in ausfuehrung.get(str(n["header_id"]), [])})
        betroffen = {n["meldemonat"], *monate} & zeitraum
        if n["art"] != "beleg" or not monate or n["meldemonat"] in monate or not betroffen:
            continue
        nummer = nummern.get(str(n["header_id"]), n["header_id"])
        if festgelegt.get((str(n["position_id"]), int(n["fassung"]), n["meldemonat"])) == ",".join(monate):
            hinweise.append(f"Kennzahl 42: Beleg {nummer} - Meldemonat {n['meldemonat']} abweichend von der "
                            f"Belegkette ({', '.join(monate)}) begründet festgelegt und freigegeben.")
            continue
        klaerungen.append(
            f"Kennzahl 42: Beleg {nummer} ist für {n['meldemonat']} bestätigt, die Belegkette nennt "
            f"{', '.join(monate)} - Meldemonat begründet festlegen und freigeben lassen (Vier-Augen) oder den "
            f"Nachweis berichtigen (Position {n['position_id']}).")

    klaerungen += [f"{periode}: Kennzahl 42: Buchung {nr or buchung} über {summe:.2f} EUR ist ohne Beleg gebucht - "
                   "ohne Ausführungsnachweis nicht in Kennzahl 42 enthalten."
                   for buchung, (nr, periode, summe) in sorted(direkt.items(), key=lambda p: (p[1][1], str(p[1][0])))
                   if summe]
    return betrag, klaerungen, hinweise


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
        kz42, kz42_klaerungen, kz42_hinweise = _kz42_dreieck(db, tenant_id, ps)
        klaerungen += kz42_klaerungen
        hinweise += kz42_hinweise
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


def abgleich(db: Session, tenant_id: str, jahr: int) -> list[str]:
    """Monats-, Quartals- und Jahreswerte und die ZM stimmen ueberein (Arbeitsauftrag #490, Punkt 8).

    Jede Kennzahl eines Quartals ist die Summe ihrer Monate, das Jahr die Summe der Quartale, Kz 42 eines Quartals
    gleich der Dreieckssumme der ZM. Gibt die Abweichungen zurueck; leer = stimmig.
    """
    from app.finance.steuerfindung.zusammenfassende_meldung import _meldedaten

    def werte(va: Voranmeldung) -> dict[tuple[str, str], Decimal]:
        aus: dict[tuple[str, str], Decimal] = {}
        for z in va.zeilen:
            for feld, wert in (("bemessung", z.bemessungsgrundlage), ("steuer", z.steuer)):
                if wert:
                    aus[(z.kennzahl, feld)] = wert
        aus[("zahllast", "")] = va.zahllast
        return aus

    abweichungen: list[str] = []
    jahr_summe: dict[tuple[str, str], Decimal] = {}
    for quartal in range(1, 5):
        zeitraum = f"{jahr}-Q{quartal}"
        q = werte(berechne(db, tenant_id, zeitraum))
        monate: dict[tuple[str, str], Decimal] = {}
        for periode in perioden(zeitraum):
            for k, v in werte(berechne(db, tenant_id, periode)).items():
                monate[k] = monate.get(k, NULL) + v
        for k in sorted(set(q) | set(monate)):
            if q.get(k, NULL) != monate.get(k, NULL):
                abweichungen.append(f"{zeitraum}: {k[0]} {k[1]} Quartal {q.get(k, NULL):.2f} ungleich Summe der Monate "
                                    f"{monate.get(k, NULL):.2f}.")
            jahr_summe[k] = jahr_summe.get(k, NULL) + q.get(k, NULL)
        zm = sum((z.bemessungsgrundlage for z in _meldedaten(db, tenant_id, perioden(zeitraum))[1]
                  if z.meldeart == "dreieck"), NULL)
        if zm != q.get(("42", "bemessung"), NULL):
            abweichungen.append(f"{zeitraum}: Kennzahl 42 {q.get(('42', 'bemessung'), NULL):.2f} ungleich ZM "
                                f"Dreiecksgeschaefte {zm:.2f}.")
    monate_jahr: dict[tuple[str, str], Decimal] = {}
    for monat in range(1, 13):
        for k, v in werte(berechne(db, tenant_id, f"{jahr}-{monat:02d}")).items():
            monate_jahr[k] = monate_jahr.get(k, NULL) + v
    for k in sorted(set(jahr_summe) | set(monate_jahr)):
        if jahr_summe.get(k, NULL) != monate_jahr.get(k, NULL):
            abweichungen.append(f"{jahr}: {k[0]} {k[1]} Summe der Quartale {jahr_summe.get(k, NULL):.2f} ungleich Summe "
                                f"der Monate {monate_jahr.get(k, NULL):.2f}.")
    return abweichungen
