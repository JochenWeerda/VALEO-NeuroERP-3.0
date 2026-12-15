"""Beschlussordnung: wer worueber wie beschliesst - als Daten der Satzung, geprueft ohne Datenbank (ADR-089).

Drei Ebenen bleiben getrennt:

* **Organ** (``LEGAL_ORGAN``): Vorstand, Aufsichtsrat, General- oder Vertreterversammlung. Nur ein Organ beschliesst.
* **Fachrolle** (``BUSINESS_ROLE``) und **externe Pruefrolle** (``EXTERNAL_ASSURANCE_ROLE``): Treasury,
  Finanzbuchhaltung, Pruefungsverband, Steuerberater - sie bereiten vor, fuehren aus oder weisen nach, stimmen nie ab.
* **Technische Rolle** (Keycloak, ``require_roles``) und Agentenidentitaet: erlauben das Ausloesen einer Fachaktion und
  ersetzen keinen Beschluss.

Die Regeln (Beschlussfaehigkeit, Mehrheit, Umlaufverfahren, gemeinsame Sitzung) stehen im Abschnitt ``governance`` des
Satzungsprofils. Fehlt er, gibt es keine Beschlussordnung - und kein Beschluss wird wirksam. Ein angenommener
Standard waere eine Satzungsregel, die keine Generalversammlung beschlossen hat.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

# -- Klassifikation -------------------------------------------------------------------------------------------------

LEGAL_ORGAN = "LEGAL_ORGAN"
BUSINESS_ROLE = "BUSINESS_ROLE"
EXTERNAL_ASSURANCE_ROLE = "EXTERNAL_ASSURANCE_ROLE"
TECHNICAL_ROLE = "TECHNICAL_ROLE"

ORGANE = ("BOARD", "SUPERVISORY_BOARD", "GENERAL_ASSEMBLY", "REPRESENTATIVE_ASSEMBLY")
MITGLIEDERORGANE = ("GENERAL_ASSEMBLY", "REPRESENTATIVE_ASSEMBLY")
#: Organe, deren Mitwirkende einzeln mit Mandat nachzuweisen sind. Die Generalversammlung zaehlt anwesende Mitglieder.
MANDATSGEBUNDEN = ("BOARD", "SUPERVISORY_BOARD", "REPRESENTATIVE_ASSEMBLY")
KLASSIFIKATION: dict[str, str] = {
    **dict.fromkeys(ORGANE, LEGAL_ORGAN),
    **dict.fromkeys(("FINANCE", "TREASURY", "CONTROLLING", "MANAGEMENT_WITHOUT_ORGAN", "RESOLUTION_ADMIN"),
                    BUSINESS_ROLE),
    **dict.fromkeys(("AUDIT_ASSOCIATION", "COOPERATIVE_AUDITOR", "PUBLIC_ACCOUNTANT", "TAX_ADVISOR"),
                    EXTERNAL_ASSURANCE_ROLE),
    **dict.fromkeys(("SYSTEM_ADMIN", "AI_AGENT"), TECHNICAL_ROLE),
}
FUNKTIONEN = ("CHAIR", "DEPUTY_CHAIR", "MEMBER", "SUBSTITUTE", "SECRETARY")
VORSITZ = ("CHAIR", "DEPUTY_CHAIR")

# -- Verfahren, Gegenstaende, Zustaende ------------------------------------------------------------------------------

JOINT_SESSION_SEPARATE_VOTES = "JOINT_SESSION_SEPARATE_VOTES"
SEPARATE_ORGAN_RESOLUTIONS = "SEPARATE_ORGAN_RESOLUTIONS"
CIRCULAR_RESOLUTION = "CIRCULAR_RESOLUTION"
SINGLE_ORGAN_RESOLUTION = "SINGLE_ORGAN_RESOLUTION"
VERFAHREN = (JOINT_SESSION_SEPARATE_VOTES, SEPARATE_ORGAN_RESOLUTIONS, CIRCULAR_RESOLUTION, SINGLE_ORGAN_RESOLUTION)
SITZUNGSARTEN = ("SESSION", "JOINT_SESSION", "CIRCULAR", "ASSEMBLY")

#: Beschlussgegenstand -> Schluessel der Zustaendigkeit im Satzungsprofil (``None``: gesetzlich der Mitgliederversammlung,
#: § 48 Abs. 1 GenG).
GEGENSTAENDE: dict[str, str | None] = {
    "MEMBER_REBATE": "member_rebate.approval",
    "ANNUAL_ACCOUNTS_ADOPTION": None,
    "PROFIT_APPROPRIATION": "dividend.approval",
    "LOSS_COVERAGE": "loss_coverage.approval",
}
#: Gegenstaende, die § 48 Abs. 2 GenG beruehrt: geaenderter, bereits geprufter Abschluss -> erst nach Nachtragspruefung.
ABSCHLUSSGEBUNDEN = ("ANNUAL_ACCOUNTS_ADOPTION", "PROFIT_APPROPRIATION", "LOSS_COVERAGE")

ZUSTAENDE = ("DRAFT", "PROPOSED", "VOTED", "REJECTED", "PENDING_EFFECTIVENESS", "EFFECTIVE", "EXECUTED", "REVOKED",
             "SUPERSEDED")
UEBERGAENGE: dict[str, tuple[str, ...]] = {
    "DRAFT": ("PROPOSED",),
    "PROPOSED": ("VOTED", "REJECTED"),
    "VOTED": ("PENDING_EFFECTIVENESS", "EFFECTIVE", "REVOKED", "SUPERSEDED"),
    "PENDING_EFFECTIVENESS": ("EFFECTIVE", "REVOKED", "SUPERSEDED"),
    "EFFECTIVE": ("EXECUTED", "REVOKED", "SUPERSEDED"),
    "EXECUTED": (),
    "REJECTED": (),
    "REVOKED": (),
    "SUPERSEDED": (),
}

QUOREN = ("MORE_THAN_HALF", "NONE")
MEHRHEITEN = ("SIMPLE", "THREE_QUARTERS")
UMLAUFREGELN = ("NO_OBJECTION", "CHAIR_INITIATES_NO_OBJECTION", "NOT_ALLOWED")


class OrdnungsFehler(ValueError):
    """Die Beschlussordnung im Satzungsprofil fehlt, ist unvollstaendig oder widerspruechlich."""


@dataclass(frozen=True)
class Organregel:
    quorum: str
    mehrheit: str
    umlauf: str


@dataclass(frozen=True)
class Beschlussordnung:
    mitgliederorgan: str
    organe: dict[str, Organregel]
    gemeinsame_verfahren: tuple[str, ...]
    gemeinsamer_umlauf: str
    quelle: str

    def zustaendig(self, gegenstand: str, profil: dict) -> tuple[str, ...]:
        """Die Organe, die ueber ``gegenstand`` beschliessen - aus der Satzungsversion ``profil``."""
        if gegenstand not in GEGENSTAENDE:
            raise OrdnungsFehler(f"Beschlussgegenstand {gegenstand!r} unbekannt")
        pfad = GEGENSTAENDE[gegenstand]
        organ = "GENERAL_ASSEMBLY" if pfad is None else _feld(profil, pfad)
        if organ == "BOARD_AND_SUPERVISORY_BOARD":
            return ("BOARD", "SUPERVISORY_BOARD")
        if organ == "GENERAL_ASSEMBLY":
            # Die Satzung bestimmt das Mitgliederorgan (§ 43a GenG); die Mitgliederzahl allein stellt nichts um.
            return (self.mitgliederorgan,)
        raise OrdnungsFehler(f"Zustaendigkeit {organ!r} fuer {gegenstand} unbekannt")

    def verfahren(self, organe: tuple[str, ...]) -> tuple[str, ...]:
        if len(organe) > 1:
            return self.gemeinsame_verfahren
        regel = self.organe[organe[0]]
        return (SINGLE_ORGAN_RESOLUTION,) + ((CIRCULAR_RESOLUTION,) if regel.umlauf != "NOT_ALLOWED" else ())


def _feld(daten: dict, pfad: str) -> Any:
    wert: Any = daten
    for teil in pfad.split("."):
        if not isinstance(wert, dict) or teil not in wert:
            raise OrdnungsFehler(f"Satzungsprofil: Pflichtangabe '{pfad}' fehlt")
        wert = wert[teil]
    return wert


def _wahl(daten: dict, pfad: str, erlaubt: tuple[str, ...]) -> str:
    wert = _feld(daten, pfad)
    if wert not in erlaubt:
        raise OrdnungsFehler(f"Satzungsprofil: '{pfad}' = {wert!r}; erlaubt: {', '.join(erlaubt)}")
    return str(wert)


def lade_beschlussordnung(profil: dict) -> Beschlussordnung:
    """Die Beschlussordnung aus dem Abschnitt ``governance`` des Satzungsprofils - oder ``OrdnungsFehler``."""
    if "governance" not in profil:
        raise OrdnungsFehler("Satzungsprofil ohne Beschlussordnung (Abschnitt 'governance') - erst eine Satzungsversion "
                             "mit Organregeln anlegen; ohne sie wird kein Beschluss wirksam.")
    mitgliederorgan = _wahl(profil, "governance.member_body", MITGLIEDERORGANE)
    organe: dict[str, Organregel] = {}
    for organ in ("BOARD", "SUPERVISORY_BOARD", mitgliederorgan):
        basis = f"governance.bodies.{organ}"
        organe[organ] = Organregel(quorum=_wahl(profil, f"{basis}.quorum", QUOREN),
                                   mehrheit=_wahl(profil, f"{basis}.majority", MEHRHEITEN),
                                   umlauf=_wahl(profil, f"{basis}.circular", UMLAUFREGELN))
    verfahren = _feld(profil, "governance.joint.procedures")
    if not isinstance(verfahren, list) or not verfahren or any(
            v not in (JOINT_SESSION_SEPARATE_VOTES, SEPARATE_ORGAN_RESOLUTIONS, CIRCULAR_RESOLUTION) for v in verfahren):
        raise OrdnungsFehler("Satzungsprofil: 'governance.joint.procedures' braucht mindestens ein Verfahren aus "
                             f"{JOINT_SESSION_SEPARATE_VOTES}, {SEPARATE_ORGAN_RESOLUTIONS}, {CIRCULAR_RESOLUTION}")
    return Beschlussordnung(mitgliederorgan=mitgliederorgan, organe=organe, gemeinsame_verfahren=tuple(verfahren),
                            gemeinsamer_umlauf=_wahl(profil, "governance.joint.circular", UMLAUFREGELN),
                            quelle=str(_feld(profil, "governance.source")))


# -- Abstimmung ------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Stimmen:
    """Die Abstimmung eines Organs. ``mitglieder`` ist die Sollzahl am Sitzungstag (aktive Mandate mit Stimmrecht)."""
    organ: str
    mitglieder: int | None
    mitwirkende: int
    ja: int
    nein: int
    enthaltung: int = 0
    ungueltig: int = 0


@dataclass(frozen=True)
class Ergebnis:
    organ: str
    beschlussfaehig: bool
    angenommen: bool
    grund: str


def werte_aus(stimmen: Stimmen, regel: Organregel) -> Ergebnis:
    """Beschlussfaehigkeit und Mehrheit eines Organs; Enthaltungen und ungueltige Stimmen zaehlen nicht mit."""
    if min(stimmen.mitwirkende, stimmen.ja, stimmen.nein, stimmen.enthaltung, stimmen.ungueltig) < 0:
        raise OrdnungsFehler("Stimmen koennen nicht negativ sein")
    if stimmen.ja + stimmen.nein + stimmen.enthaltung + stimmen.ungueltig != stimmen.mitwirkende:
        raise OrdnungsFehler(f"{stimmen.organ}: Ja, Nein, Enthaltungen und ungueltige Stimmen ergeben nicht die Zahl "
                             "der Mitwirkenden")
    if regel.quorum == "MORE_THAN_HALF":
        if not stimmen.mitglieder:
            raise OrdnungsFehler(f"{stimmen.organ}: Ohne aktive Mandate ist das Organ nicht besetzt")
        if stimmen.mitwirkende * 2 <= stimmen.mitglieder:
            return Ergebnis(stimmen.organ, False, False,
                            f"nicht beschlussfaehig: {stimmen.mitwirkende} von {stimmen.mitglieder} wirken mit, "
                            "erforderlich ist mehr als die Haelfte")
    gueltig = stimmen.ja + stimmen.nein
    if regel.mehrheit == "SIMPLE":
        angenommen = stimmen.ja > stimmen.nein
    else:
        angenommen = gueltig > 0 and stimmen.ja * 4 >= gueltig * 3
    if angenommen:
        return Ergebnis(stimmen.organ, True, True, f"angenommen {stimmen.ja}:{stimmen.nein}")
    if stimmen.ja == stimmen.nein:
        return Ergebnis(stimmen.organ, True, False, f"abgelehnt bei Stimmengleichheit {stimmen.ja}:{stimmen.nein}")
    return Ergebnis(stimmen.organ, True, False, f"abgelehnt {stimmen.ja}:{stimmen.nein}")


def gesamtergebnis(ergebnisse: list[Ergebnis], zustaendig: tuple[str, ...]) -> tuple[bool, str]:
    """Angenommen nur, wenn **jedes** zustaendige Organ beschlussfaehig war und zustimmte (§ 23 Abs. 5, 6 Satzung).

    Die Stimmen der Organe werden nie zusammengezaehlt.
    """
    je_organ = {e.organ: e for e in ergebnisse}
    fremd = [o for o in je_organ if o not in zustaendig]
    if fremd:
        raise OrdnungsFehler(f"Unzustaendiges Organ: {', '.join(fremd)} (zustaendig: {', '.join(zustaendig)})")
    fehlend = [o for o in zustaendig if o not in je_organ]
    if fehlend:
        raise OrdnungsFehler(f"Abstimmung fehlt fuer: {', '.join(fehlend)}")
    abgelehnt = [e for e in ergebnisse if not e.angenommen]
    if abgelehnt:
        return False, "; ".join(f"{e.organ}: {e.grund}" for e in abgelehnt)
    return True, "; ".join(f"{e.organ}: {e.grund}" for e in ergebnisse)


def pruefe_uebergang(von: str, nach: str) -> None:
    if nach not in UEBERGAENGE.get(von, ()):
        raise OrdnungsFehler(f"Beschluss steht auf {von}; {nach} ist von dort nicht erlaubt")


def mandat_aktiv(amtsbeginn: date, amtsende: date | None, stichtag: date) -> bool:
    return amtsbeginn <= stichtag and (amtsende is None or stichtag <= amtsende)


# -- Inhalt ----------------------------------------------------------------------------------------------------------

def _kanonisch(wert: Any) -> Any:
    if isinstance(wert, Decimal):
        return format(wert.normalize(), "f")  # 100.00 und 100 sind derselbe Betrag
    if isinstance(wert, date):
        return wert.isoformat()
    if isinstance(wert, dict):
        return {str(k): _kanonisch(v) for k, v in wert.items()}
    if isinstance(wert, (list, tuple)):
        return [_kanonisch(v) for v in wert]
    if isinstance(wert, float):
        raise OrdnungsFehler("Beschlussinhalt: Betraege als Dezimalzahl oder Text, nicht als Gleitkommazahl")
    return wert


def kanonischer_inhalt(inhalt: dict) -> str:
    """Kanonisches JSON des Beschlussinhalts - Betraege normalisiert, Schluessel sortiert."""
    return json.dumps(_kanonisch(inhalt), sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def inhalt_hash(inhalt: dict) -> str:
    return hashlib.sha256(kanonischer_inhalt(inhalt).encode("utf-8")).hexdigest()
