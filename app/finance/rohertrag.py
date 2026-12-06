"""Rohertragsrechnung (Finanz-Wave D5) - uebliche Definition, ueber ein freigegebenes Rohertragsprofil.

Nutzerentscheidung 06.12.2026: Wareneinsatz = Einkauf + Anfangsbestand - Endbestand; Rohertrag = Umsatz - Wareneinsatz;
Rohertragsquote = Rohertrag / Umsatz. (Die Lesart der handschriftlichen Vorlage mit unsicheren Vorzeichen wird nicht
uebernommen.)

Das **Rohertragsprofil** ist ein Berichtsschema (``app/finance/berichtsengine.py``, Typ ``intern``) mit festen
Kontenzeilen - so gelten Versionen, Freigabe und Pruefung der Engine:

* ``VK`` Verkauf (Umsatzerloese netto inkl. Erloesschmaelerungen), ``EK`` Einkauf (Wareneingang inkl. Bezugskosten,
  Nachlaesse, erhaltene Skonti), ``BEST`` Bestandskonten Ware;
* optional ``WE`` Wareneinsatzkonten: dann laufende Bestandsfuehrung (Wareneinsatz beim Abgang gebucht). Der Wareneinsatz
  ist der gebuchte; ``Einkauf + AB - EB - gebuchter Wareneinsatz`` erscheint als **Inventurdifferenz** und wird nicht ein
  zweites Mal abgezogen (keine doppelte Beruecksichtigung von Bestandsveraenderungen).

Anfangs- und Endbestand sind Stichtagswerte im Geschaeftsjahr: Endbestand = alle Buchungen ab Jahresbeginn bis Ende
``bis`` (Saldenvortrag eingeschlossen); Anfangsbestand = alle Buchungen vor ``von`` - beginnt die Auswertung mit dem
Geschaeftsjahr, ist das genau der Saldenvortrag. Je **Sparte** (D4d) gibt es Bewegungen, aber keinen Spartenbestand:
eine Spartenauswertung braucht deshalb laufende Bestandsfuehrung (``WE``), sonst Klaerung.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.exceptions import ValidationFailedError
from app.finance import berichtsengine as be
from app.finance.jahresabschluss import CENT, NULL, jahresbeginn, kontensalden, zerlege_periode
from app.finance.ustva import SALDENVORTRAG

PFLICHT = ("VK", "EK", "BEST")


def rechne(umsatz: Decimal, einkauf: Decimal, anfangsbestand: Decimal, endbestand: Decimal,
           gebuchter_wareneinsatz: Optional[Decimal] = None) -> dict[str, Optional[Decimal]]:
    """Reine Rechnung. Mit ``gebuchter_wareneinsatz`` (laufende Bestandsfuehrung) zaehlt dieser; die Differenz zur
    Formel ist die Inventurdifferenz."""
    formel = einkauf + anfangsbestand - endbestand
    wareneinsatz = formel if gebuchter_wareneinsatz is None else gebuchter_wareneinsatz
    rohertrag = umsatz - wareneinsatz
    quote = None if umsatz == NULL else (rohertrag * 100 / umsatz).quantize(Decimal("0.1"))
    return {"umsatz": umsatz, "einkauf": einkauf, "anfangsbestand": anfangsbestand, "endbestand": endbestand,
            "wareneinsatz": wareneinsatz, "rohertrag": rohertrag, "rohertragsquote": quote,
            "inventurdifferenz": None if gebuchter_wareneinsatz is None else formel - gebuchter_wareneinsatz}


def _vorperiode(periode: str) -> str:
    jahr, monat = zerlege_periode(periode)
    return f"{jahr - (monat == 1):04d}-{(monat - 2) % 12 + 1:02d}"


def _summe(salden, selektoren: list[be.Selektor], zeile: str) -> tuple[Decimal, list[dict[str, str]]]:
    summe, konten = NULL, []
    for k in salden:
        if any(s.zeile == zeile and s.trifft(k.nummer, k.saldo) for s in selektoren):
            summe += k.saldo
            konten.append({"konto": k.nummer, "saldo": str(k.saldo)})
    return summe, konten


def _vortrag(db: Session, tenant_id: str, periode: str) -> list:
    """Kontosalden nur aus dem Saldenvortrag der Periode (Eroeffnungsbuchung)."""
    from app.finance.jahresabschluss import Kontosaldo

    zeilen = db.execute(text(
        "SELECT coa.account_number, COALESCE(SUM(jel.debit_amount), 0), COALESCE(SUM(jel.credit_amount), 0) "
        "FROM domain_erp.journal_entry_lines jel "
        "JOIN domain_erp.journal_entries je ON je.id = jel.journal_entry_id AND je.tenant_id = :t "
        "JOIN domain_erp.chart_of_accounts coa ON coa.id = jel.account_id AND coa.tenant_id = :t "
        "WHERE je.status IN ('posted', 'reversed') AND je.period = :p AND je.source = :vortrag "
        "GROUP BY coa.account_number"), {"t": tenant_id, "p": periode, "vortrag": SALDENVORTRAG}).fetchmany(50000)
    return [Kontosaldo(nummer=str(nr), name="", art="asset", kategorie="", soll=Decimal(str(s)).quantize(CENT),
                       haben=Decimal(str(h)).quantize(CENT)) for nr, s, h in zeilen]


def berechne(db: Session, tenant_id: str, schema_id: str, von: str, bis: str,
             sparte: Optional[str] = None) -> dict[str, Any]:
    """Rohertrag ueber ``von``..``bis`` (JJJJ-MM, im selben Geschaeftsjahr) nach dem Rohertragsprofil ``schema_id``."""
    profil = be.schema_lesen(db, tenant_id, schema_id)
    if profil["pruefung"]:
        raise ValidationFailedError("Rohertragsprofil nicht berechenbar: " + "; ".join(profil["pruefung"]))
    codes = {z["zeile"] for z in profil["zeilen"] if z["art"] == "konten"}
    if fehlend := [c for c in PFLICHT if c not in codes]:
        raise ValidationFailedError(f"Rohertragsprofil ohne Zeilen {', '.join(fehlend)}.")
    selektoren = [be.Selektor(**s) for s in profil["selektoren"]]
    jahr_beginn = jahresbeginn(db, tenant_id, von)
    if jahresbeginn(db, tenant_id, bis) != jahr_beginn:
        raise ValidationFailedError("Von und bis muessen im selben Geschaeftsjahr liegen.")
    laufend = "WE" in codes
    klaerungen: list[str] = []
    if sparte and not laufend:
        klaerungen.append("Je Sparte gibt es keinen Bestand: Spartenauswertung braucht laufende Bestandsfuehrung "
                          "(Zeile WE im Profil). Anfangs- und Endbestand sind fuer das Unternehmen gerechnet.")

    bewegung = kontensalden(db, tenant_id, von, bis, agrar_sparte=sparte)
    umsatz, vk = _summe(bewegung, selektoren, "VK")
    einkauf, ek = _summe(bewegung, selektoren, "EK")
    gebucht, we = _summe(bewegung, selektoren, "WE") if laufend else (None, [])
    ende = kontensalden(db, tenant_id, jahr_beginn, bis)
    endbestand, eb = _summe(ende, selektoren, "BEST")
    anfang = _vortrag(db, tenant_id, von) if von == jahr_beginn else kontensalden(db, tenant_id, jahr_beginn,
                                                                                    _vorperiode(von))
    anfangsbestand, ab = _summe(anfang, selektoren, "BEST")
    ergebnis = rechne(-umsatz, einkauf, anfangsbestand, endbestand, gebucht)
    if laufend and ergebnis["inventurdifferenz"] not in (None, NULL) and not sparte:
        klaerungen.append(f"Inventurdifferenz {ergebnis['inventurdifferenz']:.2f}: Einkauf + Anfangsbestand - "
                          "Endbestand weicht vom gebuchten Wareneinsatz ab (Schwund, Bewertung, Inventur pruefen).")
    if ergebnis["umsatz"] == NULL:
        klaerungen.append("Kein Umsatz im Zeitraum - keine Rohertragsquote.")
    return {
        "schema_id": schema_id, "version": profil["version"], "status": profil["status"], "von": von, "bis": bis,
        "sparte": sparte, "verfahren": "laufend" if laufend else "periodisch",
        "werte": {k: (None if v is None else str(v.quantize(CENT) if k != "rohertragsquote" else v))
                  for k, v in ergebnis.items()},
        "drilldown": {"umsatz": vk, "einkauf": ek, "anfangsbestand": ab, "endbestand": eb, "wareneinsatz": we},
        "klaerungen": klaerungen,
    }


#: Fachlicher Entwurf eines Rohertragsprofils auf SKR03-Bereichen (periodische Bestandsfuehrung). Kein L3-Original;
#: 3960-3969 (Bestandsveraenderungen) gehoeren NICHT zum Einkauf - sonst zaehlte die Bestandsveraenderung doppelt.
ROHERTRAG_ENTWURF: dict[str, Any] = {
    "schluessel": "rohertrag_agrarhandel", "typ": "intern", "name": "Rohertrag Agrarhandel (Entwurf)",
    "quelle": "Fachlicher Entwurf VALEO 06.12.2026 auf SKR03-Kontenbereichen - vor Freigabe pruefen",
    "zeilen": [
        {"zeile": "VK", "bezeichnung": "Verkauf (Umsatzerloese netto)", "art": "konten", "vorzeichen": -1},
        {"zeile": "EK", "bezeichnung": "Einkauf (Wareneingang netto)", "art": "konten"},
        {"zeile": "BEST", "bezeichnung": "Warenbestand", "art": "konten"},
    ],
    "selektoren": [
        {"zeile": "VK", "von": "8000", "bis": "8799"},
        {"zeile": "EK", "von": "3000", "bis": "3959"},
        {"zeile": "BEST", "von": "3970", "bis": "3989"},
    ],
}
