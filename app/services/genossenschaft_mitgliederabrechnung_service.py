"""Mitgliederabrechnung einer eG: Dividende und Rückvergütung je Mitglied, Steuerabzug, Zuschreibung, Auszahlung
(M3, ADR-087, Schnitt 6).

* **Rückvergütung** (je Mitglied aus dem Rückvergütungsbeschluss nach Sparten): kein Kapitalertrag, kein Steuerabzug.
  Zugeschrieben wird nach Satzung § 42a (Zuschreibungssatz bis zur Volleinzahlung).
* **Dividende** (je Mitglied aus dem Nebenbuch, Satzung § 43): Kapitalertragsteuer, Solidaritaetszuschlag und
  Kirchensteuer nach dem Steuerprofil des Mitglieds (Freistellungsauftrag im Kalenderjahr des Zuflusses,
  NV-Bescheinigung). Zugeschrieben wird der Nettobetrag bis zum vollen Anteil bzw. zur Wiederauffuellung - der
  Steuerabzug ist auch bei Zuschreibung abzufuehren (fachlicher Pruefpunkt, ADR-087).
* Die Luecke im Geschaeftsguthaben wird zuerst von der Rückvergütung, dann von der Dividende gefuellt.

Die Auszahlung bucht Hauptbuch und Nebenbuch in einem Schritt; danach stimmen beide wieder ab.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError
from app.core.uuid7 import uuid7
from app.finance.ergebnisverwendung import NULL, Steuerprofil, dividende_je_mitglied, steuerabzug, teile_gutschrift
from app.finance.geschaeftsjahr import geschaeftsjahr
from app.services import genossenschaft_nebenbuch_service as nebenbuch
from app.services import genossenschaft_satzung_service as satzung

ABRECHNUNGEN = "domain_shared.geno_mitgliederabrechnungen"
STEUERPROFILE = "domain_shared.geno_steuerprofile"
QUELLE = "geno_ergebnisverwendung"


@dataclass(frozen=True)
class Profil:
    steuer: Steuerprofil
    hinweis: str | None


def _steuerprofil(db: Session, tenant_id: str, mitglied: str, zufluss: date) -> Profil:
    zeile = db.execute(text(
        f"SELECT kirchensteuersatz, freistellungsauftrag, nv_bescheinigung_bis, kirchensteuermerkmal_abgefragt "  # nosec B608  # reviewed-safe: Tabellenname ist ein Code-Literal
        f"FROM {STEUERPROFILE} WHERE tenant_id = :t AND mitglieds_id = :m AND gueltig_ab <= :am "
        "ORDER BY gueltig_ab DESC LIMIT 1"), {"t": tenant_id, "m": mitglied, "am": zufluss}).first()
    if zeile is None:
        return Profil(Steuerprofil(), "kein Steuerprofil: ohne Freistellung, ohne Kirchensteuer - pruefen")
    satz, freistellung, nv_bis, abgefragt = zeile
    verbraucht = db.execute(text(
        f"SELECT COALESCE(SUM(freigestellt), 0) FROM {ABRECHNUNGEN} WHERE tenant_id = :t AND mitglieds_id = :m "  # nosec B608  # reviewed-safe: Tabellenname ist ein Code-Literal
        "AND art = 'DIVIDENDE' AND EXTRACT(YEAR FROM zufluss_datum) = :jahr"),
        {"t": tenant_id, "m": mitglied, "jahr": zufluss.year}).scalar()
    return Profil(Steuerprofil(kirchensteuersatz=Decimal(str(satz)).normalize() if satz else NULL,
                               freistellung_rest=max(Decimal(str(freistellung)) - Decimal(str(verbraucht)), NULL),
                               nv_bescheinigung=bool(nv_bis and nv_bis >= zufluss)),
                  None if abgefragt else "Kirchensteuermerkmal nicht abgefragt (§ 51a Abs. 2c EStG) - pruefen")


def setze_steuerprofil(db: Session, tenant_id: str, mitglied: str, *, gueltig_ab: date, akteur: str,
                       kirchensteuersatz: Decimal = NULL, freistellungsauftrag: Decimal = NULL,
                       nv_bescheinigung_bis: date | None = None, kirchensteuermerkmal_abgefragt: bool = False) -> None:
    db.execute(text(
        f"INSERT INTO {STEUERPROFILE} (tenant_id, mitglieds_id, gueltig_ab, kirchensteuersatz, freistellungsauftrag, "  # nosec B608  # reviewed-safe: Tabellenname ist ein Code-Literal
        "nv_bescheinigung_bis, kirchensteuermerkmal_abgefragt, erfasst_von) VALUES (:t, :m, :ab, :k, :f, :nv, :q, :von)"),
        {"t": tenant_id, "m": mitglied, "ab": gueltig_ab, "k": kirchensteuersatz, "f": freistellungsauftrag,
         "nv": nv_bescheinigung_bis, "q": kirchensteuermerkmal_abgefragt, "von": akteur})
    db.commit()


def abrechnungen(db: Session, tenant_id: str, lauf_id: str) -> list[dict]:
    return [dict(z) for z in db.execute(text(
        f"SELECT * FROM {ABRECHNUNGEN} WHERE tenant_id = :t AND lauf_id = :l ORDER BY mitglieds_id, art"),  # nosec B608  # reviewed-safe: Tabellenname ist ein Code-Literal
        {"t": tenant_id, "l": lauf_id}).mappings()]


def erstelle(db: Session, tenant_id: str, lauf: dict) -> list[dict]:
    """Rechnet und speichert die Einzelabrechnungen; die Summen muessen den gebuchten Verbindlichkeiten gleichen."""
    jahr = lauf["geschaeftsjahr"]
    gj = geschaeftsjahr(db, tenant_id, jahr)
    profil = satzung.profil_am(db, tenant_id, gj.ende).profil
    beschluss = lauf["beschluss"]
    from app.services.genossenschaft_ergebnisverwendung_service import zuflusstag

    zufluss = zuflusstag(beschluss)
    eingaben = beschluss["eingaben"]
    verwendung = beschluss["verwendung"]
    konten = {k.mitglieds_id: k for k in nebenbuch.konten(db, tenant_id, zufluss)}
    luecke = {m: [k.offene_einzahlung, k.verlustminderung] for m, k in konten.items()}
    zeilen: list[dict] = []

    rv_beschluss = (lauf["eingaben"] or {}).get("rueckverguetung_beschluss")
    if rv_beschluss and lauf.get("rueckverguetung_journal_id"):
        je: dict[str, Decimal] = defaultdict(lambda: NULL)
        for p in rv_beschluss["berechnung"]["positionen"]:
            je[p["mitglied"]] += Decimal(p["brutto"])
        for mitglied, brutto in sorted(je.items()):
            offen, verlust = luecke.get(mitglied, [NULL, NULL])
            teil = teile_gutschrift(brutto, offene_einzahlung=offen, verlustminderung=verlust,
                                    bis_volleinzahlung=profil.rueckverguetung_zuschreibung_bis_volleinzahlung,
                                    wiederauffuellung=False, zuschreibungssatz=profil.rueckverguetung_zuschreibungssatz)
            luecke[mitglied] = [max(offen - teil.zuschreibung, NULL), verlust]
            zeilen.append({"mitglieds_id": mitglied, "art": "RUECKVERGUETUNG", "basis": brutto, "satz": Decimal("1"),
                           "brutto": brutto, "freigestellt": NULL, "kapitalertragsteuer": NULL,
                           "solidaritaetszuschlag": NULL, "kirchensteuer": NULL, "netto": brutto,
                           "zuschreibung": teil.zuschreibung, "auszahlung": teil.auszahlung, "hinweis": None})
    elif Decimal(str(eingaben.get("rueckverguetung") or "0")) > NULL:
        raise ConflictError("Die Rückvergütung wurde ohne Sparten beschlossen - je Mitglied nicht abrechenbar.")

    dividende = Decimal(str(verwendung["dividende"]))
    if dividende > NULL:
        if eingaben.get("dividendenbasis_quelle") != "nebenbuch":
            raise ConflictError("Die Dividendenbasis wurde von Hand angegeben - je Mitglied nicht abrechenbar.")
        satz = Decimal(str(eingaben["dividendensatz"]))
        basen = nebenbuch.dividendenbasen(db, tenant_id, gj, profil)
        je_mitglied = dividende_je_mitglied(satz, basen)
        if sum(je_mitglied.values(), NULL) != dividende:
            raise ConflictError("Die Mitgliederdividenden ergeben nicht die beschlossene Dividende - das Nebenbuch "
                                "hat sich seit dem Beschluss geaendert.")
        for mitglied, brutto in sorted(je_mitglied.items()):
            if brutto <= NULL:
                continue
            steuerprofil = _steuerprofil(db, tenant_id, mitglied, zufluss)
            abzug = steuerabzug(brutto, steuerprofil.steuer)
            offen, verlust = luecke.get(mitglied, [NULL, NULL])
            teil = teile_gutschrift(abzug.netto, offene_einzahlung=offen, verlustminderung=verlust,
                                    bis_volleinzahlung=profil.dividende_zuschreibung_bis_volleinzahlung,
                                    wiederauffuellung=profil.dividende_wiederauffuellung)
            zeilen.append({"mitglieds_id": mitglied, "art": "DIVIDENDE", "basis": basen[mitglied], "satz": satz,
                           "brutto": brutto, "freigestellt": abzug.freigestellt,
                           "kapitalertragsteuer": abzug.kapitalertragsteuer,
                           "solidaritaetszuschlag": abzug.solidaritaetszuschlag, "kirchensteuer": abzug.kirchensteuer,
                           "netto": abzug.netto, "zuschreibung": teil.zuschreibung, "auszahlung": teil.auszahlung,
                           "hinweis": steuerprofil.hinweis})
    if not zeilen:
        raise ConflictError("Nichts abzurechnen - weder Dividende noch Rückvergütung je Mitglied.")
    for z in zeilen:
        db.execute(text(
            f"INSERT INTO {ABRECHNUNGEN} (id, tenant_id, lauf_id, mitglieds_id, art, zufluss_datum, basis, satz, "  # nosec B608  # reviewed-safe: Tabellenname ist ein Code-Literal
            "brutto, freigestellt, kapitalertragsteuer, solidaritaetszuschlag, kirchensteuer, netto, zuschreibung, "
            "auszahlung, hinweis) VALUES (:id, :t, :l, :mitglieds_id, :art, :zufluss, :basis, :satz, :brutto, "
            ":freigestellt, :kapitalertragsteuer, :solidaritaetszuschlag, :kirchensteuer, :netto, :zuschreibung, "
            ":auszahlung, :hinweis)"), {"id": str(uuid7()), "t": tenant_id, "l": lauf["id"], "zufluss": zufluss, **z})
    return zeilen


def buche_auszahlung(db: Session, tenant_id: str, lauf: dict, tag: date, akteur: str) -> str:
    """Ein Beleg: Verbindlichkeiten an Steuern, Geschaeftsguthaben und Bank; dazu die Zuschreibungen im Nebenbuch."""
    from app.services.finance_transaction_service import FinanceTransactionService
    from app.services.genossenschaft_rueckverguetung_service import _kreditorkonto

    jahr = lauf["geschaeftsjahr"]
    referenz = f"EV-{jahr}-AUSZAHLUNG"
    if db.execute(text("SELECT 1 FROM domain_erp.journal_entries WHERE tenant_id = :t AND source = :q "
                       "AND reference = :r AND status IN ('draft', 'posted', 'reversed')"),
                  {"t": tenant_id, "q": QUELLE, "r": referenz}).first():
        raise ConflictError(f"Die Auszahlung {jahr} ist bereits gebucht.")
    zeilen = abrechnungen(db, tenant_id, lauf["id"])
    if not zeilen:
        raise ConflictError("Keine Mitgliederabrechnung vorhanden.")
    summe: dict[str, Decimal] = defaultdict(lambda: NULL)
    rv_je: dict[str, Decimal] = defaultdict(lambda: NULL)
    for z in zeilen:
        if z["art"] == "DIVIDENDE":
            summe["dividende"] += z["brutto"]
            summe["kapitalertragsteuer"] += z["kapitalertragsteuer"]
            summe["solidaritaetszuschlag"] += z["solidaritaetszuschlag"]
            summe["kirchensteuer"] += z["kirchensteuer"]
        else:
            rv_je[z["mitglieds_id"]] += z["brutto"]
        summe["zuschreibung"] += z["zuschreibung"]
        summe["auszahlung"] += z["auszahlung"]
    if summe["dividende"] != Decimal(str(lauf["beschluss"]["verwendung"]["dividende"])):
        raise ConflictError("Die Abrechnungen ergeben nicht die gebuchte Dividendenverbindlichkeit.")
    dienst = FinanceTransactionService(db, tenant_id, commit_on_success=False)
    konto = dienst.account_id_for_number

    def zeile(rolle: str, soll: Decimal, haben: Decimal, text_: str, **extra) -> dict:
        return {"account_id": konto(satzung.konto_der_rolle(db, tenant_id, rolle)), "debit_amount": str(soll),
                "credit_amount": str(haben), "description": f"{text_} {jahr}", **extra}

    buchung = []
    if summe["dividende"]:
        buchung.append(zeile("dividende_verbindlichkeit", summe["dividende"], NULL, "Dividende"))
    for mitglied, brutto in sorted(rv_je.items()):
        buchung.append(zeile("rueckverguetung_verbindlichkeit", brutto, NULL, "Rückvergütung",
                             partner_konto=_kreditorkonto(db, tenant_id, mitglied)))
    for rolle, text_ in (("kapitalertragsteuer", "Kapitalertragsteuer"), ("solidaritaetszuschlag", "Solidaritaetszuschlag"),
                         ("kirchensteuer", "Kirchensteuer")):
        if summe[rolle]:
            buchung.append(zeile(rolle, NULL, summe[rolle], text_))
    if summe["zuschreibung"]:
        buchung.append(zeile("geschaeftsguthaben", NULL, summe["zuschreibung"], "Zuschreibung Geschaeftsguthaben"))
    if summe["auszahlung"]:
        buchung.append(zeile("bank", NULL, summe["auszahlung"], "Auszahlung an Mitglieder"))
    stichtag = datetime.combine(tag, datetime.min.time())
    try:
        eintrag = dienst.create(f"{referenz}-{tenant_id[:8]}", f"Mitgliederabrechnung {jahr}", stichtag, buchung,
                                reference=referenz, source=QUELLE, document_type="mitgliederabrechnung",
                                period=f"{tag:%Y-%m}", posting_date=stichtag)
        dienst.post(eintrag.id, posted_by=akteur)
        for z in zeilen:
            if z["zuschreibung"] > NULL:
                nebenbuch.schreibe_bewegung(
                    db, tenant_id, z["mitglieds_id"],
                    art="DIVIDENDE_ZUSCHREIBUNG" if z["art"] == "DIVIDENDE" else "RUECKVERGUETUNG_ZUSCHREIBUNG",
                    betrag=z["zuschreibung"], datum=tag, quelle_id=lauf["id"], journal_entry_id=str(eintrag.id),
                    akteur=akteur, bemerkung=f"Mitgliederabrechnung {jahr}")
    except Exception:
        db.rollback()
        raise
    return str(eintrag.id)
