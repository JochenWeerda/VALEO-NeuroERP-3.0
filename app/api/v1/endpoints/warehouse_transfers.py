"""
Warehouse transfer & stock correction endpoints (l3c-lager)
Covers Lager-zu-Lager, Bestandskorrektur, Lagerhallen, Lagerfaecher, Niederlassung.
"""

from decimal import Decimal
from typing import Optional

from fastapi import Response, APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from ....core.database import get_db
from ....core.tenant import get_tenant_id
from ....infrastructure.models import (
    Article,
    BinLocation,
    StockCorrection,
    StockCorrectionLine,
    Warehouse,
    WarehouseTransfer,
    WarehouseTransferLine,
)
from ..schemas.base import BaseSchema, PaginatedResponse
from app.auth.bereich_roles import SCHREIBEN  # Schreibrecht je Bereich (WRITE-ROLES)

from app.core.akteur import gepruefter_akteur_aus_request
from app.core.business_time import business_today
from app.services.inventory_movement_direction import direction_sql
from app.services.inventory_stock_balance import current_stock

router = APIRouter()


def _get_transfer_or_404(db: Session, transfer_id: str, tenant_id: str, *, lock: bool = False) -> WarehouseTransfer:
    query = db.query(WarehouseTransfer).filter(
        WarehouseTransfer.id == transfer_id, WarehouseTransfer.tenant_id == tenant_id,
    )
    obj = (query.with_for_update() if lock else query).first()
    if not obj:
        raise HTTPException(404, "Transfer not found")
    return obj


def _get_draft_transfer(db: Session, transfer_id: str, tenant_id: str) -> WarehouseTransfer:
    transfer = _get_transfer_or_404(db, transfer_id, tenant_id, lock=True)
    if transfer.status != "draft":
        raise HTTPException(409, "Nur Entwürfe können geändert werden.")
    return transfer


def _get_transfer_line_or_404(
    db: Session,
    transfer_id: str,
    line_id: str,
    tenant_id: str,
) -> WarehouseTransferLine:
    line = (
        db.query(WarehouseTransferLine)
        .filter(
            WarehouseTransferLine.id == line_id,
            WarehouseTransferLine.transfer_id == transfer_id,
            WarehouseTransferLine.tenant_id == tenant_id,
        )
        .first()
    )
    if not line:
        raise HTTPException(404, "Transfer line not found")
    return line


def _get_correction_or_404(db: Session, corr_id: str, tenant_id: str) -> StockCorrection:
    obj = (
        db.query(StockCorrection)
        .filter(
            StockCorrection.id == corr_id,
            StockCorrection.tenant_id == tenant_id,
        )
        .first()
    )
    if not obj:
        raise HTTPException(404, "Correction not found")
    return obj


def _get_correction_line_or_404(
    db: Session,
    corr_id: str,
    line_id: str,
    tenant_id: str,
) -> StockCorrectionLine:
    line = (
        db.query(StockCorrectionLine)
        .filter(
            StockCorrectionLine.id == line_id,
            StockCorrectionLine.correction_id == corr_id,
            StockCorrectionLine.tenant_id == tenant_id,
        )
        .first()
    )
    if not line:
        raise HTTPException(404, "Correction line not found")
    return line


class TransferOut(BaseSchema):
    id: str
    transfer_number: str
    from_warehouse_id: str
    to_warehouse_id: str
    status: str = "draft"
    notes: Optional[str] = None
    # LG-05 Browserabnahme 26.12.2026: die Maske zeigte die Lager-UUIDs; Namen fuer Liste und Detail.
    from_warehouse_name: Optional[str] = None
    to_warehouse_name: Optional[str] = None


class TransferPostOut(TransferOut):
    success: bool = True
    transfer_id: str
    movements_created: int
    replayed: bool = False


class TransferLineOut(BaseSchema):
    id: str
    transfer_id: str
    article_id: str
    quantity: float
    batch_number: Optional[str] = None
    article_number: Optional[str] = None
    article_name: Optional[str] = None


class TransferHeadIn(BaseModel):
    transfer_number: str
    from_warehouse_id: str
    to_warehouse_id: str
    notes: Optional[str] = None


class TransferLineCreate(BaseModel):
    article_id: str
    quantity: Decimal = Field(gt=0, max_digits=12, decimal_places=3)
    batch_number: Optional[str] = None


class TransferCreate(TransferHeadIn):
    lines: list[TransferLineCreate] = Field(default_factory=list, max_length=100)


class CorrectionOut(BaseSchema):
    id: str
    correction_number: str
    warehouse_id: str
    reason: Optional[str] = None
    status: str = "draft"


class CorrectionLineOut(BaseSchema):
    id: str
    correction_id: str
    article_id: str
    old_quantity: float
    new_quantity: float
    difference: float


class CorrectionCreate(BaseModel):
    correction_number: str
    warehouse_id: str
    reason: Optional[str] = None


class CorrectionLineCreate(BaseModel):
    article_id: str
    old_quantity: float
    new_quantity: float


class BinLocationOut(BaseSchema):
    id: str
    code: str
    warehouse_id: str
    zone: Optional[str] = None
    rack: Optional[str] = None
    shelf: Optional[str] = None


@router.get("/", response_model=PaginatedResponse[TransferOut], summary="Transfers auflisten")
async def list_transfers(
    tenant_id: str = Depends(get_tenant_id),
    skip: int = Query(0, ge=0),
    limit: int = Query(25, ge=1, le=200),
    db: Session = Depends(get_db),
):
    q = db.query(WarehouseTransfer).filter(WarehouseTransfer.tenant_id == tenant_id)
    total = q.count()
    items = q.offset(skip).limit(limit).all()
    page = (skip // limit) + 1
    pages = max((total + limit - 1) // limit, 1)
    lager_ids = {i.from_warehouse_id for i in items} | {i.to_warehouse_id for i in items}
    namen = dict(db.query(Warehouse.id, Warehouse.name).filter(
        Warehouse.tenant_id == tenant_id, Warehouse.id.in_(lager_ids)).limit(len(lager_ids)).all()) if lager_ids else {}
    return PaginatedResponse[TransferOut](
        items=[TransferOut.model_validate(i).model_copy(update={
            "from_warehouse_name": namen.get(i.from_warehouse_id), "to_warehouse_name": namen.get(i.to_warehouse_id),
        }) for i in items],
        total=total,
        page=page,
        size=limit,
        pages=pages,
        has_next=(skip + limit) < total,
        has_prev=skip > 0,
    )


@router.get("/{transfer_id}/lines", response_model=list[TransferLineOut], summary="Transfer lines abrufen")
async def get_transfer_lines(
    transfer_id: str,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    _get_transfer_or_404(db, transfer_id, tenant_id)
    lines = db.query(WarehouseTransferLine).filter(
        WarehouseTransferLine.transfer_id == transfer_id,
        WarehouseTransferLine.tenant_id == tenant_id,
    ).all()
    artikel_ids = {line.article_id for line in lines}
    artikel = {a.id: a for a in db.query(Article).filter(
        Article.tenant_id == tenant_id, Article.id.in_(artikel_ids)).limit(len(artikel_ids)).all()} if lines else {}
    return [TransferLineOut.model_validate(line_item).model_copy(update={
        "article_number": getattr(artikel.get(line_item.article_id), "article_number", None),
        "article_name": getattr(artikel.get(line_item.article_id), "name", None),
    }) for line_item in lines]


@router.post("/", response_model=TransferOut, status_code=201, summary="Transfer anlegen", dependencies=SCHREIBEN["LAGER"])
async def create_transfer(
    payload: TransferCreate,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    from app.core.uuid7 import uuid7

    _check_transfer_warehouses(db, tenant_id, payload.from_warehouse_id, payload.to_warehouse_id)
    for article in sorted({line.article_id for line in payload.lines}):
        _transfer_article_unit(db, tenant_id, article)
    obj = WarehouseTransfer(
        id=uuid7(),
        transfer_number=payload.transfer_number,
        from_warehouse_id=payload.from_warehouse_id,
        to_warehouse_id=payload.to_warehouse_id,
        notes=payload.notes,
        tenant_id=tenant_id,
    )
    db.add(obj)
    db.flush()
    db.add_all([
        WarehouseTransferLine(id=uuid7(), transfer_id=obj.id, tenant_id=tenant_id, **line.model_dump())
        for line in payload.lines
    ])
    db.commit()
    db.refresh(obj)
    return TransferOut.model_validate(obj)


@router.put("/{transfer_id}", response_model=TransferOut, summary="Transfer aktualisieren", dependencies=SCHREIBEN["LAGER"])
async def update_transfer(
    transfer_id: str,
    payload: TransferHeadIn,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    obj = _get_draft_transfer(db, transfer_id, tenant_id)
    _check_transfer_warehouses(db, tenant_id, payload.from_warehouse_id, payload.to_warehouse_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(obj, field, value)
    db.commit()
    db.refresh(obj)
    return TransferOut.model_validate(obj)


def _check_transfer_warehouses(db: Session, tenant_id: str, source: str, target: str) -> None:
    if source == target:
        raise HTTPException(422, "Quell- und Ziellager müssen verschieden sein.")
    for warehouse in sorted((source, target)):
        if not db.execute(text("SELECT id FROM domain_inventory.warehouses WHERE id = :id "
                               "AND tenant_id = :tenant AND deleted_at IS NULL AND is_active IS TRUE FOR SHARE"),
                          {"id": warehouse, "tenant": tenant_id}).scalar_one_or_none():
            raise HTTPException(404, "Lager nicht gefunden.")


def _transfer_article_unit(db: Session, tenant_id: str, article_id: str, *, booking: bool = False) -> str:
    unit = db.query(Article.unit).filter(
        Article.id == article_id, Article.tenant_id == tenant_id,
        Article.deleted_at.is_(None), Article.is_active.is_(True),
    ).with_for_update(read=not booking).scalar()
    if not unit:
        raise HTTPException(404, "Aktiver Artikel mit Lagereinheit nicht gefunden.")
    return unit


@router.post("/{transfer_id}/post", response_model=TransferPostOut, summary="Transfer buchen", dependencies=SCHREIBEN["LAGER"])
async def post_transfer(
    transfer_id: str,
    request: Request,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    from app.core.uuid7 import uuid7

    transfer = _get_transfer_or_404(db, transfer_id, tenant_id, lock=True)
    actor = gepruefter_akteur_aus_request(request)
    if transfer.status == "posted":
        return TransferPostOut(**TransferOut.model_validate(transfer).model_dump(), transfer_id=transfer_id,
                               movements_created=0, replayed=True)
    if transfer.status != "draft":
        raise HTTPException(409, "Nur Entwürfe können gebucht werden.")
    source, target = transfer.from_warehouse_id, transfer.to_warehouse_id
    _check_transfer_warehouses(db, tenant_id, source, target)
    from app.services.bestandssperre import sperre_lager

    # Vor der Bestandspruefung beide Lager sperren (sortiert): zwei Umlagerungen oder ein Lieferschein aus demselben
    # Quelllager lasen sonst denselben Saldo und buchten ihn gemeinsam negativ (LG-05).
    sperre_lager(db, tenant_id, [source, target])

    lines = db.query(WarehouseTransferLine).filter(
        WarehouseTransferLine.transfer_id == transfer_id,
        WarehouseTransferLine.tenant_id == tenant_id,
    ).order_by(WarehouseTransferLine.id).all()
    if not lines:
        raise HTTPException(400, "Transfer hat keine Positionen")
    units = {
        article: _transfer_article_unit(db, tenant_id, article, booking=True)
        for article in sorted({line.article_id for line in lines})
    }

    available = text(f"""
        SELECT COALESCE(SUM({direction_sql()}), 0)
        FROM domain_inventory.inventory_stock_movements
        WHERE tenant_id = :tenant AND warehouse_id = :source AND article_id = :article
          AND COALESCE(ownership_type, 'owned') = 'owned'
          AND NULLIF(charge, '') IS NOT DISTINCT FROM :charge
    """)  # nosec B608 - festes Richtungsfragment, Werte sind Bind-Parameter
    # Auch der Eigenbestand des Artikels im Quelllager insgesamt: ein Abgang ohne Charge (Lieferschein,
    # Buchungsdienst) senkt ihn, ohne den Saldo der Charge zu beruehren (LG-05, 27.12.2026).
    available_total = text(f"""
        SELECT COALESCE(SUM({direction_sql()}), 0)
        FROM domain_inventory.inventory_stock_movements
        WHERE tenant_id = :tenant AND warehouse_id = :source AND article_id = :article
          AND COALESCE(ownership_type, 'owned') = 'owned'
    """)  # nosec B608 - festes Richtungsfragment, Werte sind Bind-Parameter
    insert = text("""
        INSERT INTO domain_inventory.inventory_stock_movements
            (id, tenant_id, article_id, warehouse_id, movement_type, quantity, unit, charge,
             reference_number, source_document_type, source_document_id, movement_date,
             previous_stock, new_stock, booking_user, auto_created, ownership_type, storage_fee_relevant)
        VALUES (:id, :tenant, :article, :warehouse, :direction, :quantity, :unit, :charge,
                :reference, 'warehouse_transfer', :transfer, :date,
                :previous, :new, :actor, true, 'owned', false)
    """)
    date = business_today()
    for line in lines:
        charge = line.batch_number or None
        quantity = Decimal(str(line.quantity))
        scope = {"tenant": tenant_id, "source": source, "article": line.article_id, "charge": charge}
        if (quantity <= 0 or quantity > db.execute(available, scope).scalar_one()
                or quantity > db.execute(available_total, scope).scalar_one()):
            raise HTTPException(409, "Ungültige Menge oder unzureichender Eigenbestand im Quelllager.")
        for warehouse, direction, delta in [(source, "out", -quantity), (target, "in", quantity)]:
            previous = Decimal(str(current_stock(db, tenant_id=tenant_id, article_id=line.article_id,
                                                 warehouse_id=warehouse)))
            db.execute(insert, {"id": uuid7(), **scope, "warehouse": warehouse, "direction": direction,
                                "quantity": quantity, "unit": units[line.article_id],
                                "reference": transfer.transfer_number, "transfer": transfer_id,
                                "date": date, "previous": previous, "new": previous + delta,
                                "actor": actor})

    transfer.status = "posted"
    result = TransferPostOut(**TransferOut.model_validate(transfer).model_dump(), transfer_id=transfer_id,
                             movements_created=2 * len(lines))
    db.commit()
    return result


@router.delete("/{transfer_id}", status_code=204, response_class=Response, response_model=None, summary="Transfer löschen", dependencies=SCHREIBEN["LAGER"])
async def delete_transfer(
    transfer_id: str,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    obj = _get_draft_transfer(db, transfer_id, tenant_id)
    db.delete(obj)
    db.commit()


@router.post("/{transfer_id}/lines", response_model=TransferLineOut, status_code=201, summary="Transfer line anlegen", dependencies=SCHREIBEN["LAGER"])
async def create_transfer_line(
    transfer_id: str,
    payload: TransferLineCreate,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    from app.core.uuid7 import uuid7

    _get_draft_transfer(db, transfer_id, tenant_id)
    _transfer_article_unit(db, tenant_id, payload.article_id)
    line = WarehouseTransferLine(
        id=uuid7(),
        transfer_id=transfer_id,
        article_id=payload.article_id,
        quantity=payload.quantity,
        batch_number=payload.batch_number,
        tenant_id=tenant_id,
    )
    db.add(line)
    db.commit()
    db.refresh(line)
    return TransferLineOut.model_validate(line)


@router.put("/{transfer_id}/lines/{line_id}", response_model=TransferLineOut, summary="Transfer line aktualisieren", dependencies=SCHREIBEN["LAGER"])
async def update_transfer_line(
    transfer_id: str,
    line_id: str,
    payload: TransferLineCreate,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    _get_draft_transfer(db, transfer_id, tenant_id)
    line = _get_transfer_line_or_404(db, transfer_id, line_id, tenant_id)
    _transfer_article_unit(db, tenant_id, payload.article_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(line, field, value)
    db.commit()
    db.refresh(line)
    return TransferLineOut.model_validate(line)


@router.delete("/{transfer_id}/lines/{line_id}", status_code=204, response_class=Response, response_model=None, summary="Transfer line löschen", dependencies=SCHREIBEN["LAGER"])
async def delete_transfer_line(
    transfer_id: str,
    line_id: str,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    _get_draft_transfer(db, transfer_id, tenant_id)
    line = _get_transfer_line_or_404(db, transfer_id, line_id, tenant_id)
    db.delete(line)
    db.commit()


@router.get("/corrections", response_model=PaginatedResponse[CorrectionOut], summary="Corrections auflisten")
async def list_corrections(
    tenant_id: str = Depends(get_tenant_id),
    skip: int = Query(0, ge=0),
    limit: int = Query(25, ge=1, le=200),
    db: Session = Depends(get_db),
):
    q = db.query(StockCorrection).filter(StockCorrection.tenant_id == tenant_id)
    total = q.count()
    items = q.offset(skip).limit(limit).all()
    page = (skip // limit) + 1
    pages = max((total + limit - 1) // limit, 1)
    return PaginatedResponse[CorrectionOut](
        items=[CorrectionOut.model_validate(i) for i in items],
        total=total,
        page=page,
        size=limit,
        pages=pages,
        has_next=(skip + limit) < total,
        has_prev=skip > 0,
    )


@router.get("/corrections/{corr_id}/lines", response_model=list[CorrectionLineOut], summary="Correction lines abrufen")
async def get_correction_lines(
    corr_id: str,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    _get_correction_or_404(db, corr_id, tenant_id)
    lines = db.query(StockCorrectionLine).filter(
        StockCorrectionLine.correction_id == corr_id,
        StockCorrectionLine.tenant_id == tenant_id,
    ).all()
    return [CorrectionLineOut.model_validate(line_item) for line_item in lines]


@router.post("/corrections", response_model=CorrectionOut, status_code=201, summary="Correction anlegen", dependencies=SCHREIBEN["LAGER"])
async def create_correction(
    payload: CorrectionCreate,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    from app.core.uuid7 import uuid7

    obj = StockCorrection(
        id=uuid7(),
        correction_number=payload.correction_number,
        warehouse_id=payload.warehouse_id,
        reason=payload.reason,
        tenant_id=tenant_id,
    )
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return CorrectionOut.model_validate(obj)


@router.post("/corrections/{corr_id}/lines", response_model=CorrectionLineOut, status_code=201, summary="Correction line anlegen", dependencies=SCHREIBEN["LAGER"])
async def create_correction_line(
    corr_id: str,
    payload: CorrectionLineCreate,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    from app.core.uuid7 import uuid7

    _get_correction_or_404(db, corr_id, tenant_id)
    line = StockCorrectionLine(
        id=uuid7(),
        correction_id=corr_id,
        article_id=payload.article_id,
        old_quantity=payload.old_quantity,
        new_quantity=payload.new_quantity,
        difference=payload.new_quantity - payload.old_quantity,
        tenant_id=tenant_id,
    )
    db.add(line)
    db.commit()
    db.refresh(line)
    return CorrectionLineOut.model_validate(line)


@router.put("/corrections/{corr_id}", response_model=CorrectionOut, summary="Correction aktualisieren", dependencies=SCHREIBEN["LAGER"])
async def update_correction(
    corr_id: str,
    payload: CorrectionCreate,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    obj = _get_correction_or_404(db, corr_id, tenant_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(obj, field, value)
    db.commit()
    db.refresh(obj)
    return CorrectionOut.model_validate(obj)


@router.delete("/corrections/{corr_id}", status_code=204, response_class=Response, response_model=None, summary="Correction löschen", dependencies=SCHREIBEN["LAGER"])
async def delete_correction(
    corr_id: str,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    obj = _get_correction_or_404(db, corr_id, tenant_id)
    db.delete(obj)
    db.commit()


@router.get("/bin-locations", response_model=list[BinLocationOut], summary="Bin locations auflisten")
async def list_bin_locations(
    warehouse_id: Optional[str] = Query(None),
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    q = db.query(BinLocation).filter(
        BinLocation.tenant_id == tenant_id,
        BinLocation.is_active == True,  # noqa: E712
    )
    if warehouse_id:
        q = q.filter(BinLocation.warehouse_id == warehouse_id)
    return [BinLocationOut.model_validate(b) for b in q.all()]
