"""Tenant-bound partner references for registered document creation screens."""
from sqlalchemy import text
from app.core.belegvertrag import BELEGARTEN
from app.core.exceptions import ValidationFailedError


def _partner_sql(kind):
    if BELEGARTEN[kind].partnerrolle == 'lieferant':
        return "SELECT id::text AS value, lieferantennummer AS number, firmenname AS name FROM domain_einkauf.lieferanten WHERE tenant_id=:tenant"
    return "SELECT id::text AS value, customer_number AS number, company_name AS name FROM domain_crm.customers WHERE tenant_id=:tenant"


# Partnerquellen der Belegsuche: (Tabelle, Kennung, Nummer, Name, Verknuepfung zum Geschaeftspartner, Aktiv-Bedingung).
# Alles Code-Bezeichner, keine Eingabe.
_QUELLE = {
    "lieferant": ("domain_einkauf.lieferanten", "id", "lieferantennummer", "firmenname", "partner_id",
                  "coalesce(p.aktiv, TRUE)"),
    "kunde": ("domain_crm.customers", "id", "customer_number", "company_name", "business_partner_id",
              "p.deleted_at IS NULL"),
}


def search_partners(db, tenant_id, kind, query, limit):
    """Partnerauswahl im Beleg - nach **Suchbegriff** (Geschaeftspartner), Nummer oder Name; schnell vor vollstaendig.

    Indizierte Teilabfragen statt eines Scans (Nutzervorgabe 02.12.2026: Geschwindigkeit zuerst):
    Suchschluessel-Praefix am Geschaeftspartner, Nummern-Praefix, Namensteil per Trigramm (ab 3 Zeichen; deckt Partner
    ohne Geschaeftspartner ab) - und wie in L3 (Vorgabe 14.12.2026) PLZ-Praefix (2-5 Ziffern), Ort-Praefix (ab 3
    Zeichen) und Vertreter (Nummer, Kuerzel oder Namensanfang ab 3 Zeichen; dessen Kunden). Rangfolge: Suchbegriff vor
    Nummer vor Name vor PLZ vor Ort vor Vertreter. Ohne Eingabe: die ersten nach Suchbegriff.
    """
    from app.core.suchbegriff import suchmuster

    tabelle, kennung, nummer, name, verknuepfung, aktiv = _QUELLE[BELEGARTEN[kind].partnerrolle == "lieferant"
                                                                  and "lieferant" or "kunde"]
    eingabe = (query or "").strip()
    muster = suchmuster(eingabe)
    teile = [f"""(SELECT p.{kennung} AS value, 1 AS rang, bp.suchschluessel AS ordnung
                  FROM domain_crm.business_partners bp
                  JOIN {tabelle} p ON p.{verknuepfung} = bp.partner_id AND p.tenant_id = bp.tenant_id
                  WHERE bp.tenant_id = :tenant AND {aktiv}
                  {"AND bp.suchschluessel LIKE :muster" if muster else ""}
                  ORDER BY bp.suchschluessel LIMIT :limit)"""]
    if eingabe:
        teile.append(f"""(SELECT p.{kennung}, 2, p.{nummer} FROM {tabelle} p
                          WHERE p.tenant_id = :tenant AND {aktiv} AND p.{nummer} LIKE :nummer
                          ORDER BY p.{nummer} LIMIT :limit)""")
        if len(eingabe) >= 3:
            teile.append(f"""(SELECT p.{kennung}, 3, lower(p.{name}) FROM {tabelle} p
                              WHERE p.tenant_id = :tenant AND {aktiv} AND p.{name} ILIKE :namensteil
                              LIMIT :limit)""")
        ueber_partner = (f"FROM domain_crm.business_partners bp JOIN {tabelle} p ON p.{verknuepfung} = bp.partner_id "
                         f"AND p.tenant_id = bp.tenant_id WHERE bp.tenant_id = :tenant AND {aktiv}")
        if eingabe.isdigit() and 2 <= len(eingabe) <= 5:
            teile.append(f"""(SELECT p.{kennung}, 4, bp.postal_code {ueber_partner}
                              AND bp.postal_code LIKE :praefix ORDER BY bp.postal_code LIMIT :limit)""")
        if len(eingabe) >= 3 and not eingabe.isdigit():
            teile.append(f"""(SELECT p.{kennung}, 5, lower(bp.city) {ueber_partner}
                              AND lower(bp.city) LIKE :ort ORDER BY lower(bp.city) LIMIT :limit)""")
        teile.append(f"""(SELECT p.{kennung}, 6, bp.suchschluessel {ueber_partner}
                          AND bp.vertreter_nr IN (SELECT v.vertreter_nr FROM domain_shared.crm_vertreter v
                              WHERE v.tenant_id = :tenant AND COALESCE(v.aktiv, TRUE)
                                AND (v.vertreter_nr = :eingabe OR lower(v.kuerzel) = lower(:eingabe)
                                     OR (length(:eingabe) >= 3 AND lower(v.name) LIKE :ort)))
                          ORDER BY bp.suchschluessel LIMIT :limit)""")
    sql = (  # nosec B608 - Bezeichner aus _QUELLE, Werte gebunden
        "WITH treffer AS (" + " UNION ALL ".join(teile) + "), "
        "beste AS (SELECT DISTINCT ON (value) value, rang, ordnung FROM treffer ORDER BY value, rang) "
        f"SELECT b.value::text AS value, b.rang, p.{nummer} AS number, p.{name} AS name, bp.matchcode AS suchbegriff, "
        "bp.postal_code AS plz, bp.city AS ort, v.name AS vertreter "
        f"FROM beste b JOIN {tabelle} p ON p.{kennung} = b.value AND p.tenant_id = :tenant "
        f"LEFT JOIN domain_crm.business_partners bp ON bp.partner_id = p.{verknuepfung} AND bp.tenant_id = p.tenant_id "
        "LEFT JOIN domain_shared.crm_vertreter v ON v.tenant_id = bp.tenant_id AND v.vertreter_nr = bp.vertreter_nr "
        "ORDER BY b.rang, b.ordnung NULLS LAST LIMIT :limit"
    )
    werte = {"tenant": tenant_id, "limit": limit, "muster": muster, "nummer": f"{eingabe}%",
             "namensteil": f"%{eingabe}%", "praefix": f"{eingabe}%", "ort": f"{eingabe.lower()}%", "eingabe": eingabe}
    zeilen = db.execute(text(sql), werte).mappings()
    return [{"value": z["value"], "suchbegriff": z["suchbegriff"], "nummer": z["number"], "name": z["name"],
             "plz": z["plz"], "ort": z["ort"], "vertreter": z["vertreter"],
             # PLZ/Ort immer (gleichnamige Hoefe unterscheiden), der Vertreter nur, wenn er der Treffer war.
             "label": " · ".join(str(t) for t in (
                 z["suchbegriff"], z["number"], z["name"], " ".join(x for x in (z["plz"], z["ort"]) if x),
                 f"Vertreter {z['vertreter']}" if z["rang"] == 6 and z["vertreter"] else None) if t)}
            for z in zeilen]


def validate_partner(db, tenant_id, payload):
    kind = payload.doc_type
    if kind not in BELEGARTEN:
        raise ValidationFailedError('Unbekannte Belegvariante.')
    supplier = BELEGARTEN[kind].partnerrolle == 'lieferant'
    selected = payload.supplier_id if supplier else payload.customer_id
    opposite = payload.customer_id if supplier else payload.supplier_id
    if not selected or opposite:
        raise ValidationFailedError('Genau ein Partner der passenden Belegrolle ist erforderlich.')
    sql = "SELECT value FROM (" + _partner_sql(kind) + ") AS partners WHERE value=:selected FOR SHARE"  # nosec B608
    row = db.execute(text(sql), {'tenant': tenant_id, 'selected': selected}).first()
    if row is None:
        raise ValidationFailedError('Partner ist fuer diesen Mandanten und Belegfall nicht verfuegbar.')
