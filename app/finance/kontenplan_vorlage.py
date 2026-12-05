"""Branchenvorlage Kontenrahmen und Uebernahme je Mandant: Probelauf, Vergleich, Auswahl, Freigabe (Wave D4a).

Vorgabe 04.12.2026 (Finanzbuchhaltung, Abschn. 3/4/7/8/22). Ein historischer Kontenplan (z. B. L3-Export
"Bilanz-Zuordnungen" mit den Spalten Sachkonto, Bilanz-Aktiva, Bilanz-Passiva, Bezeichnung) ist ein **Vorschlag**:

* **Probelauf** zaehlt und prueft nur - nichts wird geschrieben. Wiederholte Importe derselben Datei (gleiche
  Pruefsumme) ergeben dieselbe Vorlage.
* **Codes getrennt:** Die Aktiva-Spalte des L3-Exports enthaelt Bilanz-Aktiva-Codes (1xxxx) *und* GuV-Codes (3xxxx);
  sie werden nach der ersten Ziffer in Aktiva bzw. GuV getrennt. Was nicht in dieses Schema passt, bleibt als
  **Konflikt** sichtbar und wird nicht umgedeutet.
* **Zwei Bilanzseiten** (Aktiva- und Passiva-Code) werden erhalten; der Ausweis je Saldo folgt erst aus einer
  bestaetigten Berichtsregel - bis dahin Pruefstatus ``offen``.
* **Kontonummern bleiben Text.** Ein Tabellenprogramm speichert sie als Zahl und verliert fuehrende Nullen; bei
  festgelegter Kontolaenge werden sie aufgefuellt.
* **Branchenvorlage ohne Mandant** (Entscheidung 04.12.2026), versioniert, geschrieben nur vom Betreiber; ein Entwurf
  geht nur in Testmandanten, eine freigegebene Vorlage in jeden Mandanten.
* **Auswahl je Mandant:** Vorschlag und bestehende Zuordnung stehen je Konto nebeneinander; uebernommen werden nur die
  gewaehlten Konten - fehlende Sachkonten werden angelegt, bestehende nie veraendert, die Zuordnung entsteht als
  Entwurf, jede Uebernahme wird protokolliert. Eine abweichende Kanzleizuordnung bleibt gueltig, bis der Mandant aendert.

Der betriebliche Kontenplan selbst gehoert nicht ins Repository; er wird aus einem privaten Pfad oder per Upload gelesen.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import zipfile
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Iterable, Optional
from xml.etree import ElementTree

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.exceptions import EntityNotFoundError, ValidationFailedError

#: Ausweisverfahren: fest (eine Seite), wechsel (Einzelkonto nach Saldo), personenkonten (brutto je Personenkonto).
AUSWEIS = ("fest", "wechsel", "personenkonten")

KOPF = ("sachkonto", "bilanz-aktiva", "bilanz-passiva", "bezeichnung sachkonto")
_ZAHL = re.compile(r"^\d+(?:[.,]0+)?$")
_CODE = re.compile(r"^\d{5}$")

_T = "{urn:oasis:names:tc:opendocument:xmlns:table:1.0}"
_X = "{urn:oasis:names:tc:opendocument:xmlns:text:1.0}"
_O = "{urn:oasis:names:tc:opendocument:xmlns:office:1.0}"


@dataclass
class Zeile:
    konto: str
    bezeichnung: str
    aktiva_code: Optional[str]
    passiva_code: Optional[str]
    guv_code: Optional[str]
    quelle_zeile: int
    pruefstatus: str = "geprueft"
    hinweise: list[str] = field(default_factory=list)


def pruefsumme(inhalt: bytes) -> str:
    return hashlib.sha256(inhalt).hexdigest()


def _ods_zeilen(inhalt: bytes) -> list[list[str]]:
    """Erstes Tabellenblatt einer ODS-Datei als Zeilen - ohne Zusatzpaket, nur ``content.xml``."""
    with zipfile.ZipFile(io.BytesIO(inhalt)) as archiv:
        wurzel = ElementTree.fromstring(archiv.read("content.xml"))  # noqa: S314 - lokale Datei des Mandanten
    blatt = next(wurzel.iter(_T + "table"), None)
    if blatt is None:
        return []
    zeilen: list[list[str]] = []
    for reihe in blatt.iter(_T + "table-row"):
        werte: list[str] = []
        for zelle in reihe:
            if zelle.tag not in (_T + "table-cell", _T + "covered-table-cell"):
                continue
            if zelle.get(_O + "value-type") in ("float", "percentage", "currency"):
                wert = zelle.get(_O + "value") or ""
            else:
                wert = "\n".join("".join(p.itertext()) for p in zelle.findall(_X + "p"))
            werte += [wert] * min(int(zelle.get(_T + "number-columns-repeated", "1")), 16)
        while werte and not werte[-1].strip():
            werte.pop()
        if werte:
            zeilen.append(werte)
    return zeilen


def tabellenzeilen(dateiname: str, inhalt: bytes) -> list[list[str]]:
    """ODS oder CSV (Semikolon, UTF-8) als Zeilen."""
    name = dateiname.lower()
    if name.endswith(".ods"):
        return _ods_zeilen(inhalt)
    if name.endswith(".csv"):
        return [r for r in csv.reader(io.StringIO(inhalt.decode("utf-8-sig")), delimiter=";") if any(c.strip() for c in r)]
    raise ValidationFailedError("Erwartet wird eine ODS- oder CSV-Datei.")


def _konto(roh: str, kontolaenge: Optional[int]) -> Optional[str]:
    wert = (roh or "").strip()
    if not _ZAHL.match(wert):
        return None
    ziffern = re.split(r"[.,]", wert)[0]
    if kontolaenge and len(ziffern) < kontolaenge:
        ziffern = ziffern.zfill(kontolaenge)
    return ziffern


def _code(roh: str) -> Optional[str]:
    wert = (roh or "").strip()
    if not wert:
        return None
    wert = re.split(r"[.,]", wert)[0] if _ZAHL.match(wert) else wert
    return wert


def zeilen_lesen(tabelle: list[list[str]], kontolaenge: Optional[int] = 4) -> list[Zeile]:
    """Datenzeilen ab der Kopfzeile ``Sachkonto | Bilanz-Aktiva | Bilanz-Passiva | Bezeichnung Sachkonto``."""
    kopf = next((i for i, r in enumerate(tabelle)
                 if tuple(c.strip().lower() for c in r[:4]) == KOPF), None)
    if kopf is None:
        raise ValidationFailedError("Kopfzeile 'Sachkonto; Bilanz-Aktiva; Bilanz-Passiva; Bezeichnung Sachkonto' fehlt.")
    ergebnis: list[Zeile] = []
    gesehen: dict[str, Zeile] = {}
    for nummer, reihe in enumerate(tabelle[kopf + 1:], start=kopf + 2):
        reihe = (reihe + ["", "", "", ""])[:4]
        konto = _konto(reihe[0], kontolaenge)
        if konto is None:
            if any(c.strip() for c in reihe):
                ergebnis.append(Zeile(konto=(reihe[0] or "").strip()[:20] or "?", bezeichnung=reihe[3].strip(),
                                      aktiva_code=None, passiva_code=None, guv_code=None, quelle_zeile=nummer,
                                      pruefstatus="konflikt", hinweise=["Sachkonto ist keine Kontonummer."]))
            continue
        links, rechts = _code(reihe[1]), _code(reihe[2])
        zeile = Zeile(konto=konto, bezeichnung=reihe[3].strip(), aktiva_code=None, passiva_code=None, guv_code=None,
                      quelle_zeile=nummer)
        if links:
            if _CODE.match(links) and links[0] == "1":
                zeile.aktiva_code = links
            elif _CODE.match(links) and links[0] == "3":
                zeile.guv_code = links
            else:
                zeile.aktiva_code = links
                zeile.pruefstatus = "konflikt"
                zeile.hinweise.append(f"Aktiva-Spalte enthaelt {links} - weder Aktiva (1xxxx) noch GuV (3xxxx).")
        if rechts:
            zeile.passiva_code = rechts
            if not (_CODE.match(rechts) and rechts[0] == "2"):
                zeile.pruefstatus = "konflikt"
                zeile.hinweise.append(f"Passiva-Spalte enthaelt {rechts} - kein Passiva-Code (2xxxx).")
        if not (zeile.aktiva_code or zeile.passiva_code or zeile.guv_code):
            zeile.pruefstatus = "offen" if zeile.pruefstatus == "geprueft" else zeile.pruefstatus
            zeile.hinweise.append("Ohne Berichtscode.")
        if zeile.aktiva_code and zeile.passiva_code and zeile.pruefstatus == "geprueft":
            zeile.pruefstatus = "offen"
            zeile.hinweise.append("Aktiva- und Passiva-Code: Ausweis erst nach bestaetigter Berichtsregel.")
        if zeile.guv_code and zeile.passiva_code and zeile.pruefstatus == "geprueft":
            zeile.pruefstatus = "offen"
            zeile.hinweise.append("GuV- und Passiva-Code zugleich.")
        if not zeile.bezeichnung:
            zeile.pruefstatus = "offen" if zeile.pruefstatus == "geprueft" else zeile.pruefstatus
            zeile.hinweise.append("Ohne Bezeichnung.")
        if konto in gesehen:
            frueher = gesehen[konto]
            for z in (frueher, zeile):
                z.pruefstatus = "konflikt"
            zeile.hinweise.append(f"Konto {konto} steht auch in Zeile {frueher.quelle_zeile}.")
            continue  # erste Fundstelle bleibt, beide sind Konflikt
        gesehen[konto] = zeile
        ergebnis.append(zeile)
    return ergebnis


def probelauf(zeilen: Iterable[Zeile]) -> dict[str, Any]:
    """Zahlen ohne Inhalte (keine Bezeichnungen) - darf in Protokolle."""
    liste = list(zeilen)
    zaehle = lambda bedingung: sum(1 for z in liste if bedingung(z))  # noqa: E731
    return {
        "zeilen": len(liste),
        "geprueft": zaehle(lambda z: z.pruefstatus == "geprueft"),
        "offen": zaehle(lambda z: z.pruefstatus == "offen"),
        "konflikt": zaehle(lambda z: z.pruefstatus == "konflikt"),
        "mit_aktiva": zaehle(lambda z: z.aktiva_code),
        "mit_passiva": zaehle(lambda z: z.passiva_code),
        "mit_guv": zaehle(lambda z: z.guv_code),
        "zwei_bilanzseiten": zaehle(lambda z: z.aktiva_code and z.passiva_code),
        "berichtscodes": len({c for z in liste for c in (z.aktiva_code, z.passiva_code, z.guv_code) if c}),
    }




# --- Branchenvorlage (mandantenunabhaengig; schreibt nur der Betreiber) ---------------------------------------------


def importieren(db: Session, zeilen: list[Zeile], *, schluessel: str, name: str, kontenrahmen: str, quelle: str,
                summe: str, quelle_stand: Optional[date] = None) -> dict[str, Any]:
    """Neue Version der Branchenvorlage - oder die bestehende derselben Datei (gleiche Pruefsumme, idempotent)."""
    vorhanden = db.execute(text("SELECT id, version, zeilen FROM domain_erp.kontenrahmen_vorlagen WHERE pruefsumme = :s"),
                           {"s": summe}).mappings().first()
    if vorhanden:
        return {"vorlage_id": vorhanden["id"], "version": vorhanden["version"], "angelegt": False,
                "zeilen": vorhanden["zeilen"]}
    version = int(db.execute(text("SELECT COALESCE(MAX(version), 0) + 1 FROM domain_erp.kontenrahmen_vorlagen "
                                  "WHERE schluessel = :k"), {"k": schluessel}).scalar_one())
    vorlage_id = db.execute(text(
        "INSERT INTO domain_erp.kontenrahmen_vorlagen (schluessel, name, version, kontenrahmen, quelle, quelle_stand, "
        "pruefsumme, zeilen) VALUES (:k, :n, :ver, :r, :q, :st, :s, :z) RETURNING id"),
        {"k": schluessel, "n": name, "ver": version, "r": kontenrahmen, "q": quelle, "st": quelle_stand, "s": summe,
         "z": len(zeilen)}).scalar_one()
    for z in zeilen:
        db.execute(text(
            "INSERT INTO domain_erp.kontenrahmen_vorlage_konten (vorlage_id, konto, bezeichnung, aktiva_code, "
            "passiva_code, guv_code, quelle_zeile, pruefstatus, hinweis) VALUES (:v, :k, :b, :a, :p, :g, :zl, :ps, :h)"),
            {"v": vorlage_id, "k": z.konto, "b": z.bezeichnung, "a": z.aktiva_code, "p": z.passiva_code,
             "g": z.guv_code, "zl": z.quelle_zeile, "ps": z.pruefstatus, "h": " ".join(z.hinweise) or None})
    return {"vorlage_id": vorlage_id, "version": version, "angelegt": True, "zeilen": len(zeilen)}


def vorlage_freigeben(db: Session, vorlage_id: str, wer: str, grund: str) -> None:
    """Fachliche Freigabe der Branchenvorlage (Betreiber, mit Begruendung) - erst dann fuer alle Mandanten."""
    if not (grund or "").strip():
        raise ValidationFailedError("Die Freigabe braucht eine Begruendung.")
    if not db.execute(text("UPDATE domain_erp.kontenrahmen_vorlagen SET status = 'freigegeben', freigegeben_von = :w, "
                           "freigegeben_am = now(), freigabe_grund = :g WHERE id = :v AND status = 'entwurf' "
                           "RETURNING id"), {"v": vorlage_id, "w": wer, "g": grund.strip()}).scalar():
        raise ValidationFailedError("Nur ein Entwurf der Vorlage kann freigegeben werden.")


def vorlagen(db: Session) -> list[dict[str, Any]]:
    return [dict(r) for r in db.execute(text(
        "SELECT id, schluessel, name, version, kontenrahmen, quelle, quelle_stand, zeilen, status, freigegeben_am, "
        "created_at FROM domain_erp.kontenrahmen_vorlagen ORDER BY schluessel, version DESC")).mappings().fetchmany(200)]


def _vorlage(db: Session, vorlage_id: str) -> dict[str, Any]:
    zeile = db.execute(text("SELECT id, status, version FROM domain_erp.kontenrahmen_vorlagen WHERE id = :v"),
                       {"v": vorlage_id}).mappings().first()
    if zeile is None:
        raise EntityNotFoundError("Kontenrahmen-Vorlage", vorlage_id)
    return dict(zeile)


def ist_testmandant(db: Session, tenant_id: str) -> bool:
    """Testmandant = ``domain_shared.tenants.settings.testmandant`` ist wahr."""
    return bool(db.execute(text("SELECT COALESCE((settings->>'testmandant')::boolean, false) "
                                "FROM domain_shared.tenants WHERE id = :t"), {"t": tenant_id}).scalar())


# --- Mandant: Vergleich, Uebernahme, eigene Zuordnung, Freigabe ------------------------------------------------------


def vergleich(db: Session, tenant_id: str, vorlage_id: str, am: date) -> list[dict[str, Any]]:
    """Je Konto: Vorschlag der Vorlage, Konto im Kontenplan des Mandanten, aktuelle Berichtszuordnung, Status."""
    _vorlage(db, vorlage_id)
    zeilen = db.execute(text(
        """
        SELECT v.konto, v.bezeichnung, v.aktiva_code, v.passiva_code, v.guv_code, v.pruefstatus, v.hinweis,
               coa.account_name AS kontenplan_name,
               b.aktiva_code AS b_aktiva, b.passiva_code AS b_passiva, b.guv_code AS b_guv, b.quelle AS b_quelle,
               b.freigabe AS b_freigabe
        FROM domain_erp.kontenrahmen_vorlage_konten v
        LEFT JOIN domain_erp.chart_of_accounts coa
               ON coa.tenant_id = :t AND coa.account_number = v.konto AND coa.deleted_at IS NULL
        LEFT JOIN LATERAL (
            SELECT aktiva_code, passiva_code, guv_code, quelle, freigabe FROM domain_erp.konto_berichtszuordnungen
            WHERE tenant_id = :t AND konto = v.konto AND freigabe <> 'gesperrt' AND gueltig_von <= :am
              AND (gueltig_bis IS NULL OR gueltig_bis >= :am)
            ORDER BY gueltig_von DESC, (freigabe = 'freigegeben') DESC LIMIT 1
        ) b ON true
        WHERE v.vorlage_id = :v
        ORDER BY v.konto
        """), {"t": tenant_id, "v": vorlage_id, "am": am}).mappings().fetchmany(20000)
    ergebnis = []
    for z in zeilen:
        vorschlag = (z["aktiva_code"], z["passiva_code"], z["guv_code"])
        bestehend = (z["b_aktiva"], z["b_passiva"], z["b_guv"])
        status = "neu" if z["b_quelle"] is None else ("gleich" if bestehend == vorschlag else "abweichend")
        ergebnis.append({
            "konto": z["konto"], "bezeichnung": z["bezeichnung"], "pruefstatus": z["pruefstatus"],
            "hinweis": z["hinweis"], "im_kontenplan": z["kontenplan_name"] is not None,
            "kontenplan_name": z["kontenplan_name"],
            "vorschlag": {"aktiva_code": vorschlag[0], "passiva_code": vorschlag[1], "guv_code": vorschlag[2]},
            "bestehend": None if z["b_quelle"] is None else {
                "aktiva_code": bestehend[0], "passiva_code": bestehend[1], "guv_code": bestehend[2],
                "quelle": z["b_quelle"], "freigabe": z["b_freigabe"]},
            "status": status,
        })
    return ergebnis


def kontoart(aktiva: Optional[str], passiva: Optional[str], guv: Optional[str]) -> Optional[str]:
    """Kontoart fuer ``chart_of_accounts`` aus den Berichtscodes der Quelle - sonst None (nicht ableitbar).

    GuV 31xxx = Ertraege, uebrige GuV = Aufwand; Passiva 21xxx = Eigenkapital, uebrige Passiva = Verbindlichkeit;
    Aktiva (auch Wechselkonto mit Aktiva-Code) = Vermoegen. Abgeleitet aus der Codeliste der Quelle.
    """
    if guv:
        return "revenue" if guv.startswith("31") else "expense"
    if aktiva:
        return "asset"
    if passiva:
        return "equity" if passiva.startswith("21") else "liability"
    return None


def uebernehmen(db: Session, tenant_id: str, vorlage_id: str, konten: list[str], gueltig_von: date,
                wer: Optional[str] = None) -> dict[str, Any]:
    """Gewaehlte Konten der Vorlage in den Mandanten uebernehmen - mit Protokoll.

    Fehlende Sachkonten werden angelegt, **bestehende nie veraendert**. Die Berichtszuordnung entsteht als Entwurf
    (Konten mit Aktiva- und Passiva-Code als Wechselkonto). Konflikte der Quelle und freigegebene Zuordnungen werden
    uebersprungen. Ein Entwurf der Vorlage geht nur in Testmandanten.
    """
    vorlage = _vorlage(db, vorlage_id)
    if vorlage["status"] == "gesperrt":
        raise ValidationFailedError("Die Vorlage ist gesperrt.")
    if vorlage["status"] == "entwurf" and not ist_testmandant(db, tenant_id):
        raise ValidationFailedError("Ein Entwurf der Vorlage kann nur in einen Testmandanten uebernommen werden.")
    gewaehlt = sorted({k.strip() for k in konten if k and k.strip()})
    if not gewaehlt:
        raise ValidationFailedError("Keine Konten gewaehlt.")
    zeilen = {z["konto"]: z for z in db.execute(text(
        "SELECT konto, bezeichnung, aktiva_code, passiva_code, guv_code, pruefstatus "
        "FROM domain_erp.kontenrahmen_vorlage_konten WHERE vorlage_id = :v AND konto = ANY(:k)"),
        {"v": vorlage_id, "k": gewaehlt}).mappings().fetchmany(20000)}
    bestand = {r["account_number"]: r["account_name"] for r in db.execute(text(
        "SELECT account_number, account_name FROM domain_erp.chart_of_accounts WHERE tenant_id = :t "
        "AND account_number = ANY(:k) AND deleted_at IS NULL"), {"t": tenant_id, "k": gewaehlt}).mappings()
        .fetchmany(20000)}
    angelegt, zugeordnet, uebersprungen = [], [], []
    for konto in gewaehlt:
        z = zeilen.get(konto)
        if z is None:
            uebersprungen.append({"konto": konto, "grund": "nicht in der Vorlage"})
            continue
        if z["pruefstatus"] == "konflikt":
            uebersprungen.append({"konto": konto, "grund": "Konflikt in der Quelle"})
            continue
        if konto in bestand:
            if (bestand[konto] or "").strip() != z["bezeichnung"].strip():
                uebersprungen.append({"konto": konto, "grund": "Sachkonto besteht mit anderer Bezeichnung - "
                                                               "unveraendert, nur Zuordnung"})
        else:
            art = kontoart(z["aktiva_code"], z["passiva_code"], z["guv_code"])
            if art is None:
                uebersprungen.append({"konto": konto, "grund": "Kontoart nicht ableitbar (ohne Berichtscode)"})
                continue
            db.execute(text(
                "INSERT INTO domain_erp.chart_of_accounts (id, tenant_id, account_number, account_name, account_type, "
                "category, is_active, posting_blocked) VALUES (gen_random_uuid()::text, :t, :k, :n, :a, :c, true, "
                "false)"),
                {"t": tenant_id, "k": konto, "n": z["bezeichnung"][:100], "a": art,
                 "c": "wechselkonto" if z["aktiva_code"] and z["passiva_code"] else "vorlage"})
            angelegt.append(konto)
        frueher = db.execute(text(
            "SELECT id, freigabe FROM domain_erp.konto_berichtszuordnungen WHERE tenant_id = :t AND konto = :k "
            "AND gueltig_von = :von"), {"t": tenant_id, "k": konto, "von": gueltig_von}).mappings().first()
        if frueher and frueher["freigabe"] != "entwurf":
            uebersprungen.append({"konto": konto, "grund": "Zuordnung zu diesem Datum bereits freigegeben oder gesperrt"})
            continue
        werte = {"t": tenant_id, "k": konto, "a": z["aktiva_code"], "p": z["passiva_code"], "g": z["guv_code"],
                 "w": "wechsel" if z["aktiva_code"] and z["passiva_code"] else "fest", "von": gueltig_von, "v": vorlage_id}
        if frueher:
            db.execute(text("UPDATE domain_erp.konto_berichtszuordnungen SET aktiva_code = :a, passiva_code = :p, "
                            "guv_code = :g, ausweis = :w, quelle = 'vorlage', vorlage_id = :v WHERE id = :id"),
                       {**werte, "id": frueher["id"]})
        else:
            db.execute(text("INSERT INTO domain_erp.konto_berichtszuordnungen (tenant_id, konto, aktiva_code, "
                            "passiva_code, guv_code, ausweis, gueltig_von, quelle, vorlage_id) VALUES (:t, :k, "
                            ":a, :p, :g, :w, :von, 'vorlage', :v)"), werte)
        zugeordnet.append(konto)
    protokoll = db.execute(text(
        "INSERT INTO domain_erp.kontenplan_uebernahmen (tenant_id, vorlage_id, gueltig_von, gewaehlt, konten_angelegt, "
        "zuordnungen, uebersprungen, ausgefuehrt_von) VALUES (:t, :v, :von, :n, CAST(:a AS jsonb), CAST(:z AS jsonb), "
        "CAST(:u AS jsonb), :w) RETURNING id"),
        {"t": tenant_id, "v": vorlage_id, "von": gueltig_von, "n": len(gewaehlt), "a": json.dumps(angelegt),
         "z": json.dumps(zugeordnet), "u": json.dumps(uebersprungen, ensure_ascii=False), "w": wer}).scalar_one()
    return {"protokoll_id": protokoll, "konten_angelegt": angelegt, "zuordnungen": zugeordnet,
            "uebersprungen": uebersprungen}


def uebernahmen(db: Session, tenant_id: str) -> list[dict[str, Any]]:
    return [dict(r) for r in db.execute(text(
        "SELECT id, vorlage_id, gueltig_von, gewaehlt, konten_angelegt, zuordnungen, uebersprungen, ausgefuehrt_von, "
        "created_at FROM domain_erp.kontenplan_uebernahmen WHERE tenant_id = :t ORDER BY created_at DESC"),
        {"t": tenant_id}).mappings().fetchmany(200)]


def zuordnung_erfassen(db: Session, tenant_id: str, konto: str, *, aktiva_code: Optional[str],
                       passiva_code: Optional[str], guv_code: Optional[str], gueltig_von: date,
                       quelle: str = "kanzlei", ausweis: str = "fest") -> str:
    """Eigene Zuordnung (Kanzlei oder manuell) als Entwurf - eine gueltige Mandantenentscheidung."""
    if quelle not in ("kanzlei", "manuell"):
        raise ValidationFailedError("Quelle ist 'kanzlei' oder 'manuell'.")
    if not (aktiva_code or passiva_code or guv_code):
        raise ValidationFailedError("Mindestens ein Berichtscode.")
    if ausweis not in AUSWEIS:
        raise ValidationFailedError(f"Ausweis ist {', '.join(AUSWEIS)}.")
    if ausweis != "fest" and not (aktiva_code and passiva_code):
        raise ValidationFailedError("Saldenabhaengiger Ausweis braucht Aktiva- und Passiva-Code.")
    return db.execute(text(
        "INSERT INTO domain_erp.konto_berichtszuordnungen (tenant_id, konto, aktiva_code, passiva_code, guv_code, "
        "ausweis, gueltig_von, quelle) VALUES (:t, :k, :a, :p, :g, :w, :von, :q) RETURNING id"),
        {"t": tenant_id, "k": konto.strip(), "a": aktiva_code, "p": passiva_code, "g": guv_code, "w": ausweis,
         "von": gueltig_von, "q": quelle}).scalar_one()


def zuordnungen(db: Session, tenant_id: str, freigabe: Optional[str] = None) -> list[dict[str, Any]]:
    return [dict(r) for r in db.execute(text(
        "SELECT id, konto, aktiva_code, passiva_code, guv_code, ausweis, gueltig_von, gueltig_bis, quelle, "
        "vorlage_id, freigabe, freigegeben_von, freigegeben_am, freigabe_grund FROM domain_erp.konto_berichtszuordnungen "
        "WHERE tenant_id = :t AND (CAST(:f AS text) IS NULL OR freigabe = :f) ORDER BY konto, gueltig_von"),
        {"t": tenant_id, "f": freigabe}).mappings().fetchmany(20000)]


def freigeben(db: Session, tenant_id: str, zuordnung_ids: list[str], wer: str, grund: str) -> int:
    """Entwuerfe fachlich freigeben (mit Begruendung). Freigegebene Zeilen aendern sich nicht mehr."""
    if not (grund or "").strip():
        raise ValidationFailedError("Die Freigabe braucht eine Begruendung.")
    ids = sorted({i for i in zuordnung_ids if i})
    if not ids:
        raise ValidationFailedError("Keine Zuordnung gewaehlt.")
    offen = db.execute(text("SELECT id FROM domain_erp.konto_berichtszuordnungen WHERE tenant_id = :t "
                            "AND id = ANY(:ids) AND freigabe = 'entwurf'"),
                       {"t": tenant_id, "ids": ids}).scalars().fetchmany(len(ids))
    if len(offen) != len(ids):
        raise ValidationFailedError("Nur eigene Entwuerfe koennen freigegeben werden.")
    db.execute(text("UPDATE domain_erp.konto_berichtszuordnungen SET freigabe = 'freigegeben', freigegeben_von = :w, "
                    "freigegeben_am = now(), freigabe_grund = :g WHERE tenant_id = :t AND id = ANY(:ids)"),
               {"t": tenant_id, "ids": ids, "w": wer, "g": grund.strip()})
    return len(ids)


def aktuell(db: Session, tenant_id: str, konto: str, am: date) -> Optional[dict[str, Any]]:
    """Die am Stichtag gueltige **freigegebene** Berichtszuordnung eines Kontos - nur sie wirkt in Berichten."""
    zeile = db.execute(text(
        "SELECT konto, aktiva_code, passiva_code, guv_code, ausweis, gueltig_von, quelle "
        "FROM domain_erp.konto_berichtszuordnungen WHERE tenant_id = :t AND konto = :k AND freigabe = 'freigegeben' "
        "AND gueltig_von <= :am AND (gueltig_bis IS NULL OR gueltig_bis >= :am) ORDER BY gueltig_von DESC LIMIT 1"),
        {"t": tenant_id, "k": konto, "am": am}).mappings().first()
    return dict(zeile) if zeile else None
