"""KS-22: NaWaRo-Lieferungen, Uebersicht, Ernteerklaerung und Druckmitteilung aus den Ernteannahmen.

Quelle sind die Ernteannahmen mit Kennzeichen **nachhaltige Biomasse** (``domain_inventory.harvest_acceptances.
is_sustainable_biomass``): Erzeuger (Debitor), Artikel, Lieferdatum, Herkunft (NUTS-2, PLZ/Ort) und das Nettogewicht
der Berechnung (Position 65, Abrechnungsmenge). Mengen in dt (Handelsgroesse im Landhandel). Erntejahr = Jahr des
Lieferdatums. Die Druckmitteilung (``nawaro_print_notifications``) ist der gespeicherte Druckauftrag: Erntejahr, Artikel
und Debitorenbereich; ihr Druck erzeugt je Erzeuger eine Erntemitteilung ueber die nachhaltig gelieferte Menge.

Die Ernteerklaerung ist eine **Vorlage** zur Selbsterklaerung des Erzeugers mit seinen Lieferungen; massgeblich sind
Wortlaut und Anforderungen des jeweiligen Zertifizierungssystems (z. B. REDcert, ISCC). Nichts wird geschrieben.
"""
from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.exceptions import EntityNotFoundError, ValidationFailedError

DT = Decimal("0.01")

#: Nachhaltige Ernteannahmen mit Erzeuger, Artikel und Nettogewicht (Position 65); ohne stornierte Annahmen
_LIEFERUNGEN = """
    SELECT h.id, h.acceptance_number AS annahme_nr, h.delivery_date AS datum,
           CAST(EXTRACT(YEAR FROM h.delivery_date) AS integer) AS erntejahr,
           h.customer_id AS erzeuger_id, c.customer_number AS erzeuger_nr, c.company_name AS erzeuger,
           a.article_number AS artikel, a.name AS artikel_name,
           coalesce(p.quantity_kg, 0) AS nettogewicht_kg,
           h.origin_nuts2_code AS nuts2, h.origin_postal_code AS herkunft_plz, h.origin_city AS herkunft_ort,
           h.contract_id AS kontrakt, h.release_status AS status
    FROM domain_inventory.harvest_acceptances h
    LEFT JOIN domain_crm.customers c ON c.tenant_id = h.tenant_id AND c.id::text = h.customer_id
    LEFT JOIN domain_inventory.articles a ON a.tenant_id = h.tenant_id AND a.id::text = h.article_id
    LEFT JOIN domain_inventory.harvest_acceptance_positions p
           ON p.tenant_id = h.tenant_id AND p.harvest_acceptance_id = h.id AND p.position_number = 65
    WHERE h.tenant_id = :t AND h.is_sustainable_biomass IS TRUE
      AND coalesce(h.release_status, '') NOT IN ('storniert', 'cancelled', 'reversed')
      AND (CAST(:jahr AS integer) IS NULL OR EXTRACT(YEAR FROM h.delivery_date) = :jahr)
      AND (CAST(:artikel AS text) IS NULL OR a.article_number = :artikel)
      AND (CAST(:erzeuger AS text) IS NULL OR h.customer_id = :erzeuger OR c.customer_number = :erzeuger)
      AND (CAST(:von AS text) IS NULL OR c.customer_number >= :von)
      AND (CAST(:bis AS text) IS NULL OR c.customer_number <= :bis)
    ORDER BY c.customer_number NULLS LAST, h.delivery_date, h.acceptance_number"""


def _dt(kg: Any) -> Decimal:
    return (Decimal(str(kg or 0)) / Decimal(100)).quantize(DT, ROUND_HALF_UP)


def lieferungen(db: Session, tenant_id: str, *, erntejahr: Optional[int] = None, artikel: Optional[str] = None,
                erzeuger: Optional[str] = None, debitor_von: Optional[str] = None,
                debitor_bis: Optional[str] = None) -> list[dict[str, Any]]:
    """Die nachhaltigen Lieferungen, je Annahme eine Zeile mit Menge in dt."""
    zeilen = db.execute(text(_LIEFERUNGEN), {
        "t": tenant_id, "jahr": erntejahr, "artikel": (artikel or None), "erzeuger": (erzeuger or None),
        "von": (debitor_von or None), "bis": (debitor_bis or None)}).mappings().all()
    return [{**dict(z), "menge_dt": _dt(z["nettogewicht_kg"])} for z in zeilen]


def uebersicht(db: Session, tenant_id: str, *, erntejahr: Optional[int] = None,
               artikel: Optional[str] = None) -> list[dict[str, Any]]:
    """Je Erzeuger, Erntejahr und Artikel: Lieferungen, Menge in dt und Herkuenfte (NUTS-2)."""
    gruppen: dict[tuple, dict[str, Any]] = {}
    for z in lieferungen(db, tenant_id, erntejahr=erntejahr, artikel=artikel):
        schluessel = (z["erzeuger_id"], z["erntejahr"], z["artikel"])
        g = gruppen.setdefault(schluessel, {
            "id": f"{z['erzeuger_id']}|{z['erntejahr']}|{z['artikel']}", "erzeuger_id": z["erzeuger_id"],
            "erzeuger_nr": z["erzeuger_nr"], "erzeuger": z["erzeuger"], "erntejahr": z["erntejahr"],
            "artikel": z["artikel"], "artikel_name": z["artikel_name"], "lieferungen": 0, "menge_dt": Decimal("0.00"),
            "herkuenfte": set()})
        g["lieferungen"] += 1
        g["menge_dt"] += z["menge_dt"]
        if z["nuts2"]:
            g["herkuenfte"].add(z["nuts2"])
    return [{**g, "herkuenfte": ", ".join(sorted(g["herkuenfte"]))} for g in gruppen.values()]


def zertifizierungssystem(db: Session, tenant_id: str) -> Optional[str]:
    """Zertifizierungssystem des Aufkaeufers fuer nachhaltige Biomasse (Mandanteneinstellung ``nawaro``).

    Steht in ``domain_shared.tenants.settings`` als ``{"nawaro": {"zertifizierungssystem": "REDcert-DE"}}``; ohne
    Eintrag None - die Erklaerung nennt dann kein System und weist darauf hin (KS-22, 26.12.2026).
    """
    zeile = db.execute(text("SELECT settings FROM domain_shared.tenants WHERE id = :t"), {"t": tenant_id}).first()
    einstellungen = (zeile[0] if zeile else None) or {}
    wert = ((einstellungen.get("nawaro") or {}) if isinstance(einstellungen, dict) else {}).get("zertifizierungssystem")
    return (str(wert).strip() or None) if wert else None


def ernteerklaerung(db: Session, tenant_id: str, erzeuger: str, erntejahr: int) -> dict[str, Any]:
    """Druckdaten der Ernteerklaerung eines Erzeugers fuer ein Erntejahr. Ohne nachhaltige Lieferung 404."""
    from app.services.futtermittel_etikett import firmenangaben

    posten = lieferungen(db, tenant_id, erntejahr=erntejahr, erzeuger=erzeuger)
    if not posten:
        raise EntityNotFoundError("NaWaRo-Lieferungen des Erzeugers", f"{erzeuger}/{erntejahr}")
    erster = posten[0]
    return {"erzeuger": erster["erzeuger"], "erzeuger_nr": erster["erzeuger_nr"], "erntejahr": erntejahr,
            "aufkaeufer": firmenangaben(db, tenant_id)["name"] or None, "lieferungen": posten,
            "zertifizierungssystem": zertifizierungssystem(db, tenant_id),
            "summe_dt": sum((p["menge_dt"] for p in posten), Decimal("0.00")),
            "herkuenfte": ", ".join(sorted({p["nuts2"] for p in posten if p["nuts2"]}))}


def mitteilungen(db: Session, tenant_id: str, notification_id: str) -> list[dict[str, Any]]:
    """Die Erntemitteilungen eines gespeicherten Druckauftrags - je Erzeuger im Debitorenbereich eine."""
    auftrag = db.execute(text(
        "SELECT id, document_name, harvest_year, article_number, debtor_from, debtor_to, copies "
        "FROM domain_inventory.nawaro_print_notifications WHERE tenant_id = :t AND id = :id"),
        {"t": tenant_id, "id": notification_id}).mappings().first()
    if not auftrag:
        raise EntityNotFoundError("NaWaRo-Druckmitteilung", notification_id)
    if not auftrag["harvest_year"]:
        raise ValidationFailedError("Die Druckmitteilung braucht ein Erntejahr.")
    try:
        jahr = int(str(auftrag["harvest_year"])[:4])
    except ValueError as fehler:
        raise ValidationFailedError(f"Erntejahr '{auftrag['harvest_year']}' ist kein Jahr.") from fehler
    je_erzeuger: dict[str, list[dict[str, Any]]] = {}
    for z in lieferungen(db, tenant_id, erntejahr=jahr, artikel=auftrag["article_number"],
                         debitor_von=auftrag["debtor_from"], debitor_bis=auftrag["debtor_to"]):
        je_erzeuger.setdefault(str(z["erzeuger_id"]), []).append(z)
    return [{"titel": auftrag["document_name"] or "NaWaRo-Erntemitteilung", "erntejahr": jahr,
             "erzeuger": posten[0]["erzeuger"], "erzeuger_nr": posten[0]["erzeuger_nr"], "lieferungen": posten,
             "summe_dt": sum((p["menge_dt"] for p in posten), Decimal("0.00")),
             "kopien": max(int(auftrag["copies"] or 1), 1)} for posten in je_erzeuger.values()]
