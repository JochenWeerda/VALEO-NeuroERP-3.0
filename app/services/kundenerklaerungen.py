"""Kundenerklaerungen (Auftrag 27.12.2026, Migration ``kundenerklaerungen_20261227``).

Der Mandant legt seine Erklaerungsarten an - Wortlaut aus den eigenen Schreiben, Vordrucktyp, Gueltigkeit und Wirkung.
Der Kunde gibt die Erklaerung elektronisch im Portal ab oder unterschreibt den Vordruck; dann erfasst der Innendienst
den Eingang (Scan oder Papier). Was fehlt, zeigt :func:`fehlende`: Arten mit Wirkung ``sperre`` verweigern die
endgueltige Abrechnung mit Gutschrift (:func:`abrechnung_pruefen`), Arten mit ``hinweis`` erscheinen an Annahme und
Abrechnung.

Die Felder je Vordrucktyp stehen hier und nicht in der Datenbank: Biomasse fragt Kulturen, Anbauregion und die
Nachhaltigkeitskriterien ab, Umsatzsteuer die Besteuerungsart und Steuernummer oder USt-IdNr. Den Wortlaut liefert
immer der Mandant; das System erfindet keinen Rechtstext.
"""
from __future__ import annotations

import base64
import binascii
import hashlib
import json
import re
from datetime import date
from io import BytesIO
from typing import Any, Optional
from xml.sax.saxutils import escape

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.business_time import business_today
from app.core.exceptions import EntityNotFoundError, ValidationFailedError
from app.services.kunden_unterlagen import MAX_BYTES

#: Felder je Vordrucktyp: key, label, typ (text | ja_nein | auswahl), pflicht, muss_ja, muster, optionen, gruppe.
VORDRUCKE: dict[str, dict[str, Any]] = {
    "biomasse": {
        "bezeichnung": "Selbsterklärung nachhaltige Biomasse", "gueltigkeit": "erntejahr", "wirkung": "sperre",
        "felder": [
            {"key": "kulturen", "label": "Angebaute Kulturen (z. B. Raps, Weizen)", "typ": "text", "pflicht": True},
            {"key": "nuts2", "label": "Anbauregion (NUTS-2-Code, z. B. DE94)", "typ": "text", "pflicht": True,
             "muster": r"^[A-Z]{2}[A-Z0-9]{1,3}$"},
            {"key": "nachhaltigkeitskriterien", "label": "Die Anbauflächen erfüllen die Nachhaltigkeitskriterien",
             "typ": "ja_nein", "pflicht": True, "muss_ja": True},
            {"key": "gute_praxis", "label": "Konditionalität und gute landwirtschaftliche Praxis eingehalten",
             "typ": "ja_nein", "pflicht": True, "muss_ja": True},
            {"key": "thg_standardwert", "label": "Treibhausgas-Standardwert der Region verwendet", "typ": "ja_nein",
             "pflicht": False},
        ],
    },
    "umsatzsteuer": {
        "bezeichnung": "Angaben zur Umsatzbesteuerung", "gueltigkeit": "bis_widerruf", "wirkung": "sperre",
        "felder": [
            {"key": "besteuerung", "label": "Besteuerung", "typ": "auswahl", "pflicht": True,
             "optionen": {"regel": "Regelbesteuerung", "durchschnitt": "Durchschnittssatzbesteuerung (§ 24 UStG)"}},
            {"key": "steuernummer", "label": "Steuernummer", "typ": "text", "gruppe": "steuer",
             "muster": r"^[0-9][0-9 /]{8,18}[0-9]$"},
            {"key": "ust_idnr", "label": "USt-IdNr.", "typ": "text", "gruppe": "steuer",
             "muster": r"^[A-Z]{2}[A-Z0-9]{2,12}$"},
        ],
        "gruppen": {"steuer": "Steuernummer oder USt-IdNr."},
    },
    "sortenschutz": {"bezeichnung": "Erklärung zum angelieferten Erntegut (Sortenschutz)",
                     "gueltigkeit": "bis_widerruf", "wirkung": "hinweis", "felder": []},
    "qualitaet": {"bezeichnung": "Qualitätsvereinbarung", "gueltigkeit": "bis_widerruf", "wirkung": "hinweis",
                  "felder": []},
    "allgemein": {"bezeichnung": "Erklärung", "gueltigkeit": "bis_widerruf", "wirkung": "hinweis", "felder": []},
}
GUELTIGKEITEN = {"bis_widerruf": "Bis auf Widerruf", "erntejahr": "Je Erntejahr"}
WIRKUNGEN = {"hinweis": "Hinweis", "sperre": "Sperrt die Abrechnung"}
EINGAENGE = {"portal": "Portal", "scan": "Scan", "papier": "Papier"}

_ART_SPALTEN = ("id, schluessel, fassung, bezeichnung, vordruck, wortlaut, wortlaut_sha256, gueltigkeit, wirkung, "
                "erneut_einholen, angelegt_von, angelegt_am, abgeloest_am, abgeloest_von, original_dateiname, "
                "original IS NOT NULL AS hat_original")
_ERKL_SPALTEN = ("e.id, e.customer_id, e.art_id, e.schluessel, e.fassung, e.erntejahr, e.angaben, e.eingang, "
                 "e.unterzeichner, e.erklaert_am, e.erfasst_von, e.erfasst_am, e.scan_dateiname, e.widerrufen_am, "
                 "e.widerrufen_von, e.widerrufen_grund")


# Feste Abfragen (nur Spaltenlisten eingesetzt, keine Eingaben im SQL).
_SQL_ARTEN = (f"SELECT {_ART_SPALTEN} FROM domain_portal.erklaerungsarten WHERE tenant_id = :t "
              "AND (:alle OR abgeloest_am IS NULL) ORDER BY abgeloest_am NULLS FIRST, bezeichnung, fassung DESC")
_SQL_AKTIVE_ART = (f"SELECT {_ART_SPALTEN} FROM domain_portal.erklaerungsarten WHERE tenant_id = :t "
                   "AND schluessel = :s AND abgeloest_am IS NULL")
_SQL_ART_ID = f"SELECT {_ART_SPALTEN} FROM domain_portal.erklaerungsarten WHERE id = :id"
_SQL_GUELTIGE = (
    f"SELECT {_ERKL_SPALTEN} FROM domain_portal.kundenerklaerungen e WHERE e.tenant_id = :t "
    "AND e.customer_id = :k AND e.schluessel = :s AND e.widerrufen_am IS NULL "
    "AND (NOT :nur_fassung OR e.fassung = :f) AND (NOT :je_jahr OR e.erntejahr = :j) "
    "ORDER BY e.erklaert_am DESC, e.erfasst_am DESC LIMIT 1")
_SQL_ERKLAERUNG = (f"SELECT {_ERKL_SPALTEN}, a.bezeichnung FROM domain_portal.kundenerklaerungen e "
                   "JOIN domain_portal.erklaerungsarten a ON a.id = e.art_id WHERE e.id = :id AND e.tenant_id = :t "
                   "AND (CAST(:k AS text) IS NULL OR e.customer_id = :k)")
_SQL_VERLAUF = (f"SELECT {_ERKL_SPALTEN}, a.bezeichnung FROM domain_portal.kundenerklaerungen e "
                "JOIN domain_portal.erklaerungsarten a ON a.id = e.art_id WHERE e.tenant_id = :t "
                "AND e.customer_id = :k ORDER BY e.widerrufen_am NULLS FIRST, e.erklaert_am DESC, e.erfasst_am DESC")


def _text(wert: Optional[str], feld: str, laenge: int, *, pflicht: bool = True) -> Optional[str]:
    bereinigt = (wert or "").strip()
    if not bereinigt:
        if pflicht:
            raise ValidationFailedError(f"{feld} fehlt.")
        return None
    if len(bereinigt) > laenge:
        raise ValidationFailedError(f"{feld} ist laenger als {laenge} Zeichen.")
    return bereinigt


def _art_zeile(z: dict[str, Any]) -> dict[str, Any]:
    zeile = dict(z)
    zeile["vordruck_anzeige"] = VORDRUCKE[z["vordruck"]]["bezeichnung"]
    zeile["gueltigkeit_anzeige"] = GUELTIGKEITEN[z["gueltigkeit"]]
    zeile["wirkung_anzeige"] = WIRKUNGEN[z["wirkung"]]
    zeile["felder"] = VORDRUCKE[z["vordruck"]]["felder"]
    zeile["stand"] = "abgeloest" if z.get("abgeloest_am") else "aktiv"
    zeile["stand_anzeige"] = "Abgelöst" if z.get("abgeloest_am") else "Aktiv"
    return zeile


# ── Erklaerungsarten ─────────────────────────────────────────────────────────


def arten(db: Session, tenant_id: str, *, alle_fassungen: bool = False) -> list[dict[str, Any]]:
    zeilen = db.execute(text(_SQL_ARTEN), {"t": tenant_id, "alle": alle_fassungen}).mappings().all()
    return [_art_zeile(z) for z in zeilen]


def _aktive_art(db: Session, tenant_id: str, schluessel: str) -> dict[str, Any]:
    z = db.execute(text(_SQL_AKTIVE_ART), {"t": tenant_id, "s": schluessel}).mappings().first()
    if not z:
        raise EntityNotFoundError("Erklaerungsart", schluessel)
    return _art_zeile(z)


def art_anlegen(db: Session, tenant_id: str, akteur: str, *, vordruck: str, wortlaut: str,
                bezeichnung: Optional[str] = None, schluessel: Optional[str] = None,
                gueltigkeit: Optional[str] = None, wirkung: Optional[str] = None,
                erneut_einholen: bool = False, original: Optional[str] = None) -> dict[str, Any]:
    """Neue Erklaerungsart oder neue Fassung einer bestehenden (gleicher Schluessel): die alte wird abgeloest.
    Ohne Angabe gelten Bezeichnung, Gueltigkeit und Wirkung des Vordrucktyps. ``original`` ist das eigene Schreiben
    des Mandanten (PDF als Base64); es gehoert zur Fassung und wird nicht in die neue Fassung uebernommen."""
    if vordruck not in VORDRUCKE:
        raise ValidationFailedError(f"Vordruck muss einer von {', '.join(VORDRUCKE)} sein.")
    vorgabe = VORDRUCKE[vordruck]
    schluessel = (schluessel or "").strip().lower() or (vordruck if vordruck != "allgemein" else "")
    if not re.fullmatch(r"[a-z][a-z0-9_]{1,59}", schluessel):
        raise ValidationFailedError("Schluessel fehlt oder ist ungueltig (Kleinbuchstaben, Ziffern, Unterstrich).")
    gueltigkeit = gueltigkeit or vorgabe["gueltigkeit"]
    wirkung = wirkung or vorgabe["wirkung"]
    if gueltigkeit not in GUELTIGKEITEN:
        raise ValidationFailedError("Gueltigkeit muss bis_widerruf oder erntejahr sein.")
    if wirkung not in WIRKUNGEN:
        raise ValidationFailedError("Wirkung muss hinweis oder sperre sein.")
    wortlaut = (wortlaut or "").strip()
    if len(wortlaut) < 20:
        raise ValidationFailedError("Wortlaut fehlt - den Text der Erklaerung aus dem eigenen Schreiben eintragen.")
    if len(wortlaut) > 20000:
        raise ValidationFailedError("Wortlaut ist laenger als 20.000 Zeichen.")
    bez = _text(bezeichnung, "Bezeichnung", 200, pflicht=False) or vorgabe["bezeichnung"]
    original_pdf = _original_pruefen(original)

    db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:k, 0))"),
               {"k": f"valeo.erklaerungsart:{tenant_id}:{schluessel}"})
    alt = db.execute(text("SELECT id, fassung, vordruck FROM domain_portal.erklaerungsarten WHERE tenant_id = :t "
                          "AND schluessel = :s ORDER BY fassung DESC LIMIT 1"),
                     {"t": tenant_id, "s": schluessel}).mappings().first()
    if alt and alt["vordruck"] != vordruck:
        raise ValidationFailedError(
            f"Schluessel {schluessel} hat den Vordruck {alt['vordruck']}; eine neue Fassung behaelt den Vordruck.")
    if alt:
        db.execute(text("UPDATE domain_portal.erklaerungsarten SET abgeloest_am = now(), abgeloest_von = :v "
                        "WHERE id = :id AND abgeloest_am IS NULL"), {"id": alt["id"], "v": akteur})
    neu_id = db.execute(text(
        "INSERT INTO domain_portal.erklaerungsarten (tenant_id, schluessel, fassung, bezeichnung, vordruck, wortlaut, "
        "wortlaut_sha256, gueltigkeit, wirkung, erneut_einholen, angelegt_von, original, original_dateiname, "
        "original_sha256) VALUES (:t, :s, :f, :b, :v, :w, :sha, :g, :wi, :e, :von, :o, :od, :osha) RETURNING id"),
        {"t": tenant_id, "s": schluessel, "f": (alt["fassung"] + 1) if alt else 1, "b": bez, "v": vordruck,
         "w": wortlaut, "sha": hashlib.sha256(wortlaut.encode("utf-8")).hexdigest(), "g": gueltigkeit,
         "wi": wirkung, "e": bool(erneut_einholen), "von": akteur, "o": original_pdf,
         "od": _original_dateiname(bez, (alt["fassung"] + 1) if alt else 1) if original_pdf else None,
         "osha": hashlib.sha256(original_pdf).hexdigest() if original_pdf else None}).scalar_one()
    return _art_zeile(db.execute(text(_SQL_ART_ID), {"id": neu_id}).mappings().one())


def _original_pruefen(original: Optional[str]) -> Optional[bytes]:
    """Originalschreiben des Mandanten: PDF bis 10 MB, das sich lesen laesst (es wird spaeter angehaengt)."""
    if not original:
        return None
    try:
        daten = base64.b64decode(original, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValidationFailedError("Originalschreiben ist kein gueltiges Base64.") from exc
    if not daten.startswith(b"%PDF-"):
        raise ValidationFailedError("Originalschreiben muss ein PDF sein.")
    if len(daten) > MAX_BYTES:
        raise ValidationFailedError("Originalschreiben ist groesser als 10 MB.")
    from pypdf import PdfReader
    from pypdf.errors import PdfReadError

    try:
        leser = PdfReader(BytesIO(daten))
        if leser.is_encrypted or not leser.pages:
            raise ValidationFailedError("Originalschreiben ist verschluesselt oder leer.")
    except (PdfReadError, ValueError, KeyError, TypeError) as exc:  # pypdf wirft bei Bruch auch Grundtypen
        raise ValidationFailedError("Originalschreiben laesst sich nicht als PDF lesen.") from exc
    return daten


_UMLAUTE = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "Ä": "Ae", "Ö": "Oe", "Ü": "Ue", "ß": "ss"})


def _dateistamm(text_: str) -> str:
    """Dateiname ohne Sonderzeichen; Umlaute ausgeschrieben ("Qualitaetsvereinbarung", nicht "Qualit_ts...")."""
    return re.sub(r"[^A-Za-z0-9_-]+", "_", text_.translate(_UMLAUTE)).strip("_")


def _original_dateiname(bezeichnung: str, fassung: int) -> str:
    return f"{_dateistamm(bezeichnung)[:180] or 'Original'}_Fassung_{fassung}_Original.pdf"


def original_inhalt(db: Session, tenant_id: str, art_id: str) -> tuple[bytes, str]:
    """Originalschreiben einer Fassung (Innendienst)."""
    z = db.execute(text("SELECT original, original_dateiname FROM domain_portal.erklaerungsarten "
                        "WHERE id = :id AND tenant_id = :t"), {"id": art_id, "t": tenant_id}).first()
    if not z or z[0] is None:
        raise EntityNotFoundError("Originalschreiben", art_id)
    return bytes(z[0]), z[1]


def art_beenden(db: Session, tenant_id: str, art_id: str, akteur: str) -> None:
    """Erklaerungsart nicht mehr einholen (ablösen ohne neue Fassung)."""
    if not db.execute(text("UPDATE domain_portal.erklaerungsarten SET abgeloest_am = now(), abgeloest_von = :v "
                           "WHERE id = :id AND tenant_id = :t AND abgeloest_am IS NULL RETURNING id"),
                      {"id": art_id, "t": tenant_id, "v": akteur}).first():
        raise EntityNotFoundError("Erklaerungsart", art_id)


# ── Erklaerungen je Kunde ─────────────────────────────────────────────────────


def _kunde(db: Session, tenant_id: str, customer_id: str) -> dict[str, Any]:
    # address ist jsonb (Strasse unter street/strasse); PLZ und Ort sind eigene Spalten.
    z = db.execute(text("SELECT id, customer_number, company_name, coalesce(address ->> 'street', "
                        "address ->> 'strasse') AS address, postal_code, city, tax_id "
                        "FROM domain_crm.customers WHERE tenant_id = :t AND id = :k"),
                   {"t": tenant_id, "k": customer_id}).mappings().first()
    if not z:
        raise EntityNotFoundError("Kunde", customer_id)
    return dict(z)


def _erklaerung_zeile(z: dict[str, Any]) -> dict[str, Any]:
    zeile = dict(z)
    zeile["eingang_anzeige"] = EINGAENGE.get(z["eingang"], z["eingang"])
    zeile["stand"] = "widerrufen" if z.get("widerrufen_am") else "gueltig"
    # Anzeige in der Maske; ``stand`` bleibt der Schluessel fuer Bedingungen (visibleWhen).
    zeile["stand_anzeige"] = "Widerrufen" if z.get("widerrufen_am") else "Gültig"
    zeile["hat_scan"] = bool(z.get("scan_dateiname"))
    return zeile


def _gueltige(db: Session, tenant_id: str, customer_id: str, art: dict[str, Any],
              erntejahr: Optional[int]) -> Optional[dict[str, Any]]:
    """Juengste nicht widerrufene Erklaerung, die fuer diese Art (und das Erntejahr) gilt."""
    if art["gueltigkeit"] == "erntejahr" and erntejahr is None:
        return None
    z = db.execute(text(_SQL_GUELTIGE),
        {"t": tenant_id, "k": customer_id, "s": art["schluessel"], "nur_fassung": bool(art["erneut_einholen"]),
         "f": art["fassung"], "je_jahr": art["gueltigkeit"] == "erntejahr", "j": erntejahr}).mappings().first()
    return _erklaerung_zeile(z) if z else None


def stand(db: Session, tenant_id: str, customer_id: str, erntejahr: Optional[int] = None) -> list[dict[str, Any]]:
    """Je aktiver Erklaerungsart: liegt eine gueltige Erklaerung vor? Erntejahr ohne Angabe = laufendes Jahr."""
    jahr = erntejahr or business_today().year
    zeilen = []
    for art in arten(db, tenant_id):
        erkl = _gueltige(db, tenant_id, customer_id, art, jahr)
        zeilen.append({
            "id": art["schluessel"], "schluessel": art["schluessel"], "bezeichnung": art["bezeichnung"],
            "vordruck": art["vordruck"], "fassung": art["fassung"], "wortlaut": art["wortlaut"],
            "felder": art["felder"], "gueltigkeit": art["gueltigkeit"], "gueltigkeit_anzeige": art["gueltigkeit_anzeige"],
            "wirkung": art["wirkung"], "wirkung_anzeige": art["wirkung_anzeige"],
            "erntejahr": jahr if art["gueltigkeit"] == "erntejahr" else None,
            "vorliegend": erkl is not None, "stand_anzeige": "Liegt vor" if erkl else "Fehlt",
            "erklaerung_id": erkl["id"] if erkl else None, "erklaert_am": erkl["erklaert_am"] if erkl else None,
            "eingang_anzeige": erkl["eingang_anzeige"] if erkl else None,
            "unterzeichner": erkl["unterzeichner"] if erkl else None, "angaben": erkl["angaben"] if erkl else {},
        })
    return zeilen


def fehlende(db: Session, tenant_id: str, customer_id: str, erntejahr: Optional[int]) -> dict[str, list[str]]:
    """``{"sperren": [...], "hinweise": [...]}`` - Bezeichnungen der fehlenden Erklaerungen nach Wirkung."""
    ergebnis: dict[str, list[str]] = {"sperren": [], "hinweise": []}
    for z in stand(db, tenant_id, customer_id, erntejahr):
        if not z["vorliegend"]:
            name = z["bezeichnung"] + (f" {z['erntejahr']}" if z["erntejahr"] else "")
            ergebnis["sperren" if z["wirkung"] == "sperre" else "hinweise"].append(name)
    return ergebnis


def hinweise(db: Session, tenant_id: str, customer_id: str, erntejahr: Optional[int]) -> list[str]:
    """Hinweistexte fuer Annahme und Abrechnung: was fehlt und was es bewirkt."""
    f = fehlende(db, tenant_id, customer_id, erntejahr)
    return ([f"Erklaerung fehlt, die Abrechnung ist gesperrt: {n}" for n in f["sperren"]]
            + [f"Erklaerung fehlt: {n}" for n in f["hinweise"]])


def abrechnung_pruefen(db: Session, tenant_id: str, customer_id: str, erntejahr: Optional[int]) -> None:
    """Verweigert die endgueltige Abrechnung, solange eine sperrende Erklaerung fehlt."""
    sperren = fehlende(db, tenant_id, customer_id, erntejahr)["sperren"]
    if sperren:
        raise ValidationFailedError(
            "Abrechnung gesperrt - es fehlt die Erklaerung des Kunden: " + "; ".join(sperren)
            + ". Im Portal abgeben lassen oder den Eingang in der Kundenakte erfassen.")


def _angaben_pruefen(vordruck: str, angaben: Optional[dict[str, Any]]) -> dict[str, Any]:
    vorgabe = VORDRUCKE[vordruck]
    roh = angaben or {}
    if not isinstance(roh, dict):
        raise ValidationFailedError("Angaben muessen ein Objekt sein.")
    bekannt = {f["key"] for f in vorgabe["felder"]}
    fremd = set(roh) - bekannt
    if fremd:
        raise ValidationFailedError(f"Unbekannte Angaben: {', '.join(sorted(fremd))}.")
    sauber: dict[str, Any] = {}
    for feld in vorgabe["felder"]:
        wert = roh.get(feld["key"])
        if feld["typ"] == "ja_nein":
            if isinstance(wert, str):
                wert = {"ja": True, "true": True, "nein": False, "false": False}.get(wert.strip().lower(), wert)
            if wert is None or wert == "":
                if feld.get("pflicht"):
                    raise ValidationFailedError(f"{feld['label']}: Ja oder Nein angeben.")
                continue
            if not isinstance(wert, bool):
                raise ValidationFailedError(f"{feld['label']}: Ja oder Nein angeben.")
            if feld.get("muss_ja") and not wert:
                raise ValidationFailedError(f"{feld['label']}: ohne Ja ist die Erklaerung nicht abgebbar.")
            sauber[feld["key"]] = wert
            continue
        wert = (str(wert).strip() if wert is not None else "")
        if not wert:
            if feld.get("pflicht"):
                raise ValidationFailedError(f"{feld['label']} fehlt.")
            continue
        if len(wert) > 300:
            raise ValidationFailedError(f"{feld['label']} ist laenger als 300 Zeichen.")
        if feld["typ"] == "auswahl" and wert not in feld["optionen"]:
            raise ValidationFailedError(f"{feld['label']} muss eines von {', '.join(feld['optionen'])} sein.")
        if feld.get("muster") and not re.fullmatch(feld["muster"], wert.upper() if feld["key"] != "kulturen" else wert):
            raise ValidationFailedError(f"{feld['label']} hat kein gueltiges Format.")
        sauber[feld["key"]] = wert.upper() if feld.get("muster") else wert
    for gruppe, name in (vorgabe.get("gruppen") or {}).items():
        if not any(sauber.get(f["key"]) for f in vorgabe["felder"] if f.get("gruppe") == gruppe):
            raise ValidationFailedError(f"{name} fehlt.")
    return sauber


def abgeben(db: Session, tenant_id: str, customer_id: str, akteur: str, *, schluessel: str, eingang: str,
            unterzeichner: str, angaben: Optional[dict[str, Any]] = None, erntejahr: Optional[int] = None,
            erklaert_am: Optional[date] = None, bestaetigt: bool = False, scan_base64: Optional[str] = None,
            scan_dateiname: Optional[str] = None) -> dict[str, Any]:
    """Erklaerung abgeben (Portal) oder ihren Eingang erfassen (Scan, Papier). Eine noch gueltige Erklaerung
    derselben Art (und desselben Erntejahrs) wird dabei widerrufen - die neue ersetzt sie, beide bleiben belegt."""
    if eingang not in EINGAENGE:
        raise ValidationFailedError("Eingang muss portal, scan oder papier sein.")
    _kunde(db, tenant_id, customer_id)
    art = _aktive_art(db, tenant_id, schluessel)
    if eingang == "portal" and not bestaetigt:
        raise ValidationFailedError("Den Wortlaut der Erklaerung ausdruecklich bestaetigen.")
    heute = business_today()
    am = erklaert_am or heute
    if am > heute:
        raise ValidationFailedError("Datum der Erklaerung liegt in der Zukunft.")
    if art["gueltigkeit"] == "erntejahr":
        erntejahr = erntejahr or heute.year
        if not 2000 <= int(erntejahr) <= 2100:
            raise ValidationFailedError("Erntejahr ist ungueltig.")
    else:
        erntejahr = None
    sauber = _angaben_pruefen(art["vordruck"], angaben)
    name = _text(unterzeichner, "Unterzeichner", 200)
    scan = None
    scan_name = None
    if eingang == "scan":
        try:
            scan = base64.b64decode(scan_base64 or "", validate=True)
        except (binascii.Error, ValueError) as exc:
            raise ValidationFailedError("Scan ist kein gueltiges Base64.") from exc
        if not scan.startswith(b"%PDF-"):
            raise ValidationFailedError("Scan muss ein PDF sein.")
        if len(scan) > MAX_BYTES:
            raise ValidationFailedError("Scan ist groesser als 10 MB.")
        scan_name = (scan_dateiname or "").strip().replace("/", "_").replace("\\", "_") or f"{schluessel}.pdf"
        if not scan_name.lower().endswith(".pdf"):
            scan_name += ".pdf"
    elif scan_base64:
        raise ValidationFailedError("Ein Scan gehoert zum Eingang scan.")

    db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:k, 0))"),
               {"k": f"valeo.kundenerklaerung:{tenant_id}:{customer_id}:{schluessel}"})
    vorher = _gueltige(db, tenant_id, customer_id, art, erntejahr)
    if vorher:
        db.execute(text("UPDATE domain_portal.kundenerklaerungen SET widerrufen_am = now(), widerrufen_von = :v, "
                        "widerrufen_grund = 'Durch neue Erklaerung ersetzt' WHERE id = :id AND widerrufen_am IS NULL"),
                   {"id": vorher["id"], "v": akteur})
    try:
        neu = db.execute(text(
            "INSERT INTO domain_portal.kundenerklaerungen (tenant_id, customer_id, art_id, schluessel, fassung, "
            "wortlaut_sha256, erntejahr, angaben, eingang, unterzeichner, erklaert_am, erfasst_von, scan, "
            "scan_dateiname, scan_sha256) VALUES (:t, :k, :art, :s, :f, :sha, :j, CAST(:a AS jsonb), :e, :u, :am, "
            ":von, :scan, :sname, :ssha) RETURNING id"),
            {"t": tenant_id, "k": customer_id, "art": art["id"], "s": schluessel, "f": art["fassung"],
             "sha": art["wortlaut_sha256"], "j": erntejahr, "a": json.dumps(sauber), "e": eingang, "u": name,
             "am": am, "von": akteur, "scan": scan, "sname": scan_name,
             "ssha": hashlib.sha256(scan).hexdigest() if scan else None}).scalar_one()
    except IntegrityError as exc:
        raise ValidationFailedError("Erklaerung verletzt eine Datenbankregel.") from exc
    return erklaerung(db, tenant_id, neu)


def erklaerung(db: Session, tenant_id: str, erklaerung_id: str, *, customer_id: Optional[str] = None) -> dict[str, Any]:
    z = db.execute(text(_SQL_ERKLAERUNG),
                   {"id": erklaerung_id, "t": tenant_id, "k": customer_id}).mappings().first()
    if not z:
        raise EntityNotFoundError("Kundenerklaerung", erklaerung_id)
    return _erklaerung_zeile(z)


def verlauf(db: Session, tenant_id: str, customer_id: str) -> list[dict[str, Any]]:
    """Alle Erklaerungen des Kunden, auch widerrufene - der Nachweis, wer wann was erklaert hat."""
    zeilen = db.execute(text(_SQL_VERLAUF), {"t": tenant_id, "k": customer_id}).mappings().all()
    return [_erklaerung_zeile(z) for z in zeilen]


def widerrufen(db: Session, tenant_id: str, erklaerung_id: str, akteur: str, grund: str, *,
               customer_id: Optional[str] = None) -> None:
    """Widerruf - durch den Kunden im Portal (``customer_id`` gesetzt) oder den Innendienst."""
    g = _text(grund, "Grund", 300)
    if not db.execute(text("UPDATE domain_portal.kundenerklaerungen SET widerrufen_am = now(), widerrufen_von = :v, "
                           "widerrufen_grund = :g WHERE id = :id AND tenant_id = :t AND widerrufen_am IS NULL "
                           "AND (CAST(:k AS text) IS NULL OR customer_id = :k) RETURNING id"),
                      {"id": erklaerung_id, "t": tenant_id, "v": akteur, "g": g, "k": customer_id}).first():
        raise EntityNotFoundError("Kundenerklaerung", erklaerung_id)


def scan_inhalt(db: Session, tenant_id: str, erklaerung_id: str) -> tuple[bytes, str]:
    z = db.execute(text("SELECT scan, scan_dateiname FROM domain_portal.kundenerklaerungen WHERE id = :id "
                        "AND tenant_id = :t AND scan IS NOT NULL"), {"id": erklaerung_id, "t": tenant_id}).first()
    if not z:
        raise EntityNotFoundError("Scan der Kundenerklaerung", erklaerung_id)
    return bytes(z[0]), z[1]


def offene(db: Session, tenant_id: str, erntejahr: Optional[int] = None) -> list[dict[str, Any]]:
    """Arbeitsliste: Kunden mit Ernteannahmen im Erntejahr, denen eine Erklaerung fehlt."""
    jahr = erntejahr or business_today().year
    kunden = db.execute(text(
        "SELECT c.id, c.customer_number, c.company_name, count(*) AS annahmen FROM domain_inventory.harvest_acceptances h "
        "JOIN domain_crm.customers c ON c.id = h.customer_id AND c.tenant_id = h.tenant_id "
        "WHERE h.tenant_id = :t AND extract(year FROM h.delivery_date) = :j AND h.release_status <> 'cancelled' "
        "GROUP BY c.id, c.customer_number, c.company_name ORDER BY c.company_name, c.id"),
        {"t": tenant_id, "j": jahr}).mappings().all()
    zeilen = []
    for k in kunden:
        f = fehlende(db, tenant_id, k["id"], jahr)
        if f["sperren"] or f["hinweise"]:
            zeilen.append({"id": k["id"], "kundennummer": k["customer_number"], "kunde": k["company_name"],
                           "annahmen": k["annahmen"], "erntejahr": jahr, "sperrend": "; ".join(f["sperren"]),
                           "hinweise": "; ".join(f["hinweise"]), "gesperrt": "Ja" if f["sperren"] else "Nein"})
    return zeilen


# ── Vordruck ──────────────────────────────────────────────────────────────────


def vordruck_pdf(db: Session, tenant_id: str, customer_id: str, schluessel: str,
                 erntejahr: Optional[int] = None) -> tuple[bytes, str]:
    """Vorbefuellter Vordruck zum Unterschreiben: Firma, Kunde, Wortlaut der aktiven Fassung, Felder mit den Angaben
    der letzten Erklaerung, Ort/Datum/Unterschrift. Schreibt nichts."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    from app.services.futtermittel_etikett import firmenangaben

    art = _aktive_art(db, tenant_id, schluessel)
    kunde = _kunde(db, tenant_id, customer_id)
    jahr = (erntejahr or business_today().year) if art["gueltigkeit"] == "erntejahr" else None
    letzte = _gueltige(db, tenant_id, customer_id, art, jahr)
    if letzte is None:
        z = db.execute(text("SELECT angaben FROM domain_portal.kundenerklaerungen WHERE tenant_id = :t "
                            "AND customer_id = :k AND schluessel = :s ORDER BY erfasst_am DESC LIMIT 1"),
                       {"t": tenant_id, "k": customer_id, "s": schluessel}).first()
        vorbelegt = (z[0] if z else None) or {}
    else:
        vorbelegt = letzte["angaben"] or {}
    firma = firmenangaben(db, tenant_id)

    ink = colors.HexColor("#15354A")
    grau = colors.HexColor("#4A6272")
    klein = ParagraphStyle("klein", fontName="Helvetica", fontSize=8, leading=10, textColor=grau)
    normal = ParagraphStyle("normal", fontName="Helvetica", fontSize=10, leading=13.5, textColor=ink)
    titel = ParagraphStyle("titel", fontName="Helvetica-Bold", fontSize=15, leading=19, textColor=ink)
    stream = BytesIO()
    doc = SimpleDocTemplate(stream, pagesize=A4, title=art["bezeichnung"], leftMargin=20 * mm, rightMargin=20 * mm,
                            topMargin=18 * mm, bottomMargin=18 * mm)

    def zeilen_text(teile: list[Optional[str]]) -> str:
        return "<br/>".join(escape(t) for t in teile if t)

    absender = zeilen_text([firma.get("name"), firma.get("strasse"),
                            " ".join(x for x in (firma.get("plz"), firma.get("ort")) if x)])
    kunde_text = zeilen_text([kunde["company_name"], kunde.get("address"),
                              " ".join(x for x in (kunde.get("postal_code"), kunde.get("city")) if x),
                              f"Kundennummer {kunde['customer_number']}"])
    inhalt: list[Any] = [
        Table([[Paragraph(kunde_text, normal), Paragraph(absender, klein)]], colWidths=[100 * mm, 70 * mm],
              style=TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")])),
        Spacer(1, 10 * mm),
        Paragraph(escape(art["bezeichnung"]) + (f" &ndash; Erntejahr {jahr}" if jahr else ""), titel),
        Paragraph(f"Fassung {art['fassung']} &middot; {escape(art['gueltigkeit_anzeige'])}", klein),
        Spacer(1, 5 * mm),
    ]
    for absatz in [a for a in re.split(r"\n\s*\n", art["wortlaut"]) if a.strip()]:
        inhalt += [Paragraph(escape(absatz.strip()).replace("\n", "<br/>"), normal), Spacer(1, 2.5 * mm)]
    felder = art["felder"]
    if felder:
        tabelle = []
        for feld in felder:
            wert = vorbelegt.get(feld["key"])
            if feld["typ"] == "ja_nein":
                anzeige = ("[X] Ja   [ ] Nein" if wert is True else "[ ] Ja   [X] Nein" if wert is False
                           else "[ ] Ja   [ ] Nein")
            elif feld["typ"] == "auswahl":
                anzeige = "   ".join(("[X] " if wert == k else "[ ] ") + v for k, v in feld["optionen"].items())
            else:
                anzeige = str(wert) if wert else ""
            tabelle.append([Paragraph(escape(feld["label"]), klein), Paragraph(escape(anzeige), normal)])
        inhalt += [Spacer(1, 4 * mm), Table(tabelle, colWidths=[70 * mm, 100 * mm], rowHeights=None, style=TableStyle([
            ("BOX", (0, 0), (-1, -1), 0.6, ink), ("INNERGRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#9DB2BF")),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7)]))]
    inhalt += [
        Spacer(1, 16 * mm),
        Table([["", ""], [Paragraph("Ort, Datum", klein), Paragraph("Unterschrift, Name in Druckbuchstaben", klein)]],
              colWidths=[70 * mm, 100 * mm],
              style=TableStyle([("LINEABOVE", (0, 1), (0, 1), 0.6, ink), ("LINEABOVE", (1, 1), (1, 1), 0.6, ink),
                                ("LEFTPADDING", (1, 0), (1, -1), 10)])),
        Spacer(1, 8 * mm),
        Paragraph("Unterschrieben zurück an den Landhandel oder im Kundenportal elektronisch abgeben. Prüfsumme des "
                  f"Wortlauts: {art['wortlaut_sha256'][:16]}", klein),
    ]
    if art.get("hat_original"):
        inhalt.append(Paragraph("Dahinter folgt das Schreiben des Landhandels zu dieser Erklärung.", klein))
    doc.build(inhalt)
    name = _dateistamm(f"{art['bezeichnung']}_{kunde['customer_number']}")
    pdf = stream.getvalue()
    if art.get("hat_original"):
        pdf = _mit_original(pdf, original_inhalt(db, tenant_id, art["id"])[0])
    return pdf, f"{name}{'_' + str(jahr) if jahr else ''}.pdf"


def _mit_original(vordruck: bytes, original: bytes) -> bytes:
    """Vorbefuellter Vordruck, dahinter das Originalschreiben des Mandanten unveraendert (keine Formularfelder)."""
    from pypdf import PdfReader, PdfWriter

    schreiber = PdfWriter()
    schreiber.append(PdfReader(BytesIO(vordruck)))
    schreiber.append(PdfReader(BytesIO(original)))
    ziel = BytesIO()
    schreiber.write(ziel)
    return ziel.getvalue()
