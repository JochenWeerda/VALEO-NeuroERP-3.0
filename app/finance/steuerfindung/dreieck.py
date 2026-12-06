"""Innergemeinschaftliches Dreiecksgeschaeft (§ 25b UStG) - Voraussetzungen pruefen, nie unterstellen.

Fachliche Vorgabe 06.12.2026 (docs/specs/steuer/dreiecksgeschaeft-d3e.md): Abgangs-, Bestimmungs- und Partnerland
reichen fuer § 25b nicht aus. Die Angaben kommen aus dem Belegbaustein ``dreiecksgeschaeft``; massgeblich sind die
**tatsaechlich verwendeten USt-IdNrn.** (nicht das Partnerland). Eine fehlende Angabe ist nie erfuellt: Ergebnis ist
eine Klaerung, keine stille Umklassifizierung in einen vermeintlich passenden Steuerfall.

Geprueft (§ 25b Abs. 1 und 2 UStG, UStAE 25b.1):

* drei Beteiligte mit USt-IdNrn. aus drei verschiedenen Mitgliedstaaten,
* Warenbewegung aus einem EU-Mitgliedstaat in einen anderen, unmittelbar vom ersten Lieferer zum letzten Abnehmer,
* Befoerderung/Versendung durch den ersten Lieferer oder den ersten Abnehmer *als Abnehmer* (sonst ist nicht die
  erste Lieferung die bewegte - kein Dreiecksgeschaeft; Abholung durch den letzten Abnehmer ebenso nicht),
* erster Abnehmer verwendet beim Einkauf und Verkauf dieselbe USt-IdNr., aus einem anderen Staat als Abgangs- und
  Bestimmungsland, und ist im Bestimmungsland nicht ansaessig,
* USt-IdNr. des letzten Abnehmers aus dem Bestimmungsland,
* Einkauf und Verkauf ueber denselben Gegenstand sind verknuepft (Gegenbeleg).

Die Rechnungsangaben nach § 14a Abs. 7 UStG prueft die Rechnungsfreigabe (``rechnungsangaben_fehlen``).
"""
from __future__ import annotations

from typing import Any, Literal, Mapping, Optional

from app.core.exceptions import ValidationFailedError
from app.finance.steuerfindung.ust_id_pruefung import normalisieren

Rolle = Literal["erster_lieferer", "erster_abnehmer", "letzter_abnehmer"]

#: Pflichtangaben der Rechnung des ersten Abnehmers (§ 14a Abs. 7 UStG). Wortlaut als Vorschlag fuer den Fusstext.
HINWEIS_DREIECK = "Innergemeinschaftliches Dreiecksgeschaeft nach § 25b UStG"
HINWEIS_STEUERSCHULDNER = "Steuerschuldnerschaft des Leistungsempfaengers"


def _land(ust_id: str) -> str:
    land = normalisieren(ust_id)[:2]
    return "GR" if land == "EL" else land


def voraussetzungen(angaben: Mapping[str, Any], abgang: str, ziel: str, eu: frozenset[str],
                    gegenbeleg: Optional[Mapping[str, Any]] = None) -> tuple[list[str], list[str]]:
    """(fehlend, nicht_erfuellt). Beide leer = § 25b-Voraussetzungen aus Sicht der Belegangaben erfuellt.

    ``gegenbeleg``: Baustein ``dreiecksgeschaeft`` des verknuepften Einkaufs/Verkaufs (None = nicht gefunden).
    """
    fehlend: list[str] = []
    verletzt: list[str] = []
    ids = {k: normalisieren(str(angaben.get(f"ust_id_{k}") or ""))
           for k in ("erster_lieferer", "erster_abnehmer", "letzter_abnehmer")}
    for k, wert in ids.items():
        if not wert:
            fehlend.append(f"USt-IdNr. {k.replace('_', ' ')}")
    for feld, text in (("transport_durch", "Transportveranlasser"),
                       ("unmittelbarer_warenfluss", "unmittelbarer Warenfluss"),
                       ("ansaessig_im_bestimmungsland", "Ansaessigkeit des ersten Abnehmers"),
                       ("gegenbeleg", "verknuepfter Einkauf/Verkauf")):
        if feld == "gegenbeleg" and angaben.get("rolle") != "erster_abnehmer":
            continue  # nur der mittlere Unternehmer hat Einkauf und Verkauf ueber denselben Gegenstand
        if not angaben.get(feld):
            fehlend.append(text)

    abgang, ziel = abgang.upper(), ziel.upper()
    if abgang not in eu or ziel not in eu or abgang == ziel:
        verletzt.append(f"Warenbewegung {abgang} -> {ziel} ist keine Bewegung zwischen zwei EU-Mitgliedstaaten")
    laender = {k: _land(v) for k, v in ids.items() if v}
    if len(laender) == 3 and len(set(laender.values())) < 3:
        verletzt.append("USt-IdNrn. stammen nicht aus drei verschiedenen Mitgliedstaaten")
    if any(land not in eu for land in laender.values()):
        verletzt.append("eine USt-IdNr. stammt nicht aus einem EU-Mitgliedstaat")
    mitte = laender.get("erster_abnehmer")
    if mitte and mitte in (abgang, ziel):
        verletzt.append("USt-IdNr. des ersten Abnehmers stammt aus dem Abgangs- oder Bestimmungsland")
    if laender.get("letzter_abnehmer") and laender["letzter_abnehmer"] != ziel:
        verletzt.append("USt-IdNr. des letzten Abnehmers stammt nicht aus dem Bestimmungsland")
    transport = angaben.get("transport_durch")
    if transport and transport not in ("erster_lieferer", "erster_abnehmer_als_abnehmer"):
        verletzt.append("Befoerderung/Versendung nicht durch den ersten Lieferer oder den ersten Abnehmer als "
                        "Abnehmer - die erste Lieferung ist nicht die bewegte")
    if angaben.get("unmittelbarer_warenfluss") == "nein":
        verletzt.append("kein unmittelbarer Warenfluss vom ersten Lieferer zum letzten Abnehmer")
    if angaben.get("ansaessig_im_bestimmungsland") == "ja":
        verletzt.append("erster Abnehmer ist im Bestimmungsland ansaessig")
    if angaben.get("gegenbeleg") and angaben.get("rolle") == "erster_abnehmer":
        if gegenbeleg is None:
            fehlend.append("verknuepfter Einkauf/Verkauf nicht gefunden")
        elif not gegenbeleg.get("ust_id_erster_abnehmer"):
            fehlend.append("Dreiecksangaben im verknuepften Einkauf/Verkauf")
        elif normalisieren(str(gegenbeleg.get("ust_id_erster_abnehmer") or "")) != ids["erster_abnehmer"]:
            verletzt.append("erster Abnehmer verwendet beim Einkauf und Verkauf unterschiedliche USt-IdNrn.")
    return fehlend, verletzt


def rechnungsangaben_fehlen(texte: Mapping[str, Any], angaben: Mapping[str, Any]) -> list[str]:
    """Pflichtangaben § 14a Abs. 7 UStG in Kopf-/Fusstext der Rechnung des ersten Abnehmers.

    Keine rueckwirkende Heilung durch spaetere Ergaenzung (EuGH C-247/21, BFH XI R 35/22) - deshalb sperrt die
    Freigabe, statt nachtraeglich zu ergaenzen.
    """
    text = " ".join(str(texte.get(k) or "") for k in ("kopftext", "fusstext")).lower()
    kompakt = normalisieren(text)
    fehlt = [h for h in (HINWEIS_DREIECK, HINWEIS_STEUERSCHULDNER) if h.lower() not in text
             and h.lower().replace("ae", "ä") not in text]
    for k in ("erster_abnehmer", "letzter_abnehmer"):
        nummer = normalisieren(str(angaben.get(f"ust_id_{k}") or ""))
        if not nummer or nummer not in kompakt:
            fehlt.append(f"USt-IdNr. {k.replace('_', ' ')}")
    return fehlt


def rechnung_freigabefaehig(header: Mapping[str, Any], pruefung: list[dict[str, Any]]) -> None:
    """Rechnung des ersten Abnehmers: ohne Pflichtangaben § 14a Abs. 7 UStG keine Freigabe.

    Ausnahme vom Grundsatz "Hinweis statt Sperre": eine spaetere Ergaenzung heilt nicht rueckwirkend (EuGH C-247/21,
    BFH XI R 35/22), der Fehler laesst die Steuerschuldverlagerung selbst entfallen.
    """
    if header.get("doc_type") != "sales_invoice":
        return
    dreieck = [p for p in pruefung if p["kategorie"] == "EU_TRIANGULAR_INTERMEDIARY_SALE"]
    if not dreieck:
        return
    bausteine = header.get("bausteine") or {}
    fehlt = rechnungsangaben_fehlen(bausteine.get("texte") or {}, bausteine.get("dreiecksgeschaeft") or {})
    mit_steuer = [str(p["pos"]) for p in dreieck if p.get("abweichung")]
    teile = ([f"Pflichtangaben fehlen im Kopf-/Fusstext: {', '.join(fehlt)}"] if fehlt else []) + (
        [f"Position {', '.join(mit_steuer)} mit Steuer oder Abweichung"] if mit_steuer else [])
    if teile:
        raise ValidationFailedError("Rechnung im Dreiecksgeschaeft (§ 14a Abs. 7 UStG) nicht freigabefaehig: "
                                    + "; ".join(teile) + ".")
