"""Berichts-Engine: deklarative, versionierte Auswertungsschemata ueber dem Hauptbuch (Finanz-Wave D4c).

Vorgabe ``docs/specs/steuer/valeo-agrar-architektur.md`` (D4c): Zeilenhierarchie, Kontenselektoren mit
Saldo-Bedingung, Vorzeichenregeln, sichere deklarative Formeln (**kein eval**), zyklusfreie Abhaengigkeiten,
Doppelzaehlungspruefung, Drilldown und reproduzierbare Berichtslaeufe. Grundlage sind die Kontensalden des
Jahresabschlusses (``app.finance.jahresabschluss.kontensalden``) - keine zweite Saldenrechnung.

Regeln:

* **Wert einer Kontenzeile** = Vorzeichen x Summe (Soll minus Haben) der Konten, die ein Selektor der Zeile trifft;
  ``soll`` nimmt nur Konten mit Soll-Saldo, ``haben`` nur solche mit Haben-Saldo. Erloeszeilen tragen Vorzeichen -1
  und erscheinen so positiv.
* **Formeln** verweisen auf Zeilen in eckigen Klammern (``[GL] - [WE]``) und kennen ``+ - * /``, Klammern und
  Zahlen. Unbekannte Verweise und Zyklen sind Fehler des Schemas; Division durch null ergibt keinen Wert.
* **Doppelzaehlung:** Trifft ein Konto Selektoren zweier Zeilen, ist das eine Klaerung.
* **Vollstaendigkeit (BWA/GuV):** Erfolgskonten mit Saldo ohne Zeile sind Klaerung - nichts verschwindet still.
* Freigegebene Schemata aendern sich nicht; Aenderung = neue Version. Jeder gespeicherte Lauf ist unveraenderlich.
"""
from __future__ import annotations

import csv
import io
import json
import re
from calendar import monthrange
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any, Optional, Union

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.exceptions import EntityNotFoundError, ValidationFailedError
from app.finance.jahresabschluss import CENT, ERFOLG, NULL, kontensalden

# --- Formeln -------------------------------------------------------------------------------------------------------

_TOKEN = re.compile(r"\s*(?:(\[[A-Za-z0-9_.-]{1,20}\])|(\d+(?:[.,]\d+)?)|([-+*/()]))")

Knoten = Union[tuple, str, Decimal]


def _tokens(formel: str) -> list[str]:
    pos, ergebnis = 0, []
    if len(formel) > 1024:
        raise ValidationFailedError("Formel zu lang.")
    formel = formel.strip()
    while pos < len(formel):
        treffer = _TOKEN.match(formel, pos)
        if not treffer or treffer.end() == pos:
            raise ValidationFailedError(f"Formel '{formel}': unerlaubtes Zeichen an Stelle {pos + 1}.")
        if len(ergebnis) >= 128:
            raise ValidationFailedError("Zu viele Formelelemente.")
        ergebnis.append(next(g for g in treffer.groups() if g is not None))
        pos = treffer.end()
    if not ergebnis:
        raise ValidationFailedError("Leere Formel.")
    return ergebnis


def parse(formel: str) -> Knoten:
    """Formel -> Baum aus ('+'|'-'|'*'|'/', links, rechts), ('neg', x), Zeilenverweis (str) oder Zahl (Decimal)."""
    tokens = _tokens(formel)
    pos = 0

    def nimm() -> Optional[str]:
        return tokens[pos] if pos < len(tokens) else None

    def ausdruck() -> Knoten:
        nonlocal pos
        knoten = term()
        while nimm() in ("+", "-"):
            op = tokens[pos]
            pos += 1
            knoten = (op, knoten, term())
        return knoten

    def term() -> Knoten:
        nonlocal pos
        knoten = faktor()
        while nimm() in ("*", "/"):
            op = tokens[pos]
            pos += 1
            knoten = (op, knoten, faktor())
        return knoten

    def faktor() -> Knoten:
        nonlocal pos
        t = nimm()
        if t is None:
            raise ValidationFailedError(f"Formel '{formel}' endet unvollstaendig.")
        pos += 1
        if t == "-":
            return ("neg", faktor())
        if t == "(":
            knoten = ausdruck()
            if nimm() != ")":
                raise ValidationFailedError(f"Formel '{formel}': schliessende Klammer fehlt.")
            pos += 1
            return knoten
        if t.startswith("["):
            return t[1:-1]
        if t[0].isdigit():
            return Decimal(t.replace(",", "."))
        raise ValidationFailedError(f"Formel '{formel}': unerwartetes '{t}'.")

    baum = ausdruck()
    if pos != len(tokens):
        raise ValidationFailedError(f"Formel '{formel}': unerwartetes '{tokens[pos]}'.")
    return baum


def verweise(baum: Knoten) -> set[str]:
    if isinstance(baum, str):
        return {baum}
    if isinstance(baum, tuple):
        return set().union(*(verweise(k) for k in baum[1:]))
    return set()


def auswerten(baum: Knoten, werte: dict[str, Optional[Decimal]]) -> Optional[Decimal]:
    if isinstance(baum, Decimal):
        return baum
    if isinstance(baum, str):
        return werte.get(baum)
    if baum[0] == "neg":
        x = auswerten(baum[1], werte)
        return None if x is None else -x
    links, rechts = auswerten(baum[1], werte), auswerten(baum[2], werte)
    if links is None or rechts is None:
        return None
    if baum[0] == "+":
        return links + rechts
    if baum[0] == "-":
        return links - rechts
    if baum[0] == "*":
        return links * rechts
    return None if rechts == NULL else links / rechts


# --- Schema pruefen ------------------------------------------------------------------------------------------------


@dataclass
class Selektor:
    zeile: str
    von: str
    bis: str
    bedingung: str = "alle"
    herkunft: str = "entwurf"

    def trifft(self, konto: str, saldo: Decimal) -> bool:
        if len(konto) != len(self.von) or not (self.von <= konto <= self.bis):
            return False
        return self.bedingung == "alle" or (self.bedingung == "soll" and saldo > NULL) or (
            self.bedingung == "haben" and saldo < NULL)


def reihenfolge(zeilen: list[dict[str, Any]]) -> list[str]:
    """Berechnungsreihenfolge der Formelzeilen; Fehler bei unbekanntem Verweis oder Zyklus."""
    codes = {z["zeile"] for z in zeilen}
    abh = {z["zeile"]: verweise(parse(z["formel"])) for z in zeilen if z["art"] == "formel"}
    for zeile, refs in abh.items():
        if unbekannt := sorted(refs - codes):
            raise ValidationFailedError(f"Zeile {zeile}: unbekannte Verweise {', '.join(unbekannt)}.")
    fertig: list[str] = []
    zustand: dict[str, int] = {}

    def besuche(z: str, pfad: list[str]) -> None:
        if len(pfad) >= 128:
            raise ValidationFailedError("Zu viele verschachtelte Formelverweise.")
        if zustand.get(z) == 2:
            return
        if zustand.get(z) == 1:
            raise ValidationFailedError("Zyklus in den Formeln: " + " -> ".join(pfad + [z]))
        zustand[z] = 1
        for r in sorted(abh.get(z, ())):
            besuche(r, pfad + [z])
        zustand[z] = 2
        if z in abh:
            fertig.append(z)

    for z in sorted(abh):
        besuche(z, [])
    return fertig


def pruefe(zeilen: list[dict[str, Any]], selektoren: list[Selektor]) -> list[str]:
    """Fehler des Schemas (leer = berechenbar): Formeln, Zyklen, Bezugszeilen, Selektoren an Nicht-Kontenzeilen,
    sich ueberschneidende Bereiche verschiedener Zeilen (moegliche Doppelzaehlung)."""
    fehler: list[str] = []
    try:
        reihenfolge(zeilen)
    except ValidationFailedError as exc:
        fehler.append(str(exc))
    art = {z["zeile"]: z["art"] for z in zeilen}
    for z in zeilen:
        if z.get("bezug_zeile") and z["bezug_zeile"] not in art:
            fehler.append(f"Zeile {z['zeile']}: Bezugszeile {z['bezug_zeile']} fehlt.")
    for s in selektoren:
        if art.get(s.zeile) != "konten":
            fehler.append(f"Selektor {s.von}-{s.bis} haengt an Zeile {s.zeile}, die keine Kontenzeile ist.")
    for i, a in enumerate(selektoren):
        for b in selektoren[i + 1:]:
            if a.zeile != b.zeile and len(a.von) == len(b.von) and a.von <= b.bis and b.von <= a.bis and (
                    "alle" in (a.bedingung, b.bedingung) or a.bedingung == b.bedingung):
                fehler.append(f"Bereiche {a.von}-{a.bis} (Zeile {a.zeile}) und {b.von}-{b.bis} (Zeile {b.zeile}) "
                              "ueberschneiden sich - Doppelzaehlung moeglich.")
    return fehler


# --- Datenbank: Schema, Selektoren, Freigabe -----------------------------------------------------------------------


def _schema(db: Session, tenant_id: str, schema_id: str, *, sperren: bool = False) -> dict[str, Any]:
    if sperren:
        db.execute(text("SELECT id FROM domain_erp.berichtsschemata WHERE tenant_id = :t AND id = :s FOR UPDATE"),
                   {"t": tenant_id, "s": schema_id})
    zeile = db.execute(text("SELECT id, schluessel, typ, version, name, status, gueltig_von, gueltig_bis, quelle, "
                            "freigegeben_von, freigegeben_am FROM domain_erp.berichtsschemata "
                            "WHERE tenant_id = :t AND id = :s"), {"t": tenant_id, "s": schema_id}).mappings().first()
    if zeile is None:
        raise EntityNotFoundError("Berichtsschema", schema_id)
    return dict(zeile)


def _zeilen(db: Session, tenant_id: str, schema_id: str) -> list[dict[str, Any]]:
    rows = db.execute(text(
        "SELECT id, zeile, bezeichnung, reihenfolge, art, formel, vorzeichen, bezug_zeile FROM domain_erp.berichtszeilen "
        "WHERE tenant_id = :t AND schema_id = :s ORDER BY reihenfolge, zeile"),
        {"t": tenant_id, "s": schema_id}).mappings().fetchmany(2001)
    if len(rows) > 2000:
        raise ValidationFailedError("Zu viele Berichtszeilen.")
    return [dict(r) for r in rows]


def _selektoren(db: Session, tenant_id: str, schema_id: str) -> list[Selektor]:
    rows = db.execute(text(
        "SELECT z.zeile, s.konto_von, s.konto_bis, s.bedingung, s.herkunft FROM domain_erp.berichtszeilen_selektoren s "
        "JOIN domain_erp.berichtszeilen z ON z.id = s.zeile_id AND z.tenant_id = s.tenant_id "
        "WHERE s.tenant_id = :t AND z.schema_id = :s ORDER BY z.reihenfolge, s.konto_von"),
        {"t": tenant_id, "s": schema_id}).mappings().fetchmany(20001)
    if len(rows) > 20000:
        raise ValidationFailedError("Zu viele Kontenselektoren.")
    return [Selektor(zeile=r["zeile"], von=r["konto_von"], bis=r["konto_bis"], bedingung=r["bedingung"],
                     herkunft=r["herkunft"]) for r in rows]


def schema_anlegen(db: Session, tenant_id: str, vorlage: dict[str, Any], gueltig_von: Any) -> str:
    """Neue Version eines Schemas als Entwurf aus einer Vorlage (Zeilen und Selektoren)."""
    zeilen = vorlage["zeilen"]
    selektoren = [Selektor(**s) for s in vorlage.get("selektoren", [])]
    if fehler := pruefe(zeilen, selektoren):
        raise ValidationFailedError("Vorlage nicht berechenbar: " + "; ".join(fehler))
    db.execute(text("SELECT pg_advisory_xact_lock(hashtext(:t), hashtext(:k))"),
               {"t": tenant_id, "k": vorlage["schluessel"]})
    version = int(db.execute(text("SELECT COALESCE(MAX(version), 0) + 1 FROM domain_erp.berichtsschemata "
                                  "WHERE tenant_id = :t AND schluessel = :k"),
                             {"t": tenant_id, "k": vorlage["schluessel"]}).scalar_one())
    schema_id = db.execute(text(
        "INSERT INTO domain_erp.berichtsschemata (tenant_id, schluessel, typ, version, name, gueltig_von, quelle) "
        "VALUES (:t, :k, :typ, :v, :n, :von, :q) RETURNING id"),
        {"t": tenant_id, "k": vorlage["schluessel"], "typ": vorlage["typ"], "v": version, "n": vorlage["name"],
         "von": gueltig_von, "q": vorlage["quelle"]}).scalar_one()
    ids = {}
    for i, z in enumerate(zeilen, 1):
        ids[z["zeile"]] = db.execute(text(
            "INSERT INTO domain_erp.berichtszeilen (tenant_id, schema_id, zeile, bezeichnung, reihenfolge, art, formel, "
            "vorzeichen, bezug_zeile) VALUES (:t, :s, :z, :b, :r, :a, :f, :v, :bz) RETURNING id"),
            {"t": tenant_id, "s": schema_id, "z": z["zeile"], "b": z["bezeichnung"], "r": z.get("reihenfolge", i * 10),
             "a": z["art"], "f": z.get("formel"), "v": z.get("vorzeichen", 1), "bz": z.get("bezug_zeile")}).scalar_one()
    for s in selektoren:
        _selektor_einfuegen(db, tenant_id, ids[s.zeile], s)
    return schema_id


def _selektor_einfuegen(db: Session, tenant_id: str, zeile_id: str, s: Selektor) -> None:
    db.execute(text("INSERT INTO domain_erp.berichtszeilen_selektoren (tenant_id, zeile_id, konto_von, konto_bis, "
                    "bedingung, herkunft) VALUES (:t, :z, :von, :bis, :b, :h)"),
               {"t": tenant_id, "z": zeile_id, "von": s.von, "bis": s.bis, "b": s.bedingung, "h": s.herkunft})


def neue_version(db: Session, tenant_id: str, schema_id: str, gueltig_von: Any) -> str:
    """Kopie eines Schemas als neuer Entwurf - so wird ein freigegebenes Schema geaendert."""
    alt = _schema(db, tenant_id, schema_id)
    vorlage = {"schluessel": alt["schluessel"], "typ": alt["typ"], "name": alt["name"],
               "quelle": f"Version {alt['version']} ({alt['quelle']})",
               "zeilen": _zeilen(db, tenant_id, schema_id),
               "selektoren": [s.__dict__ for s in _selektoren(db, tenant_id, schema_id)]}
    return schema_anlegen(db, tenant_id, vorlage, gueltig_von)


def selektoren_importieren(db: Session, tenant_id: str, schema_id: str, inhalt: bytes,
                           herkunft: str = "l3") -> dict[str, Any]:
    """Kontenzuordnung aus CSV (``zeile;konto_von;konto_bis;bedingung``) in einen Entwurf - z. B. L3-BWA-Zuordnungen.

    Unbekannte Zeilen und ungueltige Bereiche werden nicht uebernommen, sondern berichtet. Vorhandene identische
    Selektoren werden nicht verdoppelt.
    """
    if herkunft not in ("l3", "kanzlei", "manuell", "entwurf"):
        raise ValidationFailedError("Herkunft ist l3, kanzlei, manuell oder entwurf.")
    if _schema(db, tenant_id, schema_id, sperren=True)["status"] != "entwurf":
        raise ValidationFailedError("Nur ein Entwurf nimmt Zuordnungen auf.")
    zeilen = {z["zeile"]: z for z in _zeilen(db, tenant_id, schema_id)}
    vorhanden = {(s.zeile, s.von, s.bis, s.bedingung) for s in _selektoren(db, tenant_id, schema_id)}
    neu, abgelehnt = 0, []
    leser = csv.reader(io.StringIO(inhalt.decode("utf-8-sig")), delimiter=";")
    for nummer, reihe in enumerate(leser, 1):
        if not any(c.strip() for c in reihe) or (nummer == 1 and reihe and reihe[0].strip().lower() == "zeile"):
            continue
        reihe = [c.strip() for c in reihe] + ["", "", "", ""]
        zeile, von, bis, bedingung = reihe[0], reihe[1], reihe[2] or reihe[1], reihe[3] or "alle"
        if zeilen.get(zeile, {}).get("art") != "konten":
            abgelehnt.append({"csv_zeile": nummer, "grund": f"keine Kontenzeile {zeile}"})
            continue
        if not (von.isdigit() and bis.isdigit() and len(von) == len(bis) and von <= bis) or bedingung not in (
                "alle", "soll", "haben"):
            abgelehnt.append({"csv_zeile": nummer, "grund": "ungueltiger Bereich oder Bedingung"})
            continue
        if (zeile, von, bis, bedingung) in vorhanden:
            continue
        _selektor_einfuegen(db, tenant_id, zeilen[zeile]["id"], Selektor(zeile, von, bis, bedingung, herkunft))
        vorhanden.add((zeile, von, bis, bedingung))
        neu += 1
    return {"uebernommen": neu, "abgelehnt": abgelehnt,
            "pruefung": pruefe(list(zeilen.values()), _selektoren(db, tenant_id, schema_id))}


def schema_lesen(db: Session, tenant_id: str, schema_id: str) -> dict[str, Any]:
    schema = _schema(db, tenant_id, schema_id)
    zeilen = _zeilen(db, tenant_id, schema_id)
    selektoren = _selektoren(db, tenant_id, schema_id)
    return {**schema, "zeilen": zeilen, "selektoren": [s.__dict__ for s in selektoren],
            "pruefung": pruefe(zeilen, selektoren)}


def schemata(db: Session, tenant_id: str) -> list[dict[str, Any]]:
    return [dict(r) for r in db.execute(text(
        "SELECT id, schluessel, typ, version, name, status, gueltig_von, gueltig_bis, quelle, freigegeben_am "
        "FROM domain_erp.berichtsschemata WHERE tenant_id = :t ORDER BY schluessel, version DESC"),
        {"t": tenant_id}).mappings().fetchmany(500)]


def freigeben(db: Session, tenant_id: str, schema_id: str, wer: str, grund: str) -> None:
    """Fachliche Freigabe - nur fuer einen berechenbaren Entwurf, mit Begruendung."""
    if not (wer or "").strip():
        raise ValidationFailedError("Die Freigabe erfordert einen geprüften Bearbeiter.")
    if not (grund or "").strip():
        raise ValidationFailedError("Die Freigabe braucht eine Begruendung.")
    schema = _schema(db, tenant_id, schema_id, sperren=True)
    if schema["status"] != "entwurf":
        raise ValidationFailedError("Nur ein Entwurf kann freigegeben werden.")
    if fehler := pruefe(_zeilen(db, tenant_id, schema_id), _selektoren(db, tenant_id, schema_id)):
        raise ValidationFailedError("Schema nicht berechenbar: " + "; ".join(fehler))
    db.execute(text("UPDATE domain_erp.berichtsschemata SET status = 'freigegeben', freigegeben_von = :w, "
                    "freigegeben_am = now(), freigabe_grund = :g WHERE tenant_id = :t AND id = :s"),
               {"t": tenant_id, "s": schema_id, "w": wer, "g": grund.strip()})


# --- Berechnung und Laeufe -----------------------------------------------------------------------------------------


def berechne(db: Session, tenant_id: str, schema_id: str, von: str, bis: str, sparte: str | None = None) -> dict[str, Any]:
    """Auswertung ueber die Perioden ``von`` bis ``bis`` (JJJJ-MM) mit Drilldown, Klaerungen und SuSa-Abstimmung."""
    schema = _schema(db, tenant_id, schema_id)
    zeilen = _zeilen(db, tenant_id, schema_id)
    selektoren = _selektoren(db, tenant_id, schema_id)
    if fehler := pruefe(zeilen, selektoren):
        raise ValidationFailedError("Schema nicht berechenbar: " + "; ".join(fehler))
    salden = [k for k in kontensalden(db, tenant_id, von, bis, agrar_sparte=sparte) if k.saldo != NULL]
    werte: dict[str, Optional[Decimal]] = {}
    anteile: dict[str, list[dict[str, str]]] = {}
    gezaehlt: dict[str, list[str]] = {}
    for z in zeilen:
        if z["art"] != "konten":
            continue
        summe, liste = NULL, []
        for k in salden:
            if any(s.zeile == z["zeile"] and s.trifft(k.nummer, k.saldo) for s in selektoren):
                summe += k.saldo
                liste.append({"konto": k.nummer, "saldo": str(k.saldo)})
                gezaehlt.setdefault(k.nummer, []).append(z["zeile"])
        wert = (summe * z["vorzeichen"]).quantize(CENT)
        werte[z["zeile"]] = NULL if wert == NULL else wert  # keine "-0.00" bei leerer Erloeszeile
        anteile[z["zeile"]] = liste
    for code in reihenfolge(zeilen):
        formel = next(z["formel"] for z in zeilen if z["zeile"] == code)
        wert = auswerten(parse(formel), werte)
        werte[code] = None if wert is None else wert.quantize(CENT)
    klaerungen = [f"Konto {k} zaehlt in den Zeilen {', '.join(z)}." for k, z in sorted(gezaehlt.items()) if len(z) > 1]
    nicht_zugeordnet = [{"konto": k.nummer, "saldo": str(k.saldo)} for k in salden
                        if k.art in ERFOLG and k.nummer not in gezaehlt]
    if schema["typ"] in ("bwa", "guv"):
        klaerungen += [f"Erfolgskonto {n['konto']} ({n['saldo']}) ist keiner Zeile zugeordnet." for n in nicht_zugeordnet]
    erfolg_summe = sum((k.saldo for k in salden if k.art in ERFOLG), NULL)
    zugeordnet_summe = sum((k.saldo for k in salden if k.art in ERFOLG and k.nummer in gezaehlt), NULL)
    ergebnis = []
    for z in zeilen:
        wert = werte.get(z["zeile"])
        bezug = werte.get(z["bezug_zeile"]) if z.get("bezug_zeile") else None
        prozent = None
        if wert is not None and bezug not in (None, NULL):
            try:
                prozent = str((wert * 100 / bezug).quantize(Decimal("0.1")))
            except InvalidOperation:  # pragma: no cover - quantize grosser Werte
                prozent = None
        ergebnis.append({"zeile": z["zeile"], "bezeichnung": z["bezeichnung"], "art": z["art"],
                         "wert": None if wert is None else str(wert), "prozent": prozent,
                         "konten": anteile.get(z["zeile"], [])})
    return {
        "schema_id": schema_id, "schluessel": schema["schluessel"], "version": schema["version"],
        "status": schema["status"], "von": von, "bis": bis, "sparte": sparte, "zeilen": ergebnis, "klaerungen": klaerungen,
        "nicht_zugeordnet": nicht_zugeordnet,
        "abstimmung": {"erfolgskonten": str(erfolg_summe), "zugeordnet": str(zugeordnet_summe),
                       "nicht_zugeordnet": str(erfolg_summe - zugeordnet_summe)},
    }


def lauf_speichern(db: Session, tenant_id: str, schema_id: str, von: str, bis: str, wer: Optional[str],
                   sparte: str | None = None) -> dict[str, Any]:
    """Berechnet und speichert einen unveraenderlichen Berichtslauf (reproduzierbar mit Schema-Version)."""
    schema = _schema(db, tenant_id, schema_id, sperren=True)
    if schema["status"] != "freigegeben":
        raise ValidationFailedError("Gespeicherte Berichtsläufe benötigen ein freigegebenes Schema.")
    if von > bis or von + "-01" < schema["gueltig_von"].isoformat():
        raise ValidationFailedError("Berichtszeitraum außerhalb der Schemagültigkeit.")
    monatsbeginn = date.fromisoformat(bis + "-01")
    monatsende = monatsbeginn.replace(day=monthrange(monatsbeginn.year, monatsbeginn.month)[1])
    if schema["gueltig_bis"] and monatsende > schema["gueltig_bis"]:
        raise ValidationFailedError("Berichtszeitraum außerhalb der Schemagültigkeit.")
    ergebnis = berechne(db, tenant_id, schema_id, von, bis, sparte)
    lauf_id = db.execute(text(
        "INSERT INTO domain_erp.berichtslaeufe (tenant_id, schema_id, schema_version, von, bis, ergebnis, "
        "ausgefuehrt_von) VALUES (:t, :s, :v, :von, :bis, CAST(:e AS jsonb), :w) RETURNING id"),
        {"t": tenant_id, "s": schema_id, "v": ergebnis["version"], "von": von, "bis": bis,
         "e": json.dumps(ergebnis, ensure_ascii=False), "w": wer}).scalar_one()
    return {"lauf_id": lauf_id, **ergebnis}


def lauf_lesen(db: Session, tenant_id: str, schema_id: str, lauf_id: str) -> dict[str, Any]:
    ergebnis = db.execute(text(
        "SELECT ergebnis FROM domain_erp.berichtslaeufe WHERE tenant_id = :t AND schema_id = :s AND id = :l"),
        {"t": tenant_id, "s": schema_id, "l": lauf_id}).scalar_one_or_none()
    if ergebnis is None:
        raise EntityNotFoundError("Berichtslauf", lauf_id)
    return {"lauf_id": lauf_id, **ergebnis}


def laeufe(db: Session, tenant_id: str, schema_id: str) -> list[dict[str, Any]]:
    return [dict(r) for r in db.execute(text(
        "SELECT id, schema_version, von, bis, ausgefuehrt_von, created_at FROM domain_erp.berichtslaeufe "
        "WHERE tenant_id = :t AND schema_id = :s ORDER BY created_at DESC"),
        {"t": tenant_id, "s": schema_id}).mappings().fetchmany(500)]


# --- Vorlage: BWA Agrarhandel (fachlicher Entwurf) -----------------------------------------------------------------

#: Neutraler Entwurf einer BWA fuer den Agrarhandel auf SKR03-Kontenbereichen. **Kein L3-Original** und keine
#: Kanzleivorgabe: Bereiche und Gliederung sind ein fachlicher Vorschlag, der vor der Freigabe zu pruefen ist. Die
#: Aufteilung nach Sparten (Getreide, Futtermittel, Duenger ...) kommt ueber Dimensionen (Wave D4d), nicht ueber
#: zusaetzliche Konten.
BWA_AGRAR_ENTWURF: dict[str, Any] = {
    "schluessel": "bwa_agrarhandel", "typ": "bwa", "name": "BWA Agrarhandel (Entwurf)",
    "quelle": "Fachlicher Entwurf VALEO 05.12.2026 auf SKR03-Kontenbereichen - vor Freigabe pruefen",
    "zeilen": [
        {"zeile": "U", "bezeichnung": "Umsatzerloese", "art": "konten", "vorzeichen": -1, "bezug_zeile": "GL"},
        {"zeile": "ES", "bezeichnung": "Erloesschmaelerungen", "art": "konten", "vorzeichen": -1, "bezug_zeile": "GL"},
        {"zeile": "SE", "bezeichnung": "Sonstige Erloese und Bestandsveraenderungen", "art": "konten",
         "vorzeichen": -1, "bezug_zeile": "GL"},
        {"zeile": "GL", "bezeichnung": "Gesamtleistung", "art": "formel", "formel": "[U] + [ES] + [SE]",
         "bezug_zeile": "GL"},
        {"zeile": "WE", "bezeichnung": "Wareneinsatz", "art": "konten", "bezug_zeile": "GL"},
        {"zeile": "RE", "bezeichnung": "Rohertrag", "art": "formel", "formel": "[GL] - [WE]", "bezug_zeile": "GL"},
        {"zeile": "PK", "bezeichnung": "Personalkosten", "art": "konten", "bezug_zeile": "RE"},
        {"zeile": "RK", "bezeichnung": "Raumkosten", "art": "konten", "bezug_zeile": "RE"},
        {"zeile": "VB", "bezeichnung": "Steuern, Versicherungen, Beitraege", "art": "konten", "bezug_zeile": "RE"},
        {"zeile": "FZ", "bezeichnung": "Fahrzeugkosten", "art": "konten", "bezug_zeile": "RE"},
        {"zeile": "WR", "bezeichnung": "Werbe- und Reisekosten", "art": "konten", "bezug_zeile": "RE"},
        {"zeile": "WA", "bezeichnung": "Kosten der Warenabgabe (Fracht, Verpackung)", "art": "konten",
         "bezug_zeile": "RE"},
        {"zeile": "IH", "bezeichnung": "Reparatur und Instandhaltung", "art": "konten", "bezug_zeile": "RE"},
        {"zeile": "AF", "bezeichnung": "Abschreibungen", "art": "konten", "bezug_zeile": "RE"},
        {"zeile": "SO", "bezeichnung": "Sonstige Kosten", "art": "konten", "bezug_zeile": "RE"},
        {"zeile": "GK", "bezeichnung": "Gesamtkosten", "art": "formel",
         "formel": "[PK] + [RK] + [VB] + [FZ] + [WR] + [WA] + [IH] + [AF] + [SO]", "bezug_zeile": "RE"},
        {"zeile": "BE", "bezeichnung": "Betriebsergebnis", "art": "formel", "formel": "[RE] - [GK]",
         "bezug_zeile": "GL"},
        {"zeile": "NB", "bezeichnung": "Neutrales Ergebnis (Zinsen, ausserordentlich)", "art": "konten",
         "vorzeichen": -1},
        {"zeile": "EV", "bezeichnung": "Ergebnis vor Steuern", "art": "formel", "formel": "[BE] + [NB]",
         "bezug_zeile": "GL"},
    ],
    "selektoren": [
        {"zeile": "U", "von": "8000", "bis": "8699"}, {"zeile": "ES", "von": "8700", "bis": "8799"},
        {"zeile": "SE", "von": "8800", "bis": "8999"}, {"zeile": "WE", "von": "3000", "bis": "3999"},
        {"zeile": "PK", "von": "4100", "bis": "4199"}, {"zeile": "RK", "von": "4200", "bis": "4299"},
        {"zeile": "VB", "von": "4300", "bis": "4499"}, {"zeile": "FZ", "von": "4500", "bis": "4599"},
        {"zeile": "WR", "von": "4600", "bis": "4699"}, {"zeile": "WA", "von": "4700", "bis": "4799"},
        {"zeile": "IH", "von": "4800", "bis": "4819"}, {"zeile": "AF", "von": "4820", "bis": "4899"},
        {"zeile": "SO", "von": "4900", "bis": "4999"}, {"zeile": "NB", "von": "2000", "bis": "2999"},
    ],
}

VORLAGEN = {"bwa-agrar": BWA_AGRAR_ENTWURF}
