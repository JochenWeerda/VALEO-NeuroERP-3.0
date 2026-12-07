"""EN-16931-Steuerangaben der E-Rechnung aus der festgehaltenen Steuerentscheidung (Vorgabe 07.12.2026).

Die Steuerentscheidung je Position (``metadata.steuerentscheidung``, bei der Freigabe festgehalten) ist die einzige
Quelle - die E-Rechnung leitet Kategorie, Befreiungsgrund und Pflichthinweise daraus ab, nie aus einer zweiten Logik.

| Steuerfall (intern)                  | BT-118/151 | BT-121        | BT-120                                       |
|--------------------------------------|------------|---------------|----------------------------------------------|
| EU_TRIANGULAR_INTERMEDIARY_SALE      | AE         | VATEX-EU-AE   | Steuerschuldnerschaft des Leistungsempfaengers |
| DE_REVERSE_CHARGE (§ 13b Inland)     | AE         | VATEX-EU-AE   | Steuerschuldnerschaft des Leistungsempfaengers |
| EU_INTRA_COMMUNITY_SUPPLY            | K          | VATEX-EU-IC   | Steuerfreie innergemeinschaftliche Lieferung |
| THIRD_COUNTRY_EXPORT                 | G          | VATEX-EU-G    | Steuerfreie Ausfuhrlieferung                 |

Dreiecksgeschaeft und § 13b teilen die EN-16931-Kategorie AE; intern bleiben sie getrennte Steuerfaelle (Kz 42/ZM
gegen Kz 60). Zusaetzlich fuer das Dreiecksgeschaeft: BT-22 "Innergemeinschaftliches Dreiecksgeschaeft nach § 25b
UStG", BT-31/BT-48 die **tatsaechlich verwendeten** USt-IdNrn. (erster und letzter Abnehmer), BT-117 = 0,00.

Eine formal valide EN-16931-Rechnung erfuellt nicht zwingend § 25b/§ 14a Abs. 7 UStG - deshalb die eigene Pruefung
``pruefe_dreieck`` vor der Erzeugung. Offene Klaerung (TAX_REVIEW_REQUIRED) = keine E-Rechnung.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Any

from app.core.belegvertrag import Beleg
from app.core.exceptions import ValidationFailedError
from app.finance.steuerfindung.ust_id_pruefung import normalisieren

HINWEIS_DREIECK = "Innergemeinschaftliches Dreiecksgeschäft nach § 25b UStG"
GRUND_AE = "Steuerschuldnerschaft des Leistungsempfängers"

#: Interner Steuerfall -> (EN-16931-Kategorie, VATEX-Code, Befreiungsgrund).
KATEGORIE_EN16931: dict[str, tuple[str, str, str]] = {
    "EU_TRIANGULAR_INTERMEDIARY_SALE": ("AE", "VATEX-EU-AE", GRUND_AE),
    "DE_REVERSE_CHARGE": ("AE", "VATEX-EU-AE", GRUND_AE),
    "EU_INTRA_COMMUNITY_SUPPLY": ("K", "VATEX-EU-IC", "Steuerfreie innergemeinschaftliche Lieferung"),
    "THIRD_COUNTRY_EXPORT": ("G", "VATEX-EU-G", "Steuerfreie Ausfuhrlieferung"),
}


def steuerangaben(beleg: Beleg, entscheidungen: dict[int, dict[str, Any]], zeilen: list[dict[str, Any]],
                  verkaeufer: dict[str, Any], kunde: dict[str, Any]) -> dict[str, Any]:
    """Setzt Kategorie und Satz der Zeilen aus der Steuerentscheidung und liefert BT-22, BT-72/80, BT-120/121.

    ``verkaeufer``/``kunde`` werden fuer das Dreiecksgeschaeft um die tatsaechlich verwendeten USt-IdNrn. ergaenzt.
    """
    befreiungen: dict[str, dict[str, str]] = {}
    hinweise: list[str] = []
    kategorien: set[str] = set()
    steuer_je_zeile = {str(p.pos_nr): Decimal(str(p.steuer or 0)) for p in beleg.positionen}
    for zeile in zeilen:
        e = entscheidungen.get(int(zeile["line_id"])) if str(zeile["line_id"]).isdigit() else None
        if not e:
            continue
        if e.get("kategorie") == "TAX_REVIEW_REQUIRED":
            raise ValidationFailedError(f"Position {zeile['line_id']}: steuerliche Klaerung offen - keine E-Rechnung "
                                        f"vor der Klaerung ({e.get('begruendung') or 'ohne Begruendung'}).")
        abbildung = KATEGORIE_EN16931.get(str(e.get("kategorie")))
        if not abbildung:
            continue
        kategorie, code, grund = abbildung
        if steuer_je_zeile.get(str(zeile["line_id"]), Decimal(0)) != 0:
            raise ValidationFailedError(f"Position {zeile['line_id']}: {e.get('kategorie')} mit ausgewiesener Steuer "
                                        "- keine E-Rechnung (Steuerausweis widerspricht der Steuerentscheidung).")
        zeile["vat_category_code"], zeile["vat_rate_percent"] = kategorie, 0.0
        befreiungen[kategorie] = {"code": code, "reason": grund}
        kategorien.add(str(e.get("kategorie")))
    if "EU_TRIANGULAR_INTERMEDIARY_SALE" in kategorien:
        angaben = beleg.bausteine.get("dreiecksgeschaeft") or {}
        verkaeufer["vat_id"] = normalisieren(str(angaben.get("ust_id_erster_abnehmer") or ""))
        kunde["vat_id"] = normalisieren(str(angaben.get("ust_id_letzter_abnehmer") or ""))
        hinweise.append(HINWEIS_DREIECK)
    ergebnis: dict[str, Any] = {"tax_exemptions": befreiungen, "notes": hinweise}
    if kategorien & {"EU_INTRA_COMMUNITY_SUPPLY", "EU_TRIANGULAR_INTERMEDIARY_SALE"}:
        bewegung = beleg.bausteine.get("warenbewegung") or {}
        lieferung = beleg.bausteine.get("lieferung") or {}
        land = str(bewegung.get("bestimmungsland") or "").upper()
        if not land or str(kunde.get("country_code") or "").upper() != land:
            # BT-80 ist Pflicht (BR-IC-12), die XRechnung verlangt dann Ort und PLZ (BR-DE-10/11); die freie
            # Lieferadresse wird nicht geraten.
            raise ValidationFailedError("E-Rechnung: strukturierte Lieferanschrift im Bestimmungsland fehlt (Kunde mit "
                                        f"Anschrift in {land or '?'}) - Lieferanschrift angeben.")
        ergebnis.update({"delivery_country": land, "delivery_city": kunde.get("city", ""),
                         "delivery_postal_code": kunde.get("postal_code", ""), "delivery_street": kunde.get("street", ""),
                         "delivery_date": str(lieferung.get("liefertermin") or beleg.belegdatum.isoformat())[:10]})
    return ergebnis


def pruefe_dreieck(daten: dict[str, Any], angaben: dict[str, Any]) -> None:
    """Eigene fachliche Pruefung der E-Rechnung des ersten Abnehmers (§ 25b, § 14a Abs. 7 UStG) - zusaetzlich zum
    Validator, der nur EN 16931/XRechnung kennt. Wirft bei jeder Abweichung."""
    dreieck = [z for z in daten.get("lines") or [] if z.get("vat_category_code") == "AE"
               and (daten.get("tax_exemptions") or {}).get("AE")]
    if HINWEIS_DREIECK not in (daten.get("notes") or []):
        return  # kein Dreiecksgeschaeft
    fehler = []
    erster = normalisieren(str(angaben.get("ust_id_erster_abnehmer") or ""))
    letzter = normalisieren(str(angaben.get("ust_id_letzter_abnehmer") or ""))
    if not erster or (daten.get("supplier") or {}).get("vat_id") != erster:
        fehler.append("BT-31 ist nicht die verwendete USt-IdNr. des ersten Abnehmers")
    if not letzter or (daten.get("customer") or {}).get("vat_id") != letzter:
        fehler.append("BT-48 ist nicht die USt-IdNr. des letzten Abnehmers")
    if not dreieck:
        fehler.append("keine Position mit Kategorie AE")
    if any(float(z.get("vat_rate_percent") or 0) != 0 for z in dreieck):
        fehler.append("Steuersatz der AE-Positionen nicht 0")
    befreiung = (daten.get("tax_exemptions") or {}).get("AE") or {}
    if befreiung.get("code") != "VATEX-EU-AE" or befreiung.get("reason") != GRUND_AE:
        fehler.append("BT-121/BT-120 fehlen oder weichen ab")
    if Decimal(str(daten.get("total_vat") or 0)) != 0 and all(z.get("vat_category_code") == "AE"
                                                            for z in daten.get("lines") or []):
        fehler.append("BT-110/BT-117 nicht 0,00")
    if fehler:
        raise ValidationFailedError("E-Rechnung im Dreiecksgeschaeft nicht erzeugt: " + "; ".join(fehler) + ".")
