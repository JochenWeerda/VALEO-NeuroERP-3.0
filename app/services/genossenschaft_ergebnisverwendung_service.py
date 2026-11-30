"""Ergebnisverwendungslauf einer eG - Zustaende, Kontrollen und Buchungen (M3, ADR-087, Schnitt 4).

Ein Lauf je Geschaeftsjahr. Die Reihenfolge ist die des Genossenschaftsrechts:

=================  ==============================================================================================
Zustand            Bedeutung / was der Uebergang dorthin tut
=================  ==============================================================================================
ENTWURF            angelegt; Satzungsversion am Ende des Geschaeftsjahres festgehalten
BERECHNET          Vorschlag aus dem Hauptbuch gerechnet (wiederholbar bis zur Aufstellung)
GEPRUEFT           fachlich geprueft - von einer anderen Person als der, die gerechnet hat
RV_BESCHLOSSEN     Vorstand und Aufsichtsrat haben die Rückvergütung beschlossen (Satzung § 42a, vor der Bilanz)
RV_GEBUCHT         die Rückvergütungsbuchung im Geschaeftsjahr ist nachgewiesen (Betrag = Beschluss)
AUFGESTELLT        Jahresabschluss aufgestellt: Mindestzufuehrungen als Vorwegzuweisung im letzten Monat gebucht
                   (§ 268 Abs. 1 HGB); der Monat darf dafuer nicht gesperrt sein
AR_GEPRUEFT        Aufsichtsrat hat geprueft
VORGESCHLAGEN      Verwendungsvorschlag an die Generalversammlung - erzeugt **keine** Dividendenverbindlichkeit
FESTGESTELLT       Generalversammlung hat den Jahresabschluss festgestellt (§ 48 GenG)
BESCHLOSSEN        Generalversammlung hat die Verwendung beschlossen; darf vom Vorschlag abweichen
GEBUCHT            Verwendung im neuen Geschaeftsjahr gebucht (nach dem Saldenvortrag)
ABGERECHNET        Mitgliederabrechnung erstellt (Schnitt 6)
AUSGEZAHLT         Auszahlung bzw. Zuschreibung abgeschlossen (Schnitt 6)
ARCHIVIERT         abgeschlossen
=================  ==============================================================================================

Jede Buchung traegt die Referenz ``EV-<Jahr>-<Schritt>``; ein zweiter Lauf desselben Schritts wird abgewiesen,
Lauf und Zustand sind dabei gesperrt (``FOR UPDATE``). Ein Verlustjahr endet vor der Aufstellung mit dem Hinweis auf
die Verlustdeckung (Schnitt 7) - hier wird kein Verlust verteilt.
"""
from __future__ import annotations

import json
from dataclasses import asdict, fields
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.exceptions import BadRequestError, ConflictError, EntityNotFoundError
from app.core.uuid7 import uuid7
from app.finance.ergebnisverwendung import NULL, Abschlusszahlen, Verwendungsvorschlag, schlage_verwendung_vor
from app.finance.geschaeftsjahr import Geschaeftsjahr, geschaeftsjahr, geschaeftsjahr_am
from app.finance.jahresabschluss import bilanz, guv, kontensalden
from app.services import genossenschaft_satzung_service as satzung

LAEUFE = "domain_shared.geno_ergebnisverwendungen"
PROTOKOLL = "domain_shared.geno_ergebnisverwendung_protokoll"
QUELLE = "geno_ergebnisverwendung"

ZUSTAENDE = ("ENTWURF", "BERECHNET", "GEPRUEFT", "RV_BESCHLOSSEN", "RV_GEBUCHT", "AUFGESTELLT", "AR_GEPRUEFT",
             "VORGESCHLAGEN", "FESTGESTELLT", "BESCHLOSSEN", "GEBUCHT", "ABGERECHNET", "AUSGEZAHLT", "ARCHIVIERT")

#: Rollen, ohne die kein Lauf rechnet - alle werden spaeter gebucht oder gelesen.
PFLICHTROLLEN = ("gesetzliche_ruecklage", "andere_ergebnisruecklagen", "ergebnisverwendung",
                 "gewinnvortrag_vor_verwendung", "gewinnvortrag", "dividende_verbindlichkeit")

#: Eingaben, die nicht aus dem Hauptbuch kommen, sondern beschlossen bzw. (bis Schnitt 6) angegeben werden.
BESCHLUSSFELDER = ("rueckverguetung", "dividendensatz", "dividendenbasis", "weitere_gesetzliche", "weitere_andere")


# --- Ablage --------------------------------------------------------------------------------------------------------

def _json(wert: Any) -> str:
    return json.dumps(wert, default=lambda w: str(w) if isinstance(w, (Decimal, date)) else None)


def _zahlen_aus(daten: dict) -> Abschlusszahlen:
    return Abschlusszahlen(**{f.name: Decimal(str(daten[f.name])) for f in fields(Abschlusszahlen)
                              if daten.get(f.name) is not None})


def _vorschlag_als_dict(v: Verwendungsvorschlag) -> dict:
    daten = asdict(v)
    daten["verwendet"] = v.verwendet
    daten["beschlussfaehig"] = v.beschlussfaehig
    return json.loads(_json(daten))


def _lauf(db: Session, tenant_id: str, jahr: int, *, sperren: bool = False) -> dict:
    zeile = db.execute(text(
        f"SELECT * FROM {LAEUFE} WHERE tenant_id = :t AND geschaeftsjahr = :j"  # nosec B608  # reviewed-safe: Tabellenname ist ein Code-Literal
        + (" FOR UPDATE" if sperren else "")), {"t": tenant_id, "j": jahr}).mappings().first()
    if zeile is None:
        raise EntityNotFoundError("Ergebnisverwendungslauf", str(jahr))
    return dict(zeile)


def _protokolliere(db: Session, lauf: dict, aktion: str, nach: str, akteur: str, bemerkung: str | None = None) -> None:
    db.execute(text(
        f"INSERT INTO {PROTOKOLL} (id, tenant_id, lauf_id, aktion, von_status, nach_status, akteur, bemerkung) "  # nosec B608  # reviewed-safe: Tabellenname ist ein Code-Literal
        "VALUES (:id, :t, :l, :a, :von, :nach, :akteur, :b)"),
        {"id": str(uuid7()), "t": lauf["tenant_id"], "l": lauf["id"], "a": aktion, "von": lauf["status"],
         "nach": nach, "akteur": akteur, "b": bemerkung})


def _setze(db: Session, lauf: dict, aktion: str, nach: str, akteur: str, bemerkung: str | None = None,
           **spalten: Any) -> None:
    zuweisung = ", ".join(f"{name} = CAST(:{name} AS jsonb)" if name in ("eingaben", "vorschlag", "beschluss")
                          else f"{name} = :{name}" for name in spalten)
    werte = {name: (_json(w) if name in ("eingaben", "vorschlag", "beschluss") else w) for name, w in spalten.items()}
    db.execute(text(
        f"UPDATE {LAEUFE} SET status = :nach, geaendert_am = now()"  # nosec B608  # reviewed-safe: Tabellen- und Spaltennamen sind Code-Literale
        + (f", {zuweisung}" if zuweisung else "") + " WHERE id = :id AND tenant_id = :t"),
        {"nach": nach, "id": lauf["id"], "t": lauf["tenant_id"], **werte})
    _protokolliere(db, lauf, aktion, nach, akteur, bemerkung)
    db.commit()


def _verlange(lauf: dict, *erlaubt: str) -> None:
    if lauf["status"] not in erlaubt:
        raise ConflictError(f"Ergebnisverwendung {lauf['geschaeftsjahr']} steht auf {lauf['status']}; erlaubt ist "
                            f"dieser Schritt nur aus {', '.join(erlaubt)}.")


def protokoll(db: Session, tenant_id: str, jahr: int) -> list[dict]:
    lauf = _lauf(db, tenant_id, jahr)
    return [dict(z) for z in db.execute(text(
        f"SELECT aktion, von_status, nach_status, akteur, zeitpunkt, bemerkung FROM {PROTOKOLL} "  # nosec B608  # reviewed-safe: Tabellenname ist ein Code-Literal
        "WHERE tenant_id = :t AND lauf_id = :l ORDER BY zeitpunkt, id"), {"t": tenant_id, "l": lauf["id"]}).mappings()]


def lies(db: Session, tenant_id: str, jahr: int) -> dict:
    return _lauf(db, tenant_id, jahr)


# --- Hauptbuch -----------------------------------------------------------------------------------------------------

def _saldo_der_rolle(db: Session, tenant_id: str, gj: Geschaeftsjahr, rolle: str, bis: str | None = None,
                     *, von: str | None = None, pflicht: bool = True) -> Decimal:
    """Soll minus Haben des Rollenkontos in den Perioden des Geschaeftsjahres (Eroeffnung eingeschlossen)."""
    if pflicht:
        nummer = satzung.konto_der_rolle(db, tenant_id, rolle)
    else:
        nummer = satzung.kontenrollen(db, tenant_id).get(rolle)
        if nummer is None:
            return NULL
    for konto in kontensalden(db, tenant_id, von or gj.erste_periode, bis or gj.letzte_periode):
        if konto.nummer == nummer:
            return konto.saldo
    return NULL


def _eingaben_aus_hauptbuch(db: Session, tenant_id: str, gj: Geschaeftsjahr, beschlossen: dict,
                            *, rueckverguetung_gebucht: bool) -> dict:
    for rolle in PFLICHTROLLEN:
        satzung.konto_der_rolle(db, tenant_id, rolle)
    ergebnis = guv(db, tenant_id, gj.erste_periode, gj.letzte_periode).ergebnis
    rueckverguetung = Decimal(str(beschlossen.get("rueckverguetung") or "0"))
    if not rueckverguetung_gebucht:
        # Vorschau vor der Rückvergütungsbuchung: Jahresueberschuss nach der vorgesehenen Rückvergütung.
        ergebnis -= rueckverguetung
    werte: dict[str, Any] = {feld: beschlossen.get(feld) for feld in BESCHLUSSFELDER}
    werte["dividendenbasis_quelle"] = "angegeben"
    if werte.get("dividendenbasis") is None:
        werte.update(_dividende_aus_nebenbuch(db, tenant_id, gj, werte.get("dividendensatz")))
    return {
        "jahresergebnis": ergebnis,
        "bilanzsumme": bilanz(db, tenant_id, gj.letzte_periode).summe_aktiva,
        "gesetzliche_ruecklage": -_saldo_der_rolle(db, tenant_id, gj, "gesetzliche_ruecklage"),
        "gewinnvortrag": max(-_saldo_der_rolle(db, tenant_id, gj, "gewinnvortrag"), NULL),
        "verlustvortrag": max(_saldo_der_rolle(db, tenant_id, gj, "verlustvortrag_vor_verwendung", pflicht=False)
                              + _saldo_der_rolle(db, tenant_id, gj, "verlustvortrag", pflicht=False), NULL),
        **werte,
    }


def _dividende_aus_nebenbuch(db: Session, tenant_id: str, gj: Geschaeftsjahr, satz: Any) -> dict[str, Any]:
    """Basis und - bei Satz - Dividende als Summe der je Mitglied gerundeten Betraege (Mitglieder-Nebenbuch,
    Satzung § 43). So ist die gebuchte Dividende genau die Summe der spaeteren Mitgliederabrechnungen."""
    from app.finance.ergebnisverwendung import dividende_je_mitglied
    from app.services.genossenschaft_nebenbuch_service import dividendenbasen

    basen = dividendenbasen(db, tenant_id, gj, satzung.profil_am(db, tenant_id, gj.ende).profil)
    werte: dict[str, Any] = {"dividendenbasis": sum(basen.values(), NULL), "dividendenbasis_quelle": "nebenbuch",
                             "dividende_je_mitglied_summe": None}
    if satz:
        werte["dividende_je_mitglied_summe"] = sum(dividende_je_mitglied(Decimal(str(satz)), basen).values(), NULL)
    return werte


def _profil(db: Session, tenant_id: str, lauf: dict):
    return satzung.profil_am(db, tenant_id, geschaeftsjahr(db, tenant_id, lauf["geschaeftsjahr"]).ende).profil


def _vorschlag(db: Session, tenant_id: str, lauf: dict, eingaben: dict) -> Verwendungsvorschlag:
    return schlage_verwendung_vor(_profil(db, tenant_id, lauf), _zahlen_aus(eingaben))


def _beschlussfelder(werte: dict) -> dict:
    unbekannt = set(werte) - set(BESCHLUSSFELDER)
    if unbekannt:
        raise BadRequestError(f"Unbekannte Angaben: {', '.join(sorted(unbekannt))}")
    geprueft = {}
    for feld in BESCHLUSSFELDER:
        roh = werte.get(feld)
        if roh is None:
            continue
        zahl = Decimal(str(roh))
        if zahl < 0:
            raise BadRequestError(f"{feld} darf nicht negativ sein")
        geprueft[feld] = zahl
    return geprueft


def _buchung_vorhanden(db: Session, tenant_id: str, referenz: str) -> str | None:
    zeile = db.execute(text(
        "SELECT id FROM domain_erp.journal_entries WHERE tenant_id = :t AND source = :q AND reference = :r "
        "AND status IN ('draft', 'posted', 'reversed') LIMIT 1"), {"t": tenant_id, "q": QUELLE, "r": referenz}).first()
    return str(zeile[0]) if zeile else None


def _buche(db: Session, tenant_id: str, referenz: str, text_: str, tag: date, zeilen: list[tuple[str, Decimal]],
           akteur: str) -> str:
    """Bucht ``zeilen`` (Rolle, Soll minus Haben) ueber den kanonischen Buchungsdienst - einmal je Referenz."""
    from app.services.finance_transaction_service import FinanceTransactionService

    if _buchung_vorhanden(db, tenant_id, referenz):
        raise ConflictError(f"{text_}: Buchung {referenz} besteht bereits - kein zweiter Buchungslauf.")
    dienst = FinanceTransactionService(db, tenant_id, commit_on_success=False)
    buchungszeilen = []
    for rolle, betrag in zeilen:
        if betrag == NULL:
            continue
        buchungszeilen.append({
            "account_id": dienst.account_id_for_number(satzung.konto_der_rolle(db, tenant_id, rolle)),
            "description": f"{text_} - {satzung.KONTENROLLEN[rolle][0]}",
            "debit_amount": str(betrag) if betrag > NULL else "0",
            "credit_amount": str(-betrag) if betrag < NULL else "0"})
    if sum((b for _r, b in zeilen), NULL) != NULL:
        raise ConflictError(f"{text_}: Soll und Haben weichen ab - nichts gebucht.")
    stichtag = datetime.combine(tag, datetime.min.time())
    try:
        eintrag = dienst.create(f"{referenz}-{tenant_id[:8]}", text_, stichtag, buchungszeilen, reference=referenz,
                                source=QUELLE, document_type="ergebnisverwendung", period=f"{tag:%Y-%m}",
                                posting_date=stichtag)
        dienst.post(eintrag.id, posted_by=akteur)
    except Exception:
        # Kein halber Beleg und kein halber Zustandswechsel: Die Periodensperre oder ein fehlendes Konto bricht
        # den ganzen Schritt ab.
        db.rollback()
        raise
    return str(eintrag.id)


# --- Schritte ------------------------------------------------------------------------------------------------------

def lege_an(db: Session, tenant_id: str, jahr: int, *, akteur: str) -> dict:
    gj = geschaeftsjahr(db, tenant_id, jahr)
    version = satzung.profil_am(db, tenant_id, gj.ende)
    if (version.profil.gj_beginn_monat, version.profil.gj_beginn_tag) != (gj.beginn.month, gj.beginn.day):
        raise ConflictError(f"Die Satzung (Version {version.version}) beginnt das Geschaeftsjahr am "
                            f"{version.profil.gj_beginn_tag:02d}.{version.profil.gj_beginn_monat:02d}., die FIBU am "
                            f"{gj.beginn:%d.%m.} - erst angleichen.")
    if db.execute(text(f"SELECT 1 FROM {LAEUFE} WHERE tenant_id = :t AND geschaeftsjahr = :j"),  # nosec B608  # reviewed-safe: Tabellenname ist ein Code-Literal
                  {"t": tenant_id, "j": jahr}).first():
        raise ConflictError(f"Fuer das Geschaeftsjahr {jahr} besteht bereits ein Ergebnisverwendungslauf.")
    lauf = {"id": str(uuid7()), "tenant_id": tenant_id, "status": None}
    db.execute(text(
        f"INSERT INTO {LAEUFE} (id, tenant_id, geschaeftsjahr, profil_version, status, angelegt_von) "  # nosec B608  # reviewed-safe: Tabellenname ist ein Code-Literal
        "VALUES (:id, :t, :j, :v, 'ENTWURF', :von)"),
        {"id": lauf["id"], "t": tenant_id, "j": jahr, "v": version.version, "von": akteur})
    _protokolliere(db, lauf, "anlegen", "ENTWURF", akteur, f"Satzungsversion {version.version}")
    db.commit()
    return lies(db, tenant_id, jahr)


def berechne(db: Session, tenant_id: str, jahr: int, *, akteur: str, **beschlossen: Any) -> dict:
    lauf = _lauf(db, tenant_id, jahr, sperren=True)
    _verlange(lauf, "ENTWURF", "BERECHNET", "GEPRUEFT")
    gj = geschaeftsjahr(db, tenant_id, jahr)
    eingaben = _eingaben_aus_hauptbuch(db, tenant_id, gj, _beschlussfelder(beschlossen), rueckverguetung_gebucht=False)
    vorschlag = _vorschlag(db, tenant_id, lauf, eingaben)
    _setze(db, lauf, "berechnen", "BERECHNET", akteur,
           None if vorschlag.beschlussfaehig else "Vorschlag nicht beschlussfaehig",
           eingaben=eingaben, vorschlag=_vorschlag_als_dict(vorschlag))
    return lies(db, tenant_id, jahr)


def _letzter_akteur(db: Session, lauf: dict, aktion: str) -> str | None:
    zeile = db.execute(text(
        f"SELECT akteur FROM {PROTOKOLL} WHERE tenant_id = :t AND lauf_id = :l AND aktion = :a "  # nosec B608  # reviewed-safe: Tabellenname ist ein Code-Literal
        "ORDER BY zeitpunkt DESC, id DESC LIMIT 1"), {"t": lauf["tenant_id"], "l": lauf["id"], "a": aktion}).first()
    return str(zeile[0]) if zeile else None


def pruefe(db: Session, tenant_id: str, jahr: int, *, akteur: str) -> dict:
    lauf = _lauf(db, tenant_id, jahr, sperren=True)
    _verlange(lauf, "BERECHNET")
    if _letzter_akteur(db, lauf, "berechnen") == akteur:
        raise ConflictError("Fachliche Pruefung durch eine andere Person als die, die gerechnet hat (vier Augen).")
    if not lauf["vorschlag"].get("beschlussfaehig"):
        raise ConflictError("Der Vorschlag ist nicht beschlussfaehig - Kontrollen pruefen und neu berechnen.")
    if Decimal(str(lauf["vorschlag"]["basis"])) <= NULL:
        raise ConflictError("Kein Bilanzgewinn zu verwenden - Verlustdeckung bzw. Vortrag (Schnitt 7).")
    _setze(db, lauf, "pruefen", "GEPRUEFT", akteur)
    return lies(db, tenant_id, jahr)


def _rueckverguetung(lauf: dict) -> Decimal:
    return Decimal(str((lauf["eingaben"] or {}).get("rueckverguetung") or "0"))


def beschliesse_rueckverguetung(db: Session, tenant_id: str, jahr: int, *, akteur: str, beschluss_datum: date,
                                sparten: list[dict] | None = None) -> dict:
    """Beschluss von Vorstand und Aufsichtsrat (Satzung § 42a) - vor der Bilanz.

    Mit ``sparten`` (Name, Art BEZUG/ABSATZ, Konten, Satz) wird die Rückvergütung je Mitglied aus den gebuchten
    Umsaetzen gerechnet; der beschlossene Betrag ersetzt den vorgesehenen. Ohne Sparten bleibt der vorgesehene
    Betrag, und die Buchung ist nachzuweisen.
    """
    from app.finance.rueckverguetung import hoechstbetrag
    from app.services import genossenschaft_rueckverguetung_service as rvdienst

    lauf = _lauf(db, tenant_id, jahr, sperren=True)
    _verlange(lauf, "GEPRUEFT")
    if _rueckverguetung(lauf) <= NULL:
        raise ConflictError("Keine Rückvergütung vorgesehen - direkt aufstellen.")
    bemerkung = f"Beschluss Vorstand und Aufsichtsrat vom {beschluss_datum:%d.%m.%Y}"
    spalten: dict[str, Any] = {}
    if sparten is not None:
        gj = geschaeftsjahr(db, tenant_id, jahr)
        liste = rvdienst.sparten_aus(sparten)
        rv = rvdienst.ermittle(db, tenant_id, gj, liste)
        if rv.netto <= NULL:
            raise ConflictError("Nach den beschlossenen Saetzen entsteht keine Rückvergütung.")
        ueberschuss = guv(db, tenant_id, gj.erste_periode, gj.letzte_periode).ergebnis
        grenze = hoechstbetrag(ueberschuss, rv)
        eingaben = dict(lauf["eingaben"])
        eingaben["rueckverguetung"] = rv.netto
        eingaben["rueckverguetung_beschluss"] = {
            "datum": beschluss_datum, "sparten": sparten, "berechnung": rvdienst.als_dict(rv),
            "hoechstbetrag": {"ueberschuss_vor_rueckverguetung": grenze.ueberschuss_vor_rueckverguetung,
                              "mitgliederanteil": grenze.mitgliederanteil, "hoechstbetrag": grenze.hoechstbetrag,
                              "abziehbar": grenze.abziehbar, "nicht_abziehbar": grenze.nicht_abziehbar}}
        spalten["eingaben"] = eingaben
        if grenze.nicht_abziehbar > NULL:
            bemerkung += (f"; steuerlich nicht abziehbar {grenze.nicht_abziehbar:.2f} (§ 22 KStG, Hoechstbetrag "
                          f"{grenze.hoechstbetrag:.2f}) - fachlich pruefen")
    _setze(db, lauf, "rueckverguetung_beschliessen", "RV_BESCHLOSSEN", akteur, bemerkung, **spalten)
    return lies(db, tenant_id, jahr)


def buche_rueckverguetung(db: Session, tenant_id: str, jahr: int, *, akteur: str) -> dict:
    """Bucht die nach Sparten beschlossene Rückvergütung je Mitglied (Erloesschmaelerung bzw. Wareneinsatz,
    Steuerberichtigung nach § 17 UStG, Verbindlichkeit je Mitglied) am letzten Tag des Geschaeftsjahres."""
    from app.services import genossenschaft_rueckverguetung_service as rvdienst

    lauf = _lauf(db, tenant_id, jahr, sperren=True)
    _verlange(lauf, "RV_BESCHLOSSEN")
    beschluss = (lauf["eingaben"] or {}).get("rueckverguetung_beschluss")
    if not beschluss:
        raise ConflictError("Die Rückvergütung wurde ohne Sparten beschlossen - ihre Buchung ist nachzuweisen.")
    gj = geschaeftsjahr(db, tenant_id, jahr)
    sparten = rvdienst.sparten_aus(beschluss["sparten"])
    rv = rvdienst.ermittle(db, tenant_id, gj, sparten)
    if str(rv.netto) != str(beschluss["berechnung"]["netto"]):
        raise ConflictError(f"Die Umsaetze haben sich seit dem Beschluss geaendert ({rv.netto:.2f} statt "
                            f"{Decimal(beschluss['berechnung']['netto']):.2f}) - neu beschliessen.")
    beleg = rvdienst.buche(db, tenant_id, gj, jahr, sparten, rv, akteur)
    _setze(db, lauf, "rueckverguetung_buchen", "RV_GEBUCHT", akteur, rueckverguetung_journal_id=beleg)
    return lies(db, tenant_id, jahr)


def weise_rueckverguetungsbuchung_nach(db: Session, tenant_id: str, jahr: int, *, akteur: str,
                                       journal_entry_id: str) -> dict:
    """Die Rückvergütung ist im Geschaeftsjahr gebucht: gebuchter Beleg, Haben auf der Rückvergütungsverbindlichkeit
    in Hoehe des Beschlusses. Die Buchung je Mitglied mit Umsatzsteuerkorrektur entsteht in Schnitt 5."""
    lauf = _lauf(db, tenant_id, jahr, sperren=True)
    _verlange(lauf, "RV_BESCHLOSSEN")
    gj = geschaeftsjahr(db, tenant_id, jahr)
    konto = satzung.konto_der_rolle(db, tenant_id, "rueckverguetung_verbindlichkeit")
    zeile = db.execute(text(
        "SELECT je.status, je.period, COALESCE(SUM(jel.credit_amount - jel.debit_amount), 0) "
        "FROM domain_erp.journal_entries je JOIN domain_erp.journal_entry_lines jel ON jel.journal_entry_id = je.id "
        "JOIN domain_erp.chart_of_accounts coa ON coa.id = jel.account_id AND coa.tenant_id = :t "
        "WHERE je.id = :id AND je.tenant_id = :t AND coa.account_number = :nr GROUP BY je.status, je.period"),
        {"id": journal_entry_id, "t": tenant_id, "nr": konto}).first()
    if zeile is None or zeile[0] != "posted":
        raise ConflictError("Der Beleg ist nicht gebucht oder bucht nicht auf die Rückvergütungsverbindlichkeit.")
    if zeile[1] not in gj.perioden:
        raise ConflictError(f"Die Rückvergütung gehoert in das Geschaeftsjahr {jahr} (Periode {zeile[1]}).")
    if Decimal(str(zeile[2])).quantize(NULL) != _rueckverguetung(lauf):
        raise ConflictError(f"Gebucht sind {Decimal(str(zeile[2])):.2f}, beschlossen {_rueckverguetung(lauf):.2f}.")
    _setze(db, lauf, "rueckverguetung_nachweisen", "RV_GEBUCHT", akteur, rueckverguetung_journal_id=journal_entry_id)
    return lies(db, tenant_id, jahr)


def stelle_auf(db: Session, tenant_id: str, jahr: int, *, akteur: str) -> dict:
    """Aufstellung: Vorschlag aus dem nun gebuchten Hauptbuch neu rechnen, Mindestzufuehrungen vorweg buchen."""
    lauf = _lauf(db, tenant_id, jahr, sperren=True)
    _verlange(lauf, "GEPRUEFT", "RV_GEBUCHT")
    if lauf["status"] == "GEPRUEFT" and _rueckverguetung(lauf) > NULL:
        raise ConflictError("Die vorgesehene Rückvergütung ist erst zu beschliessen und zu buchen.")
    gj = geschaeftsjahr(db, tenant_id, jahr)
    beschlossen = {f: (lauf["eingaben"] or {}).get(f) for f in BESCHLUSSFELDER}
    if (lauf["eingaben"] or {}).get("dividendenbasis_quelle") == "nebenbuch":
        beschlossen["dividendenbasis"] = None  # zum Stand der Aufstellung neu aus dem Nebenbuch
    eingaben = _eingaben_aus_hauptbuch(db, tenant_id, gj, beschlossen, rueckverguetung_gebucht=True)
    if (lauf["eingaben"] or {}).get("rueckverguetung_beschluss"):
        eingaben["rueckverguetung_beschluss"] = lauf["eingaben"]["rueckverguetung_beschluss"]
    vorschlag = _vorschlag(db, tenant_id, lauf, eingaben)
    if not vorschlag.beschlussfaehig or vorschlag.basis <= NULL:
        raise ConflictError("Nach dem gebuchten Stand ist der Vorschlag nicht beschlussfaehig - neu pruefen.")
    zeilen = [("ergebnisverwendung", vorschlag.gesetzliche_mindest + vorschlag.andere_mindest),
              ("gesetzliche_ruecklage", -vorschlag.gesetzliche_mindest),
              ("andere_ergebnisruecklagen", -vorschlag.andere_mindest)]
    beleg = None
    if zeilen[0][1] != NULL:
        beleg = _buche(db, tenant_id, f"EV-{jahr}-VORWEG", f"Vorwegzuweisung Ruecklagen {jahr} (Satzung)", gj.ende,
                       zeilen, akteur)
    _setze(db, lauf, "aufstellen", "AUFGESTELLT", akteur, eingaben=eingaben, vorschlag=_vorschlag_als_dict(vorschlag),
           vorweg_journal_id=beleg)
    return lies(db, tenant_id, jahr)


def pruefe_durch_aufsichtsrat(db: Session, tenant_id: str, jahr: int, *, akteur: str) -> dict:
    lauf = _lauf(db, tenant_id, jahr, sperren=True)
    _verlange(lauf, "AUFGESTELLT")
    _setze(db, lauf, "aufsichtsrat_pruefen", "AR_GEPRUEFT", akteur)
    return lies(db, tenant_id, jahr)


def schlage_vor(db: Session, tenant_id: str, jahr: int, *, akteur: str) -> dict:
    lauf = _lauf(db, tenant_id, jahr, sperren=True)
    _verlange(lauf, "AR_GEPRUEFT")
    _setze(db, lauf, "vorschlagen", "VORGESCHLAGEN", akteur, "Vorschlag an die Generalversammlung")
    return lies(db, tenant_id, jahr)


def stelle_fest(db: Session, tenant_id: str, jahr: int, *, akteur: str, versammlung_datum: date) -> dict:
    lauf = _lauf(db, tenant_id, jahr, sperren=True)
    _verlange(lauf, "VORGESCHLAGEN")
    if versammlung_datum <= geschaeftsjahr(db, tenant_id, jahr).ende:
        raise ConflictError("Die Generalversammlung stellt einen abgelaufenen Jahresabschluss fest.")
    _setze(db, lauf, "feststellen", "FESTGESTELLT", akteur,
           f"Feststellung durch die Generalversammlung am {versammlung_datum:%d.%m.%Y} (§ 48 GenG)")
    return lies(db, tenant_id, jahr)


def beschliesse(db: Session, tenant_id: str, jahr: int, *, akteur: str, beschluss_datum: date,
                **beschlossen: Any) -> dict:
    """Verwendungsbeschluss der Generalversammlung - darf vom Vorschlag abweichen, nicht von der Satzung.

    Rückvergütung und Mindestzufuehrungen stehen seit der Aufstellung fest; beschlossen werden Dividende und
    weitere Zufuehrungen. Bis zur Buchung kann ein geaenderter Beschluss den vorigen ersetzen.
    """
    lauf = _lauf(db, tenant_id, jahr, sperren=True)
    _verlange(lauf, "FESTGESTELLT", "BESCHLOSSEN")
    werte = _beschlussfelder(beschlossen)
    if "rueckverguetung" in werte:
        raise BadRequestError("Die Rückvergütung beschliessen Vorstand und Aufsichtsrat vor der Bilanz, nicht die "
                              "Generalversammlung.")
    eingaben = dict(lauf["eingaben"])
    for feld in ("dividendensatz", "weitere_gesetzliche", "weitere_andere"):
        eingaben[feld] = werte.get(feld)
    if werte.get("dividendenbasis") is not None:
        eingaben.update(dividendenbasis=werte["dividendenbasis"], dividendenbasis_quelle="angegeben",
                        dividende_je_mitglied_summe=None)
    elif eingaben.get("dividendenbasis_quelle") == "nebenbuch":
        eingaben.update(_dividende_aus_nebenbuch(db, tenant_id, geschaeftsjahr(db, tenant_id, jahr),
                                                 werte.get("dividendensatz")))
    vorschlag = _vorschlag(db, tenant_id, lauf, eingaben)
    alt = lauf["vorschlag"]
    if (str(vorschlag.gesetzliche_mindest) != str(alt["gesetzliche_mindest"])
            or str(vorschlag.andere_mindest) != str(alt["andere_mindest"])):
        raise ConflictError("Die Mindestzufuehrungen weichen von der Aufstellung ab - der Abschluss hat sich "
                            "geaendert.")
    if not vorschlag.beschlussfaehig:
        hinweise = "; ".join(k.hinweis for k in vorschlag.kontrollen if not k.erfuellt)
        raise ConflictError(f"Der Beschluss ist so nicht zulaessig: {hinweise}")
    beschluss = {"datum": beschluss_datum, "eingaben": eingaben, "verwendung": _vorschlag_als_dict(vorschlag)}
    _setze(db, lauf, "beschliessen", "BESCHLOSSEN", akteur,
           "geaenderter Beschluss" if lauf["status"] == "BESCHLOSSEN" else None, beschluss=beschluss)
    return lies(db, tenant_id, jahr)


def buche_verwendung(db: Session, tenant_id: str, jahr: int, *, akteur: str) -> dict:
    """Bucht den Beschluss im neuen Geschaeftsjahr, am Tag des Beschlusses.

    Nach dem Saldenvortrag steht das Jahresergebnis auf "Gewinnvortrag vor Verwendung", die Vorwegzuweisung auf
    "Ergebnisverwendung". Die Buchung loest beide auf und bucht die weiteren Zufuehrungen, die
    Dividendenverbindlichkeit und den neuen Gewinnvortrag. Bereits vorweg gebuchte Mindestzufuehrungen werden nicht
    noch einmal gebucht.
    """
    from app.finance.steuerschluessel import kontenrahmen
    from app.services.finance_saldenvortrag_service import VORTRAGSKONTEN

    lauf = _lauf(db, tenant_id, jahr, sperren=True)
    _verlange(lauf, "BESCHLOSSEN")
    v = lauf["beschluss"]["verwendung"]
    tag = date.fromisoformat(str(lauf["beschluss"]["datum"]))
    gj = geschaeftsjahr(db, tenant_id, jahr)
    folge = geschaeftsjahr_am(db, tenant_id, gj.folgebeginn)
    if not folge.beginn <= tag <= folge.ende:
        raise ConflictError(f"Der Beschluss vom {tag:%d.%m.%Y} liegt nicht im Folgejahr des Geschaeftsjahres {jahr}.")
    if not db.execute(text("SELECT 1 FROM domain_erp.journal_entries WHERE tenant_id = :t AND source = "
                           "'saldenvortrag' AND reference = :r AND status = 'posted'"),
                      {"t": tenant_id, "r": f"SV-{jahr}"}).first():
        raise ConflictError(f"Erst den Saldenvortrag {jahr} buchen - die Verwendung bucht aus dem vorgetragenen "
                            "Ergebnis.")
    rahmen = kontenrahmen(db, tenant_id)
    if VORTRAGSKONTEN.get(rahmen, (None, None))[1] != satzung.konto_der_rolle(db, tenant_id,
                                                                            "gewinnvortrag_vor_verwendung"):
        raise ConflictError("Die Rolle 'Gewinnvortrag vor Verwendung' muss das Konto sein, auf das der "
                            "Saldenvortrag das Ergebnis traegt.")
    periode = f"{tag:%Y-%m}"
    jahresergebnis = Decimal(str(v["jahresergebnis"]))
    vorgetragen = -_saldo_der_rolle(db, tenant_id, folge, "gewinnvortrag_vor_verwendung", periode)
    if vorgetragen != jahresergebnis:
        raise ConflictError(f"Auf Gewinnvortrag vor Verwendung stehen {vorgetragen:.2f}, das Jahresergebnis war "
                            f"{jahresergebnis:.2f} - erst klaeren.")
    vorweg = Decimal(str(v["gesetzliche_mindest"])) + Decimal(str(v["andere_mindest"]))
    eingaben = lauf["beschluss"]["eingaben"]
    profil = _profil(db, tenant_id, lauf)
    # Nur ein Vortrag, der in die Ergebnisbasis einging, wird hier verrechnet (Satzungsprofil allocation_basis).
    alt_gv = Decimal(str(eingaben.get("gewinnvortrag") or "0")) if profil.basis_mit_gewinnvortrag else NULL
    alt_vv = Decimal(str(eingaben.get("verlustvortrag") or "0")) if profil.basis_abzueglich_verlustvortrag else NULL
    if alt_vv and not satzung.kontenrollen(db, tenant_id).get("verlustvortrag"):
        raise ConflictError("Ein Verlustvortrag wird verrechnet - Kontenrolle 'Verlustvortrag' zuordnen.")
    zeilen = [
        ("gewinnvortrag_vor_verwendung", jahresergebnis),
        ("gewinnvortrag", alt_gv - Decimal(str(v["gewinnvortrag_neu"]))),
        ("ergebnisverwendung", -vorweg),
        ("gesetzliche_ruecklage", -(Decimal(str(v["gesetzliche"])) - Decimal(str(v["gesetzliche_mindest"])))),
        ("andere_ergebnisruecklagen", -(Decimal(str(v["andere"])) - Decimal(str(v["andere_mindest"])))),
        ("dividende_verbindlichkeit", -Decimal(str(v["dividende"]))),
    ]
    if alt_vv:
        zeilen.append(("verlustvortrag", -alt_vv))
    beleg = _buche(db, tenant_id, f"EV-{jahr}-BESCHLUSS", f"Ergebnisverwendung {jahr} (Beschluss vom {tag:%d.%m.%Y})",
                   tag, zeilen, akteur)
    _setze(db, lauf, "buchen", "GEBUCHT", akteur, beschluss_journal_id=beleg)
    return lies(db, tenant_id, jahr)


def rechne_mitglieder_ab(db: Session, tenant_id: str, jahr: int, *, akteur: str) -> dict:
    """Einzelabrechnung je Mitglied (Dividende mit Steuerabzug, Rückvergütung, Zuschreibung/Auszahlung) - ohne Buchung."""
    from app.services import genossenschaft_mitgliederabrechnung_service as abrechnung

    lauf = _lauf(db, tenant_id, jahr, sperren=True)
    _verlange(lauf, "GEBUCHT")
    zeilen = abrechnung.erstelle(db, tenant_id, lauf)
    hinweise = sorted({z["hinweis"] for z in zeilen if z.get("hinweis")})
    _setze(db, lauf, "mitglieder_abrechnen", "ABGERECHNET", akteur,
           f"{len(zeilen)} Abrechnungen" + (f"; {'; '.join(hinweise)}" if hinweise else ""))
    return lies(db, tenant_id, jahr)


def zahle_aus(db: Session, tenant_id: str, jahr: int, *, akteur: str, auszahlungsdatum: date) -> dict:
    """Bucht Steuerabzug, Zuschreibung zum Geschaeftsguthaben (Hauptbuch und Nebenbuch) und Auszahlung."""
    from app.services import genossenschaft_mitgliederabrechnung_service as abrechnung

    lauf = _lauf(db, tenant_id, jahr, sperren=True)
    _verlange(lauf, "ABGERECHNET")
    if auszahlungsdatum < date.fromisoformat(str(lauf["beschluss"]["datum"])):
        raise ConflictError("Ausgezahlt wird nicht vor dem Beschluss der Generalversammlung.")
    beleg = abrechnung.buche_auszahlung(db, tenant_id, lauf, auszahlungsdatum, akteur)
    _setze(db, lauf, "auszahlen", "AUSGEZAHLT", akteur, f"Beleg {beleg}")
    return lies(db, tenant_id, jahr)


def archiviere(db: Session, tenant_id: str, jahr: int, *, akteur: str) -> dict:
    lauf = _lauf(db, tenant_id, jahr, sperren=True)
    _verlange(lauf, "AUSGEZAHLT")
    _setze(db, lauf, "archivieren", "ARCHIVIERT", akteur)
    return lies(db, tenant_id, jahr)
