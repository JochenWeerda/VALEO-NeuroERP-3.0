"""Lizenzabrechnung fuer Z-Saatgut je Sorte und Wirtschaftsjahr (Schritt S1c, 17.12.2026).

Wer Z-Saatgut geschuetzter Sorten abgibt, fuehrt je Sorte die Lizenzgebuehr an den Sortenschutzinhaber bzw. dessen
Verwerter ab. Grundlage hier:

* Menge: die abgegebenen Mengen aus der Aufzeichnung nach SaatAufzV (``app.services.saatgut_aufzeichnungen``, S1a) im
  Wirtschaftsjahr (1. Juli bis 30. Juni), ohne stornierte Belege - dieselbe Quelle wie fuer die Saatgutverkehrs-
  kontrolle, keine zweite Erfassung.
* Satz: Lizenzgebuehr in EUR/dt der Sorte fuer dieses Wirtschaftsjahr (``agrar_sorten_gebuehren``, K4b) mit Quelle.

Die Berechnung ist eine Vorschau; Festschreiben legt je Sorte eine Zeile in ``agrar_saatgut_lizenzen`` an (mit der
bestaetigten Zahl der Zeilen, wie die Katalog-Uebernahme). Die festgeschriebene Abrechnung bleibt (Trigger); die
Zahlung wird einmal vermerkt; eine unbezahlte Abrechnung laesst sich verwerfen und neu festschreiben.

Personenbezug: keiner - die Abrechnung summiert je Sorte und nennt keine Abnehmer. Die Nachbau-Auskunft nach
§ 10a Abs. 6 SortSchG (Landwirt, Menge) ist ein eigener Schritt (S1d) und nur mit dokumentierter Rechtsgrundlage.
"""
from __future__ import annotations

import re
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.business_time import business_today
from app.core.exceptions import EntityNotFoundError, ValidationFailedError
from app.services import saatgut_aufzeichnungen
from app.services.katalog.sorten import wirtschaftsjahr as wirtschaftsjahr_am

#: Gewichtseinheiten der Belegposition, wenn das Saatgutabbild kein Gewicht traegt.
_KG_JE_EINHEIT = {"kg": Decimal(1), "dt": Decimal(100), "t": Decimal(1000), "to": Decimal(1000)}
_CENT = Decimal("0.01")

_SQL_GEBUEHREN = ("SELECT g.sorte_id, g.lizenzgebuehr_eur_dt, g.quelle FROM domain_agrar.agrar_sorten_gebuehren g "
                  "WHERE g.tenant_id = :t AND g.wirtschaftsjahr = :wj AND g.lizenzgebuehr_eur_dt IS NOT NULL")
_SQL_FESTGESCHRIEBEN = (
    "SELECT l.id, l.sorte_id, s.name AS sorte, l.menge_kg, l.positionen, l.gebuehr_eur_dt, l.gebuehr_quelle, "
    "l.gesamt_gebuehr, l.bezahlt, l.bezahlt_am, l.festgeschrieben_von, l.created_at "
    "FROM domain_agrar.agrar_saatgut_lizenzen l JOIN domain_shared.agrar_sorten s "
    "ON s.id = l.sorte_id AND s.tenant_id = l.tenant_id "
    "WHERE l.tenant_id = :t AND l.wirtschaftsjahr = :wj AND l.typ = 'lizenz'")
_SQL_EINFUEGEN = (
    "INSERT INTO domain_agrar.agrar_saatgut_lizenzen (id, tenant_id, sorte_id, wirtschaftsjahr, typ, menge_kg, "
    "positionen, gebuehr_eur_dt, gebuehr_quelle, gesamt_gebuehr, festgeschrieben_von) VALUES (gen_random_uuid()::text, "
    ":t, :sorte, :wj, 'lizenz', :kg, :pos, :satz, :quelle, :betrag, :von)")
_SQL_EINE = ("SELECT id, bezahlt FROM domain_agrar.agrar_saatgut_lizenzen WHERE tenant_id = :t AND id = :id "
             "FOR UPDATE")
_SQL_BEZAHLT = ("UPDATE domain_agrar.agrar_saatgut_lizenzen SET bezahlt = true, bezahlt_am = :am "
                "WHERE tenant_id = :t AND id = :id")
_SQL_VERWERFEN = "DELETE FROM domain_agrar.agrar_saatgut_lizenzen WHERE tenant_id = :t AND id = :id"


def zeitraum(wirtschaftsjahr: str) -> tuple[date, date]:
    """``2025/26`` -> 01.07.2025 bis 30.06.2026."""
    treffer = re.fullmatch(r"(\d{4})/(\d{2})", wirtschaftsjahr or "")
    if not treffer or (int(treffer[1]) + 1) % 100 != int(treffer[2]):
        raise ValidationFailedError(f"Wirtschaftsjahr {wirtschaftsjahr!r} ist nicht JJJJ/JJ (z. B. 2025/26).")
    beginn = int(treffer[1])
    return date(beginn, 7, 1), date(beginn + 1, 6, 30)


def _kg(zeile: dict[str, Any]) -> Optional[Decimal]:
    if zeile.get("kg") is not None:
        return Decimal(zeile["kg"])
    faktor = _KG_JE_EINHEIT.get(str(zeile.get("einheit") or "").strip().lower())
    return None if faktor is None or zeile.get("menge") is None else Decimal(zeile["menge"]) * faktor


def _abgaben(db: Session, tenant_id: str, wirtschaftsjahr: str) -> tuple[dict[str, dict[str, Any]], dict[str, int]]:
    von, bis = zeitraum(wirtschaftsjahr)
    zeilen = saatgut_aufzeichnungen.aufzeichnungen(db, tenant_id, von, bis, "ausgang")
    if len(zeilen) >= saatgut_aufzeichnungen.MAX_ZEILEN:
        # Nie still kuerzen: eine abgeschnittene Menge waere eine zu niedrige Abrechnung.
        raise ValidationFailedError("Das Wirtschaftsjahr hat mehr Saatgutpositionen, als eine Abrechnung liest.")
    je_sorte: dict[str, dict[str, Any]] = {}
    ausgelassen = {"ohne_sorte": 0, "ohne_gewicht": 0}
    for z in zeilen:
        if z["storniert"]:
            continue
        if not z.get("sorte_id"):
            ausgelassen["ohne_sorte"] += 1
            continue
        kg = _kg(z)
        eintrag = je_sorte.setdefault(z["sorte_id"], {"sorte": z["sortenbezeichnung"], "menge_kg": Decimal(0),
                                                      "positionen": 0, "ohne_gewicht": 0})
        if kg is None:
            eintrag["ohne_gewicht"] += 1
            ausgelassen["ohne_gewicht"] += 1
            continue
        eintrag["menge_kg"] += kg
        eintrag["positionen"] += 1
    return je_sorte, ausgelassen


def _betrag(menge_kg: Decimal, satz: Decimal) -> Decimal:
    return (menge_kg / Decimal(100) * satz).quantize(_CENT, rounding=ROUND_HALF_UP)


def abrechnung(db: Session, tenant_id: str, wirtschaftsjahr: str) -> dict[str, Any]:
    """Vorschau je Sorte mit Stand: offen, ohne_gebuehr, festgeschrieben, abweichend, bezahlt."""
    je_sorte, ausgelassen = _abgaben(db, tenant_id, wirtschaftsjahr)
    saetze = {g["sorte_id"]: g for g in db.execute(text(_SQL_GEBUEHREN), {"t": tenant_id, "wj": wirtschaftsjahr})
              .mappings()}
    fest = {f["sorte_id"]: dict(f) for f in db.execute(text(_SQL_FESTGESCHRIEBEN),
                                                      {"t": tenant_id, "wj": wirtschaftsjahr}).mappings()}
    zeilen = []
    for sorte_id in sorted(set(je_sorte) | set(fest), key=lambda s: (je_sorte.get(s) or fest[s])["sorte"] or ""):
        abgabe = je_sorte.get(sorte_id, {"sorte": fest.get(sorte_id, {}).get("sorte"), "menge_kg": Decimal(0),
                                         "positionen": 0, "ohne_gewicht": 0})
        satz = saetze.get(sorte_id)
        zeile: dict[str, Any] = {
            "id": sorte_id, "sorte_id": sorte_id, "sorte": abgabe["sorte"], "wirtschaftsjahr": wirtschaftsjahr,
            "menge_kg": abgabe["menge_kg"], "menge_dt": abgabe["menge_kg"] / Decimal(100),
            "positionen": abgabe["positionen"], "ohne_gewicht": abgabe["ohne_gewicht"],
            "gebuehr_eur_dt": satz["lizenzgebuehr_eur_dt"] if satz else None,
            "gebuehr_quelle": satz["quelle"] if satz else None,
            "betrag": _betrag(abgabe["menge_kg"], satz["lizenzgebuehr_eur_dt"]) if satz else None,
            "abrechnung_id": None, "bezahlt_am": None, "festgeschrieben_betrag": None,
        }
        gespeichert = fest.get(sorte_id)
        if gespeichert:
            zeile.update(id=gespeichert["id"], abrechnung_id=gespeichert["id"], bezahlt_am=gespeichert["bezahlt_am"],
                         festgeschrieben_betrag=gespeichert["gesamt_gebuehr"])
            gleich = (gespeichert["menge_kg"] == abgabe["menge_kg"]
                      and gespeichert["gebuehr_eur_dt"] == zeile["gebuehr_eur_dt"])
            zeile["stand"] = "bezahlt" if gespeichert["bezahlt"] else ("festgeschrieben" if gleich else "abweichend")
        elif satz is None:
            zeile["stand"] = "ohne_gebuehr"
        else:
            zeile["stand"] = "offen" if abgabe["positionen"] else "ohne_menge"
        zeilen.append(zeile)
    return {"wirtschaftsjahr": wirtschaftsjahr, "items": zeilen, "total": len(zeilen),
            "summe_eur": sum((z["betrag"] or Decimal(0) for z in zeilen), Decimal(0)),
            "offen": sum(1 for z in zeilen if z["stand"] == "offen"), **ausgelassen}


def festschreiben(db: Session, tenant_id: str, wirtschaftsjahr: str, akteur: str, anzahl: int) -> dict[str, Any]:
    """Alle offenen Sorten eines abgelaufenen Wirtschaftsjahres festschreiben; ``anzahl`` bestaetigt die Vorschau."""
    if zeitraum(wirtschaftsjahr)[1] >= business_today():
        raise ValidationFailedError(f"Das Wirtschaftsjahr {wirtschaftsjahr} ist noch nicht abgelaufen.")
    vorschau = abrechnung(db, tenant_id, wirtschaftsjahr)
    offen = [z for z in vorschau["items"] if z["stand"] == "offen"]
    if not offen:
        raise ValidationFailedError("Keine offene Sorte mit Menge und Lizenzgebuehr.")
    if anzahl != len(offen):
        raise ValidationFailedError(f"Die Vorschau hat {len(offen)} offene Sorten, bestaetigt wurden {anzahl}. "
                                    "Bitte neu laden.")
    try:
        with db.begin_nested():
            for z in offen:
                db.execute(text(_SQL_EINFUEGEN), {
                    "t": tenant_id, "sorte": z["sorte_id"], "wj": wirtschaftsjahr, "kg": z["menge_kg"],
                    "pos": z["positionen"], "satz": z["gebuehr_eur_dt"], "quelle": z["gebuehr_quelle"],
                    "betrag": z["betrag"], "von": akteur})
    except IntegrityError as exc:
        raise ValidationFailedError("Eine Sorte wurde inzwischen festgeschrieben. Bitte neu laden.") from exc
    return abrechnung(db, tenant_id, wirtschaftsjahr)


def _sperren(db: Session, tenant_id: str, abrechnung_id: str) -> dict[str, Any]:
    zeile = db.execute(text(_SQL_EINE), {"t": tenant_id, "id": abrechnung_id}).mappings().first()
    if zeile is None:
        raise EntityNotFoundError("Lizenzabrechnung", abrechnung_id)
    if zeile["bezahlt"]:
        raise ValidationFailedError("Die Lizenzabrechnung ist bereits bezahlt.")
    return dict(zeile)


def bezahlt(db: Session, tenant_id: str, abrechnung_id: str, am: Optional[date] = None) -> None:
    _sperren(db, tenant_id, abrechnung_id)
    tag = am or business_today()
    if tag > business_today():
        raise ValidationFailedError("Das Zahldatum liegt in der Zukunft.")
    db.execute(text(_SQL_BEZAHLT), {"t": tenant_id, "id": abrechnung_id, "am": tag})


def verwerfen(db: Session, tenant_id: str, abrechnung_id: str) -> None:
    """Unbezahlte Abrechnung verwerfen, damit sie mit geaenderten Mengen oder Saetzen neu festgeschrieben wird."""
    _sperren(db, tenant_id, abrechnung_id)
    db.execute(text(_SQL_VERWERFEN), {"t": tenant_id, "id": abrechnung_id})


def abzurechnendes_wirtschaftsjahr() -> str:
    """Das zuletzt abgelaufene Wirtschaftsjahr (am 17.12.2026: ``2025/26``)."""
    beginn = int(wirtschaftsjahr_am(business_today())[:4]) - 1
    return f"{beginn}/{(beginn + 1) % 100:02d}"
