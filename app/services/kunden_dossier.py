"""KI-Zusammenfassung der Kundenakte (M4 CRM-Paritaet, 24.12.2026).

Zwei Stufen, damit die Akte immer eine Antwort hat und die Bewertung nachvollziehbar bleibt:

1. ``bewerten`` rechnet aus den Fakten der Akte (Kreditlimit, offene Posten, Ueberfaelligkeit, Sperren,
   Chefanweisung, Auftraege, Kontakte) Score, Status, Chancen und Risiken - regelbasiert und deterministisch.
2. ``mit_sprachmodell`` laesst ein beim Mandanten eingerichtetes Sprachmodell nur den Text formulieren und Hinweise
   ergaenzen. Score und Status bleiben bei der Regel: Ein Modell darf einen gesperrten Kunden nicht "Stabil" nennen.

An das Modell gehen nur zusammengefasste Kennzahlen - kein Name, keine Anschrift, keine Ansprechpartner
(Datenminimierung, Art. 5 Abs. 1 lit. c DSGVO). Faellt das Modell aus oder antwortet unbrauchbar, bleibt Stufe 1.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field, replace
from typing import Any, Callable, Iterable, Optional


@dataclass(frozen=True)
class Fakten:
    kreditlimit: float
    offen: float
    ueberfaellig: float
    max_tage_ueberfaellig: int
    offene_posten: int
    auftraege: int
    auftragsvolumen: float
    kontakte: int
    gesperrt: bool
    chefanweisung: str


@dataclass(frozen=True)
class Dossier:
    score: int
    status: str
    text: str
    chancen: tuple[str, ...]
    risiken: tuple[str, ...]
    quelle: str = "regelbasiert"
    hinweise: tuple[str, ...] = field(default_factory=tuple)


def _zahl(wert: Any) -> float:
    try:
        return float(wert or 0)
    except (TypeError, ValueError):
        return 0.0


def fakten(profil: dict[str, Any], offene_posten: Iterable[dict[str, Any]], auftraege: Iterable[dict[str, Any]],
           aktivitaeten: Iterable[dict[str, Any]]) -> Fakten:
    posten = [p for p in offene_posten if _zahl(p.get("amount")) > 0]
    ueber = [p for p in posten if int(_zahl(p.get("days_overdue"))) > 0]
    liste = list(auftraege)
    return Fakten(
        kreditlimit=_zahl(profil.get("credit_limit")),
        offen=round(sum(_zahl(p.get("amount")) for p in posten), 2),
        ueberfaellig=round(sum(_zahl(p.get("amount")) for p in ueber), 2),
        max_tage_ueberfaellig=max((int(_zahl(p.get("days_overdue"))) for p in ueber), default=0),
        offene_posten=len(posten),
        auftraege=len(liste),
        auftragsvolumen=round(sum(_zahl(a.get("total_amount")) for a in liste), 2),
        kontakte=sum(1 for _ in aktivitaeten),
        gesperrt=bool(profil.get("gesperrt_lieferung") or profil.get("gesperrt_rechnung")),
        chefanweisung=str(profil.get("chefanweisung") or "").strip(),
    )


def _eur(betrag: float) -> str:
    return f"{betrag:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".") + " EUR"


def bewerten(f: Fakten) -> Dossier:
    auslastung = f.offen / f.kreditlimit * 100 if f.kreditlimit > 0 else 0.0
    score = 90
    if f.gesperrt or auslastung > 90 or f.max_tage_ueberfaellig > 60:
        score = 35
    elif auslastung > 60 or f.max_tage_ueberfaellig > 30:
        score = 60
    elif auslastung > 30 or f.ueberfaellig > 0:
        score = 78
    status = "Stabil" if score >= 85 else ("Beobachten" if score >= 60 else "Risiko")
    risiken: list[str] = []
    if f.gesperrt:
        risiken.append("Kunde gesperrt - Lieferung oder Rechnung nur mit Freigabe.")
    if f.ueberfaellig > 0:
        risiken.append(f"Ueberfaellig: {_eur(f.ueberfaellig)}, aeltester Posten {f.max_tage_ueberfaellig} Tage.")
    if f.kreditlimit > 0 and auslastung > 60:
        risiken.append(f"Kreditlimit zu {auslastung:.0f} % ausgeschoepft.")
    if f.chefanweisung:
        risiken.append(f"Chefanweisung beachten: {f.chefanweisung}")
    chancen: list[str] = []
    if f.auftraege == 0:
        chancen.append("Noch kein Auftrag - Erstgeschaeft mit einem Angebot anbahnen.")
    if f.kontakte == 0:
        chancen.append("Noch kein Kontakt protokolliert - Besuch oder Anruf einplanen.")
    if f.auftraege > 0 and score >= 78:
        chancen.append("Gute Zahlungslage - Sortimentserweiterung oder Vorkontrakt anbieten.")
    text = (f"{f.auftraege} Auftraege ({_eur(f.auftragsvolumen)}), {f.kontakte} Kontakte. "
            f"Offen {_eur(f.offen)} in {f.offene_posten} Posten"
            + (f" bei Kreditlimit {_eur(f.kreditlimit)}." if f.kreditlimit > 0 else ", kein Kreditlimit hinterlegt."))
    return Dossier(score=score, status=status, text=text,
                   chancen=tuple(chancen) or ("Beziehung pflegen.",),
                   risiken=tuple(risiken) or ("Keine akuten Risiken erkennbar.",))


def _prompt(f: Fakten, regel: Dossier) -> str:
    kennzahlen = {"kreditlimit_eur": f.kreditlimit, "offen_eur": f.offen, "ueberfaellig_eur": f.ueberfaellig,
                  "aeltester_posten_tage": f.max_tage_ueberfaellig, "offene_posten": f.offene_posten,
                  "auftraege": f.auftraege, "auftragsvolumen_eur": f.auftragsvolumen, "kontakte": f.kontakte,
                  "gesperrt": f.gesperrt, "chefanweisung_vorhanden": bool(f.chefanweisung),
                  "status_regel": regel.status}
    return ("Du bist Vertriebsanalyst im Agrarhandel. Fasse die Lage eines Kunden in zwei Saetzen zusammen und gib "
            "hoechstens drei konkrete Hinweise fuer den Aussendienst. Bewerte nicht neu, der Status steht fest. "
            'Antworte NUR als JSON {"text": "...", "hinweise": ["..."]}.\n\nKennzahlen: '
            + json.dumps(kennzahlen, ensure_ascii=False, sort_keys=True))


def mit_sprachmodell(f: Fakten, regel: Dossier, vervollstaendigen: Callable[[str], Optional[str]],
                     lesen: Callable[[str], dict[str, Any]]) -> Dossier:
    antwort = vervollstaendigen(_prompt(f, regel))
    if not antwort:
        return regel
    try:
        daten = lesen(antwort)
    except (ValueError, TypeError):
        return regel
    text = str(daten.get("text") or "").strip()[:600]
    hinweise = tuple(str(h).strip()[:200] for h in (daten.get("hinweise") or []) if str(h).strip())[:3]
    if not text:
        return regel
    return replace(regel, text=text, hinweise=hinweise, quelle="KI")


def zeilen(d: Dossier) -> list[dict[str, str]]:
    """Tabellenzeilen des Registers: eine Aussage je Zeile, Reihenfolge fest."""
    paare = [("Status", f"{d.status} (Score {d.score} von 100)"), ("Lage", d.text)]
    paare += [("Risiko", r) for r in d.risiken] + [("Chance", c) for c in d.chancen]
    paare += [("Hinweis", h) for h in d.hinweise] + [("Quelle", d.quelle)]
    return [{"id": f"{i:02d}", "art": art, "aussage": aussage} for i, (art, aussage) in enumerate(paare, 1)]
