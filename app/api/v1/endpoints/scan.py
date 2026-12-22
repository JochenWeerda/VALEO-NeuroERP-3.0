"""Mobile-Scan / Barcode-Dispatch API.

POST /scan/barcode — nimmt einen Barcode-String entgegen, ermittelt den Artikel
(EAN/GTIN oder interne Artikelnummer) und gibt Artikel-Info + aktuellen Lagerbestand zurück.
"""

from __future__ import annotations

from typing import Optional
from uuid import uuid4

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.tenant import get_tenant_id
from app.services.artikel_kennungen import artikel_zu_code
from app.services.inventory_stock_balance import current_stock
from app.auth.bereich_roles import SCHREIBEN, hat_marge_sicht  # Schreibrecht je Bereich (WRITE-ROLES)
from app.auth.deps import get_current_user

router = APIRouter(prefix="/scan", tags=["scan", "mobile"])



class BarcodeScanRequest(BaseModel):
    barcode: str = Field(..., description="Gescannter Code: EAN-8/13, UPC-A, GTIN-14, GS1-128/Datenmatrix, QR-Code als GS1 Digital Link oder Artikelnummer")
    barcode_type: Optional[str] = Field(None, description="Typ: ean13|ean8|code128|qr|intern")
    warehouse_id: Optional[str] = Field(None, description="Kontext-Lager für Bestandsinfo")
    action: Optional[str] = Field(
        "info",
        description="Gewünschte Aktion: info|wareneingang|warenausgang|inventur",
    )


class ArtikelInfo(BaseModel):
    artikel_id: str
    artikel_nummer: str
    name: str
    einheit: Optional[str]
    ean: Optional[str]
    charge: Optional[str]
    lagerbestand: Optional[float]
    warehouse_id: Optional[str]
    letzter_einkaufspreis: Optional[float]
    verkaufspreis: Optional[float]


class BarcodeScanResponse(BaseModel):
    scan_id: str
    barcode: str
    barcode_type: Optional[str]
    action: str
    gefunden: bool
    artikel: Optional[ArtikelInfo]
    hinweis: Optional[str]


@router.post(
    "/barcode",
    response_model=BarcodeScanResponse,
    status_code=200,
    summary="Barcode scannen und Artikel identifizieren", dependencies=SCHREIBEN["LAGER"])
async def scan_barcode(
    payload: BarcodeScanRequest,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
    user: dict = Depends(get_current_user),
) -> BarcodeScanResponse:
    """Barcode-Lookup: sucht Artikel per Kennung (GTIN, Herstellernummer, ...) oder Artikelnummer.

    Rückgabe enthält Artikel-Stammdaten + aktuellen Bestand im angegebenen Lager.
    Falls der Artikel nicht gefunden wird, wird `gefunden=False` zurückgegeben
    (kein 404) — das ermöglicht Fremdware-Erkennung im Frontend.

    Der Mandant kommt aus dem Kontext; bis 07.10.2026 aus einem Query-Parameter,
    sonst aus dem Standardmandanten — der Scanner fand fremde Artikel samt Bestand.
    """
    t_id = tenant_id
    scan_id = str(uuid4())
    barcode = payload.barcode.strip()

    # Ein Code, eine Suche: aktive Artikelkennung (GTIN zuerst, auch je Verpackung), sonst die Artikelnummer
    # (app/services/artikel_kennungen.py). Bis 15.12.2026 vier Artikelspalten mit stillem Rueckfall bei Fehlern.
    treffer = artikel_zu_code(db, t_id, barcode)
    artikel_row = None
    if treffer is not None:
        artikel_row = db.execute(
            text(
                "SELECT a.id, a.article_number, a.name, a.unit, a.purchase_price, a.sales_price, "
                "(SELECT k.code FROM domain_inventory.artikel_kennungen k WHERE k.tenant_id = a.tenant_id "
                "AND k.artikel_id = a.id AND k.hauptkennung) AS haupt_gtin "
                "FROM domain_inventory.articles a WHERE a.tenant_id = :tenant_id AND a.id = :id AND a.is_active"
            ),
            {"tenant_id": t_id, "id": treffer["artikel_id"]},
        ).mappings().first()

    if not artikel_row:
        return BarcodeScanResponse(
            scan_id=scan_id,
            barcode=barcode,
            barcode_type=payload.barcode_type,
            action=payload.action or "info",
            gefunden=False,
            artikel=None,
            hinweis=(
                f"Artikel mit Barcode '{barcode}' nicht im Stamm gefunden. "
                "Bitte prüfen ob Fremdware oder neuer Artikel angelegt werden soll."
            ),
        )

    # Bestand im angegebenen Lager (vereinfacht: alle gebuchten Mengen)
    lagerbestand: Optional[float] = None
    if payload.warehouse_id:
        # DOM-INV-005: derselbe Saldo wie in GET /lager/bestaende. Vorher hat
        # der ELSE-Zweig hier jeden nicht aufgezaehlten Typ positiv gezaehlt.
        lagerbestand = current_stock(
            db,
            tenant_id=t_id,
            article_id=artikel_row["id"],
            warehouse_id=payload.warehouse_id,
        )

    hinweis = None
    if lagerbestand is not None and lagerbestand <= 0 and payload.action in ("warenausgang",):
        hinweis = f"Achtung: Kein Bestand für Artikel {artikel_row['article_number']} in diesem Lager."

    return BarcodeScanResponse(
        scan_id=scan_id,
        barcode=barcode,
        barcode_type=payload.barcode_type,
        action=payload.action or "info",
        gefunden=True,
        artikel=ArtikelInfo(
            artikel_id=artikel_row["id"],
            artikel_nummer=artikel_row["article_number"],
            name=artikel_row["name"],
            einheit=artikel_row["unit"],
            ean=barcode if treffer and treffer["typ"] == "gtin" else artikel_row["haupt_gtin"],
            charge=None,
            lagerbestand=float(lagerbestand) if lagerbestand is not None else None,
            warehouse_id=payload.warehouse_id,
            # EK nur mit Sicht auf Einkaufspreis und Marge (Spec preisbezug-saatguteinheiten)
            letzter_einkaufspreis=(float(artikel_row["purchase_price"])
                                   if artikel_row["purchase_price"] and hat_marge_sicht(user) else None),
            verkaufspreis=float(artikel_row["sales_price"]) if artikel_row["sales_price"] else None,
        ),
        hinweis=hinweis,
    )
