"""FEED-CHAIN-004: Einzelfuttermittel ↔ domain_inventory.articles + Bewegungsbelege."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.uuid7 import uuid7
from app.infrastructure.models.futtermittel_models import Einzelfuttermittel


class FeedInventoryLinkError(ValueError):
    """Fachlicher Fehler bei Feed-Lager-Verknüpfung."""


def _movement_reference(production_order_id: str, ef_id: str, movement_type: str) -> str:
    """Kurzreferenz (max. 50 Zeichen) für idempotente Bewegungsbuchung."""
    p = production_order_id.replace("-", "")[:12]
    e = ef_id.replace("-", "")[:12]
    suffix = "O" if movement_type == "out" else "I"
    return f"FP{p}{e}{suffix}"


class FeedInventoryLinkService:
    def __init__(self, db: Session, tenant_id: str) -> None:
        self.db = db
        self.tenant_id = tenant_id

    def resolve_warehouse_id(self) -> str | None:
        row = self.db.execute(
            text("""
                SELECT id FROM domain_inventory.warehouses
                WHERE tenant_id = :tid AND COALESCE(is_active, true) = true
                ORDER BY created_at NULLS LAST
                LIMIT 1
            """),
            {"tid": self.tenant_id},
        ).first()
        return str(row[0]) if row else None

    def get_link(self, einzelfutter_id: str) -> dict[str, Any]:
        ef = (
            self.db.query(Einzelfuttermittel)
            .filter(
                Einzelfuttermittel.id == einzelfutter_id,
                Einzelfuttermittel.tenant_id == self.tenant_id,
            )
            .first()
        )
        if ef is None:
            raise FeedInventoryLinkError("Einzelfuttermittel nicht gefunden")
        article_id = getattr(ef, "inventory_article_id", None)
        article = None
        if article_id:
            article = self.db.execute(
                text(
                    "SELECT id, article_number, name FROM domain_inventory.articles "
                    "WHERE id = :id AND tenant_id = :tid"
                ),
                {"id": article_id, "tid": self.tenant_id},
            ).mappings().first()
        return {
            "einzelfutter_id": ef.id,
            "artikel_nummer": ef.artikel_nummer,
            "name": ef.name,
            "inventory_article_id": article_id,
            "article": dict(article) if article else None,
            "verfuegbar_t": float(ef.verfuegbar_t or 0),
        }

    def ensure_article_link(self, einzelfutter_id: str) -> dict[str, Any]:
        ef = (
            self.db.query(Einzelfuttermittel)
            .filter(
                Einzelfuttermittel.id == einzelfutter_id,
                Einzelfuttermittel.tenant_id == self.tenant_id,
            )
            .with_for_update()
            .first()
        )
        if ef is None:
            raise FeedInventoryLinkError("Einzelfuttermittel nicht gefunden")

        if getattr(ef, "inventory_article_id", None):
            return {"ok": True, "created": False, "article_id": ef.inventory_article_id}

        existing = self.db.execute(
            text("""
                SELECT id FROM domain_inventory.articles
                WHERE tenant_id = :tid AND article_number = :nr
                LIMIT 1
            """),
            {"tid": self.tenant_id, "nr": ef.artikel_nummer},
        ).first()
        if existing:
            article_id = str(existing[0])
            self.db.execute(
                text("""
                    UPDATE domain_shared.futtermittel_einzelfutter
                    SET inventory_article_id = :aid, updated_at = NOW()
                    WHERE id = :id AND tenant_id = :tid
                """),
                {"aid": article_id, "id": ef.id, "tid": self.tenant_id},
            )
            self.db.flush()
            return {"ok": True, "created": False, "article_id": article_id, "matched": True}

        article_id = str(uuid7())
        self.db.execute(
            text("""
                INSERT INTO domain_inventory.articles
                    (id, article_number, name, description, unit, category,
                     sales_price, currency, current_stock, available_stock,
                     lager_silo, tenant_id, is_active, created_at,
                     lagerartikel, mhd_erforderlich, lagerorte, chargenpflicht,
                     qs_pruefung_erforderlich, bio_kennzeichnung, gmp_plus_relevanz)
                VALUES
                    (:id, :nr, :name, :desc, 't', 'futtermittel',
                     0, 'EUR', 0, 0,
                     true, :tid, true, NOW(),
                     true, false, '[]'::jsonb, false, false, false, false)
            """),
            {
                "id": article_id,
                "nr": ef.artikel_nummer,
                "name": ef.name,
                "desc": f"Einzelfuttermittel {ef.art}",
                "tid": self.tenant_id,
            },
        )
        self.db.execute(
            text("""
                UPDATE domain_shared.futtermittel_einzelfutter
                SET inventory_article_id = :aid, updated_at = NOW()
                WHERE id = :id AND tenant_id = :tid
            """),
            {"aid": article_id, "id": ef.id, "tid": self.tenant_id},
        )
        self.db.flush()
        return {"ok": True, "created": True, "article_id": article_id}

    def list_links(
        self,
        *,
        limit: int = 100,
        offset: int = 0,
        mapped: bool | None = None,
    ) -> dict[str, Any]:
        """Mapping-Liste als Seite plus Zaehler ueber den gesamten Bestand.

        ``total``/``mapped_count``/``unmapped_count`` zaehlen alle aktiven
        Einzelfuttermittel des Mandanten, nicht nur die ausgelieferte Seite.
        Sonst meldet die Oberflaeche bei mehr Datensaetzen als ``limit``
        einen Verknuepfungsstand, der nichts mit dem Bestand zu tun hat.
        """
        counts = self.db.execute(
            text("""
                SELECT count(*) AS total,
                       count(inventory_article_id) AS mapped
                FROM domain_shared.futtermittel_einzelfutter
                WHERE tenant_id = :tid AND aktiv = true
            """),
            {"tid": self.tenant_id},
        ).mappings().first()
        total = int(counts["total"] or 0) if counts else 0
        mapped_count = int(counts["mapped"] or 0) if counts else 0

        page_limit = max(1, min(limit, 500))
        page_offset = max(0, offset)
        rows = self.db.execute(
            text("""
                SELECT ef.id, ef.artikel_nummer, ef.name, ef.inventory_article_id,
                       ef.verfuegbar_t, a.article_number AS inv_article_number
                FROM domain_shared.futtermittel_einzelfutter ef
                LEFT JOIN domain_inventory.articles a
                  ON a.id = ef.inventory_article_id AND a.tenant_id = ef.tenant_id
                WHERE ef.tenant_id = :tid AND ef.aktiv = true
                  AND (:mapped IS NULL
                       OR (:mapped = true AND ef.inventory_article_id IS NOT NULL)
                       OR (:mapped = false AND ef.inventory_article_id IS NULL))
                ORDER BY ef.artikel_nummer
                LIMIT :lim OFFSET :off
            """),
            {
                "tid": self.tenant_id,
                "mapped": mapped,
                "lim": page_limit,
                "off": page_offset,
            },
        ).mappings().all()
        return {
            "items": [dict(r) for r in rows],
            "total": total,
            "mapped_count": mapped_count,
            "unmapped_count": total - mapped_count,
            "limit": page_limit,
            "offset": page_offset,
            "returned": len(rows),
            "filter_mapped": mapped,
        }

    def book_snapshot_movements(
        self,
        *,
        snapshot: list[dict],
        direction: int,
        production_order_id: str,
        booked_by: str,
        warehouse_id: str | None = None,
    ) -> dict[str, Any]:
        """Schreibt inventory_stock_movements für Verbrauchs-Snapshot (fail-soft ohne Mapping)."""
        wh = warehouse_id or self.resolve_warehouse_id()
        if not wh:
            return {"ok": False, "reason": "no_warehouse", "movements": []}

        movement_type = "out" if direction < 0 else "in"
        booked: list[dict[str, Any]] = []
        skipped: list[dict[str, str]] = []

        for row in snapshot:
            ef_id = row.get("einzelfutter_id")
            if not ef_id:
                skipped.append({"reason": "no_einzelfutter_id", "name": str(row.get("name"))})
                continue
            try:
                link = self.ensure_article_link(str(ef_id))
            except FeedInventoryLinkError as exc:
                skipped.append({"reason": str(exc), "einzelfutter_id": str(ef_id)})
                continue

            article_id = link["article_id"]
            qty = abs(Decimal(str(row.get("menge_t") or "0")))
            if qty <= 0:
                continue

            ref = _movement_reference(production_order_id, str(ef_id), movement_type)
            existing = self.db.execute(
                text("""
                    SELECT id FROM domain_inventory.inventory_stock_movements
                    WHERE tenant_id = :tid
                      AND reference_number = :ref
                      AND source_document_type = 'feed_production'
                      AND source_document_id = :doc
                    LIMIT 1
                """),
                {
                    "tid": self.tenant_id,
                    "ref": ref,
                    "doc": f"{production_order_id}:{ef_id}",
                },
            ).first()
            if existing:
                booked.append({"idempotent": True, "movement_id": str(existing[0])})
                continue

            signed_qty = float(qty) if direction > 0 else float(-qty)
            # Kanonischer Buchungsdienst (Konsolidierung, 25.11.2026): echter Bestandsverlauf statt 0/0,
            # Buchungsschluessel je Produktionsposition. Die Referenzsuche oben
            # bleibt fuer Bewegungen, die vor dem Schluessel gebucht wurden.
            from app.domains.inventory.application.services.inventory_service import InventoryService
            from app.services.produktion_rohwarenchargen import chargen_bestand, zuteilen

            # PM-12: Abgang nach FIFO auf die Rohwarenchargen; der Storno bucht genau die Teile der Freigabe zurueck.
            teile = row.get("chargen") if direction > 0 and row.get("chargen") else (
                zuteilen(chargen_bestand(self.db, self.tenant_id, str(article_id), str(wh)), qty) if direction < 0
                else [{"charge": None, "menge_t": float(qty)}])
            gebucht_teile = []
            for nr, teil in enumerate(teile):
                schluessel = f"futter:{production_order_id}:{ef_id}:{movement_type}" + (f":{nr}" if nr else "")
                try:
                    bewegung = InventoryService(self.db).process_stock_movement(
                        str(article_id), str(wh), movement_type, Decimal(str(teil["menge_t"])), unit="t",
                        reference_number=ref, charge=teil.get("charge"),
                        notes=f"Produktion {production_order_id}: {row.get('name')} {signed_qty:+.3f}t",
                        booking_user=booked_by, auto_created=True, tenant_id=self.tenant_id,
                        source_document_type="feed_production", source_document_id=f"{production_order_id}:{ef_id}",
                        buchungsschluessel=schluessel, commit=False,
                        # Der Futterkomponenten-Bestand (verfuegbar_t) fuehrt und ist vor der Freigabe geprueft; das
                        # Lagerjournal spiegelt ihn. Bis die doppelte Fuehrung konsolidiert ist, blockiert es nicht.
                        unterdeckung_pruefen=False)
                except ValueError as fehler:
                    raise FeedInventoryLinkError(f"{row.get('name')}: {fehler}") from fehler
                gebucht_teile.append({**teil, "movement_id": str(bewegung.id)})
            booked.append({"movement_id": gebucht_teile[0]["movement_id"], "article_id": article_id,
                           "quantity_t": float(qty), "einzelfutter_id": str(ef_id), "chargen": gebucht_teile})

        return {"ok": True, "warehouse_id": wh, "movements": booked, "skipped": skipped}

    def ensure_product_article(self, *, artikel_nummer: str, name: str) -> str:
        """Lagerartikel des Erzeugnisses (Mischfutter) zur Artikelnummer; fehlt er, wird er angelegt (PM-05)."""
        vorhanden = self.db.execute(
            text("SELECT id FROM domain_inventory.articles WHERE tenant_id = :tid AND article_number = :nr LIMIT 1"),
            {"tid": self.tenant_id, "nr": artikel_nummer},
        ).first()
        if vorhanden:
            return str(vorhanden[0])
        article_id = str(uuid7())
        self.db.execute(
            text("""
                INSERT INTO domain_inventory.articles
                    (id, article_number, name, description, unit, category,
                     sales_price, currency, current_stock, available_stock,
                     lager_silo, tenant_id, is_active, created_at,
                     lagerartikel, mhd_erforderlich, lagerorte, chargenpflicht,
                     qs_pruefung_erforderlich, bio_kennzeichnung, gmp_plus_relevanz)
                VALUES
                    (:id, :nr, :name, 'Mischfutter aus Eigenproduktion', 't', 'futtermittel',
                     0, 'EUR', 0, 0,
                     true, :tid, true, NOW(),
                     true, false, '[]'::jsonb, true, false, false, true)
            """),
            {"id": article_id, "nr": artikel_nummer, "name": name, "tid": self.tenant_id},
        )
        self.db.flush()
        return article_id

    def book_finished_goods(
        self,
        *,
        production_order_id: str,
        artikel_nummer: str,
        name: str,
        menge_t: Decimal,
        chargen_id: str,
        booked_by: str,
        unit_cost: Decimal | None = None,
    ) -> dict[str, Any]:
        """Zugang des hergestellten Erzeugnisses mit Charge ins Lager der Komponentenbuchung (Abnahme PM-05).

        Bis 25.12.2026 gingen die Rohstoffe bei der Freigabe aus dem Bestand, die Fertigware kam bei der
        Fertigmeldung nicht hinein. Gebucht wird in dasselbe Lager wie die Komponenten (``resolve_warehouse_id``);
        ohne Lager bucht auch die Komponentenseite nichts, und beides bleibt aus. Idempotent ueber den
        Buchungsschluessel ``futter:<auftrag>:erzeugnis:in``.
        """
        wh = self.resolve_warehouse_id()
        if not wh:
            return {"ok": False, "reason": "no_warehouse"}
        qty = abs(Decimal(str(menge_t or "0")))
        if qty <= 0:
            return {"ok": False, "reason": "no_quantity"}
        article_id = self.ensure_product_article(artikel_nummer=artikel_nummer, name=name)
        from app.domains.inventory.application.services.inventory_service import InventoryService

        try:
            bewegung = InventoryService(self.db).process_stock_movement(
                article_id, wh, "in", qty, unit="t",
                reference_number=f"FP{production_order_id.replace('-', '')[:24]}E",
                notes=f"Produktion {production_order_id}: Zugang {name} {float(qty):.3f}t",
                charge=chargen_id, booking_user=booked_by, auto_created=True, tenant_id=self.tenant_id,
                unit_cost=unit_cost,  # PM-14: Einstandspreis = Rohstoffwert je t; ohne Bewertung None
                source_document_type="feed_production", source_document_id=f"{production_order_id}:erzeugnis",
                buchungsschluessel=f"futter:{production_order_id}:erzeugnis:in", commit=False,
            )
        except ValueError as fehler:
            raise FeedInventoryLinkError(f"Fertigwarenzugang {name}: {fehler}") from fehler
        return {"ok": True, "warehouse_id": wh, "article_id": article_id, "movement_id": str(bewegung.id),
                "quantity_t": float(qty)}
