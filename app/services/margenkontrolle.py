"""Margenkontrolle in Artikelmaske, Angebot und Auftrag (Spec preisbezug-saatguteinheiten-20261210, PR 3).

Rechnet mit dem Kern ``app/core/preisbezug.py`` und der Stammanbindung ``app/services/preisbezug_position.py``; keine
zweite Umrechnung, keine zweite Rohertragsrechnung.

* **Kalkulatorischer Einstand** = EK aus dem Artikelstamm (``articles.purchase_price`` je Artikeleinheit), normiert auf
  den Kalkulationspreisbezug, plus die **Nebenkostenvorgaben** (``domain_inventory.nebenkostenvorgaben``): Vorgaben am
  Artikel, sonst die gleiche Art an seiner Warengruppe. Der gleitende Durchschnitt des Bestands ist hier bewusst nicht
  die Grundlage: er enthaelt bereits tatsaechliche Kosten, Vorgaben darauf wuerden doppelt zaehlen.
* **Artikel:** VK aus dem Stamm (``sales_price`` je Artikeleinheit) gegen den kalkulatorischen Einstand.
* **Beleg (Angebot, Auftrag):** je Warenposition der Nettopreis (Rabatt eingerechnet) gegen den kalkulatorischen
  Einstand ihres Artikels; Rohertrag der Position ueber die Menge im Kalkulationsbezug. D-Positionen (Nebenleistungen)
  und Positionen ohne Artikel zaehlen nicht. Der Rohertrag je Vorgang aus Belegen und Buchungen bleibt
  ``app/finance/rohertrag_vorgang.py``.

Fehlt etwas (Bezug, EK, VK, Faktor), steht der Grund als Hinweis im Ergebnis - die Maske zeigt ihn, nichts sperrt.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.exceptions import EntityNotFoundError, ValidationFailedError
from app.core.preisbezug import (
    CENT,
    PREISBEZUG_VERSION,
    PROZENT,
    Einstand,
    Herkunft,
    Nebenkosten,
    Preis,
    PreisbezugNichtRechenbar,
    einstandspreis,
    gerundet,
    kennzahlen,
    normiere,
)
from app.services.preisbezug_position import StammUmrechnung, kalkulationsbezug, preis_der_position

_VORGABE_FELDER = ("id", "artikel_id", "warengruppe_id", "art", "betrag", "einheit", "bezugsmenge", "aktiv",
                   "bemerkung", "erfasst_am", "geaendert_am")


# --------------------------------------------------------------------------------------------- Vorgaben pflegen
def _artikel(db: Session, tenant_id: str, artikel: str) -> dict[str, Any]:
    zeile = db.execute(text(
        "SELECT id::text AS id, article_number, name, unit, purchase_price, sales_price, warengruppe_id "
        "FROM domain_inventory.articles WHERE tenant_id = :t AND deleted_at IS NULL "
        "AND (id::text = :a OR article_number = :a) ORDER BY (id::text = :a) DESC LIMIT 1"),
        {"t": tenant_id, "a": str(artikel).strip()}).mappings().first()
    if zeile is None:
        raise EntityNotFoundError("Artikel", str(artikel))
    return dict(zeile)


def vorgaben(db: Session, tenant_id: str, *, artikel_id: Optional[str] = None,
             warengruppe_id: Optional[str] = None, nur_aktive: bool = True) -> list[dict[str, Any]]:
    """Gepflegte Vorgaben genau eines Ziels (Artikel oder Warengruppe)."""
    if (artikel_id is None) == (warengruppe_id is None):
        raise ValidationFailedError("Genau ein Ziel angeben: Artikel oder Warengruppe.")
    spalte, wert = ("artikel_id", artikel_id) if artikel_id else ("warengruppe_id", warengruppe_id)
    zeilen = db.execute(text(
        f"SELECT {', '.join(_VORGABE_FELDER)} FROM domain_inventory.nebenkostenvorgaben "  # nosec B608 - feste Spalten
        f"WHERE tenant_id = :t AND {spalte} = :w AND (aktiv OR NOT :nur) ORDER BY lower(art), erfasst_am"),
        {"t": tenant_id, "w": wert, "nur": nur_aktive}).mappings().all()
    return [dict(z) for z in zeilen]


def _pruefe_einheit(einheit: str) -> str:
    einheit = (einheit or "").strip()
    if not einheit:
        raise ValidationFailedError("Einheit der Vorgabe fehlt.")
    return einheit


def lege_vorgabe_an(db: Session, tenant_id: str, *, art: str, betrag: Decimal, einheit: str,
                    bezugsmenge: Decimal = Decimal(1), artikel_id: Optional[str] = None,
                    warengruppe_id: Optional[str] = None, bemerkung: Optional[str] = None) -> dict[str, Any]:
    """Neue aktive Vorgabe; eine bisher aktive Vorgabe derselben Art am selben Ziel wird dabei deaktiviert."""
    if (artikel_id is None) == (warengruppe_id is None):
        raise ValidationFailedError("Genau ein Ziel angeben: Artikel oder Warengruppe.")
    art = (art or "").strip().lower()
    if not art:
        raise ValidationFailedError("Art der Nebenkosten fehlt (z. B. fracht, maut).")
    if betrag < 0 or bezugsmenge <= 0:
        raise ValidationFailedError("Betrag darf nicht negativ, Bezugsmenge muss positiv sein.")
    einheit = _pruefe_einheit(einheit)
    if artikel_id is not None:
        artikel_id = _artikel(db, tenant_id, artikel_id)["id"]
    elif db.execute(text("SELECT 1 FROM domain_shared.warengruppen WHERE tenant_id = :t AND id = :w"),
                    {"t": tenant_id, "w": warengruppe_id}).scalar() is None:
        raise EntityNotFoundError("Warengruppe", str(warengruppe_id))
    spalte, wert = ("artikel_id", artikel_id) if artikel_id else ("warengruppe_id", warengruppe_id)
    db.execute(text(
        f"UPDATE domain_inventory.nebenkostenvorgaben SET aktiv = false, geaendert_am = now() "  # nosec B608
        f"WHERE tenant_id = :t AND {spalte} = :w AND lower(art) = :art AND aktiv"),
        {"t": tenant_id, "w": wert, "art": art})
    zeile = db.execute(text(
        f"INSERT INTO domain_inventory.nebenkostenvorgaben "  # nosec B608 - feste Spalten
        f"(tenant_id, artikel_id, warengruppe_id, art, betrag, einheit, bezugsmenge, bemerkung) "
        f"VALUES (:t, :a, :w, :art, :b, :e, :m, :bem) RETURNING {', '.join(_VORGABE_FELDER)}"),
        {"t": tenant_id, "a": artikel_id, "w": warengruppe_id, "art": art, "b": betrag, "e": einheit,
         "m": bezugsmenge, "bem": bemerkung}).mappings().one()
    return dict(zeile)


def deaktiviere_vorgabe(db: Session, tenant_id: str, vorgabe_id: str) -> dict[str, Any]:
    zeile = db.execute(text(
        f"UPDATE domain_inventory.nebenkostenvorgaben SET aktiv = false, geaendert_am = now() "  # nosec B608
        f"WHERE tenant_id = :t AND id = :id RETURNING {', '.join(_VORGABE_FELDER)}"),
        {"t": tenant_id, "id": vorgabe_id}).mappings().first()
    if zeile is None:
        raise EntityNotFoundError("Nebenkostenvorgabe", vorgabe_id)
    return dict(zeile)


def wirksame_vorgaben(db: Session, tenant_id: str, artikel_id: str,
                      warengruppe_id: Optional[str]) -> list[Nebenkosten]:
    """Aktive Vorgaben des Artikels; je Art ohne Artikelvorgabe die seiner Warengruppe."""
    zeilen = db.execute(text(
        "SELECT DISTINCT ON (lower(art)) lower(art) AS art, betrag, einheit, bezugsmenge "
        "FROM domain_inventory.nebenkostenvorgaben WHERE tenant_id = :t AND aktiv "
        "AND (artikel_id = :a OR (CAST(:w AS text) IS NOT NULL AND warengruppe_id = :w)) "
        "ORDER BY lower(art), (artikel_id IS NULL), erfasst_am DESC"),
        {"t": tenant_id, "a": artikel_id, "w": warengruppe_id}).mappings().all()
    return [Nebenkosten(z["art"], Herkunft.KALKULATORISCH,
                        preis=Preis(Decimal(str(z["betrag"])), z["einheit"], Decimal(str(z["bezugsmenge"]))))
            for z in zeilen]


# --------------------------------------------------------------------------------------------- Kalkulation
def _kalk_einstand(db: Session, tenant_id: str, artikel: dict[str, Any], einheit: str,
                   profil: StammUmrechnung, hinweise: list[str]) -> Optional[Einstand]:
    if artikel["purchase_price"] is None:
        hinweise.append("Artikel ohne Einkaufspreis im Stamm - kein Einstand.")
        return None
    if not (artikel["unit"] or "").strip():
        hinweise.append("Artikel ohne Einheit - der Einkaufspreis hat keinen Bezug.")
        return None
    ek = Preis(Decimal(str(artikel["purchase_price"])), str(artikel["unit"]).strip())
    try:
        return einstandspreis(ek, einheit, wirksame_vorgaben(db, tenant_id, artikel["id"], artikel["warengruppe_id"]),
                              profil=profil)
    except PreisbezugNichtRechenbar as fehler:
        hinweise.append(str(fehler))
        return None


def _p(wert: Optional[Decimal], stellen: Decimal = CENT) -> Optional[str]:
    return None if wert is None else str(gerundet(wert, stellen))


def kalkulation_des_artikels(db: Session, tenant_id: str, artikel: str) -> dict[str, Any]:
    """EK, Einstand, VK im Kalkulationspreisbezug und Kennzahlen des Artikels (alles aus dem Stamm)."""
    stamm = _artikel(db, tenant_id, artikel)
    artikel_id, einheit = kalkulationsbezug(db, tenant_id, stamm["id"])
    ergebnis: dict[str, Any] = {"version": PREISBEZUG_VERSION, "artikel_id": stamm["id"],
                                "artikel_nr": stamm["article_number"], "bezeichnung": stamm["name"],
                                "einheit": einheit, "herkunft": Herkunft.KALKULATORISCH.value,
                                "einstand": None, "vk": None, "kennzahlen": None, "hinweise": []}
    hinweise: list[str] = ergebnis["hinweise"]
    if einheit is None:
        hinweise.append("Artikel ohne Kalkulationspreisbezug (Mengeneinheitengruppe oder abweichende Preiseinheit).")
        return ergebnis
    profil = StammUmrechnung(db, tenant_id, artikel_id)
    einstand = _kalk_einstand(db, tenant_id, stamm, einheit, profil, hinweise)
    if einstand is not None:
        ergebnis["einstand"] = einstand.abbild()
    vk = None
    if stamm["sales_price"] is None or not (stamm["unit"] or "").strip():
        hinweise.append("Artikel ohne Verkaufspreis im Stamm.")
    else:
        try:
            vk = normiere(Preis(Decimal(str(stamm["sales_price"])), str(stamm["unit"]).strip()), einheit, profil)
            ergebnis["vk"] = vk.abbild()
        except PreisbezugNichtRechenbar as fehler:
            hinweise.append(str(fehler))
    if einstand is not None and vk is not None:
        ergebnis["kennzahlen"] = kennzahlen(einstand.preis, vk.ergebnis, profil).abbild()
    return ergebnis


def marge_des_belegs(db: Session, tenant_id: str, header_id: str) -> dict[str, Any]:
    """Rohertrag, Spanne und Aufschlag je Warenposition und fuer den Beleg (kalkulatorischer Einstand)."""
    kopf = db.execute(text(
        "SELECT id::text AS id, doc_type AS document_type, doc_number AS document_number "
        "FROM domain_docflow.document_headers WHERE tenant_id = :t AND id::text = :h"), {"t": tenant_id, "h": header_id}).mappings().first()
    if kopf is None:
        raise EntityNotFoundError("Beleg", header_id)
    zeilen = db.execute(text(
        "SELECT id::text AS id, line_number, article_number, description, quantity, unit, unit_price, "
        "price_unit_quantity, discount_percent FROM domain_docflow.document_items "
        "WHERE tenant_id = :t AND header_id::text = :h AND coalesce(metadata->>'kategorie', '') <> 'D' "
        "ORDER BY line_number"), {"t": tenant_id, "h": header_id}).mappings().all()
    positionen, vk_summe, einstand_summe, roh_summe, vollstaendig = [], Decimal(0), Decimal(0), Decimal(0), True
    for pos in zeilen:
        eintrag = _marge_der_position(db, tenant_id, dict(pos))
        positionen.append(eintrag)
        if eintrag["rohertrag"] is None:
            vollstaendig = vollstaendig and not eintrag["zaehlt"]
            continue
        vk_summe += eintrag.pop("_vk_wert")
        einstand_summe += eintrag.pop("_einstand_wert")
        roh_summe += Decimal(eintrag["rohertrag"])
    for eintrag in positionen:
        eintrag.pop("zaehlt", None)
        eintrag.pop("_vk_wert", None)
        eintrag.pop("_einstand_wert", None)
    return {
        "version": PREISBEZUG_VERSION, "beleg_id": kopf["id"], "belegart": kopf["document_type"],
        "belegnummer": kopf["document_number"], "herkunft": Herkunft.KALKULATORISCH.value,
        "positionen": positionen,
        "summe": {"vk_netto": _p(vk_summe), "einstand": _p(einstand_summe), "rohertrag": _p(roh_summe),
                  "spanne_prozent": _p(roh_summe / vk_summe * 100, PROZENT) if vk_summe else None,
                  "aufschlag_prozent": _p(roh_summe / einstand_summe * 100, PROZENT) if einstand_summe else None,
                  "vollstaendig": vollstaendig},
    }


def _marge_der_position(db: Session, tenant_id: str, pos: dict[str, Any]) -> dict[str, Any]:
    eintrag: dict[str, Any] = {"position_id": pos["id"], "zeile": pos["line_number"],
                               "artikel_nr": pos["article_number"], "bezeichnung": pos["description"],
                               "einheit": None, "kennzahlen": None, "rohertrag": None, "hinweis": None,
                               "zaehlt": bool((pos["article_number"] or "").strip())}
    artikel_id, einheit = kalkulationsbezug(db, tenant_id, pos["article_number"])
    if artikel_id is None:
        eintrag["hinweis"] = "Position ohne Artikel." if not eintrag["zaehlt"] else "Artikel nicht gefunden."
        return eintrag
    eintrag["einheit"] = einheit
    if einheit is None:
        eintrag["hinweis"] = "Artikel ohne Kalkulationspreisbezug."
        return eintrag
    hinweise: list[str] = []
    profil = StammUmrechnung(db, tenant_id, artikel_id)
    einstand = _kalk_einstand(db, tenant_id, _artikel(db, tenant_id, artikel_id), einheit, profil, hinweise)
    vk = preis_der_position(pos, rabatt=True)
    if vk is None:
        hinweise.append("Position ohne Preis oder Einheit.")
    faktor = profil.faktor(str(pos["unit"]), einheit) if pos["unit"] else None
    if vk is not None and faktor is None:
        hinweise.append(f"Menge in {pos['unit']} laesst sich nicht in {einheit} umrechnen.")
    if einstand is None or vk is None or faktor is None:
        eintrag["hinweis"] = " ".join(hinweise)
        return eintrag
    try:
        k = kennzahlen(einstand.preis, vk, profil)
    except PreisbezugNichtRechenbar as fehler:
        eintrag["hinweis"] = str(fehler)
        return eintrag
    menge = Decimal(str(pos["quantity"] or 0)) * faktor
    eintrag.update(kennzahlen=k.abbild(), einstand=einstand.abbild(), menge=_p(menge, Decimal("0.0001")),
                   rohertrag=str(k.rohertrag_position(menge)), _vk_wert=k.vk * menge,
                   _einstand_wert=k.einstand * menge)
    return eintrag


# --------------------------------------------------------------------------------------------- Zeilen fuer Masken
OHNE_SICHT = "Fuer Einkaufspreis und Marge fehlt die Berechtigung (Fachrolle MARGE_LESEN)."


def _zeile(nr: int, bestandteil: str, betrag: Optional[str], einheit: Optional[str], herkunft: str = "",
           rechenweg: str = "") -> dict[str, Any]:
    return {"id": str(nr), "bestandteil": bestandteil, "betrag": betrag, "einheit": einheit, "herkunft": herkunft,
            "rechenweg": rechenweg}


def kalkulationszeilen(kalkulation: dict[str, Any]) -> list[dict[str, Any]]:
    """Die Kalkulation des Artikels als Tabelle (Register der Artikelmaske): EK, Nebenkosten, Einstand, VK, Kennzahlen,
    zuletzt die Hinweise."""
    zeilen: list[dict[str, Any]] = []
    einheit = kalkulation["einheit"]
    bezug = f"EUR/{einheit}" if einheit else None
    einstand = kalkulation["einstand"]
    if einstand:
        ek = einstand["ek"]
        zeilen.append(_zeile(len(zeilen) + 1, "Einkaufspreis (Stamm)", ek["kalkulation"]["betrag"], bezug, "Stamm",
                             ek["rechenweg"]))
        for nk in einstand["nebenkosten"]:
            zeilen.append(_zeile(len(zeilen) + 1, f"Nebenkosten {nk['art']}", nk["je_einheit"], bezug,
                                 "Vorgabe" if nk["herkunft"] == Herkunft.KALKULATORISCH.value else "Beleg",
                                 nk["rechenweg"]))
        zeilen.append(_zeile(len(zeilen) + 1, "Einstandspreis", einstand["einstand"], bezug, einstand["herkunft"]))
    vk = kalkulation["vk"]
    if vk:
        zeilen.append(_zeile(len(zeilen) + 1, "Verkaufspreis (Stamm)", vk["kalkulation"]["betrag"], bezug, "Stamm",
                             vk["rechenweg"]))
    k = kalkulation["kennzahlen"]
    if k:
        zeilen.append(_zeile(len(zeilen) + 1, "Rohertrag", k["rohertrag"], bezug))
        zeilen.append(_zeile(len(zeilen) + 1, "Handelsspanne (vom VK)", k["spanne_prozent"], "%"))
        zeilen.append(_zeile(len(zeilen) + 1, "Kalkulationsaufschlag (vom Einstand)", k["aufschlag_prozent"], "%"))
    for hinweis in kalkulation["hinweise"]:
        zeilen.append(_zeile(len(zeilen) + 1, "Hinweis", None, None, rechenweg=hinweis))
    return zeilen


def vorgabezeilen(db: Session, tenant_id: str, artikel: str) -> list[dict[str, Any]]:
    """Aktive Vorgaben des Artikels und seiner Warengruppe, mit der Angabe, welche wirkt."""
    stamm = _artikel(db, tenant_id, artikel)
    eigene = vorgaben(db, tenant_id, artikel_id=stamm["id"])
    gruppe = vorgaben(db, tenant_id, warengruppe_id=stamm["warengruppe_id"]) if stamm["warengruppe_id"] else []
    arten = {v["art"].lower() for v in eigene}
    zeilen = []
    for ebene, liste in (("Artikel", eigene), ("Warengruppe", gruppe)):
        for v in liste:
            zeilen.append({**{k: v[k] for k in ("id", "art", "betrag", "einheit", "bezugsmenge", "bemerkung")},
                           "ebene": ebene,
                           "wirksam": ebene == "Artikel" or v["art"].lower() not in arten})
    return zeilen
