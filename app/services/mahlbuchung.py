"""PM-08: Mahlbuchung - eine Rohwarencharge vermahlen, mehrere Erzeugnisse mit Ausbeute und Verpackung buchen.

Ein Vorgang, eine Transaktion:

* Rohware: Abgang aus dem Lager, mit der genannten Charge oder - ohne Angabe - nach FIFO auf die Chargen mit
  Restbestand (PM-12, ``produktion_rohwarenchargen``). Mehr als der Bestand geht nicht (Unterdeckung bricht ab).
* Erzeugnisse (Mehl, Kleie, Nachmehl ...): je ein Zugang mit eigener Fertigcharge ``<Nummer>-<n>``; die Ausbeute ist
  Erzeugnismenge / Rohwarenmenge. Die Summe der Erzeugnisse darf die Rohware nicht uebersteigen, der Rest ist Schwund.
* Verpackung (Saecke, Big Bags ...): Abgang je Verpackungsartikel als Rezepturposten der Mahlung.
* Bewertung: Wert der Rohware und der Verpackung zum gleitenden Durchschnitt, verteilt nach Menge auf die Erzeugnisse
  (Einstandspreis je Einheit). Ist ein Teil nicht bewertbar, bleibt der Einstandspreis leer - erfunden wird keiner.
* Chargenkette: jede verbrauchte Rohwarencharge zeigt auf jede Fertigcharge (``charge_lineage_links``, ``split``).

Der Storno bucht jede Bewegung gegen und loest die Verknuepfungen; ist ein Erzeugnis schon weiterverkauft, bricht er
mit Unterdeckung ab.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Optional

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.inventur_zaehlzeile import _artikel, _lager
from app.core.uuid7 import uuid7
from app.services.bestandsbewertung import BewertungNichtBestimmbar, bewerte
from app.services.produktion_rohwarenchargen import chargen_bestand, zuteilen

QUELLE = "mahlbuchung"
GENAU = Decimal("0.001")


@dataclass
class Posten:
    artikel: str
    menge: Decimal
    einheit: Optional[str] = None


def _bewegung(db: Session, tenant_id: str, artikel_id: str, lager: str, art: str, menge: Decimal, einheit: str,
              schluessel: str, mahl_id: str, nummer: str, akteur: str, datum: date, charge: Optional[str] = None,
              unit_cost: Optional[Decimal] = None) -> str:
    from app.domains.inventory.application.services.inventory_service import InventoryService

    try:
        bewegung = InventoryService(db).process_stock_movement(
            artikel_id, lager, art, menge, unit=einheit, movement_date=datum, reference_number=nummer,
            notes=f"Mahlbuchung {nummer}", charge=charge, booking_user=akteur, auto_created=True,
            tenant_id=tenant_id, unit_cost=unit_cost, source_document_type=QUELLE, source_document_id=mahl_id,
            buchungsschluessel=schluessel, commit=False)
    except ValueError as fehler:
        raise HTTPException(409, f"Mahlbuchung {nummer}: {fehler}") from fehler
    return str(bewegung.id)


def _wert(db: Session, tenant_id: str, artikel_id: str, menge: Decimal, einheit: str, datum: date) -> Optional[Decimal]:
    try:
        return bewerte(db, tenant_id, artikel_id, menge, einheit, datum)
    except BewertungNichtBestimmbar:
        return None


def buche_mahlung(db: Session, tenant_id: str, *, lager_ref: str, rohware: Posten, rohware_charge: Optional[str],
                  erzeugnisse: list[Posten], verpackung: list[Posten], datum: date, akteur: str,
                  bemerkung: Optional[str] = None) -> dict[str, Any]:
    if not erzeugnisse:
        raise HTTPException(422, "Eine Mahlbuchung braucht mindestens ein Erzeugnis")
    einheit = rohware.einheit or "t"
    lager = _lager(db, tenant_id, lager_ref)
    roh_id = _artikel(db, tenant_id, rohware.artikel)
    erz = [(_artikel(db, tenant_id, e.artikel), Decimal(str(e.menge))) for e in erzeugnisse]
    if any(m <= 0 for _, m in erz):
        raise HTTPException(422, "Erzeugnismengen muessen groesser 0 sein")
    if roh_id in {a for a, _ in erz} or len({a for a, _ in erz}) != len(erz):
        raise HTTPException(422, "Jedes Erzeugnis einmal, und keines ist die Rohware selbst")
    menge = Decimal(str(rohware.menge))
    summe = sum((m for _, m in erz), Decimal("0"))
    if summe > menge:
        raise HTTPException(422, f"Erzeugnisse ({summe} {einheit}) uebersteigen die Rohware ({menge} {einheit})")
    verp = [(_artikel(db, tenant_id, v.artikel), Decimal(str(v.menge)), v.einheit or "Stk") for v in verpackung]
    if any(m <= 0 for _, m, _ in verp):
        raise HTTPException(422, "Verpackungsmengen muessen groesser 0 sein")

    mahl_id = str(uuid7())
    nummer = f"MB-{datum:%Y%m%d}-{mahl_id.replace('-', '')[-6:].upper()}"
    if rohware_charge:
        verfuegbar = dict(chargen_bestand(db, tenant_id, roh_id, lager)).get(rohware_charge, Decimal("0"))
        if verfuegbar < menge:
            raise HTTPException(409, f"Charge {rohware_charge}: nur {verfuegbar} {einheit} im Lager")
        teile = [{"charge": rohware_charge, "menge": float(menge)}]
    else:
        teile = [{"charge": t["charge"], "menge": t["menge_t"]} for t in
                 zuteilen(chargen_bestand(db, tenant_id, roh_id, lager), menge)]

    # Wert vor den Abgaengen bestimmen: der Durchschnitt gilt fuer den Bestand vor der Mahlung.
    werte = [_wert(db, tenant_id, roh_id, menge, einheit, datum)] + [
        _wert(db, tenant_id, a, m, e, datum) for a, m, e in verp]
    gesamtwert = None if any(w is None for w in werte) else sum(werte, Decimal("0"))
    einstand = (gesamtwert / summe).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP) if gesamtwert else None

    positionen: list[dict[str, Any]] = []
    for nr, teil in enumerate(teile):
        mid = _bewegung(db, tenant_id, roh_id, lager, "out", Decimal(str(teil["menge"])), einheit,
                        f"mahl:{mahl_id}:roh:{nr}", mahl_id, nummer, akteur, datum, charge=teil["charge"])
        positionen.append({"rolle": "rohware", "artikel_id": roh_id, "menge": teil["menge"], "einheit": einheit,
                           "charge": teil["charge"], "movement_id": mid})
    for nr, (artikel_id, m) in enumerate(erz, start=1):
        charge = f"{nummer}-{nr}"
        mid = _bewegung(db, tenant_id, artikel_id, lager, "in", m, einheit, f"mahl:{mahl_id}:erz:{nr}", mahl_id,
                        nummer, akteur, datum, charge=charge, unit_cost=einstand)
        positionen.append({"rolle": "erzeugnis", "artikel_id": artikel_id, "menge": float(m), "einheit": einheit,
                           "charge": charge, "movement_id": mid,
                           "ausbeute_prozent": float((m / menge * 100).quantize(Decimal("0.01"), ROUND_HALF_UP)),
                           "einstandspreis": float(einstand) if einstand is not None else None})
    for nr, (artikel_id, m, e) in enumerate(verp):
        mid = _bewegung(db, tenant_id, artikel_id, lager, "out", m, e, f"mahl:{mahl_id}:verp:{nr}", mahl_id, nummer,
                        akteur, datum)
        positionen.append({"rolle": "verpackung", "artikel_id": artikel_id, "menge": float(m), "einheit": e,
                           "charge": None, "movement_id": mid})

    for roh in (p for p in positionen if p["rolle"] == "rohware" and p["charge"]):
        for ziel in (p for p in positionen if p["rolle"] == "erzeugnis"):
            anteil = Decimal(str(roh["menge"])) * Decimal(str(ziel["menge"])) / summe
            db.execute(text(
                "INSERT INTO domain_inventory.charge_lineage_links (id, tenant_id, article_id, from_charge, to_charge, "
                "process_type, quantity_share, share_percent, source_movement_id, target_movement_id, notes, "
                "created_by, created_at) VALUES (:id, :t, :a, :von, :nach, 'split', :m, :p, :q, :z, :n, :wer, NOW())"),
                {"id": str(uuid7()), "t": tenant_id, "a": ziel["artikel_id"], "von": roh["charge"],
                 "nach": ziel["charge"], "m": anteil.quantize(Decimal("0.000001")),
                 "p": (Decimal(str(ziel["menge"])) / menge * 100).quantize(Decimal("0.01")),
                 "q": roh["movement_id"], "z": ziel["movement_id"], "n": f"Mahlbuchung {nummer}", "wer": akteur})

    db.execute(text(
        "INSERT INTO domain_inventory.mahlbuchungen (id, tenant_id, nummer, warehouse_id, rohware_artikel_id, "
        "rohware_menge, einheit, schwund_menge, positionen, status, buchungsdatum, bemerkung, gebucht_von) VALUES "
        "(:id, :t, :n, :w, :a, :m, :e, :s, CAST(:p AS jsonb), 'gebucht', :d, :b, :wer)"),
        {"id": mahl_id, "t": tenant_id, "n": nummer, "w": lager, "a": roh_id, "m": menge, "e": einheit,
         "s": (menge - summe).quantize(GENAU), "p": json.dumps(positionen), "d": datum, "b": bemerkung,
         "wer": akteur})
    return lese_mahlung(db, tenant_id, mahl_id)


_EINE = text(
    "SELECT id, nummer, warehouse_id, rohware_artikel_id, rohware_menge, einheit, schwund_menge, positionen, status, "
    "buchungsdatum, bemerkung, gebucht_von, storniert_von, storniert_am FROM domain_inventory.mahlbuchungen "
    "WHERE tenant_id = :t AND (id = :r OR nummer = :r)")
_LISTE = text(
    "SELECT id, nummer, warehouse_id, rohware_artikel_id, rohware_menge, einheit, schwund_menge, positionen, status, "
    "buchungsdatum, bemerkung, gebucht_von, storniert_von, storniert_am FROM domain_inventory.mahlbuchungen "
    "WHERE tenant_id = :t ORDER BY buchungsdatum DESC, created_at DESC LIMIT :l")


def lese_mahlung(db: Session, tenant_id: str, ref: str) -> dict[str, Any]:
    zeile = db.execute(_EINE, {"t": tenant_id, "r": ref}).mappings().first()
    if zeile is None:
        raise HTTPException(404, f"Mahlbuchung {ref} nicht gefunden")
    return _aus(zeile)


def _aus(zeile: Any) -> dict[str, Any]:
    daten = dict(zeile)
    for k in ("rohware_menge", "schwund_menge"):
        daten[k] = float(daten[k])
    daten["buchungsdatum"] = daten["buchungsdatum"].isoformat()
    daten["storniert_am"] = daten["storniert_am"].isoformat() if daten["storniert_am"] else None
    erz = [p for p in daten["positionen"] if p["rolle"] == "erzeugnis"]
    daten["ausbeute_prozent"] = round(sum(p["ausbeute_prozent"] for p in erz), 2)
    daten["erzeugnisse"] = len(erz)
    return daten


def storniere_mahlung(db: Session, tenant_id: str, ref: str, akteur: str, datum: date) -> dict[str, Any]:
    zeile = db.execute(text(
        "SELECT id, nummer, warehouse_id, positionen, status FROM domain_inventory.mahlbuchungen "
        "WHERE tenant_id = :t AND (id = :r OR nummer = :r) FOR UPDATE"), {"t": tenant_id, "r": ref}).mappings().first()
    if zeile is None:
        raise HTTPException(404, f"Mahlbuchung {ref} nicht gefunden")
    if zeile["status"] != "gebucht":
        raise HTTPException(409, f"Mahlbuchung {zeile['nummer']} ist bereits storniert")
    # Erst die Erzeugnisse zurueck (Unterdeckung = schon weiterverkauft), dann Rohware und Verpackung.
    for nr, p in sorted(enumerate(zeile["positionen"]), key=lambda x: x[1]["rolle"] != "erzeugnis"):
        gegen = "out" if p["rolle"] == "erzeugnis" else "in"
        _bewegung(db, tenant_id, p["artikel_id"], zeile["warehouse_id"], gegen, Decimal(str(p["menge"])),
                  p["einheit"], f"mahl:{zeile['id']}:storno:{nr}", zeile["id"], zeile["nummer"], akteur, datum,
                  charge=p.get("charge"))
    db.execute(text("DELETE FROM domain_inventory.charge_lineage_links WHERE tenant_id = :t AND process_type = 'split' "
                    "AND notes = :n"), {"t": tenant_id, "n": f"Mahlbuchung {zeile['nummer']}"})
    db.execute(text("UPDATE domain_inventory.mahlbuchungen SET status = 'storniert', storniert_von = :wer, "
                    "storniert_am = NOW() WHERE id = :id AND tenant_id = :t"),
               {"wer": akteur, "id": zeile["id"], "t": tenant_id})
    return lese_mahlung(db, tenant_id, zeile["id"])


def liste_mahlungen(db: Session, tenant_id: str, limit: int = 200) -> list[dict[str, Any]]:
    zeilen = db.execute(_LISTE, {"t": tenant_id, "l": limit}).mappings().all()
    return [_aus(z) for z in zeilen]
