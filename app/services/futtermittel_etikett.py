"""PM-13: Etikett einer produzierten Mischfuttercharge nach VO (EG) 767/2009 (Art. 11, 15-17, Anhaenge I, IV, VI, VII).

Quelle ist die Charge selbst: der Produktionsauftrag (Menge, Herstelldatum), dessen Verbrauchs-Snapshot (die
tatsaechlich eingesetzte Rezeptur, nicht die heutige) und das Produktionsrezept (Futtermittelart, Tierart, Haltbarkeit,
Gebrauchsanweisung, Zusatzstoffe). Hersteller und Registriernummer stammen aus den Firmenangaben des Mandanten.

Fehlt eine Pflichtangabe, entsteht kein Etikett: ``EtikettUnvollstaendig`` nennt jede fehlende Angabe. Ein
rechtlich unvollstaendiges Etikett ist nicht moeglich - auch nicht mit einer Vorgabe wie "90 Tage" oder leeren
Zusatzstoffen.
"""
from __future__ import annotations

from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.infrastructure.models.futtermittel_models import (
    Einzelfuttermittel,
    ProduktionsAuftrag,
    FuttermittelRezept,
    RezeptKomponente,
)

RECHTSGRUNDLAGE = "VO (EG) Nr. 767/2009"
FUTTERMITTELARTEN = ("Alleinfuttermittel", "Ergaenzungsfuttermittel", "Mineralfuttermittel",
                     "Milchaustausch-Futtermittel", "Diaetfuttermittel")
#: Art. 16 / Anhang I Nr. 3: Gebrauchsanweisung verpflichtend
MIT_GEBRAUCHSANWEISUNG = ("Ergaenzungsfuttermittel", "Mineralfuttermittel", "Diaetfuttermittel")
#: Anhang VII Kapitel I: analytische Bestandteile von Mischfuttermitteln fuer Nutztiere
BESTANDTEILE = (("Rohprotein", "protein"), ("Rohfett", "fett"), ("Rohfaser", "faser"), ("Rohasche", "asche"))
FREIGEGEBEN = ("freigegeben", "in_produktion", "fertig")


class EtikettUnvollstaendig(Exception):
    def __init__(self, fehlend: list[str]):
        super().__init__("Etikett unvollstaendig: " + "; ".join(fehlend))
        self.fehlend = fehlend


class ChargeUnbekannt(Exception):
    pass


def firmenangaben(db: Session, tenant_id: str) -> dict[str, Any]:
    zeile = db.execute(text("SELECT name, settings FROM domain_shared.tenants WHERE id = :t"), {"t": tenant_id}).first()
    einstellungen = (zeile[1] if zeile else None) or {}
    adresse = einstellungen.get("anschrift") or {}
    return {"name": (einstellungen.get("firmenname") or (zeile[0] if zeile else None) or "").strip(),
            "strasse": adresse.get("strasse", ""), "plz": adresse.get("plz", ""), "ort": adresse.get("ort", ""),
            "registriernummer": ((einstellungen.get("futtermittel") or {}).get("registriernummer") or "").strip()}


def _prozent(wert: Decimal) -> float:
    return float(wert.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def etikett_der_charge(db: Session, tenant_id: str, ref: str) -> dict[str, Any]:
    auftrag = db.query(ProduktionsAuftrag).filter(
        ProduktionsAuftrag.tenant_id == tenant_id,
        (ProduktionsAuftrag.chargen_id == ref) | (ProduktionsAuftrag.id == ref)).first()
    if auftrag is None:
        raise ChargeUnbekannt(ref)
    fehlend: list[str] = []
    if auftrag.status not in FREIGEGEBEN or not auftrag.verbrauch:
        raise EtikettUnvollstaendig(["Charge ist nicht freigegeben - ohne Verbrauch keine Zusammensetzung"])
    rezept = db.query(FuttermittelRezept).filter(FuttermittelRezept.tenant_id == tenant_id,
                                                 FuttermittelRezept.id == auftrag.rezept_id).first()
    if rezept is None:
        raise EtikettUnvollstaendig(["Produktionsrezept der Charge nicht gefunden"])

    art = rezept.futtermittelart
    if art not in FUTTERMITTELARTEN:
        fehlend.append("Art des Futtermittels am Rezept")
    if art in MIT_GEBRAUCHSANWEISUNG and not (rezept.gebrauchsanweisung or "").strip():
        fehlend.append(f"Gebrauchsanweisung (Pflicht fuer {art})")
    if not rezept.haltbarkeit_tage:
        fehlend.append("Mindesthaltbarkeit am Rezept (Tage ab Herstellung)")
    firma = firmenangaben(db, tenant_id)
    for feld, name in (("name", "Firmenname"), ("strasse", "Anschrift (Strasse)"), ("plz", "Anschrift (PLZ)"),
                       ("ort", "Anschrift (Ort)"), ("registriernummer", "Registrier-/Zulassungsnummer des Betriebs")):
        if not firma[feld]:
            fehlend.append(f"Firmenangaben: {name}")

    # Zusatzstoffe stehen an der Rezeptkomponente (Kennnummer, Funktionsgruppe, Gehalt je kg)
    zusatz = {k.einzelfutter_id: k for k in db.query(RezeptKomponente).filter(
        RezeptKomponente.tenant_id == tenant_id, RezeptKomponente.rezept_id == rezept.id,
        RezeptKomponente.zusatzstoff_kennnummer.isnot(None)).all()}
    futter = {f.id: f for f in db.query(Einzelfuttermittel).filter(
        Einzelfuttermittel.tenant_id == tenant_id,
        Einzelfuttermittel.id.in_([z.get("einzelfutter_id") for z in auftrag.verbrauch])).all()}

    zusammensetzung, zusatzstoffe = [], []
    summe = {schluessel: Decimal("0") for _, schluessel in BESTANDTEILE}
    for zeile in sorted(auftrag.verbrauch, key=lambda z: -float(z.get("anteil") or 0)):
        anteil = Decimal(str(zeile.get("anteil") or 0))
        ef = futter.get(zeile.get("einzelfutter_id"))
        name = (ef.name if ef else None) or zeile.get("name")
        for bezeichnung, schluessel in BESTANDTEILE:
            wert = getattr(ef, schluessel, None) if ef else None
            if wert is None:
                fehlend.append(f"{bezeichnung} von {name}")
            else:
                summe[schluessel] += anteil * Decimal(str(wert))
        komp = zusatz.get(zeile.get("einzelfutter_id"))
        if komp is not None:
            if komp.zusatzstoff_gehalt is None or not komp.zusatzstoff_funktion or not komp.zusatzstoff_einheit:
                fehlend.append(f"Zusatzstoff {name}: Funktionsgruppe, Gehalt und Einheit")
                continue
            zusatzstoffe.append({"kennnummer": komp.zusatzstoff_kennnummer, "bezeichnung": name,
                                 "funktionsgruppe": komp.zusatzstoff_funktion,
                                 "gehalt": float(komp.zusatzstoff_gehalt), "einheit": komp.zusatzstoff_einheit})
        else:
            zusammensetzung.append({"einzelfuttermittel": name, "anteil_prozent": _prozent(anteil * 100)})
    if fehlend:
        raise EtikettUnvollstaendig(fehlend)

    hergestellt: date = (auftrag.fertig_am or auftrag.freigegeben_am).date()
    return {
        "rechtsgrundlage": RECHTSGRUNDLAGE,
        "futtermittelart": art,
        "handelsname": rezept.name,
        "tierart": rezept.tierart,
        "hersteller": {k: firma[k] for k in ("name", "strasse", "plz", "ort")},
        "registriernummer": firma["registriernummer"],
        "charge": auftrag.chargen_id,
        "nettomenge_kg": float(Decimal(str(auftrag.menge_t)) * 1000),
        "herstelldatum": hergestellt.isoformat(),
        "mindestens_haltbar_bis": (hergestellt + timedelta(days=rezept.haltbarkeit_tage)).isoformat(),
        "zusammensetzung": zusammensetzung,
        "analytische_bestandteile": [{"bestandteil": b, "prozent": _prozent(summe[s])} for b, s in BESTANDTEILE],
        "zusatzstoffe": zusatzstoffe,
        "gebrauchsanweisung": rezept.gebrauchsanweisung,
        "rezept_version": rezept.version,
    }
