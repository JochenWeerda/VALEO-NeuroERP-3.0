"""Mobile-Scan / Barcode-Dispatch API.

POST /scan/barcode — nimmt einen Barcode-String entgegen, ermittelt den Artikel
(EAN/GTIN oder interne Artikelnummer) und gibt Artikel-Info + aktuellen Lagerbestand zurück.
"""

from __future__ import annotations

from typing import Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.tenant import get_tenant_id
from app.services.inventory_stock_balance import current_stock
from app.auth.bereich_roles import SCHREIBEN, hat_marge_sicht  # Schreibrecht je Bereich (WRITE-ROLES)
from app.auth.deps import get_current_user

router = APIRouter(prefix="/scan", tags=["scan", "mobile"])



class BarcodeScanRequest(BaseModel):
    barcode: str = Field(..., description="Barcode-String (EAN-13, EAN-8, Code128, interne Nr.)")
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
    """Barcode-Lookup: sucht Artikel per EAN, Artikelnummer oder internem Code.

    Rückgabe enthält Artikel-Stammdaten + aktuellen Bestand im angegebenen Lager.
    Falls der Artikel nicht gefunden wird, wird `gefunden=False` zurückgegeben
    (kein 404) — das ermöglicht Fremdware-Erkennung im Frontend.

    Der Mandant kommt aus dem Kontext; bis 07.10.2026 aus einem Query-Parameter,
    sonst aus dem Standardmandanten — der Scanner fand fremde Artikel samt Bestand.
    """
    t_id = tenant_id
    scan_id = str(uuid4())
    barcode = payload.barcode.strip()

    # Suche nach EAN, Artikelnummer oder Name
    try:
        artikel_row = db.execute(
            text("""
                SELECT
                    id,
                    article_number,
                    name,
                    unit,
                    ean_code,
                    barcode,
                    purchase_price,
                    sales_price
                FROM domain_inventory.articles
                WHERE tenant_id = :tenant_id
                  AND is_active = TRUE
                  AND (
                      ean_code = :barcode
                      OR alt_ean_code = :barcode
                      OR article_number = :barcode
                      OR barcode = :barcode
                  )
                LIMIT 1
            """),
            {"tenant_id": t_id, "barcode": barcode},
        ).mappings().first()
    except Exception:  # noqa: BLE001 — Spalte oder Schema fehlt im Dev-System
        db.rollback()
        # Fallback ohne optionale Spalten
        try:
            artikel_row = db.execute(
                text("""
                    SELECT id, article_number, name, unit, ean_code,
                           NULL AS barcode, NULL AS purchase_price, NULL AS sales_price
                    FROM domain_inventory.articles
                    WHERE tenant_id = :tenant_id
                      AND (ean_code = :barcode OR article_number = :barcode)
                    LIMIT 1
                """),
                {"tenant_id": t_id, "barcode": barcode},
            ).mappings().first()
        except Exception:  # noqa: BLE001
            db.rollback()
            artikel_row = None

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
            ean=artikel_row["ean_code"],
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
