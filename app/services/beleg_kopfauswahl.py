"""Kopffelder des Belegs als Auswahl aus den Stammdaten (Nutzervorgabe 03.12.2026).

Zahlungsbedingung, Niederlassung, Kostenstelle und Lager waren Freitext: getippt wurde, was gerade einfiel, und kein
Folgeprozess konnte sich darauf verlassen. Jetzt gilt:

- Die Maske sucht im Stamm (``kopfauswahl``), gespeichert wird die fachliche Nummer des Stammsatzes (lesbar im Beleg).
- Beim Speichern prueft der Server, dass der Wert im Mandanten existiert und aktiv ist (``kopfauswahl_pruefen``) -
  ein getippter Wert ohne Stammsatz ist ein Pruefgrund, kein stilles Uebernehmen.
- Die Zahlungsbedingung bringt ihre Konditionen mit: Skonto, Faelligkeit und den Zahlungstext fuer Druck und
  E-Rechnung fuellt das System aus dem Stamm, soweit nicht abweichend erfasst.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.exceptions import ValidationFailedError


@dataclass(frozen=True)
class Quelle:
    """Stammtabelle einer Auswahl: Schluessel = gespeicherter Wert, Anzeige = was die Liste zeigt."""

    tabelle: str
    schluessel: str
    anzeige: str
    aktiv: str
    stammname: str
    sortierung: str = ""  # leer = nach Schluessel


#: (Baustein, Feld) -> Stammquelle. Tabellen und Spalten aus fester Auswahl, nie aus der Anfrage.
QUELLEN: dict[tuple[str, str], Quelle] = {
    ("zahlung", "zahlungsbedingung"): Quelle("domain_shared.zahlungsbedingungen", "zabd_nr", "bezeichnung", "aktiv",
                                            "Zahlungsbedingung"),
    # Nummer 0-19, Art nach Nummernbereich (app/core/niederlassungen.py); Anzeige mit Ort.
    ("organisation", "niederlassung"): Quelle("domain_shared.branches", "branch_number::text",
                                             "concat_ws(' · ', name, address ->> 'city')", "is_active",
                                             "Niederlassung", "branch_number"),
    ("organisation", "kostenstelle"): Quelle("domain_finance.kostenstellen", "nummer", "bezeichnung", "aktiv",
                                            "Kostenstelle"),
    ("lager", "lager"): Quelle("domain_inventory.warehouses", "warehouse_code", "name", "is_active", "Lager"),
    # Vertreter wie in L3 als Nummer/Kuerzel; Vorschlag aus dem Partnerstamm (docflow_create_command._kopf_vorbelegen).
    ("organisation", "vertreter"): Quelle("domain_shared.crm_vertreter", "vertreter_nr",
                                         "concat_ws(' · ', kuerzel, concat_ws(' ', vorname, name))",
                                         "aktiv", "Vertreter"),
}


def quelle(baustein: str, feld: str) -> Optional[Quelle]:
    return QUELLEN.get((baustein, feld))


def kopfauswahl(db: Session, tenant_id: str, baustein: str, feld: str, eingabe: str = "",
                limit: int = 25) -> list[dict[str, Any]]:
    """Aktive Stammsaetze, Nummer-Praefix vor Treffer im Namen; ohne Eingabe die ersten nach Nummer."""
    q = quelle(baustein, feld)
    if q is None:
        return []
    muster = eingabe.strip()
    zeilen = db.execute(text(  # nosec B608 - Tabelle/Spalten aus QUELLEN, Werte gebunden
        f"""SELECT {q.schluessel} AS wert, {q.anzeige} AS name FROM {q.tabelle}
            WHERE tenant_id = :t AND coalesce({q.aktiv}, TRUE)
              AND (:m = '' OR {q.schluessel} ILIKE :praefix OR {q.anzeige} ILIKE :teil)
            ORDER BY ({q.schluessel} ILIKE :praefix) DESC, {q.sortierung or q.schluessel}
            LIMIT :limit"""),
        {"t": tenant_id, "m": muster, "praefix": f"{muster}%", "teil": f"%{muster}%", "limit": limit}).mappings().all()
    return [{"value": z["wert"], "label": " · ".join(t for t in (z["wert"], z["name"]) if t)} for z in zeilen]


def _zahlungstext(zb: Any) -> str:
    """Zahlungstext wie auf dem Beleg, z. B. "14 Tage 2 % Skonto, 30 Tage netto"."""
    teile = []
    for tage, prozent in ((zb["skonto1_tage"], zb["skonto1_prozent"]), (zb["skonto2_tage"], zb["skonto2_prozent"])):
        if tage and prozent:
            teile.append(f"{tage} Tage {format(prozent.normalize(), 'f').replace('.', ',')} % Skonto")
    netto = zb["netto_tage"] or zb["zahlungsziel_tage"]
    if netto:
        teile.append(f"{netto} Tage netto")
    return ", ".join(teile) or str(zb["bezeichnung"] or "")


def _zahlung_aus_stamm(db: Session, tenant_id: str, zahlung: dict[str, Any],
                       belegdatum: Optional[date]) -> dict[str, Any]:
    zb = db.execute(text(
        "SELECT bezeichnung, zahlungsziel_tage, skonto1_tage, skonto1_prozent, skonto2_tage, skonto2_prozent, "
        "netto_tage FROM domain_shared.zahlungsbedingungen WHERE tenant_id = :t AND zabd_nr = :nr"),
        {"t": tenant_id, "nr": zahlung["zahlungsbedingung"]}).mappings().first()
    ergebnis = {**zahlung, "zahlungstext": _zahlungstext(zb)}
    if zahlung.get("skonto_prozent") in (None, "") and zb["skonto1_prozent"]:
        ergebnis["skonto_prozent"] = float(zb["skonto1_prozent"])
        ergebnis["skonto_tage"] = zb["skonto1_tage"]
    netto = zb["netto_tage"] or zb["zahlungsziel_tage"]
    if zahlung.get("faellig_am") in (None, "") and belegdatum and netto:
        ergebnis["faellig_am"] = (belegdatum + timedelta(days=int(netto))).isoformat()
    return ergebnis


def kopfauswahl_pruefen(db: Session, tenant_id: str, bausteine: dict[str, dict[str, Any]],
                        belegdatum: Optional[date] = None) -> dict[str, dict[str, Any]]:
    """Beim Speichern: jeder Auswahlwert muss ein aktiver Stammsatz des Mandanten sein; Zahlung aus dem Stamm fuellen."""
    ergebnis = dict(bausteine)
    for (baustein, feld), q in QUELLEN.items():
        wert = (bausteine.get(baustein) or {}).get(feld)
        if wert in (None, ""):
            continue
        gefunden = db.execute(text(  # nosec B608 - Tabelle/Spalten aus QUELLEN, Wert gebunden
            f"SELECT 1 FROM {q.tabelle} WHERE tenant_id = :t AND {q.schluessel} = :w AND coalesce({q.aktiv}, TRUE)"),
            {"t": tenant_id, "w": str(wert)}).first()
        if not gefunden:
            raise ValidationFailedError(f"{q.stammname} {wert} ist im Stamm nicht (aktiv) angelegt - bitte aus der "
                                        "Auswahl waehlen.")
    zahlung = ergebnis.get("zahlung") or {}
    if zahlung.get("zahlungsbedingung"):
        ergebnis["zahlung"] = _zahlung_aus_stamm(db, tenant_id, zahlung, belegdatum)
    elif "zahlungstext" in zahlung:
        ergebnis["zahlung"] = {k: v for k, v in zahlung.items() if k != "zahlungstext"}
    return ergebnis


def niederlassung_vorgeben(db: Session, tenant_id: str, bausteine: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Ohne Angabe gehoert der Beleg zur Hauptgeschaeftsstelle (0); die Systemniederlassungen legt das System an."""
    from app.core.niederlassungen import STANDARD, SYSTEMNIEDERLASSUNGEN

    organisation = bausteine.get("organisation") or {}
    if organisation.get("niederlassung") not in (None, ""):
        return bausteine
    for nummer, name in SYSTEMNIEDERLASSUNGEN:  # nur fuer angelegte Mandanten (Fremdschluessel)
        db.execute(text(
            "INSERT INTO domain_shared.branches (id, tenant_id, branch_number, name, address, is_active, created_at, "
            "updated_at) SELECT gen_random_uuid()::text, t.id, :nr, :name, '{}'::jsonb, TRUE, now(), now() "
            "FROM domain_shared.tenants t WHERE t.id = :t ON CONFLICT (tenant_id, branch_number) DO NOTHING"),
            {"t": tenant_id, "nr": nummer, "name": name})
    vorhanden = db.execute(text("SELECT 1 FROM domain_shared.branches WHERE tenant_id = :t AND branch_number = :nr "
                                "AND is_active"), {"t": tenant_id, "nr": STANDARD}).first()
    if not vorhanden:
        return bausteine  # ohne Hauptgeschaeftsstelle keine Vorgabe (Pruefung lehnte sonst den Beleg ab)
    return {**bausteine, "organisation": {**organisation, "niederlassung": str(STANDARD)}}
