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
* Einkauf und Verkauf ueber denselben Gegenstand sind verknuepft (Gegenbeleg): eindeutig, gegenlaeufige Belegart im
  eigenen Mandanten, dieselben drei Beteiligten, dieselbe Warenbewegung, dieselben Artikel (Teilmengen zulaessig),
  kein Selbst- oder Fremdverweis (Haertung 07.12.2026 nach Code-Review),
* jede auslaendische USt-IdNr. der Beteiligten ist per VIES bestaetigt (``ust_id_pruefung``, wie bei jeder EU-Lieferung),
* Auswahlfelder nur mit genau ``ja``/``nein`` - jeder andere Wert ist nicht beantwortet.

Die Rechnungsangaben nach § 14a Abs. 7 UStG prueft die Rechnungsfreigabe (``rechnungsangaben_fehlen``).
"""
from __future__ import annotations

from decimal import Decimal
from typing import Any, Literal, Mapping, Optional

from app.core.exceptions import ValidationFailedError
from app.finance.steuerfindung.ust_id_pruefung import auslaendisch_eu, normalisieren

Rolle = Literal["erster_lieferer", "erster_abnehmer", "letzter_abnehmer"]

#: Pflichtangaben der Rechnung des ersten Abnehmers (§ 14a Abs. 7 UStG). Wortlaut als Vorschlag fuer den Fusstext.
HINWEIS_DREIECK = "Innergemeinschaftliches Dreiecksgeschaeft nach § 25b UStG"
HINWEIS_STEUERSCHULDNER = "Steuerschuldnerschaft des Leistungsempfaengers"


def _land(ust_id: str) -> str:
    land = normalisieren(ust_id)[:2]
    return "GR" if land == "EL" else land


_GUELTIG = {"VALID", "QUALIFIED_MATCH"}
_UNGUELTIG = {"INVALID", "QUALIFIED_MISMATCH"}


def _ja_nein(wert: Any) -> Optional[bool]:
    """Nur genau 'ja'/'nein' zaehlen; alles andere (auch 'unbekannt') ist nicht beantwortet."""
    return {"ja": True, "nein": False}.get(wert) if isinstance(wert, str) else None


def voraussetzungen(angaben: Mapping[str, Any], abgang: str, ziel: str, eu: frozenset[str],
                    gegenbeleg: Optional[Mapping[str, Any]] = None,
                    ust_status: Optional[Mapping[str, str]] = None) -> tuple[list[str], list[str]]:
    """(fehlend, nicht_erfuellt). Beide leer = § 25b-Voraussetzungen aus Sicht der Belegangaben erfuellt.

    ``gegenbeleg``: Baustein ``dreiecksgeschaeft`` des verknuepften Einkaufs/Verkaufs (None = nicht gefunden), mit den
    Belegdaten unter ``_beleg``. ``ust_status``: VIES-Status je auslaendischer USt-IdNr. (fehlt = nicht geprueft).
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
        wert = angaben.get(feld)
        if feld in ("unmittelbarer_warenfluss", "ansaessig_im_bestimmungsland"):
            if _ja_nein(wert) is None:
                fehlend.append(text + (f" (Wert '{wert}' unzulaessig)" if wert not in (None, "") else ""))
        elif not wert:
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
    if _ja_nein(angaben.get("unmittelbarer_warenfluss")) is False:
        verletzt.append("kein unmittelbarer Warenfluss vom ersten Lieferer zum letzten Abnehmer")
    if _ja_nein(angaben.get("ansaessig_im_bestimmungsland")) is True:
        verletzt.append("erster Abnehmer ist im Bestimmungsland ansaessig")
    for nummer in sorted({v for v in ids.values() if v and auslaendisch_eu(v)}):
        status = (ust_status if ust_status is not None else {}).get(nummer, "NOT_CHECKED")
        if status in _UNGUELTIG:
            verletzt.append(f"USt-IdNr. {nummer} laut Pruefung ungueltig ({status})")
        elif status not in _GUELTIG:
            fehlend.append(f"bestaetigte USt-IdNr.-Pruefung fuer {nummer} ({status})")
    if angaben.get("gegenbeleg") and angaben.get("rolle") == "erster_abnehmer":
        if gegenbeleg is None:
            fehlend.append("verknuepfter Einkauf/Verkauf nicht gefunden")
        elif not gegenbeleg.get("ust_id_erster_abnehmer"):
            fehlend.append("Dreiecksangaben im verknuepften Einkauf/Verkauf")
        elif normalisieren(str(gegenbeleg.get("ust_id_erster_abnehmer") or "")) != ids["erster_abnehmer"]:
            verletzt.append("erster Abnehmer verwendet beim Einkauf und Verkauf unterschiedliche USt-IdNrn.")
        else:
            f, v = gegenbeleg_abweichungen(ids, abgang, ziel, gegenbeleg)
            fehlend += f
            verletzt += v
    return fehlend, verletzt


def gegenbeleg_abweichungen(ids: Mapping[str, str], abgang: str, ziel: str,
                            gegenbeleg: Mapping[str, Any]) -> tuple[list[str], list[str]]:
    """Gehoeren Einkauf und Verkauf zu derselben Lieferkette ueber dieselbe Ware?"""
    beleg = gegenbeleg.get("_beleg")
    if not isinstance(beleg, Mapping):
        return ["Belegdaten des verknuepften Einkaufs/Verkaufs"], []
    fehlend: list[str] = []
    verletzt: list[str] = []
    if beleg.get("anzahl", 1) != 1:
        fehlend.append(f"eindeutiger Gegenbeleg (Nummer {beleg.get('doc_number')} mehrfach vergeben)")
    if beleg.get("doc_number") and beleg.get("doc_number") == beleg.get("eigene_nummer"):
        verletzt.append("Gegenbeleg verweist auf den Beleg selbst")
    if beleg.get("rueckverweis_fremd"):
        verletzt.append("der verknuepfte Beleg verweist auf einen anderen Einkauf/Verkauf")
    if gegenbeleg.get("rolle") != "erster_abnehmer":
        verletzt.append("verknuepfter Beleg fuehrt eine andere Rolle im Dreiecksgeschaeft")
    for k in ("erster_lieferer", "letzter_abnehmer"):
        if normalisieren(str(gegenbeleg.get(f"ust_id_{k}") or "")) != ids[k]:
            verletzt.append(f"verknuepfter Beleg nennt einen anderen {k.replace('_', ' ')}")
    if (beleg.get("abgangsland"), beleg.get("bestimmungsland")) != (abgang, ziel):
        verletzt.append(f"verknuepfter Beleg hat eine andere Warenbewegung ({beleg.get('abgangsland')} -> "
                        f"{beleg.get('bestimmungsland')})")
    eigen, gegen = _mengenblock(beleg.get("eigene_artikel")), _mengenblock(beleg.get("artikel"))
    weitere = _mengenblock(beleg.get("weitere_artikel"))
    if eigen["ohne_artikel"] or gegen["ohne_artikel"]:
        fehlend.append("Artikelidentitaet (Positionen ohne Artikelnummer im Einkauf/Verkauf)")
    gemischt = sorted(set(eigen["unvergleichbar"]) | set(gegen["unvergleichbar"]))
    if gemischt:
        fehlend.append("einheitliche Mengeneinheit je Artikel: " + ", ".join(gemischt))
    fremd = sorted(set(eigen["mengen"]) - set(gegen["mengen"]))
    if fremd:
        verletzt.append("Liefergegenstaende nicht im verknuepften Beleg: " + ", ".join(fremd))
    andere_einheit = sorted(a for a in set(eigen["mengen"]) & set(gegen["mengen"])
                            if eigen["einheiten"].get(a) != gegen["einheiten"].get(a))
    if andere_einheit:
        fehlend.append("umrechenbare Mengeneinheiten zwischen Einkauf und Verkauf: " + ", ".join(andere_einheit))
    if str(beleg.get("doc_type", "")).startswith("purchase"):
        # Teilverkaeufe sind zulaessig - kumuliert (alle Verkaufsbelege derselben Art auf denselben Einkauf) nie
        # mehr als eingekauft: keine Doppelzuordnung, keine Ueberfakturierung.
        zu_viel = sorted(
            a for a in set(eigen["mengen"]) & set(gegen["mengen"]) if a not in andere_einheit
            and Decimal(eigen["mengen"][a]) + (Decimal(weitere["mengen"][a]) if weitere["einheiten"].get(a)
                                               == eigen["einheiten"].get(a) and a in weitere["mengen"] else 0)
            > Decimal(gegen["mengen"][a]))
        if zu_viel:
            verletzt.append("Verkaufsmenge (kumuliert ueber alle Teilverkaeufe) uebersteigt die Einkaufsmenge: "
                            + ", ".join(zu_viel))
    return fehlend, verletzt


def _mengenblock(wert: Any) -> dict[str, Any]:
    """Mengenangaben eines Belegs (``beleg._mengen``); aeltere flache Form {Artikel: Menge} ohne Einheit."""
    if isinstance(wert, Mapping) and "mengen" in wert:
        return {"mengen": dict(wert["mengen"]), "einheiten": dict(wert.get("einheiten") or {}),
                "ohne_artikel": int(wert.get("ohne_artikel") or 0), "unvergleichbar": list(wert.get("unvergleichbar")
                                                                                         or [])}
    mengen = dict(wert or {})
    return {"mengen": mengen, "einheiten": {a: "" for a in mengen}, "ohne_artikel": 0, "unvergleichbar": []}


#: Status, in denen eine Ausgangsrechnung endgueltig ausgestellt ist (Positivliste; Review 07.12.2026).
RECHNUNG_AUSGESTELLT = frozenset({"open", "posted", "completed"})


def einkauf_endgueltig(gegenbeleg: Optional[Mapping[str, Any]]) -> Optional[str]:
    """§ 25b Abs. 3 wirkt nur, wenn die Steuer wirksam auf den letzten Abnehmer uebergeht (§ 25b Abs. 1 Nr. 4, Abs. 2).

    Das setzt die ordnungsgemaesse Ausgangsrechnung des ersten Abnehmers voraus (§ 14a Abs. 7, keine rueckwirkende
    Heilung). Ergebnis: None = endgueltig, sonst der Grund, warum die Einordnung des Einkaufs vorlaeufig bleibt.
    """
    beleg = (gegenbeleg or {}).get("_beleg") or {}
    if beleg.get("doc_type") != "sales_invoice" or beleg.get("status") not in RECHNUNG_AUSGESTELLT:
        return "die Ausgangsrechnung an den letzten Abnehmer ist noch nicht freigegeben"
    fehlt = rechnungsangaben_fehlen(beleg.get("texte") or {}, gegenbeleg or {})
    if fehlt:
        return "der Ausgangsrechnung fehlen Pflichtangaben nach § 14a Abs. 7 UStG: " + ", ".join(fehlt)
    entscheidungen = beleg.get("entscheidungen") or []
    if not entscheidungen or any(k != "EU_TRIANGULAR_INTERMEDIARY_SALE" for k in entscheidungen):
        return ("die bei Freigabe festgehaltene Steuerentscheidung der Ausgangsrechnung ist nicht durchgehend "
                "'Dreiecksgeschaeft erster Abnehmer'")
    if beleg.get("abweichungen") or Decimal(str(beleg.get("steuer") or 0)) != 0:
        return "die Ausgangsrechnung weist Steuer aus oder weicht von der Steuerentscheidung ab"
    return None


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
    if header.get("doc_type") not in ("sales_invoice", "purchase_invoice"):
        return
    bausteine = header.get("bausteine") or {}
    offen = [str(p["pos"]) for p in pruefung if p["kategorie"] == "TAX_REVIEW_REQUIRED"]
    if bausteine.get("dreiecksgeschaeft") and offen:
        # Als Dreiecksgeschaeft erfasst, aber nicht bestaetigt: keine endgueltige Buchung ohne Klaerung.
        gruende = sorted({str(p.get("begruendung") or "") for p in pruefung if p["kategorie"] == "TAX_REVIEW_REQUIRED"})
        raise ValidationFailedError(f"Rechnung im Dreiecksgeschaeft nicht freigabefaehig: Position {', '.join(offen)} "
                                    "braucht steuerliche Klaerung - " + " / ".join(gruende))
    if header.get("doc_type") != "sales_invoice":
        return
    dreieck = [p for p in pruefung if p["kategorie"] == "EU_TRIANGULAR_INTERMEDIARY_SALE"]
    if not dreieck:
        return
    fehlt = rechnungsangaben_fehlen(bausteine.get("texte") or {}, bausteine.get("dreiecksgeschaeft") or {})
    mit_steuer = [str(p["pos"]) for p in dreieck if p.get("abweichung")]
    teile = ([f"Pflichtangaben fehlen im Kopf-/Fusstext: {', '.join(fehlt)}"] if fehlt else []) + (
        [f"Position {', '.join(mit_steuer)} mit Steuer oder Abweichung"] if mit_steuer else [])
    if teile:
        raise ValidationFailedError("Rechnung im Dreiecksgeschaeft (§ 14a Abs. 7 UStG) nicht freigabefaehig: "
                                    + "; ".join(teile) + ".")
