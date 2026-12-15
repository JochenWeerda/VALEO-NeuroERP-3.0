"""Beschlussverwaltung des Governance-Kerns: Organe, Mandate, Sitzungen, Beschluesse und ihre Wirksamkeit (ADR-089).

Ein Beschluss durchlaeuft ``DRAFT -> PROPOSED -> VOTED | REJECTED -> (PENDING_EFFECTIVENESS) -> EFFECTIVE -> EXECUTED``.
**Gefasst ist nicht wirksam:** ``VOTED`` heisst, die zustaendigen Organe haben zugestimmt. Wirksam wird er erst mit
archiviertem Protokoll, dokumentierter Bestaetigung durch eine zweite Person mit Vorsitzmandat und - bei einem
geaenderten, bereits geprueften Jahresabschluss - nach der Nachtragspruefung (§ 48 Abs. 2 GenG).

Ausgefuehrt wird er nur einmal, nur mit genau dem beschlossenen Inhalt (Hash) und nie von der Person, die ihn erfasst
hat. Die technische Rolle des Ausloesenden prueft der Zugang (REST, Maske, MCP); sie ersetzt hier nichts.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.business_time import business_today
from app.core.exceptions import ConflictError, EntityNotFoundError, ValidationFailedError
from app.core.uuid7 import uuid7
from app.governance import beschlussordnung as ordnung
from app.governance.beschlussordnung import OrdnungsFehler, Stimmen

S = "domain_shared"
NACHTRAGSPRUEFUNG = "SUPPLEMENTARY_AUDIT_REQUIRED"


def _id() -> str:
    return str(uuid7())


def _fehler(exc: OrdnungsFehler) -> ValidationFailedError:
    return ValidationFailedError(str(exc))


# -- Organe und Mandate ----------------------------------------------------------------------------------------------

def lege_gremium_an(db: Session, tenant_id: str, *, organ: str, bezeichnung: str, gueltig_ab: date,
                    akteur: str) -> str:
    if organ not in ordnung.ORGANE:
        raise ValidationFailedError(f"{organ!r} ist kein Organ; Fach-, Pruef- und technische Rollen stimmen nicht ab")
    kennung = _id()
    db.execute(text(f"INSERT INTO {S}.governance_gremien (id, tenant_id, organ, bezeichnung, gueltig_ab, erfasst_von) "  # nosec B608  # reviewed-safe: Schemaname ist ein Code-Literal
                    "VALUES (:id, :t, :organ, :bez, :ab, :von)"),
               {"id": kennung, "t": tenant_id, "organ": organ, "bez": bezeichnung, "ab": gueltig_ab, "von": akteur})
    return kennung


def _gremium_am(db: Session, tenant_id: str, organ: str, stichtag: date) -> str:
    kennung = db.execute(text(
        f"SELECT id FROM {S}.governance_gremien WHERE tenant_id = :t AND organ = :organ AND gueltig_ab <= :am "  # nosec B608  # reviewed-safe: Schemaname ist ein Code-Literal
        "AND (gueltig_bis IS NULL OR gueltig_bis >= :am) ORDER BY gueltig_ab DESC LIMIT 1"),
        {"t": tenant_id, "organ": organ, "am": stichtag}).scalar()
    if kennung is None:
        raise ValidationFailedError(f"Am {stichtag:%d.%m.%Y} ist kein Organ {organ} angelegt")
    return str(kennung)


def bestelle(db: Session, tenant_id: str, *, gremium_id: str, person_name: str, funktion: str, amtsbeginn: date,
             bestellungsnachweis: str, akteur: str, amtsende: date | None = None, identitaet: str | None = None,
             partner_id: str | None = None, mitglieds_id: str | None = None, wahlbezirk: str | None = None,
             stimmrecht: bool = True) -> str:
    if funktion not in ordnung.FUNKTIONEN:
        raise ValidationFailedError(f"Funktion {funktion!r} unbekannt")
    kennung = _id()
    db.execute(text(
        f"INSERT INTO {S}.governance_mandate (id, tenant_id, gremium_id, person_name, partner_id, mitglieds_id, "  # nosec B608  # reviewed-safe: Schemaname ist ein Code-Literal
        "identitaet, funktion, wahlbezirk, stimmrecht, amtsbeginn, amtsende, bestellungsnachweis, erfasst_von) "
        "VALUES (:id, :t, :g, :name, :p, :m, :sub, :f, :bez, :st, :von_tag, :bis_tag, :nachweis, :von)"),
        {"id": kennung, "t": tenant_id, "g": gremium_id, "name": person_name, "p": partner_id, "m": mitglieds_id,
         "sub": identitaet, "f": funktion, "bez": wahlbezirk, "st": stimmrecht, "von_tag": amtsbeginn,
         "bis_tag": amtsende, "nachweis": bestellungsnachweis, "von": akteur})
    return kennung


def beende_mandat(db: Session, tenant_id: str, mandat_id: str, *, amtsende: date) -> None:
    geaendert = db.execute(text(
        f"UPDATE {S}.governance_mandate SET amtsende = :ende WHERE tenant_id = :t AND id = :id AND amtsende IS NULL"),  # nosec B608  # reviewed-safe: Schemaname ist ein Code-Literal
        {"t": tenant_id, "id": mandat_id, "ende": amtsende}).rowcount
    if not geaendert:
        raise ConflictError("Mandat nicht gefunden oder bereits beendet")


def _mandate(db: Session, tenant_id: str, gremium_id: str, stichtag: date) -> dict[str, Any]:
    """Die am ``stichtag`` aktiven Mandate des Gremiums (Ersatzmitglieder zaehlen nicht zur Sollzahl)."""
    zeilen = db.execute(text(
        f"SELECT id, funktion, stimmrecht, identitaet, amtsbeginn, amtsende FROM {S}.governance_mandate "  # nosec B608  # reviewed-safe: Schemaname ist ein Code-Literal
        "WHERE tenant_id = :t AND gremium_id = :g"), {"t": tenant_id, "g": gremium_id}).mappings().all()
    return {str(z["id"]): z for z in zeilen if ordnung.mandat_aktiv(z["amtsbeginn"], z["amtsende"], stichtag)}


# -- Sitzungen und Protokolle ----------------------------------------------------------------------------------------

def erfasse_sitzung(db: Session, tenant_id: str, *, art: str, datum: date, gremien: list[str], akteur: str,
                    veranlasst_von_mandat: str | None = None, widerspruch: bool = False) -> str:
    if art not in ordnung.SITZUNGSARTEN:
        raise ValidationFailedError(f"Sitzungsart {art!r} unbekannt")
    kennung = _id()
    db.execute(text(
        f"INSERT INTO {S}.governance_sitzungen (id, tenant_id, art, datum, gremien, veranlasst_von_mandat, "  # nosec B608  # reviewed-safe: Schemaname ist ein Code-Literal
        "widerspruch, erfasst_von) VALUES (:id, :t, :art, :datum, CAST(:gremien AS text[]), :veranlasser, :wid, :von)"),
        {"id": kennung, "t": tenant_id, "art": art, "datum": datum, "gremien": "{" + ",".join(gremien) + "}",
         "veranlasser": veranlasst_von_mandat, "wid": widerspruch, "von": akteur})
    return kennung


def _archiviere(db: Session, tenant_id: str, *, doc_type: str, nummer: str, quelle: str, inhalt: bytes,
                dateiname: str, akteur: str) -> tuple[str, str]:
    """Legt das Dokument versioniert im Docflow-Archiv ab (wie die Abrechnungs-PDFs) - Rueckgabe: Artefakt-ID, SHA-256."""
    if not inhalt:
        raise ValidationFailedError("Ein leeres Dokument ist kein Nachweis")
    db.execute(text("""
        INSERT INTO domain_docflow.document_headers
            (id, tenant_id, doc_type, doc_number, status, source_system, source_ref, currency)
        VALUES (:id, :t, :typ, :nr, 'completed', 'domain_shared.governance', :quelle, 'EUR')
        ON CONFLICT (tenant_id, doc_type, doc_number) DO NOTHING
    """), {"id": _id(), "t": tenant_id, "typ": doc_type, "nr": nummer, "quelle": quelle})
    kopf = db.execute(text("SELECT id FROM domain_docflow.document_headers WHERE tenant_id = :t AND doc_type = :typ "
                           "AND doc_number = :nr FOR UPDATE"), {"t": tenant_id, "typ": doc_type, "nr": nummer}).scalar_one()
    version = db.execute(text("SELECT COALESCE(MAX(version), 0) + 1 FROM domain_docflow.document_artifacts "
                              "WHERE tenant_id = :t AND header_id = :h"), {"t": tenant_id, "h": kopf}).scalar_one()
    artefakt, digest = _id(), hashlib.sha256(inhalt).hexdigest()
    art = "pdf" if inhalt.startswith(b"%PDF-") else "other"
    db.execute(text("""
        INSERT INTO domain_docflow.document_artifacts
            (id, tenant_id, header_id, artifact_type, content_hash_sha256, storage_key, file_name, created_by,
             content_bytes, version, freigabe_status)
        VALUES (:id, :t, :h, :art, :hash, :key, :datei, :von, :inhalt, :version, 'archiviert')
    """), {"id": artefakt, "t": tenant_id, "h": kopf, "art": art, "hash": digest,
           "key": "postgresql:document_artifacts:" + artefakt, "datei": re.sub(r"[^A-Za-z0-9_.-]", "_", dateiname),
           "von": akteur, "inhalt": inhalt, "version": version})
    return artefakt, digest


def hinterlege_protokoll(db: Session, tenant_id: str, sitzung_id: str, *, nummer: str, inhalt: bytes, dateiname: str,
                         akteur: str) -> dict[str, str]:
    artefakt, digest = _archiviere(db, tenant_id, doc_type="governance_protokoll", nummer=nummer, quelle=sitzung_id,
                                   inhalt=inhalt, dateiname=dateiname, akteur=akteur)
    geaendert = db.execute(text(
        f"UPDATE {S}.governance_sitzungen SET protokoll_nummer = :nr, protokoll_artifact_id = :a, "  # nosec B608  # reviewed-safe: Schemaname ist ein Code-Literal
        "protokoll_sha256 = :h WHERE tenant_id = :t AND id = :id AND protokoll_artifact_id IS NULL"),
        {"t": tenant_id, "id": sitzung_id, "nr": nummer, "a": artefakt, "h": digest}).rowcount
    if not geaendert:
        raise ConflictError("Sitzung nicht gefunden oder Protokoll bereits hinterlegt")
    return {"artifact_id": artefakt, "sha256": digest}


# -- Beschluesse -----------------------------------------------------------------------------------------------------

def _satzung_am(db: Session, tenant_id: str, stichtag: date) -> tuple[str, dict]:
    zeile = db.execute(text(
        f"SELECT id, profil FROM {S}.geno_satzungsprofile WHERE tenant_id = :t AND gueltig_ab <= :am "  # nosec B608  # reviewed-safe: Schemaname ist ein Code-Literal
        "ORDER BY gueltig_ab DESC LIMIT 1"), {"t": tenant_id, "am": stichtag}).first()
    if zeile is None:
        raise ConflictError(f"Fuer den {stichtag:%d.%m.%Y} ist keine Satzungsversion hinterlegt - ohne Satzung kein "
                            "zustaendiges Organ.")
    daten = zeile.profil if isinstance(zeile.profil, dict) else json.loads(zeile.profil)
    return str(zeile.id), daten


def _ordnung_und_organe(db: Session, tenant_id: str, gegenstand: str, stichtag: date):
    profil_id, daten = _satzung_am(db, tenant_id, stichtag)
    try:
        regeln = ordnung.lade_beschlussordnung(daten)
        return profil_id, regeln, regeln.zustaendig(gegenstand, daten)
    except OrdnungsFehler as exc:
        raise _fehler(exc) from exc


def _beschluss(db: Session, tenant_id: str, beschluss_id: str, *, sperren: bool = False) -> dict:
    zeile = db.execute(text(
        f"SELECT * FROM {S}.governance_beschluesse WHERE tenant_id = :t AND id = :id"  # nosec B608  # reviewed-safe: Schemaname ist ein Code-Literal
        + (" FOR UPDATE" if sperren else "")), {"t": tenant_id, "id": beschluss_id}).mappings().first()
    if zeile is None:
        raise EntityNotFoundError("Beschluss", beschluss_id)
    return dict(zeile)


def _wechsle(db: Session, tenant_id: str, beschluss: dict, nach: str, akteur: str, bemerkung: str | None = None,
             **spalten: Any) -> None:
    try:
        ordnung.pruefe_uebergang(beschluss["status"], nach)
    except OrdnungsFehler as exc:
        raise ConflictError(str(exc)) from exc
    zuweisung = "".join(f", {name} = " + ("CAST(:" + name + " AS jsonb)" if name in ("bedingungen", "ausfuehrung")
                                          else ":" + name) for name in spalten)
    werte = {name: (json.dumps(w) if name in ("bedingungen", "ausfuehrung") else w) for name, w in spalten.items()}
    db.execute(text(f"UPDATE {S}.governance_beschluesse SET status = :nach{zuweisung} "  # nosec B608  # reviewed-safe: Spaltennamen kommen aus dem Code, Werte sind gebunden
                    "WHERE tenant_id = :t AND id = :id"), {"t": tenant_id, "id": beschluss["id"], "nach": nach, **werte})
    db.execute(text(
        f"INSERT INTO {S}.governance_beschluss_ereignisse (id, tenant_id, beschluss_id, von, nach, akteur, bemerkung) "  # nosec B608  # reviewed-safe: Schemaname ist ein Code-Literal
        "VALUES (:id, :t, :b, :von, :nach, :akteur, :bem)"),
        {"id": _id(), "t": tenant_id, "b": beschluss["id"], "von": beschluss["status"], "nach": nach,
         "akteur": akteur, "bem": bemerkung})
    beschluss["status"] = nach


def entwerfe(db: Session, tenant_id: str, *, gegenstand: str, geschaeftsjahr: int, beschluss_datum: date,
             verfahren: str, inhalt: dict, prozess_referenz: str, akteur: str, abschluss_hash: str | None = None,
             ersetzt_beschluss: str | None = None, ersetzungsart: str | None = None) -> str:
    """Erfasst den Beschluss als Entwurf - gegen die am Beschlusstag geltende Satzungsversion."""
    profil_id, regeln, organe = _ordnung_und_organe(db, tenant_id, gegenstand, beschluss_datum)
    if verfahren not in regeln.verfahren(organe):
        raise ValidationFailedError(f"Verfahren {verfahren} ist fuer {gegenstand} ({' und '.join(organe)}) nach der "
                                    f"Satzung nicht zulaessig; zulaessig: {', '.join(regeln.verfahren(organe))}")
    if gegenstand in ordnung.ABSCHLUSSGEBUNDEN and not abschluss_hash:
        raise ValidationFailedError(f"{gegenstand} bezieht sich auf einen Jahresabschluss - dessen Hash fehlt")
    if ersetzt_beschluss:
        alt = _beschluss(db, tenant_id, ersetzt_beschluss)
        if alt["gegenstand"] != gegenstand or alt["prozess_referenz"] != prozess_referenz:
            raise ValidationFailedError("Ein Folgebeschluss ersetzt nur einen Beschluss desselben Gegenstands und Vorgangs")
        if alt["status"] not in ("VOTED", "PENDING_EFFECTIVENESS", "EFFECTIVE"):
            raise ConflictError(f"Der Beschluss steht auf {alt['status']} und kann nicht mehr ersetzt werden")
    try:
        digest = ordnung.inhalt_hash(inhalt)
        kanonisch = ordnung.kanonischer_inhalt(inhalt)
    except OrdnungsFehler as exc:
        raise _fehler(exc) from exc
    kennung = _id()
    db.execute(text(
        f"INSERT INTO {S}.governance_beschluesse (id, tenant_id, gegenstand, geschaeftsjahr, satzungsprofil_id, "  # nosec B608  # reviewed-safe: Schemaname ist ein Code-Literal
        "verfahren, beschluss_datum, inhalt, inhalt_hash, prozess_referenz, abschluss_hash, ersetzt_beschluss, "
        "ersetzungsart, erfasst_von) VALUES (:id, :t, :g, :gj, :profil, :verfahren, :datum, CAST(:inhalt AS jsonb), "
        ":hash, :prozess, :abschluss, :ersetzt, :art, :von)"),
        {"id": kennung, "t": tenant_id, "g": gegenstand, "gj": geschaeftsjahr, "profil": profil_id,
         "verfahren": verfahren, "datum": beschluss_datum, "inhalt": kanonisch, "hash": digest,
         "prozess": prozess_referenz, "abschluss": abschluss_hash, "ersetzt": ersetzt_beschluss,
         "art": ersetzungsart, "von": akteur})
    db.execute(text(
        f"INSERT INTO {S}.governance_beschluss_ereignisse (id, tenant_id, beschluss_id, von, nach, akteur) "  # nosec B608  # reviewed-safe: Schemaname ist ein Code-Literal
        "VALUES (:id, :t, :b, NULL, 'DRAFT', :akteur)"), {"id": _id(), "t": tenant_id, "b": kennung, "akteur": akteur})
    return kennung


def schlage_vor(db: Session, tenant_id: str, beschluss_id: str, *, akteur: str) -> dict:
    beschluss = _beschluss(db, tenant_id, beschluss_id, sperren=True)
    _wechsle(db, tenant_id, beschluss, "PROPOSED", akteur)
    return beschluss


def _sitzung(db: Session, tenant_id: str, sitzung_id: str) -> dict:
    zeile = db.execute(text(f"SELECT * FROM {S}.governance_sitzungen WHERE tenant_id = :t AND id = :id"),  # nosec B608  # reviewed-safe: Schemaname ist ein Code-Literal
                       {"t": tenant_id, "id": sitzung_id}).mappings().first()
    if zeile is None:
        raise ValidationFailedError(f"Sitzung {sitzung_id} nicht gefunden")
    return dict(zeile)


def _pruefe_umlauf(db: Session, tenant_id: str, sitzung: dict, regel: str, stichtag: date) -> None:
    """Umlaufverfahren: zulaessig nach Satzung, ohne Widerspruch und - wo verlangt - vom AR-Vorsitz veranlasst."""
    if regel == "NOT_ALLOWED":
        raise ValidationFailedError("Ein Umlaufbeschluss ist nach der Satzung fuer dieses Organ nicht zulaessig")
    if sitzung["widerspruch"]:
        raise ValidationFailedError("Dem Umlaufverfahren wurde widersprochen - der Beschluss braucht eine Sitzung")
    if regel == "CHAIR_INITIATES_NO_OBJECTION":
        aufsichtsrat = _gremium_am(db, tenant_id, "SUPERVISORY_BOARD", stichtag)
        mandat = _mandate(db, tenant_id, aufsichtsrat, stichtag).get(str(sitzung["veranlasst_von_mandat"] or ""))
        if mandat is None or mandat["funktion"] not in ordnung.VORSITZ:
            raise ValidationFailedError("Das Umlaufverfahren muss der Vorsitzende des Aufsichtsrats oder sein "
                                        "Stellvertreter veranlassen")


def stimme_ab(db: Session, tenant_id: str, beschluss_id: str, *, abstimmungen: list[dict], akteur: str) -> dict:
    """Erfasst die Abstimmungen **je Organ getrennt** und stellt fest, ob der Beschluss gefasst ist.

    Jede Abstimmung: ``organ``, ``sitzung_id``, ``ja``, ``nein`` (+ ``enthaltung``, ``ungueltig``) und - bei
    mandatsgebundenen Organen - ``mitwirkende_mandate`` (sonst ``mitwirkende`` als Zahl der Anwesenden).
    """
    beschluss = _beschluss(db, tenant_id, beschluss_id, sperren=True)
    if beschluss["status"] != "PROPOSED":
        raise ConflictError(f"Abgestimmt wird ueber einen vorgeschlagenen Beschluss; er steht auf {beschluss['status']}")
    stichtag = beschluss["beschluss_datum"]
    _, regeln, organe = _ordnung_und_organe(db, tenant_id, beschluss["gegenstand"], stichtag)
    sitzungen = {a["sitzung_id"]: _sitzung(db, tenant_id, a["sitzung_id"]) for a in abstimmungen}
    verfahren = beschluss["verfahren"]
    for s in sitzungen.values():
        if s["datum"] != stichtag:
            raise ValidationFailedError(f"Die Sitzung vom {s['datum']:%d.%m.%Y} ist nicht die des Beschlusstags")
    erwartete_art = {ordnung.JOINT_SESSION_SEPARATE_VOTES: "JOINT_SESSION", ordnung.CIRCULAR_RESOLUTION: "CIRCULAR",
                     ordnung.SEPARATE_ORGAN_RESOLUTIONS: "SESSION"}.get(verfahren)
    if verfahren == ordnung.SINGLE_ORGAN_RESOLUTION:
        erwartete_art = "ASSEMBLY" if organe[0] in ordnung.MITGLIEDERORGANE else "SESSION"
    for s in sitzungen.values():
        if s["art"] != erwartete_art:
            raise ValidationFailedError(f"Verfahren {verfahren} verlangt die Sitzungsart {erwartete_art}, nicht {s['art']}")
    if verfahren in (ordnung.JOINT_SESSION_SEPARATE_VOTES, ordnung.CIRCULAR_RESOLUTION) and len(sitzungen) != 1:
        raise ValidationFailedError(f"Verfahren {verfahren}: alle Organe stimmen in derselben Sitzung ab")
    if verfahren == ordnung.SEPARATE_ORGAN_RESOLUTIONS and len(sitzungen) != len(abstimmungen):
        raise ValidationFailedError("Getrennte Organbeschluesse: jedes Organ in seiner eigenen Sitzung")
    if verfahren == ordnung.CIRCULAR_RESOLUTION:
        regel = regeln.gemeinsamer_umlauf if len(organe) > 1 else regeln.organe[organe[0]].umlauf
        _pruefe_umlauf(db, tenant_id, next(iter(sitzungen.values())), regel, stichtag)

    ergebnisse, zeilen = [], []
    for a in abstimmungen:
        organ = a["organ"]
        if organ not in organe:
            raise ValidationFailedError(f"Unzustaendiges Organ: {organ} beschliesst nicht ueber "
                                        f"{beschluss['gegenstand']} (zustaendig: {', '.join(organe)})")
        gremium = _gremium_am(db, tenant_id, organ, stichtag)
        if gremium not in (sitzungen[a["sitzung_id"]]["gremien"] or []):
            raise ValidationFailedError(f"{organ} war an der Sitzung nicht beteiligt")
        mitglieder, mandate = None, None
        if organ in ordnung.MANDATSGEBUNDEN:
            aktiv = {k: m for k, m in _mandate(db, tenant_id, gremium, stichtag).items()
                     if m["stimmrecht"] and m["funktion"] != "SUBSTITUTE"}
            mandate = list(a.get("mitwirkende_mandate") or [])
            if len(set(mandate)) != len(mandate):
                raise ValidationFailedError(f"{organ}: ein Mandat wirkt nur einmal mit")
            ungueltig = [m for m in mandate if m not in aktiv]
            if ungueltig:
                raise ValidationFailedError(f"{organ}: Mandat ohne Stimmrecht am {stichtag:%d.%m.%Y} (abgelaufen, "
                                            f"nicht begonnen oder fremdes Organ): {', '.join(ungueltig)}")
            mitglieder, mitwirkende = len(aktiv), len(mandate)
        else:
            mitwirkende = int(a["mitwirkende"])
        stimmen = Stimmen(organ=organ, mitglieder=mitglieder, mitwirkende=mitwirkende, ja=int(a["ja"]),
                          nein=int(a["nein"]), enthaltung=int(a.get("enthaltung", 0)),
                          ungueltig=int(a.get("ungueltig", 0)))
        try:
            ergebnis = ordnung.werte_aus(stimmen, regeln.organe[organ])
        except OrdnungsFehler as exc:
            raise _fehler(exc) from exc
        ergebnisse.append(ergebnis)
        zeilen.append((a, gremium, stimmen, mandate, ergebnis))
    try:
        angenommen, grund = ordnung.gesamtergebnis(ergebnisse, organe)
    except OrdnungsFehler as exc:
        raise _fehler(exc) from exc
    for a, gremium, st, mandate, ergebnis in zeilen:
        db.execute(text(
            f"INSERT INTO {S}.governance_abstimmungen (tenant_id, beschluss_id, organ, gremium_id, sitzung_id, "  # nosec B608  # reviewed-safe: Schemaname ist ein Code-Literal
            "mitglieder, mitwirkende_mandate, mitwirkende, ja, nein, enthaltung, ungueltig, beschlussfaehig, angenommen, "
            "grund, erfasst_von) VALUES (:t, :b, :organ, :g, :s, :soll, CAST(:mandate AS text[]), :mit, :ja, :nein, "
            ":enth, :ung, :bf, :an, :grund, :von)"),
            {"t": tenant_id, "b": beschluss_id, "organ": st.organ, "g": gremium, "s": a["sitzung_id"],
             "soll": st.mitglieder, "mandate": None if mandate is None else "{" + ",".join(mandate) + "}",
             "mit": st.mitwirkende, "ja": st.ja, "nein": st.nein, "enth": st.enthaltung, "ung": st.ungueltig,
             "bf": ergebnis.beschlussfaehig, "an": ergebnis.angenommen, "grund": ergebnis.grund, "von": akteur})
    _wechsle(db, tenant_id, beschluss, "VOTED" if angenommen else "REJECTED", akteur, grund, ergebnis=grund)
    return beschluss


def _offene_bedingungen(db: Session, tenant_id: str, beschluss: dict) -> list[str]:
    """§ 48 Abs. 2 GenG: Weicht der festgestellte Abschluss vom geprueften ab, wirkt der Beschluss erst nach der
    Nachtragspruefung - nachgewiesen durch einen Bericht ueber genau diesen Abschluss (Hash)."""
    if beschluss["gegenstand"] not in ordnung.ABSCHLUSSGEBUNDEN:
        return []
    berichte = db.execute(text(
        f"SELECT abschluss_hash FROM {S}.governance_nachweise WHERE tenant_id = :t AND geschaeftsjahr = :gj"),  # nosec B608  # reviewed-safe: Schemaname ist ein Code-Literal
        {"t": tenant_id, "gj": beschluss["geschaeftsjahr"]}).scalars().all()
    if berichte and beschluss["abschluss_hash"] not in berichte:
        return [NACHTRAGSPRUEFUNG]
    return []


def _ersetze_vorgaenger(db: Session, tenant_id: str, beschluss: dict, akteur: str) -> None:
    if not beschluss["ersetzt_beschluss"]:
        return
    alt = _beschluss(db, tenant_id, beschluss["ersetzt_beschluss"], sperren=True)
    _wechsle(db, tenant_id, alt, "REVOKED" if beschluss["ersetzungsart"] == "REVOKE" else "SUPERSEDED", akteur,
             f"durch Beschluss {beschluss['id']}")


def bestaetige(db: Session, tenant_id: str, beschluss_id: str, *, akteur: str) -> dict:
    """Dokumentierte Bestaetigung des gefassten Beschlusses - zweite Person mit Vorsitzmandat, Protokoll archiviert."""
    beschluss = _beschluss(db, tenant_id, beschluss_id, sperren=True)
    if beschluss["status"] != "VOTED":
        raise ConflictError(f"Bestaetigt wird ein gefasster Beschluss; er steht auf {beschluss['status']}")
    if akteur == beschluss["erfasst_von"]:
        raise ConflictError("Vier Augen: Wer den Beschluss erfasst hat, bestaetigt ihn nicht")
    stichtag = beschluss["beschluss_datum"]
    vorsitz = False
    for organ in ("BOARD", "SUPERVISORY_BOARD"):
        try:
            gremium = _gremium_am(db, tenant_id, organ, stichtag)
        except ValidationFailedError:
            continue
        vorsitz = vorsitz or any(m["identitaet"] == akteur and m["funktion"] in ordnung.VORSITZ
                                 for m in _mandate(db, tenant_id, gremium, stichtag).values())
    if not vorsitz:
        raise ConflictError("Bestaetigen darf nur, wer am Beschlusstag Vorsitz oder Stellvertretung in Vorstand oder "
                            "Aufsichtsrat innehat")
    ohne_protokoll = db.execute(text(
        f"SELECT count(*) FROM {S}.governance_abstimmungen a JOIN {S}.governance_sitzungen s "  # nosec B608  # reviewed-safe: Schemaname ist ein Code-Literal
        "ON s.id = a.sitzung_id AND s.tenant_id = a.tenant_id "
        "WHERE a.tenant_id = :t AND a.beschluss_id = :b AND s.protokoll_artifact_id IS NULL"),
        {"t": tenant_id, "b": beschluss_id}).scalar_one()
    if ohne_protokoll:
        raise ConflictError("Protokollnachweis fehlt - ohne archiviertes Protokoll wird kein Beschluss wirksam")
    bedingungen = _offene_bedingungen(db, tenant_id, beschluss)
    bestaetigung = {"bestaetigt_von": akteur, "bestaetigt_am": datetime.now(timezone.utc)}
    if bedingungen:
        _wechsle(db, tenant_id, beschluss, "PENDING_EFFECTIVENESS", akteur, ", ".join(bedingungen),
                 bedingungen=bedingungen, **bestaetigung)
    else:
        _wechsle(db, tenant_id, beschluss, "EFFECTIVE", akteur, None, wirksam_ab=stichtag, **bestaetigung)
        _ersetze_vorgaenger(db, tenant_id, beschluss, akteur)
    return beschluss


def weise_nach(db: Session, tenant_id: str, *, art: str, geschaeftsjahr: int, abschluss_hash: str, rolle: str,
               aussteller: str, inhalt: bytes, dateiname: str, akteur: str) -> str:
    """Pruefungsbericht oder Nachtragspruefung einer externen Pruefinstanz - kein Stimmrecht, keine Buchung."""
    if ordnung.KLASSIFIKATION.get(rolle) != ordnung.EXTERNAL_ASSURANCE_ROLE:
        raise ValidationFailedError(f"{rolle!r} ist keine externe Pruefrolle")
    kennung = _id()
    artefakt, digest = _archiviere(db, tenant_id, doc_type="governance_nachweis", nummer=kennung, quelle=kennung,
                                   inhalt=inhalt, dateiname=dateiname, akteur=akteur)
    db.execute(text(
        f"INSERT INTO {S}.governance_nachweise (id, tenant_id, art, geschaeftsjahr, abschluss_hash, rolle, aussteller, "  # nosec B608  # reviewed-safe: Schemaname ist ein Code-Literal
        "artifact_id, sha256, erfasst_von) VALUES (:id, :t, :art, :gj, :hash, :rolle, :aus, :a, :sha, :von)"),
        {"id": kennung, "t": tenant_id, "art": art, "gj": geschaeftsjahr, "hash": abschluss_hash, "rolle": rolle,
         "aus": aussteller, "a": artefakt, "sha": digest, "von": akteur})
    wartend = db.execute(text(
        f"SELECT id FROM {S}.governance_beschluesse WHERE tenant_id = :t AND geschaeftsjahr = :gj "  # nosec B608  # reviewed-safe: Schemaname ist ein Code-Literal
        "AND status = 'PENDING_EFFECTIVENESS' AND abschluss_hash = :hash FOR UPDATE"),
        {"t": tenant_id, "gj": geschaeftsjahr, "hash": abschluss_hash}).scalars().all()
    for beschluss_id in wartend:
        beschluss = _beschluss(db, tenant_id, beschluss_id)
        _wechsle(db, tenant_id, beschluss, "EFFECTIVE", akteur, f"Nachweis {kennung}", bedingungen=[],
                 wirksam_ab=business_today())
        _ersetze_vorgaenger(db, tenant_id, beschluss, akteur)
    return kennung


def pruefe_ausfuehrbar(db: Session, tenant_id: str, beschluss_id: str, *, gegenstand: str, geschaeftsjahr: int,
                       prozess_referenz: str, inhalt: dict) -> dict:
    """Wirksam, passend und unveraendert - sonst keine Ausfuehrung. Liest nur."""
    beschluss = _beschluss(db, tenant_id, beschluss_id)
    if beschluss["status"] in ("VOTED", "PENDING_EFFECTIVENESS"):
        raise ConflictError(f"Der Beschluss ist gefasst, aber nicht wirksam ({beschluss['status']})")
    if beschluss["status"] != "EFFECTIVE":
        raise ConflictError(f"Der Beschluss steht auf {beschluss['status']} und ist nicht ausfuehrbar")
    if (beschluss["gegenstand"], beschluss["geschaeftsjahr"], beschluss["prozess_referenz"]) != (
            gegenstand, geschaeftsjahr, prozess_referenz):
        raise ConflictError(f"Der Beschluss betrifft {beschluss['gegenstand']} {beschluss['geschaeftsjahr']} "
                            f"({beschluss['prozess_referenz']}), nicht {gegenstand} {geschaeftsjahr} ({prozess_referenz})")
    try:
        digest = ordnung.inhalt_hash(inhalt)
    except OrdnungsFehler as exc:
        raise _fehler(exc) from exc
    if digest != beschluss["inhalt_hash"]:
        raise ConflictError("Die Ausfuehrungsdaten weichen vom beschlossenen Inhalt ab - Ausfuehrung gesperrt; "
                            "ein neuer Organbeschluss ist erforderlich")
    return beschluss


def fuehre_aus(db: Session, tenant_id: str, beschluss_id: str, *, gegenstand: str, geschaeftsjahr: int,
               prozess_referenz: str, inhalt: dict, buchungen: list[str], akteur: str) -> dict:
    """Vermerkt die Ausfuehrung - einmalig. Ein zweiter Aufruf fuer denselben Vorgang liefert den ersten zurueck."""
    beschluss = _beschluss(db, tenant_id, beschluss_id, sperren=True)
    if beschluss["status"] == "EXECUTED":
        if (beschluss["ausfuehrung"] or {}).get("prozess_referenz") == prozess_referenz:
            return {**beschluss, "wiederholt": True}
        raise ConflictError("Der Beschluss ist bereits ausgefuehrt")
    if akteur == beschluss["erfasst_von"]:
        raise ConflictError("Funktionstrennung: Wer den Beschluss erfasst hat, fuehrt ihn nicht aus")
    pruefe_ausfuehrbar(db, tenant_id, beschluss_id, gegenstand=gegenstand, geschaeftsjahr=geschaeftsjahr,
                       prozess_referenz=prozess_referenz, inhalt=inhalt)
    ausfuehrung = {"prozess_referenz": prozess_referenz, "buchungen": list(buchungen)}
    _wechsle(db, tenant_id, beschluss, "EXECUTED", akteur, None, ausgefuehrt_von=akteur,
             ausgefuehrt_am=datetime.now(timezone.utc), ausfuehrung=ausfuehrung)
    beschluss["ausfuehrung"] = ausfuehrung
    return {**beschluss, "wiederholt": False}


def lies(db: Session, tenant_id: str, beschluss_id: str) -> dict:
    beschluss = _beschluss(db, tenant_id, beschluss_id)
    beschluss["abstimmungen"] = [dict(z) for z in db.execute(text(
        f"SELECT organ, sitzung_id, mitglieder, mitwirkende, ja, nein, enthaltung, ungueltig, beschlussfaehig, "  # nosec B608  # reviewed-safe: Schemaname ist ein Code-Literal
        f"angenommen, grund FROM {S}.governance_abstimmungen WHERE tenant_id = :t AND beschluss_id = :b ORDER BY organ"),
        {"t": tenant_id, "b": beschluss_id}).mappings()]
    beschluss["ereignisse"] = [dict(z) for z in db.execute(text(
        f"SELECT von, nach, akteur, bemerkung, zeitpunkt FROM {S}.governance_beschluss_ereignisse "  # nosec B608  # reviewed-safe: Schemaname ist ein Code-Literal
        "WHERE tenant_id = :t AND beschluss_id = :b ORDER BY zeitpunkt, id"), {"t": tenant_id, "b": beschluss_id}).mappings()]
    return beschluss
