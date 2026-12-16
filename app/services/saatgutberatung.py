"""Saatgutberatung: EH/ha, Bedarf, Kosten/ha und Gewicht/ha (Spec preisbezug-saatguteinheiten-20261210, PR 5).

Rechnet mit denselben Bausteinen wie die Belegposition (``app/services/saatgut_position.py``): Deklaration des
Artikels (Koerner je EH, Kornbezug), Partie (TKG, Keimfaehigkeit, Netto je EH), Gebinde aus dem Mengeneinheitenstamm
und der Verkaufspreis im Kalkulationspreisbezug. Keine zweite Rechnung, keine globale Kornzahl.

Aussaatstaerke: angegeben in keimfaehigen Koernern je m2 oder in kg/ha; ohne Angabe gilt die gepflegte
Aussaatstaerke der Sorte (``agrar_saatgut.aussaatstaerke``, kg/ha). Was fehlt, steht als Hinweis im Ergebnis -
die Beratung rechnet so weit, wie die Daten tragen, und raet nicht.

* **EH-Saatgut:** EH/ha = keimfaehige Koerner/ha / keimfaehige Koerner je EH. Bei physischer Deklaration zaehlt die
  Keimfaehigkeit der Partie (ohne sie: Hinweis). Aus kg/ha nur mit Partiegewicht je EH.
* **Saatgut nach Gewicht** (Z-Liniengetreide): kg/ha = Koerner/m2 x TKG / Keimfaehigkeit (%), oder die kg/ha selbst.
* **Rundung auf Verkaufseinheiten:** ganze EH bzw. kg und je Gebinde des Artikels (Sack, Big Bag) aufgerundet.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import ROUND_CEILING, Decimal
from typing import Any, Optional

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.agrar_units import ArtikelEinheiten, normalisiere
from app.core.preisbezug import Preis, PreisbezugNichtRechenbar, normiere
from app.core.saatgut_einheiten import Kornbezug
from app.services.preisbezug_position import StammUmrechnung, kalkulationsbezug
from app.services.saatgut_position import Partie, neueste_partie, partie_der_position, saatgut_artikel

_EH = "einheit"
_M2_JE_HA = Decimal(10_000)


def _rund(wert: Optional[Decimal], stellen: str = "0.01") -> Optional[str]:
    return None if wert is None else format(wert.quantize(Decimal(stellen)), "f")


def _auf(wert: Decimal) -> Decimal:
    return wert.to_integral_value(rounding=ROUND_CEILING)


@dataclass
class Beratung:
    artikel: str
    bestandseinheit: str
    flaeche_ha: Decimal
    grundlage: str
    je_ha: Optional[Decimal] = None          # EH/ha bzw. kg/ha
    bedarf: Optional[Decimal] = None          # je_ha x Flaeche
    kosten_je_ha: Optional[Decimal] = None
    gewicht_kg_je_ha: Optional[Decimal] = None
    verkaufseinheiten: list[dict[str, Any]] = field(default_factory=list)
    hinweise: list[str] = field(default_factory=list)
    partie: Optional[str] = None             # Charge, deren TKG/Keimfaehigkeit/Netto gerechnet wurde

    def abbild(self) -> dict[str, Any]:
        eh = normalisiere(self.bestandseinheit) == _EH
        return {
            "artikel": self.artikel, "bestandseinheit": self.bestandseinheit,
            "flaeche_ha": format(self.flaeche_ha.normalize(), "f"), "grundlage": self.grundlage,
            "eh_je_ha": _rund(self.je_ha, "0.0001") if eh else None,
            "kg_je_ha": (_rund(self.gewicht_kg_je_ha) if eh else _rund(self.je_ha)),
            "bedarf": _rund(self.bedarf, "0.0001"),
            "kosten_je_ha": _rund(self.kosten_je_ha),
            "gewicht_kg_je_ha": _rund(self.gewicht_kg_je_ha),
            "verkaufseinheiten": self.verkaufseinheiten,
            "partie": self.partie,
            "hinweise": self.hinweise,
        }


def _aussaatstaerke_der_sorte(db: Session, tenant_id: str, artikelnummer: str) -> Optional[Decimal]:
    wert = db.execute(text(
        "SELECT aussaatstaerke FROM domain_agrar.agrar_saatgut WHERE tenant_id = :t AND artikelnummer = :a "
        "AND coalesce(ist_aktiv, true) ORDER BY updated_at DESC NULLS LAST LIMIT 1"),
        {"t": tenant_id, "a": artikelnummer}).scalar()
    return None if wert is None else Decimal(str(wert))


def _artikelnummer(db: Session, tenant_id: str, artikel_id: str) -> str:
    return str(db.execute(text("SELECT article_number FROM domain_inventory.articles WHERE id::text = :a "
                               "AND tenant_id = :t"), {"a": artikel_id, "t": tenant_id}).scalar())


def _gebinde(db: Session, tenant_id: str, artikel_id: str, bestandseinheit: str) -> list[tuple[str, Decimal]]:
    """Gebinde-Mengeneinheiten, die sich fuer diesen Artikel in seine Bestandseinheit umrechnen lassen."""
    profil = StammUmrechnung(db, tenant_id, artikel_id)
    gebinde = []
    # Ein Gebinde mit Faktor am Artikel zaehlt nur, wenn dieser Artikel ihn fuehrt (sonst gehoert es anderen).
    for kuerzel, nur_mit_artikelfaktor, hat_artikelfaktor in db.execute(text(
            "SELECT m.einheit_kuerzel, coalesce(m.faktorherkunft, 1) <> 1, EXISTS (SELECT 1 FROM "
            "domain_shared.artikel_gebindefaktoren f WHERE f.tenant_id = m.tenant_id AND f.artikel_id = :a "
            "AND f.gueltig_ab <= current_date AND (f.gueltig_bis IS NULL OR f.gueltig_bis >= current_date) "
            "AND f.einheit_kuerzel = m.einheit_kuerzel) FROM domain_shared.artikel_mengeneinheiten m "
            "WHERE m.tenant_id = :t AND m.aktiv AND coalesce(m.gebindetyp, 0) <> 0 ORDER BY m.einheit_kuerzel"),
            {"t": tenant_id, "a": artikel_id}).all():
        if nur_mit_artikelfaktor and not hat_artikelfaktor:
            continue
        faktor = profil.faktor(kuerzel, bestandseinheit)
        if faktor is not None and faktor > 0:
            gebinde.append((str(kuerzel), faktor))
    return gebinde


def _preis_je(db: Session, tenant_id: str, artikel_id: str, artikelnummer: str, einheit: str,
              hinweise: list[str]) -> Optional[Decimal]:
    """Verkaufspreis des Artikels je ``einheit`` (aus dem Kalkulationspreisbezug normiert)."""
    vk = db.execute(text("SELECT sales_price FROM domain_inventory.articles WHERE id::text = :a AND tenant_id = :t"),
                    {"a": artikel_id, "t": tenant_id}).scalar()
    _, bezug = kalkulationsbezug(db, tenant_id, artikelnummer)
    if vk is None or bezug is None:
        hinweise.append("Kosten offen: Verkaufspreis oder Kalkulationspreisbezug fehlt.")
        return None
    try:
        return normiere(Preis(Decimal(str(vk)), bezug), einheit, StammUmrechnung(db, tenant_id, artikel_id)).ergebnis.betrag
    except PreisbezugNichtRechenbar as fehler:
        hinweise.append(f"Kosten offen: {fehler}")
        return None


def berate(db: Session, tenant_id: str, artikel: str, *, flaeche_ha: Decimal = Decimal(1),
           koerner_je_m2: Optional[Decimal] = None, kg_je_ha: Optional[Decimal] = None,
           charge: Optional[str] = None) -> Beratung:
    if flaeche_ha <= 0:
        raise HTTPException(status_code=422, detail="Die Flaeche muss groesser als 0 ha sein.")
    stamm = saatgut_artikel(db, tenant_id, artikel)
    if stamm is None:
        raise HTTPException(status_code=404, detail=f"Artikel {artikel} ohne Mengeneinheitengruppe oder unbekannt.")
    nummer = _artikelnummer(db, tenant_id, stamm.artikel_id)
    partie: Optional[Partie] = partie_der_position(db, tenant_id, stamm.artikel_id, None, charge) if charge else None
    if charge and partie is None:
        raise HTTPException(status_code=404, detail=f"Partie {charge} gibt es zu diesem Artikel nicht.")
    vorbelegt = False
    if partie is None:
        # Ohne genannte Partie: juengste Charge mit Partiewerten vorbelegen (sonst bleibt EH <-> kg offen).
        partie = neueste_partie(db, tenant_id, stamm.artikel_id)
        vorbelegt = partie is not None
    eh = normalisiere(stamm.bestandseinheit) == _EH
    if koerner_je_m2 is None and kg_je_ha is None:
        kg_je_ha = _aussaatstaerke_der_sorte(db, tenant_id, nummer)
    grundlage = (f"{koerner_je_m2.normalize():f} keimfaehige Koerner/m2" if koerner_je_m2 is not None
                 else f"{kg_je_ha.normalize():f} kg/ha" if kg_je_ha is not None else "keine Aussaatstaerke")
    b = Beratung(nummer, stamm.bestandseinheit, flaeche_ha, grundlage)
    b.partie = None if partie is None else partie.charge
    if vorbelegt:
        b.hinweise.append(f"Partie {partie.charge} vorbelegt (juengste Charge mit Partiewerten); fuer eine andere "
                          "Partie die Charge angeben.")
    if koerner_je_m2 is None and kg_je_ha is None:
        b.hinweise.append("Aussaatstaerke fehlt: keimfaehige Koerner je m2 oder kg/ha angeben (oder an der Sorte "
                          "pflegen).")
        return b

    kg_je_eh = None
    if eh:
        if stamm.deklaration is None:
            b.hinweise.append("Kornzahl je EH fehlt am Artikel: EH/ha nicht bestimmbar.")
            return b
        if partie is not None:
            profil = stamm.deklaration.partie(
                ArtikelEinheiten(basis_einheit=_EH),
                partie.charge, tkg_gramm=partie.tkg_gramm, keimfaehigkeit_prozent=partie.keimfaehigkeit_prozent,
                netto_kg_je_eh=partie.netto_kg_je_eh)
            kg_je_eh = profil.faktor("einheit", "kg")
        if koerner_je_m2 is not None:
            keimfaehig_je_eh = Decimal(stamm.deklaration.koerner_je_eh)
            if stamm.deklaration.bezug == Kornbezug.PHYSISCH:
                if partie is None or partie.keimfaehigkeit_prozent is None:
                    b.hinweise.append("Physische Kornzahl ohne Keimfaehigkeit der Partie: gerechnet mit 100 %.")
                else:
                    keimfaehig_je_eh = keimfaehig_je_eh * partie.keimfaehigkeit_prozent / 100
            b.je_ha = koerner_je_m2 * _M2_JE_HA / keimfaehig_je_eh
        elif kg_je_eh is not None:
            b.je_ha = kg_je_ha / kg_je_eh
        else:
            b.hinweise.append("kg/ha laesst sich ohne Partiegewicht je EH nicht in EH umrechnen.")
            return b
        b.gewicht_kg_je_ha = None if kg_je_eh is None else b.je_ha * kg_je_eh
        if kg_je_eh is None:
            b.hinweise.append("Gewicht/ha offen: ohne Partie (Netto je EH oder TKG) kein Gewicht.")
    else:
        if koerner_je_m2 is not None:
            if partie is None or partie.tkg_gramm is None or partie.keimfaehigkeit_prozent is None:
                b.hinweise.append("Koerner/m2 brauchen TKG und Keimfaehigkeit der Partie.")
                return b
            # kg/ha = Koerner/m2 x TKG (g) / Keimfaehigkeit (%) - 10.000 m2 und 1.000 Koerner/g kuerzen sich auf /100.
            kg_je_ha = koerner_je_m2 * partie.tkg_gramm / partie.keimfaehigkeit_prozent
        faktor = StammUmrechnung(db, tenant_id, stamm.artikel_id).faktor("kg", stamm.bestandseinheit)
        b.je_ha = kg_je_ha * (faktor or Decimal(1))
        b.gewicht_kg_je_ha = kg_je_ha

    b.bedarf = b.je_ha * flaeche_ha
    preis = _preis_je(db, tenant_id, stamm.artikel_id, nummer, stamm.bestandseinheit, b.hinweise)
    b.kosten_je_ha = None if preis is None else b.je_ha * preis
    b.verkaufseinheiten = [{"einheit": stamm.bestandseinheit, "faktor": "1", "anzahl": format(_auf(b.bedarf), "f"),
                            "menge": format(_auf(b.bedarf), "f")}]
    for kuerzel, faktor in _gebinde(db, tenant_id, stamm.artikel_id, stamm.bestandseinheit):
        anzahl = _auf(b.bedarf / faktor)
        b.verkaufseinheiten.append({"einheit": kuerzel, "faktor": format(faktor.normalize(), "f"),
                                    "anzahl": format(anzahl, "f"), "menge": format((anzahl * faktor).normalize(), "f")})
    return b


def beratungszeilen(b: Beratung) -> list[dict[str, Any]]:
    """Beratung als Tabelle fuer das Register der Artikelmaske (Kennzahl, Wert, Einheit, Rechenweg)."""
    a = b.abbild()
    eh = normalisiere(b.bestandseinheit) == _EH
    zeilen: list[dict[str, Any]] = [{"kennzahl": "Grundlage", "wert": a["grundlage"], "einheit": None, "rechenweg": None}]
    if a["partie"]:
        zeilen.append({"kennzahl": "Partie", "wert": a["partie"], "einheit": None,
                       "rechenweg": "TKG, Keimfaehigkeit bzw. Netto je EH dieser Charge"})
    if a["eh_je_ha"]:
        zeilen.append({"kennzahl": "EH je ha", "wert": a["eh_je_ha"], "einheit": "EH/ha", "rechenweg": None})
    if a["kg_je_ha"]:
        zeilen.append({"kennzahl": "Gewicht je ha", "wert": a["kg_je_ha"], "einheit": "kg/ha",
                       "rechenweg": "aus dem Partiegewicht je EH" if eh else None})
    if a["kosten_je_ha"]:
        zeilen.append({"kennzahl": "Saatgutkosten je ha", "wert": a["kosten_je_ha"], "einheit": "EUR/ha",
                       "rechenweg": "Verkaufspreis im Kalkulationspreisbezug"})
    for v in a["verkaufseinheiten"]:
        zeilen.append({"kennzahl": f"Bedarf {a['flaeche_ha']} ha in {v['einheit']}", "wert": v["anzahl"],
                       "einheit": v["einheit"], "rechenweg": f"aufgerundet, {v['menge']} {b.bestandseinheit}"})
    zeilen += [{"kennzahl": "Hinweis", "wert": None, "einheit": None, "rechenweg": h} for h in a["hinweise"]]
    for i, z in enumerate(zeilen):
        z["id"] = str(i)
    return zeilen
