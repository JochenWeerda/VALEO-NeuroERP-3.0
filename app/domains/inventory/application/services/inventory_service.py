"""
Inventory Service
Core business logic for inventory management
"""

from typing import List, Optional, Dict, Any
from decimal import Decimal
from datetime import datetime, date, time
from app.core.business_time import business_now, business_today
from app.core.uuid7 import uuid7
from app.core.hintergrund import starte
from sqlalchemy.orm import Session

from app.infrastructure.models import Article as ArticleModel, Warehouse as WarehouseModel, StockMovement as StockMovementModel


class InventoryService:
    """Service for inventory management operations."""

    def __init__(self, db: Session):
        self.db = db

    def get_article_stock(self, article_id: str, warehouse_id: Optional[str] = None) -> Dict[str, Any]:
        """Get current stock levels for an article."""
        # Der Artikel fuehrt nur den Gesamtbestand; ``warehouse_id`` kann ihn nicht je Lager aufteilen. Die Antwort
        # sagt das ausdruecklich (``warehouse_scoped``), statt einen Lagerbestand vorzutaeuschen.
        article = self.db.query(ArticleModel).filter(ArticleModel.id == article_id).first()
        if not article:
            return {"current_stock": 0, "available_stock": 0, "reserved_stock": 0, "warehouse_scoped": False}
        return {
            "current_stock": float(article.current_stock or 0),
            "available_stock": float(article.available_stock or 0),
            "reserved_stock": float(article.reserved_stock or 0),
            "warehouse_scoped": False,
        }

    def check_low_stock_alerts(self, tenant_id: str) -> List[Dict[str, Any]]:
        """Check for articles that are below minimum stock levels."""
        articles = (
            self.db.query(ArticleModel)
            .filter(
                ArticleModel.tenant_id == tenant_id,
                ArticleModel.is_active == True,
                ArticleModel.min_stock.isnot(None),
                ArticleModel.current_stock < ArticleModel.min_stock
            )
            .all()
        )

        alerts = []
        for article in articles:
            alerts.append({
                "article_id": article.id,
                "article_number": article.article_number,
                "name": article.name,
                "current_stock": float(article.current_stock or 0),
                "min_stock": float(article.min_stock or 0),
                "deficit": float((article.min_stock or 0) - (article.current_stock or 0))
            })

        return alerts

    def process_stock_movement(
        self,
        article_id: str,
        warehouse_id: str,
        movement_type: str,
        quantity: Decimal,
        unit_cost: Optional[Decimal] = None,
        unit: Optional[str] = None,
        movement_number: Optional[str] = None,
        movement_date: Optional[date] = None,
        movement_time: Optional[time] = None,
        reference_number: Optional[str] = None,
        notes: Optional[str] = None,
        warehouse_location: Optional[str] = None,
        charge: Optional[str] = None,
        booking_user: Optional[str] = None,
        auto_created: bool = False,
        linked_order_id: Optional[str] = None,
        ownership_type: str = "owned",
        owner_partner_id: Optional[str] = None,
        agrar_contract_id: Optional[str] = None,
        weighing_ticket_id: Optional[str] = None,
        storage_fee_relevant: bool = False,
        storage_fee_start_date: Optional[date] = None,
        storage_fee_monthly_rate: Optional[Decimal] = None,
        storage_fee_last_charged_until: Optional[date] = None,
        tenant_id: str = None,
        buchungsschluessel: Optional[str] = None,
        commit: bool = True,
        source_document_type: Optional[str] = None,
        source_document_id: Optional[str] = None,
        unterdeckung_pruefen: bool = True,
    ):
        """Eine Lagerbewegung buchen: Bestandsbuch und Artikelbestand in einem Commit.

        Die Richtung kommt aus ``inventory_movement_direction`` — derselben Tabelle,
        mit der jede Auswertung den Bestand liest:

        * ``in`` / ``out``: Die Menge ist **positiv**, das Vorzeichen traegt der Typ.
          Bis 07.10.2026 verlangte dieser Dienst fuer ``out`` eine negative Menge und
          schrieb sie so; die Richtungstabelle rechnet ``out`` als ``-quantity`` —
          ein Abgang haette den Bestand in jeder Auswertung **erhoeht**. Die
          Erfassungsmaske schickt positive Mengen und bekam deshalb immer
          "Invalid movement type". Eine negative ``out``-Eingabe wird als Betrag
          gelesen.
        * ``adjustment``: vorzeichenbehaftet (positiv = Zugang).
        * ``transfer``: steht in keiner Richtungstabelle und waere in jeder
          Auswertung mit 0 verschwunden; gebucht wird er als ``umbuchung``
          (vorzeichenbehaftet).

        Artikel und Lager muessen dem Mandanten gehoeren. Vorher-/Nachher-Bestand
        stammen aus dem Bestandsbuch je Lager; der Artikelbestand laeuft um dieselbe
        Menge mit. Kein Abgang macht den Lagerbestand negativ.

        ``buchungsschluessel`` (24.11.2026, docs/design/bestandsbuchung-wege-konsolidierung.md): ist der fachliche
        Vorgang schon gebucht, kommt die vorhandene Bewegung zurueck - kein zweiter Journaleintrag, kein zweiter
        Bestandszugang (Wiederholung, paralleler Zweitversuch). ``commit=False`` laesst die Transaktion beim Aufrufer.
        """
        from app.services.inventory_movement_direction import signed_quantity
        from app.services.inventory_stock_balance import current_stock

        if not tenant_id:
            raise ValueError("Mandant fehlt")
        typ = (movement_type or "").strip().lower()
        menge = Decimal(str(quantity or 0))
        if menge == 0:
            raise ValueError("Menge 0 bewegt nichts")
        if typ in ("in", "out"):
            menge = abs(menge)
        elif typ == "transfer":
            typ = "umbuchung"
        elif typ not in ("adjustment", "opening_balance"):  # beide vorzeichenbehaftet (Richtungstabelle)
            raise ValueError(f"Invalid movement type: {movement_type}")
        movement_type = typ
        quantity = menge

        article = (
            self.db.query(ArticleModel)
            .filter(ArticleModel.id == article_id, ArticleModel.tenant_id == tenant_id)
            .first()
        )
        if not article:
            raise ValueError(f"Article {article_id} not found")

        warehouse = (
            self.db.query(WarehouseModel.id)
            .filter(WarehouseModel.id == warehouse_id, WarehouseModel.tenant_id == tenant_id)
            .first()
        )
        if not warehouse:
            raise ValueError(f"Warehouse {warehouse_id} not found")

        if buchungsschluessel:
            from app.services.bestandsbuchung_schluessel import beanspruche

            vorhanden = beanspruche(self.db, tenant_id, buchungsschluessel)
            if vorhanden is not None:
                return self.db.get(StockMovementModel, vorhanden)

        from app.services.bestandssperre import sperre_lager

        sperre_lager(self.db, tenant_id, [warehouse_id])  # vor dem Saldo: gleichzeitige Buchungen warten (LG-05)
        delta = Decimal(str(signed_quantity(movement_type, float(quantity))))
        previous_stock = Decimal(str(current_stock(
            self.db, tenant_id=tenant_id, article_id=str(article_id), warehouse_id=str(warehouse_id),
        )))
        new_stock = previous_stock + delta
        # unterdeckung_pruefen=False nur, wo ein anderer Bestand fuehrt und schon geprueft hat (Futterkette,
        # verfuegbar_t) - doppelte Bestandsfuehrung, offen in docs/design/bestandsbuchung-wege-konsolidierung.md.
        if unterdeckung_pruefen and delta < 0 and new_stock < 0:
            raise ValueError(f"Insufficient stock. Current: {previous_stock}, Requested: {abs(delta)}")
        if ownership_type == "consigned" and not owner_partner_id:
            raise ValueError("owner_partner_id is required for consigned stock movements")

        # Calculate total cost if unit cost provided
        total_cost = None
        if unit_cost is not None:
            total_cost = abs(quantity) * unit_cost

        # Create stock movement record
        movement = StockMovementModel(
            id=uuid7(),
            article_id=article_id,
            warehouse_id=warehouse_id,
            movement_type=movement_type,
            quantity=quantity,
            unit_cost=unit_cost,
            unit=unit,
            movement_number=movement_number,
            movement_date=movement_date or business_today(),
            movement_time=movement_time or business_now().time().replace(microsecond=0),
            reference_number=reference_number,
            notes=notes,
            warehouse_location=warehouse_location,
            charge=charge,
            booking_user=booking_user,
            auto_created=auto_created,
            linked_order_id=linked_order_id,
            ownership_type=ownership_type,
            owner_partner_id=owner_partner_id,
            agrar_contract_id=agrar_contract_id,
            weighing_ticket_id=weighing_ticket_id,
            storage_fee_relevant=storage_fee_relevant,
            storage_fee_start_date=storage_fee_start_date,
            storage_fee_monthly_rate=storage_fee_monthly_rate,
            storage_fee_last_charged_until=storage_fee_last_charged_until,
            source_document_type=source_document_type,
            source_document_id=source_document_id,
            previous_stock=previous_stock,
            new_stock=new_stock,
            total_cost=total_cost,
            tenant_id=tenant_id
        )

        # Der Artikelbestand laeuft um dieselbe Menge mit (er summiert alle Lager).
        article.current_stock = (article.current_stock or Decimal(0)) + delta
        article.available_stock = article.current_stock - (article.reserved_stock or Decimal(0))
        article.updated_at = datetime.utcnow()

        # Save changes
        self.db.add(movement)
        self.db.flush()
        if buchungsschluessel:
            from app.services.bestandsbuchung_schluessel import verknuepfe

            verknuepfe(self.db, tenant_id, buchungsschluessel, str(movement.id))
        if not commit:
            return movement
        self.db.commit()
        self.db.refresh(movement)

        # Best-effort event publishing; do not break core booking if event infra is unavailable.
        try:
            from app.core.event_publisher import get_event_publisher
            from app.domains.shared.events.inventory_events import StockMovementRecordedEvent

            event_publisher = get_event_publisher()
            resolved_tenant_id = tenant_id or article.tenant_id
            event = StockMovementRecordedEvent(
                aggregate_id=article_id,
                timestamp=datetime.utcnow(),
                event_id=f"movement-{movement.id}",
                movement_id=movement.id,
                article_id=article_id,
                warehouse_id=warehouse_id,
                movement_type=movement_type,
                quantity=quantity,
                previous_stock=previous_stock,
                new_stock=new_stock,
                reference_number=reference_number,
                tenant_id=resolved_tenant_id
            )
            starte(event_publisher.publish(event))
        except Exception:  # noqa: BLE001 — Event-Publishing fehlgeschlagen; Haupttransaktion nicht betroffen
            pass

        return movement

    def get_stock_movements(
        self,
        article_id: Optional[str] = None,
        warehouse_id: Optional[str] = None,
        movement_type: Optional[str] = None,
        tenant_id: str = None,
        limit: int = 50
    ) -> List[StockMovementModel]:
        """Get stock movement history with optional filters."""

        query = self.db.query(StockMovementModel).filter(StockMovementModel.tenant_id == tenant_id)

        if article_id:
            query = query.filter(StockMovementModel.article_id == article_id)
        if warehouse_id:
            query = query.filter(StockMovementModel.warehouse_id == warehouse_id)
        if movement_type:
            query = query.filter(StockMovementModel.movement_type == movement_type)

        movements = query.order_by(StockMovementModel.created_at.desc()).limit(limit).all()
        return movements

    def calculate_inventory_value(self, tenant_id: str) -> Dict[str, Any]:
        """Calculate total inventory value and statistics."""

        articles = (
            self.db.query(ArticleModel)
            .filter(
                ArticleModel.tenant_id == tenant_id,
                ArticleModel.is_active == True
            )
            .all()
        )

        total_value = Decimal(0)
        total_items = 0
        low_stock_items = 0

        for article in articles:
            if article.current_stock and article.current_stock > 0:
                # Use sales price for valuation (could also use purchase price)
                if article.sales_price:
                    total_value += article.current_stock * article.sales_price
                total_items += 1

            # Check for low stock
            if article.min_stock and article.current_stock and article.current_stock < article.min_stock:
                low_stock_items += 1

        return {
            "total_value": float(total_value),
            "total_items": total_items,
            "low_stock_items": low_stock_items,
            "currency": "EUR"  # Could be made configurable per tenant
        }
