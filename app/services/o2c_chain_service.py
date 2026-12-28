"""Order-to-Cash-Kette (DOM-SALES-004) — Angebot → Auftrag → Lieferschein → Rechnung.

Read-only Sicht je Kundenauftrag. Quelle ist DocFlow, der einzige Belegspeicher (BELEG-052): die Belege stehen in
``domain_docflow.document_headers``, ihre Folge in ``document_header_links`` (``offer_to_order``,
``order_to_delivery``, ``delivery_to_invoice``, ``order_to_invoice``). Stornierte Folgebelege zaehlen nicht als
erreichte Stufe. Liefert den kanonischen Stand (angebot→auftrag→geliefert→berechnet) und Luecken (kein
Lieferschein, keine Rechnung). Keine Schreibvorgaenge.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.business_time import business_timezone
from app.core.exceptions import ConflictError
from app.core.niederlassungen import STANDARD, art


def _f(v):
    return float(v) if hasattr(v, "__float__") and not isinstance(v, bool) else v


def _iso(v):
    return v.isoformat() if hasattr(v, "isoformat") else v


class O2CChainService:
    def __init__(self, db: Session, tenant_id: str | None = None) -> None:
        self.db = db
        if not tenant_id:  # kein Rueckfall auf den Standardmandanten (bis 28.10.2026)
            raise ValueError("Mandant fehlt")
        self.tenant_id = tenant_id

    def list_open_positions(self, *, skip: int, limit: int, include_allocated: bool = False) -> list[dict[str, Any]]:
        """Freigegebene Positionen, optional auch bei vollständiger Zuordnung."""
        rows = self.db.execute(
            text("""
                SELECT i.id, h.id AS order_id, h.doc_number AS order_number,
                       i.line_number, i.article_number, i.description, i.unit,
                       i.quantity AS ordered_quantity, delivery.quantity AS allocated_quantity,
                       i.quantity - delivery.quantity AS open_quantity
                FROM domain_docflow.document_headers h
                JOIN domain_docflow.document_items i ON i.header_id = h.id AND i.tenant_id = h.tenant_id
                CROSS JOIN LATERAL (
                    SELECT COALESCE(SUM(l.quantity_linked), 0) AS quantity
                    FROM domain_docflow.document_links l
                    JOIN domain_docflow.document_headers d ON d.id = l.to_header_id AND d.tenant_id = l.tenant_id
                    WHERE l.tenant_id = h.tenant_id AND l.from_header_id = h.id AND l.from_item_id = i.id
                      AND l.relation_type = 'order_to_delivery' AND d.doc_type = 'sales_delivery'
                      AND d.deleted_at IS NULL AND d.status NOT IN ('cancelled', 'reversed')
                ) delivery
                WHERE h.tenant_id = :tenant AND h.doc_type = 'sales_order'
                  AND h.status = 'open' AND h.deleted_at IS NULL AND (:include_allocated OR i.quantity > delivery.quantity)
                ORDER BY h.document_date DESC, h.id, i.line_number, i.id
                LIMIT :limit OFFSET :skip
                """),
            {"tenant": self.tenant_id, "limit": limit, "skip": skip, "include_allocated": include_allocated},
        ).mappings()
        return [dict(row) for row in rows]

    @staticmethod
    def _require_invoice_control(user: Any) -> None:
        from app.auth.beleg_roles import verlange

        verlange(user, "lesen", "sales_delivery")
        verlange(user, "bearbeiten", "sales_invoice")

    def invoice_control_pdf(
        self, *, user: Any, customer_id: str, branch_number: int, start: date, end: date,
    ) -> bytes:
        """VK-05: Kontrollausdruck nur für die Sachbearbeitung der Verkaufsrechnung."""
        from app.core.vk05_kontrolldruck import kontroll_pdf

        self._require_invoice_control(user)
        rows = self.list_invoice_candidates(
            customer_id=customer_id, branch_number=branch_number, start=start, end=end,
        )
        return kontroll_pdf(rows, customer_id=customer_id, branch_number=branch_number, start=start, end=end)

    #: Obergrenze fuer den Lauf ueber alle Kunden (Positionen); darueber den Zeitraum teilen.
    LAUF_HOECHSTPOSITIONEN = 5000

    def list_invoice_candidates(
        self, *, customer_id: str | None, branch_number: int, start: date, end: date,
    ) -> list[dict[str, Any]]:
        """VK-05: offene Positionen abgeschlossener Lieferungen an beiden Grenztagen einschließen.

        Auswahl nach Belegdatum in Betriebszeit. Keine Reservierung: vor einer Übernahme
        muss DocFlow Rechnungsweg und Restmenge unter der Belegsperre erneut prüfen.
        """
        # None = alle Kunden (Fakturierungslauf ueber eine Niederlassung, VK-05 26.12.2026).
        if customer_id is not None and (not isinstance(customer_id, str) or not customer_id.strip()):
            raise ValueError("Kunde fehlt")
        if type(branch_number) is not int or art(branch_number) is None:
            raise ValueError("Unbekannte Niederlassung")
        if type(start) is not date or type(end) is not date or end < start or end == date.max:
            raise ValueError("Ungültiger Belegzeitraum")
        zone = business_timezone()
        rows = self.db.execute(
            text("""
                SELECT d.id AS delivery_id, d.doc_number, d.document_date, d.currency, d.customer_id,
                       d.version, i.id AS item_id, i.line_number, i.article_number, i.description, i.unit,
                       i.quantity AS delivered_quantity, billed.quantity AS allocated_quantity,
                       i.quantity - billed.quantity AS open_quantity
                FROM domain_docflow.document_headers d
                JOIN domain_docflow.document_items i ON i.header_id = d.id AND i.tenant_id = d.tenant_id
                CROSS JOIN LATERAL (
                    SELECT COALESCE(SUM(l.quantity_linked), 0) AS quantity
                    FROM domain_docflow.document_links l
                    JOIN domain_docflow.document_headers r ON r.id = l.to_header_id AND r.tenant_id = l.tenant_id
                    WHERE l.tenant_id = d.tenant_id AND l.from_header_id = d.id AND l.from_item_id = i.id
                      AND l.relation_type = 'delivery_to_invoice'
                      AND r.deleted_at IS NULL AND r.status NOT IN ('cancelled', 'reversed')
                ) billed
                WHERE d.tenant_id = :tenant AND (:alle OR d.customer_id = :customer) AND d.doc_type = 'sales_delivery'
                  AND d.status IN ('completed', 'posted') AND d.deleted_at IS NULL
                  AND d.document_date >= :since AND d.document_date < :until
                  AND COALESCE(NULLIF(d.bausteine #>> '{organisation,niederlassung}', ''), :standard) = :branch
                  AND i.quantity > billed.quantity
                  AND NOT EXISTS (
                      SELECT 1 FROM domain_docflow.document_header_links src
                      JOIN domain_docflow.document_header_links direct
                        ON direct.tenant_id = src.tenant_id AND direct.from_header_id = src.from_header_id
                       AND direct.relation_type = 'order_to_invoice'
                      JOIN domain_docflow.document_headers inv
                        ON inv.tenant_id = direct.tenant_id AND inv.id = direct.to_header_id
                      WHERE src.tenant_id = d.tenant_id AND src.to_header_id = d.id
                        AND src.relation_type = 'order_to_delivery'
                        AND inv.deleted_at IS NULL AND inv.status NOT IN ('cancelled', 'reversed')
                  )
                ORDER BY d.customer_id, d.currency, d.document_date, d.id, i.line_number, i.id
                LIMIT :grenze
            """),
            {
                "tenant": self.tenant_id, "customer": customer_id or "", "alle": customer_id is None,
                "grenze": self.LAUF_HOECHSTPOSITIONEN + 1,
                "branch": str(branch_number), "standard": str(STANDARD),
                "since": datetime.combine(start, time.min, tzinfo=zone),
                "until": datetime.combine(end + timedelta(days=1), time.min, tzinfo=zone),
            },
        ).mappings()
        ergebnis = [dict(row) for row in rows]
        if len(ergebnis) > self.LAUF_HOECHSTPOSITIONEN:
            raise ValueError("Zu viele offene Positionen - bitte den Zeitraum teilen")
        return ergebnis

    def invoice_run_overview(self, *, user: Any, branch_number: int, start: date, end: date) -> list[dict[str, Any]]:
        """VK-05 Fakturierungslauf (L3 F8 'Aufbereiten'): je Kunde und Waehrung die offenen Lieferscheine mit Versionen.

        Liest nur. Der Lauf nimmt genau diese Liste entgegen und prueft sie je Kunde erneut.
        """
        self._require_invoice_control(user)
        rows = self.list_invoice_candidates(customer_id=None, branch_number=branch_number, start=start, end=end)
        kunden: dict[tuple[str, str], dict[str, Any]] = {}
        for row in rows:
            schluessel = (str(row["customer_id"]), str(row.get("currency") or "EUR"))
            eintrag = kunden.setdefault(schluessel, {
                "customer_id": schluessel[0], "currency": schluessel[1], "customer_name": None,
                "deliveries": {}, "positions": 0,
            })
            eintrag["positions"] += 1
            eintrag["deliveries"].setdefault(str(row["delivery_id"]), {
                "delivery_id": str(row["delivery_id"]), "doc_number": row.get("doc_number"),
                "expected_version": int(row.get("version") or 1),
            })
        namen: dict[str, str] = {}
        ids = sorted({k for k, _ in kunden})
        if ids:
            namen = {str(r[0]): r[1] for r in self.db.execute(text(
                "SELECT CAST(c.id AS text), c.company_name FROM domain_crm.customers c "
                "WHERE c.tenant_id = :t AND CAST(c.id AS text) = ANY(:ids) LIMIT :n"),
                {"t": self.tenant_id, "ids": ids, "n": len(ids)}).all()}
        ergebnis = []
        for eintrag in kunden.values():
            eintrag["customer_name"] = namen.get(eintrag["customer_id"])
            eintrag["deliveries"] = list(eintrag["deliveries"].values())
            ergebnis.append(eintrag)
        return ergebnis

    def invoice_run_all(
        self, *, user: Any, akteur: str, idempotency_key: str, branch_number: int, start: date, end: date,
        groups: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """VK-05 Fakturierungslauf ueber alle Kunden: je Kunde und Waehrung eine ungebuchte Rechnung.

        Jede Gruppe laeuft ueber ``invoice_run`` mit einem aus dem Laufschluessel abgeleiteten Schluessel - eine
        Wiederholung liefert dieselben Rechnungen. Eine abgelehnte Gruppe (geaenderter Lieferschein, Rechnungsweg)
        haelt die uebrigen nicht auf; sie steht mit Grund im Ergebnis.
        """
        import hashlib

        from app.core.exceptions import DomainError

        self._require_invoice_control(user)
        gruppen: dict[tuple[str, str], dict[str, Any]] = {}
        for gruppe in groups:
            kunde = str(gruppe.get("customer_id") or "").strip()
            waehrung = str(gruppe.get("currency") or "").strip()
            if not kunde or not waehrung or (kunde, waehrung) in gruppen:
                raise ValueError("Ungueltige oder doppelte Kundengruppe")
            gruppen[kunde, waehrung] = gruppe

        ergebnisse: list[dict[str, Any]] = []
        for (kunde, waehrung), gruppe in gruppen.items():
            schluessel = "fl-" + hashlib.sha256(f"{idempotency_key}|{kunde}|{waehrung}".encode()).hexdigest()[:48]
            try:
                lauf = self.invoice_run(user=user, akteur=akteur, idempotency_key=schluessel, customer_id=kunde,
                                        branch_number=branch_number, start=start, end=end,
                                        deliveries=list(gruppe.get("deliveries") or []))
                ergebnisse.append({"customer_id": kunde, "currency": waehrung, "status": "erzeugt",
                                   "invoice_id": lauf["invoice_id"], "doc_number": lauf.get("doc_number")})
            except (ConflictError, ValueError, DomainError) as exc:
                self.db.rollback()
                grund = ("Auswahl ist nicht mehr aktuell" if isinstance(exc, ConflictError)
                         else str(getattr(exc, "detail", None) or exc) or "abgelehnt")
                ergebnisse.append({"customer_id": kunde, "currency": waehrung, "status": "abgelehnt", "grund": grund})
        return {"ergebnisse": ergebnisse,
                "erzeugt": sum(1 for e in ergebnisse if e["status"] == "erzeugt"),
                "abgelehnt": sum(1 for e in ergebnisse if e["status"] == "abgelehnt")}

    def invoice_preview(
        self, *, user: Any, customer_id: str, branch_number: int, start: date, end: date,
    ) -> list[dict[str, Any]]:
        """VK-05: Kontrollliste ohne Buchung. Mengen nur innerhalb derselben Einheit addieren."""
        self._require_invoice_control(user)
        rows = self.list_invoice_candidates(
            customer_id=customer_id, branch_number=branch_number, start=start, end=end,
        )
        return list(self._invoice_groups(rows, customer_id, branch_number).values())

    @staticmethod
    def _invoice_groups(
        rows: list[dict[str, Any]], customer_id: str, branch_number: int,
    ) -> dict[str, dict[str, Any]]:
        """Gepruefte Lieferpositionen ohne Umrechnung nach Waehrung gruppieren."""
        from app.core.vk05_kontrolldruck import kontrollpositionen

        groups: dict[str, dict[str, Any]] = {}
        for row, currency, _, unit in kontrollpositionen(rows, customer_id):
            quantity = row["open_quantity"]
            group = groups.setdefault(currency, {
                "customer_id": customer_id, "branch_number": branch_number, "currency": currency,
                "items": [], "quantities_by_unit": {},
            })
            group["items"].append(row)
            totals = group["quantities_by_unit"]
            totals[unit] = totals.get(unit, Decimal(0)) + quantity
        return groups

    def invoice_selection(
        self, *, user: Any, customer_id: str, branch_number: int, start: date, end: date,
        deliveries: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """VK-05: exakte Quellen und Versionen vor einer spaeteren Schreibaktion erneut pruefen.

        Der Vertrag reserviert und schreibt nichts. Die spaetere atomare Entwurfserstellung muss
        dieselben Quellen unter Sperre nochmals pruefen.
        """
        self._require_invoice_control(user)
        versions: dict[str, int] = {}
        for delivery in deliveries:
            delivery_id = str(delivery.get("delivery_id") or "").strip()
            version = delivery.get("expected_version")
            if not delivery_id or type(version) is not int or version < 1 or delivery_id in versions:
                raise ValueError("Ungueltige oder doppelte Lieferscheinauswahl")
            versions[delivery_id] = version
        if not versions:
            raise ValueError("Lieferscheinauswahl fehlt")

        rows = self.list_invoice_candidates(
            customer_id=customer_id, branch_number=branch_number, start=start, end=end,
        )
        selected = [row for row in rows if str(row.get("delivery_id")) in versions]
        found = {str(row.get("delivery_id")) for row in selected}
        if found != set(versions):
            raise ConflictError("Auswahl ist nicht mehr offen oder passt nicht zum Filter")
        for row in selected:
            if int(row.get("version") or 0) != versions[str(row["delivery_id"])]:
                raise ConflictError("Lieferschein wurde geaendert")
        groups = self._invoice_groups(selected, customer_id, branch_number)
        if len(groups) != 1:
            raise ConflictError("Ausgewaehlte Lieferscheine haben verschiedene Waehrungen")
        return next(iter(groups.values()))

    def invoice_run(
        self, *, user: Any, akteur: str, idempotency_key: str, customer_id: str, branch_number: int,
        start: date, end: date, deliveries: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """VK-05 Sammellauf (26.12.2026): aus der geprueften Auswahl genau eine ungebuchte Rechnung.

        Prueft die Auswahl erneut (Versionen, offene Mengen, eine Waehrung) und baut die Rechnung aus den Docflow-
        Bausteinen: Umwandlung des ersten Lieferscheins, die weiteren per Uebernahme in denselben Entwurf - je mit den
        offenen Mengen. Gebucht wird nichts; die Rechnung geht durch Freigabe und Druck wie jede andere.

        Idempotent: derselbe Schluessel mit derselben Auswahl liefert dieselbe Rechnung (auch nach einem Abbruch
        mittendrin - jeder Schritt traegt einen aus dem Laufschluessel abgeleiteten eigenen Schluessel).
        """
        import hashlib

        from app.api.v1.schemas.docflow_schemas import DocflowConvertRequest
        from app.services.docflow_service import DocflowService

        self._require_invoice_control(user)
        svc = DocflowService(self.db, self.tenant_id, akteur)
        inhalt = {"kunde": customer_id, "niederlassung": branch_number,
                  "lieferscheine": sorted(str(d.get("delivery_id")) for d in deliveries)}
        fertig = svc.load_idempotent_response("sammellauf", customer_id, idempotency_key, inhalt)
        if fertig:
            return {**fertig, "idempotent_hit": True}

        def schritt(quelle: str) -> str:
            return "lauf-" + hashlib.sha256(f"{idempotency_key}|{quelle}".encode()).hexdigest()[:48]

        rechnung: str | None = None
        erster = None
        for d in deliveries:
            kandidat = svc.load_idempotent_response("convert", str(d.get("delivery_id")), schritt(str(d.get("delivery_id"))))
            if kandidat and kandidat.get("target_doc_id"):
                rechnung, erster = str(kandidat["target_doc_id"]), str(d.get("delivery_id"))
                break
        if rechnung is None:
            gruppe = self.invoice_selection(user=user, customer_id=customer_id, branch_number=branch_number,
                                            start=start, end=end, deliveries=deliveries)
            mengen: dict[str, dict[str, str]] = {}
            for item in gruppe["items"]:
                mengen.setdefault(str(item["delivery_id"]), {})[str(item["item_id"])] = str(item["open_quantity"])
        else:
            # Wiederaufnahme nach Abbruch: der erste Schritt ist gelaufen, die uebrigen tragen ihre eigenen Schluessel.
            mengen = {str(d.get("delivery_id")): {} for d in deliveries}
        reihenfolge = list(mengen)
        if rechnung is None:
            erster = reihenfolge[0]
            ergebnis = svc.convert(erster, DocflowConvertRequest(
                target_doc_type="sales_invoice", idempotency_key=schritt(erster),
                quantities_by_source_item_id=mengen[erster]))
            rechnung = str(ergebnis["target_doc_id"])
        for quelle in reihenfolge:
            if quelle == erster:
                continue
            svc.quelle_uebernehmen(rechnung, quelle, mengen[quelle] or None, schritt(quelle))
        kopf = svc.fetch_header(rechnung) or {}
        antwort = {"invoice_id": rechnung, "doc_number": kopf.get("doc_number"), "status": kopf.get("status"),
                   "deliveries": reihenfolge, "idempotent_hit": False}
        svc.store_idempotent_response("sammellauf", customer_id, idempotency_key, antwort, inhalt)
        self.db.commit()
        return antwort

    def _order(self, ref: str) -> dict | None:
        r = self.db.execute(
            text(
                "SELECT h.id, h.doc_number AS order_number, h.customer_id, h.status, h.total_gross AS total_amount, "
                "h.currency, h.created_at, "
                "(SELECT c.company_name FROM domain_crm.customers c WHERE c.id = h.customer_id "
                " AND c.tenant_id = h.tenant_id LIMIT 1) AS customer_name "
                "FROM domain_docflow.document_headers h "
                "WHERE h.tenant_id = :t AND h.doc_type = 'sales_order' AND (h.id = :v OR h.doc_number = :v) "
                "AND h.deleted_at IS NULL LIMIT 1"
            ),
            {"t": self.tenant_id, "v": ref},
        ).mappings().first()
        return dict(r) if r else None

    def _offer(self, order_id: str) -> dict | None:
        r = self.db.execute(
            text("SELECT a.id, a.doc_number AS offer_number, a.status, a.total_gross AS total_amount, a.created_at "
                 "FROM domain_docflow.document_header_links k "
                 "JOIN domain_docflow.document_headers a ON a.id = k.from_header_id AND a.tenant_id = k.tenant_id "
                 "WHERE k.tenant_id = :t AND k.to_header_id = :oid AND k.relation_type = 'offer_to_order' "
                 "AND a.deleted_at IS NULL ORDER BY k.created_at LIMIT 1"),
            {"t": self.tenant_id, "oid": order_id},
        ).mappings().first()
        return dict(r) if r else None

    def _deliveries(self, order_id: str) -> list[dict]:
        rows = self.db.execute(
            text("SELECT d.id, d.doc_number AS delivery_note_number, d.document_date AS delivery_date, d.status, "
                 "(SELECT r.doc_number FROM domain_docflow.document_header_links kr "
                 "  JOIN domain_docflow.document_headers r ON r.id = kr.to_header_id AND r.tenant_id = kr.tenant_id "
                 "  WHERE kr.tenant_id = d.tenant_id AND kr.from_header_id = d.id "
                 "  AND kr.relation_type = 'delivery_to_invoice' AND r.deleted_at IS NULL "
                 "  AND r.status NOT IN ('cancelled', 'reversed') ORDER BY kr.created_at LIMIT 1) AS invoice_number "
                 "FROM domain_docflow.document_header_links k "
                 "JOIN domain_docflow.document_headers d ON d.id = k.to_header_id AND d.tenant_id = k.tenant_id "
                 "WHERE k.tenant_id = :t AND k.from_header_id = :oid AND k.relation_type = 'order_to_delivery' "
                 "AND d.deleted_at IS NULL AND d.status NOT IN ('cancelled', 'reversed') "
                 "ORDER BY d.document_date"),
            {"oid": order_id, "t": self.tenant_id},
        ).mappings().all()
        return [dict(r) for r in rows]

    def _direct_invoices(self, order_id: str) -> list[str]:
        """Rechnungen, die unmittelbar aus dem Auftrag entstanden sind (ohne Lieferschein)."""
        return [str(n) for n in self.db.execute(
            text("SELECT r.doc_number FROM domain_docflow.document_header_links k "
                 "JOIN domain_docflow.document_headers r ON r.id = k.to_header_id AND r.tenant_id = k.tenant_id "
                 "WHERE k.tenant_id = :t AND k.from_header_id = :oid AND k.relation_type = 'order_to_invoice' "
                 "AND r.deleted_at IS NULL AND r.status NOT IN ('cancelled', 'reversed')"),
            {"oid": order_id, "t": self.tenant_id},
        ).scalars().all()]

    def trace(self, ref: str) -> dict[str, Any]:
        order = self._order(ref)
        if not order:
            return {"found": False, "detail": "Auftrag nicht auflösbar."}
        oid = str(order["id"])
        offer = self._offer(oid)
        deliveries = self._deliveries(oid)
        invoices = sorted({d["invoice_number"] for d in deliveries if d.get("invoice_number")}
                          | set(self._direct_invoices(oid)))

        nodes: list[dict] = []
        if offer:
            nodes.append({"stage": "angebot", "label": "Angebot", "ref": offer["offer_number"],
                          "status": offer["status"], "betrag": _f(offer["total_amount"]),
                          "zeitpunkt": _iso(offer["created_at"])})
        nodes.append({"stage": "auftrag", "label": "Auftrag", "ref": order["order_number"],
                      "status": order["status"], "betrag": _f(order["total_amount"]),
                      "kunde": order.get("customer_name"), "zeitpunkt": _iso(order["created_at"])})
        for d in deliveries:
            nodes.append({"stage": "lieferschein", "label": "Lieferschein", "ref": d["delivery_note_number"],
                          "status": d["status"], "zeitpunkt": _iso(d["delivery_date"]),
                          "rechnung": d.get("invoice_number")})
        for inv in invoices:
            nodes.append({"stage": "rechnung", "label": "Rechnung", "ref": inv, "status": None})

        luecken: list[dict] = []
        if not offer:
            luecken.append({"stufe": "angebot", "schwere": "info", "text": "Kein Angebot verknüpft."})
        if not deliveries:
            luecken.append({"stufe": "lieferschein", "schwere": "warnung", "text": "Kein Lieferschein zum Auftrag."})
        if deliveries and not invoices:
            luecken.append({"stufe": "rechnung", "schwere": "warnung", "text": "Lieferung(en) ohne Rechnung."})

        # Kanonischer Status (höchste erreichte Stufe).
        if invoices:
            status = "berechnet"
        elif deliveries:
            status = "geliefert"
        elif order:
            status = "auftrag"
        else:
            status = "angebot"

        return {
            "found": True,
            "order_number": order["order_number"],
            "kunde": order.get("customer_name"),
            "kette": nodes,
            "luecken": luecken,
            "summary": {
                "stufen": len(nodes),
                "lieferscheine": len(deliveries),
                "rechnungen": len(invoices),
                "status": status,
                "vollstaendig": bool(deliveries and invoices),
                "offene_luecken": len(luecken),
            },
        }

    def list_orders(self, limit: int = 50) -> list[dict]:
        rows = self.db.execute(
            text(
                """
                SELECT o.doc_number AS order_number, o.status, o.total_gross AS total_amount, o.created_at,
                       (SELECT c.company_name FROM domain_crm.customers c
                         WHERE c.id = o.customer_id AND c.tenant_id = o.tenant_id LIMIT 1) AS customer_name,
                       (SELECT count(*) FROM domain_docflow.document_header_links k
                         JOIN domain_docflow.document_headers z ON z.id = k.to_header_id AND z.tenant_id = k.tenant_id
                         WHERE k.tenant_id = o.tenant_id AND k.from_header_id = o.id
                           AND k.relation_type = 'order_to_delivery' AND z.deleted_at IS NULL AND z.status NOT IN ('cancelled', 'reversed')) AS n_ls,
                       (SELECT count(*) FROM domain_docflow.document_header_links k
                         JOIN domain_docflow.document_headers z ON z.id = k.to_header_id AND z.tenant_id = k.tenant_id
                         WHERE k.tenant_id = o.tenant_id AND z.deleted_at IS NULL AND z.status NOT IN ('cancelled', 'reversed')
                           AND ((k.from_header_id = o.id AND k.relation_type = 'order_to_invoice')
                             OR (k.relation_type = 'delivery_to_invoice' AND k.from_header_id IN (
                                   SELECT kl.to_header_id FROM domain_docflow.document_header_links kl
                                    WHERE kl.tenant_id = o.tenant_id AND kl.from_header_id = o.id
                                      AND kl.relation_type = 'order_to_delivery')))) AS n_rg
                FROM domain_docflow.document_headers o
                WHERE o.tenant_id = :t AND o.doc_type = 'sales_order' AND o.deleted_at IS NULL
                ORDER BY o.created_at DESC LIMIT :lim
                """
            ),
            {"t": self.tenant_id, "lim": max(1, min(limit, 500))},
        ).mappings().all()
        out = []
        for r in rows:
            n_ls, n_rg = int(r["n_ls"]), int(r["n_rg"])
            out.append({
                "order_number": r["order_number"], "kunde": r["customer_name"], "status": r["status"],
                "betrag": _f(r["total_amount"]), "datum": _iso(r["created_at"]),
                "hat_lieferschein": n_ls > 0, "hat_rechnung": n_rg > 0,
                "vollstaendig": n_ls > 0 and n_rg > 0,
            })
        return out
