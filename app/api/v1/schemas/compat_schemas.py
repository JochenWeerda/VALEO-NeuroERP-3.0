"""Pydantic schemas for the compat domain (only the response models compat.py imports)."""
from __future__ import annotations

from pydantic import Field

from app.api.v1.schemas.base import BaseSchema


class CsvImportResponse(BaseSchema):
    created: int = 0
    updated: int = 0
    errors: list[str] = []


class PurchaseOrderListOut(BaseSchema):
    data: list[dict] = []
    page: int = 1
    pageSize: int = 50
    total: int = 0
    totalPages: int = 1


class ServiceEntrySheetOut(BaseSchema):
    """Existing service-entry read projection; no approval or posting authority."""

    id: str
    number: str
    supplierId: str | None
    purchaseOrderId: str | None
    serviceDate: str
    description: str
    quantity: float
    unitPrice: float
    amount: float
    status: str
    createdAt: str


class ServiceEntrySheetListOut(BaseSchema):
    items: list[ServiceEntrySheetOut]
    total: int = Field(ge=0)
