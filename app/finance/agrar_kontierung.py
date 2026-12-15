"""Mandantengebundene, datierte Kontenfindung vor der Übergabe an das Hauptbuch."""
from datetime import date

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, ValidationFailedError
from app.finance.agrar_rollenkatalog import pruefe_kontierung
from app.services.funktionale_gruppen import KONTENFINDUNG, KONTENFINDUNGSGRUPPE_VON_A, gruppe_pruefen, kontenfindungsgruppe


class AgrarRegel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    katalogversion: int = 1
    #: Schluessel der Kontenfindungsgruppe (app/services/funktionale_gruppen.py), nicht der Freitext am Artikel.
    artikelgruppe: str = Field(min_length=1, max_length=80)
    belegart: str = Field(min_length=1, max_length=80)
    rolle: str = Field(min_length=1, max_length=40)
    sparte: str = Field(min_length=1, max_length=40)
    konto_id: str = Field(min_length=1, max_length=36)
    gueltig_von: date
    gueltig_bis: date
    freigabegrund: str = Field(min_length=5, max_length=500)


def freigeben(db: Session, tenant_id: str, regel: AgrarRegel, akteur: str) -> str:
    pruefe_kontierung(regel.katalogversion, regel.sparte, regel.rolle)
    gruppe_pruefen(db, tenant_id, KONTENFINDUNG, regel.artikelgruppe)
    if regel.gueltig_bis < regel.gueltig_von:
        raise ValidationFailedError("Ungültiger Gültigkeitszeitraum.")
    try:
        with db.begin_nested():
            regel_id = db.execute(text("""
                INSERT INTO domain_erp.kontierungsregeln_agrar
                    (tenant_id, katalogversion, artikelgruppe, belegart, rolle, sparte, konto_id,
                     gueltig_von, gueltig_bis, freigabegrund, freigegeben_von)
                SELECT :t, :katalogversion, :artikelgruppe, :belegart, :rolle, :sparte, id,
                       :gueltig_von, :gueltig_bis, :freigabegrund, :wer
                FROM domain_erp.chart_of_accounts
                WHERE id = :konto_id AND tenant_id = :t AND is_active AND NOT posting_blocked AND deleted_at IS NULL
                RETURNING id
            """), {**regel.model_dump(), "t": tenant_id, "wer": akteur}).scalar_one_or_none()
    except IntegrityError as exc:
        if getattr(getattr(exc.orig, "diag", None), "constraint_name", None) == "agrar_regel_eindeutig":
            raise ConflictError("Für diesen Zeitraum besteht bereits eine freigegebene Kontierung.") from exc
        raise
    if regel_id is None:
        raise ValidationFailedError("Kein bebuchbares Mandantenkonto gefunden.")
    return regel_id


def aufloesen(db: Session, tenant_id: str, artikelgruppe: str, belegart: str, rolle: str, am: date) -> dict:
    treffer = db.execute(text("""
        SELECT r.id AS regel_id, r.katalogversion, r.sparte, r.rolle, r.konto_id, k.account_number AS konto
        FROM domain_erp.kontierungsregeln_agrar r
        JOIN domain_erp.chart_of_accounts k ON (k.id, k.tenant_id) = (r.konto_id, r.tenant_id)
        WHERE r.tenant_id = :t AND r.artikelgruppe = :gruppe AND r.belegart = :beleg AND r.rolle = :rolle
          AND :am BETWEEN r.gueltig_von AND r.gueltig_bis AND k.is_active AND NOT k.posting_blocked
          AND k.deleted_at IS NULL LIMIT 2
    """), {"t": tenant_id, "gruppe": artikelgruppe, "beleg": belegart, "rolle": rolle, "am": am}).mappings().all()
    if len(treffer) != 1:
        raise ValidationFailedError("Automatische AGRAR-Kontierung braucht genau ein freigegebenes Mandantenkonto.")
    regel = dict(treffer[0])
    pruefe_kontierung(regel["katalogversion"], regel["sparte"], regel["rolle"])
    return regel


def profil_aktiv(db: Session, tenant_id: str, belegart: str, am: date) -> bool:
    return bool(db.execute(text("""
        SELECT 1 FROM domain_erp.kontierungsregeln_agrar
        WHERE tenant_id = :t AND belegart = :beleg AND gueltig_von <= :am LIMIT 1
    """), {"t": tenant_id, "beleg": belegart, "am": am}).scalar())


def lagerabgang(db: Session, tenant_id: str, artikel_id: str, am: date) -> tuple[dict, dict] | None:
    if not profil_aktiv(db, tenant_id, "lagerabgang", am):
        return None
    gruppe = kontenfindungsgruppe(db, tenant_id, artikel_id)
    aufwand = aufloesen(db, tenant_id, gruppe, "lagerabgang", "wareneinsatz", am)
    bestand = aufloesen(db, tenant_id, gruppe, "lagerabgang", "bestand", am)
    if aufwand["sparte"] != bestand["sparte"]:
        raise ValidationFailedError("Bestand und Wareneinsatz müssen zur selben AGRAR-Sparte gehören.")
    return aufwand, bestand


def belegzeilen(db: Session, tenant_id: str, beleg_id: str, am: date, belegart: str) -> list[dict] | None:
    """Kontiert einen DocFlow-Beleg positionsweise, sobald der Mandant diese Belegart eingerichtet hat."""
    basis = {"sales_credit_memo": "sales_invoice", "purchase_credit_memo": "purchase_invoice"}.get(belegart, belegart)
    if not profil_aktiv(db, tenant_id, belegart, am) and (basis == belegart or not profil_aktiv(db, tenant_id, basis, am)):
        return None
    positionen = db.execute(text(f"""
        SELECT i.line_number, i.line_total_net, i.tax_code,
               (SELECT {KONTENFINDUNGSGRUPPE_VON_A} FROM domain_inventory.articles a
                WHERE a.tenant_id = i.tenant_id AND a.article_number = i.article_number) AS gruppe
        FROM domain_docflow.document_items i
        JOIN domain_docflow.document_headers h ON (h.tenant_id, h.id) = (i.tenant_id, i.header_id)
        WHERE i.tenant_id = :t AND i.header_id = :beleg AND h.doc_type = :art ORDER BY i.line_number
    """), {"t": tenant_id, "beleg": beleg_id, "art": belegart}).mappings().all()  # nosec B608 - feste Teilabfrage
    if not positionen:
        raise ValidationFailedError("AGRAR-Kontierung benötigt Belegpositionen.")
    zeilen = []
    verkaufsrolle = {"sales_invoice": "umsatz", "sales_credit_memo": "erloesschmaelerung"}.get(belegart)
    im_haben = belegart in ("sales_invoice", "purchase_credit_memo")
    for pos in positionen:
        if pos["line_total_net"] == 0:
            continue
        rolle = verkaufsrolle or _einkaufsrolle(db, tenant_id, pos["gruppe"], belegart, am)
        regel = aufloesen(db, tenant_id, pos["gruppe"], belegart, rolle, am)
        betrag = pos["line_total_net"] if im_haben else -pos["line_total_net"]
        zeilen.append({"account_id": regel["konto_id"], "agrar_regel_id": regel["regel_id"],
                       "debit_amount": max(-betrag, 0), "credit_amount": max(betrag, 0),
                       "tax_code": pos["tax_code"], "_position": pos["line_number"],
                       "description": f"{rolle} Position {pos['line_number']}"})
    return zeilen


def _einkaufsrolle(db: Session, tenant_id: str, gruppe: str, belegart: str, am: date) -> str:
    rollen = db.execute(text("""
        SELECT rolle FROM domain_erp.kontierungsregeln_agrar
        WHERE tenant_id = :t AND artikelgruppe = :g AND belegart = :beleg
          AND rolle IN ('wareneinsatz', 'bestand', 'direkte_kosten')
          AND :am BETWEEN gueltig_von AND gueltig_bis LIMIT 2
    """), {"t": tenant_id, "g": gruppe, "beleg": belegart, "am": am}).scalars().all()
    if len(rollen) != 1:
        raise ValidationFailedError("Einkaufsposition braucht eine eindeutige Kontierungsrolle.")
    return rollen[0]
