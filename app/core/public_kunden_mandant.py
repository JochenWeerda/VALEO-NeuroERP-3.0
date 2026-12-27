"""Mandantengrenze fuer ``public.kunden`` und seine Satelliten.

Seit CR-01 (26.12.2026) traegt ``public.kunden`` den Mandanten selbst, seit ``kunden_satelliten_mandant_20261226``
auch die neun Satelliten (Schluessel ``(kunden_nr, tenant_id)``, Zeilensicherheit). Der folgende Absatz beschreibt den
Stand davor.

Die L3-Kompatibilitaetstabellen (``public.kunden``, ``kunden_lookup``,
``kunden_crm360``, ``kunden_ansprechpartner``, …) tragen keinen Mandanten.
Eigentum laeuft ueber ``business_partner_id`` → ``domain_crm.business_partners.tenant_id``
bzw. parallel ueber ``domain_crm.customers.customer_number``.

Jeder lesende oder schreibende Weg auf diese Tabellen muss eine der beiden
Verknuepfungen mit dem verifizierten Token-Mandanten pruefen — sonst entstehen
Mandantenlecks (M4-CR-P0).
"""

from __future__ import annotations

from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

# Alias ``k`` = public.kunden / kunden_lookup-Zeile.
# CR-01 (26.12.2026): ``public.kunden`` traegt den Mandanten selbst (Migration kunden_mandant_20261226, Zeilensicherheit);
# ``kunden_lookup`` fuehrt ihn mit. Bis dahin lief die Grenze ueber Partner oder Kundennummer - die Kundennummer liess
# eine fremde Zeile durch, wenn der eigene Mandant zufaellig dieselbe Nummer fuehrte (Abnahme LO-03).
KUNDE_GEHOERT_MANDANT = "(k.tenant_id = :tid)"

# Frueher strenger als ``KUNDE_GEHOERT_MANDANT`` (Partner vor Kundennummer); mit eigenem Mandanten sind beide gleich.
KUNDE_GEHOERT_MANDANT_STRENG = KUNDE_GEHOERT_MANDANT


def public_kunde_im_mandanten(
    db: Session, *, kunden_nr: str, tenant_id: str
) -> Optional[dict[str, Any]]:
    """Stammzeile aus ``public.kunden``, nur wenn sie zum Mandanten gehoert."""
    if not tenant_id or not kunden_nr:
        return None
    row = db.execute(
        text(
            f"""
            SELECT k.kunden_nr, k.name1, k.strasse, k.plz, k.ort, k.land, k.tel, k.fax,
                   k.email, k.business_partner_id,
                   COALESCE(k.geloescht, false) AS geloescht, k.merged_into
            FROM public.kunden k
            WHERE k.kunden_nr = :nr AND {KUNDE_GEHOERT_MANDANT}
            LIMIT 1
            """
        ),  # nosec B608  # reviewed-safe: KUNDE_GEHOERT_MANDANT ist Modulkonstante, Werte gebunden
        {"nr": kunden_nr, "tid": tenant_id},
    ).mappings().first()
    return dict(row) if row else None
