"""Service layer for the canonical Docflow command pipeline (DOCFLOW-P0-01..03)."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Optional
from uuid import NAMESPACE_URL, uuid4, uuid5

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.belegvertrag import BELEGARTEN
from app.core.exceptions import ConflictError, EntityNotFoundError, ValidationFailedError
from app.finance.steuerschluessel import Steuerklaerung, satz_des_schluessels, steuergruppen, vorsteuergruppen
from app.services.finance_belegbuchung import (
    buche_einkaufsgutschrift, buche_verkaufsgutschrift, storniere_eingangsrechnung,
)
from app.services.finance_eingangsrechnung_buchung import buche_eingangsrechnung
from app.services.customer_sales_eligibility import assert_customer_allowed_for_invoice
from app.services.sales_posting_service import SalesPostingService
from app.services.preisbezug_position import schreibe_preisbezug
from app.services.saatgut_position import schreibe_saatgut

# ── document-type constants ───────────────────────────────────────────────────

TRANSITIONS: dict[str, dict[str, str]] = {
    "sales_offer": {"sales_order": "offer_to_order"},
    # Strecke (Z2d-4, 08.12.2026): aus dem Auftrag die Streckenbestellung beim Lieferanten (Direktlieferung).
    "sales_order": {"sales_delivery": "order_to_delivery", "sales_invoice": "order_to_invoice",
                    "purchase_order": "order_to_drop_ship"},
    "sales_delivery": {"sales_invoice": "delivery_to_invoice"},
    "sales_invoice": {"sales_credit_memo": "invoice_to_credit_memo"},
    "pos_receipt": {"sales_invoice": "receipt_to_invoice", "pos_storno": "receipt_to_storno", "pos_retoure": "receipt_to_retoure"},
    "pos_retoure": {"sales_credit_memo": "retoure_to_credit_memo"},
    # Einkauf (seit 13.10.2026): dieselbe Kette in Gegenrichtung.
    "purchase_order": {"goods_receipt": "order_to_receipt", "purchase_invoice": "order_to_purchase_invoice"},
    "goods_receipt": {"purchase_invoice": "receipt_to_purchase_invoice"},
    "purchase_invoice": {"purchase_credit_memo": "purchase_invoice_to_credit_memo"},
}

# Folgebelege, die mehr als die Restmenge aufnehmen duerfen (BELEG-052: Ueberlieferung im Wareneingang).
UEBERLIEFERUNG_ERLAUBT: frozenset[str] = frozenset({"order_to_receipt"})

# Einkaufsbelege nehmen Vorsteuerschluessel; alles andere Umsatzsteuerschluessel.
EINKAUF_TYPES: frozenset[str] = frozenset({"purchase_order", "goods_receipt", "purchase_invoice", "purchase_credit_memo"})
# Rechnung aus dem Auftrag direkt oder aus dessen Lieferungen — nie beides (sonst waere die Menge doppelt fakturiert).
RECHNUNGSWEGE: dict[str, tuple[str, str, str]] = {
    # Auftragsart: (Folgeart Lieferung, Uebergang Auftrag->Rechnung, Uebergang Lieferung->Rechnung)
    "sales_order": ("sales_delivery", "order_to_invoice", "delivery_to_invoice"),
    "purchase_order": ("goods_receipt", "order_to_purchase_invoice", "receipt_to_purchase_invoice"),
}


def steuerrichtung(doc_type: str) -> str:
    return "einkauf" if doc_type in EINKAUF_TYPES else "verkauf"

DOC_PREFIX: dict[str, str] = {
    "sales_offer": "SOF",
    "sales_order": "SOR",
    "sales_delivery": "SDL",
    "sales_invoice": "SIV",
    "sales_credit_memo": "SCM",
    "pos_receipt": "POS",
    "pos_storno": "PST",
    "pos_retoure": "PRT",
    "purchase_order": "POR",
    "goods_receipt": "GRN",
    "purchase_invoice": "PIV",
    "purchase_credit_memo": "PCM",
}

POS_TYPES: frozenset[str] = frozenset({"pos_receipt", "pos_storno", "pos_retoure"})


# ── amount helpers ────────────────────────────────────────────────────────────

def _money(v: Decimal) -> Decimal:
    return v.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _qty(v: Decimal) -> Decimal:
    return v.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)


def _line_amounts(
    quantity: Decimal, unit_price: Decimal, discount_percent: Decimal, tax_rate: Decimal,
    price_unit_quantity: Decimal = Decimal("1"),
) -> tuple[Decimal, Decimal, Decimal]:
    """Positionsbetraege aus dem kaufmaennischen Rechenkern (app/core/kaufmaennisch.py)."""
    from app.core.kaufmaennisch import positionsbetraege

    b = positionsbetraege(quantity, unit_price, discount_percent, tax_rate, price_unit_quantity)
    return b.netto, b.steuer, b.brutto


@dataclass
class DocflowConvertRequestIntern:
    """Umwandlung aus einem Fachkommando heraus (ohne HTTP-Schema), gleiche Felder wie DocflowConvertRequest."""
    target_doc_type: str
    idempotency_key: str
    quantities_by_source_item_id: dict[str, float]
    created_by: Optional[str] = None
    expected_version: Optional[int] = None
    dry_run: bool = False
    supplier_id: Optional[str] = None


class DocflowService:
    def __init__(self, db: Session, tenant_id: str, akteur: Optional[str] = None) -> None:
        # Wer handelt: die Kennung aus der geprueften Anmeldung. Ist sie gesetzt, gilt sie fuer Statushistorie
        # und Protokoll — nicht das, was die Anfrage als ``*_by`` mitschickt.
        self.akteur = (akteur or "").strip() or None
        #: Kuerzel fuer den Belegkopf (organisation.bediener); setzt der Anlageweg aus der Anmeldung.
        self.bediener: Optional[str] = None
        self.db = db
        self.tenant_id = tenant_id

    def _assert_invoice_customer_allowed(self, customer_id: Any) -> None:
        if customer_id:
            assert_customer_allowed_for_invoice(self.db, self.tenant_id, str(customer_id))

    # ── reads ─────────────────────────────────────────────────────────────────

    def fetch_header(self, doc_id: str) -> Optional[dict[str, Any]]:
        row = self.db.execute(
            text("""
                SELECT * FROM domain_docflow.document_headers
                WHERE tenant_id = :tenant_id AND id = :id AND deleted_at IS NULL
            """),
            {"tenant_id": self.tenant_id, "id": doc_id},
        ).mappings().first()
        return dict(row) if row else None

    def fetch_items(self, doc_id: str) -> list[dict[str, Any]]:
        rows = self.db.execute(
            text("""
                SELECT * FROM domain_docflow.document_items
                WHERE tenant_id = :tenant_id AND header_id = :header_id
                ORDER BY line_number ASC
            """),
            {"tenant_id": self.tenant_id, "header_id": doc_id},
        ).mappings().all()
        return [dict(r) for r in rows]

    def fetch_pos_compliance(self, doc_id: str) -> Optional[dict[str, Any]]:
        row = self.db.execute(
            text("""
                SELECT * FROM domain_docflow.pos_receipt_compliance
                WHERE tenant_id = :tenant_id AND header_id = :header_id
            """),
            {"tenant_id": self.tenant_id, "header_id": doc_id},
        ).mappings().first()
        return dict(row) if row else None

    def list_documents(self, doc_type: Optional[str], limit: int) -> list[str]:
        """Returns list of doc IDs ordered by created_at DESC."""
        where = ["tenant_id = :tenant_id", "deleted_at IS NULL"]
        params: dict[str, Any] = {"tenant_id": self.tenant_id, "limit": limit}
        if doc_type:
            where.append("doc_type = :doc_type")
            params["doc_type"] = doc_type
        rows = self.db.execute(
            text(f"""
                SELECT id FROM domain_docflow.document_headers
                WHERE {" AND ".join(where)}
                ORDER BY created_at DESC LIMIT :limit
            """),  # nosec B608  # reviewed-safe: column names code-controlled, values parameterized
            params,
        ).mappings().all()
        return [str(r["id"]) for r in rows]

    def delete_draft_document(self, doc_id: str) -> None:
        header = self.fetch_header(doc_id)
        if not header:
            raise EntityNotFoundError("DocflowDocument", doc_id)
        if str(header.get("status") or "").lower() not in {"draft", "open"}:
            raise ValidationFailedError("Only draft/open documents can be deleted")
        posting = self.db.execute(
            text("""
                SELECT 1 FROM domain_docflow.document_postings
                WHERE tenant_id = :tenant_id AND header_id = :header_id
                LIMIT 1
            """),
            {"tenant_id": self.tenant_id, "header_id": doc_id},
        ).first()
        if posting:
            raise ValidationFailedError("Posted documents cannot be deleted")
        self._kommando("delete_draft")
        self.db.execute(
            text("""
                UPDATE domain_docflow.document_headers
                SET deleted_at = NOW(), updated_at = NOW(), doc_number = 'GELOESCHT-' || id::text
                WHERE tenant_id = :tenant_id AND id = :id AND deleted_at IS NULL
            """),
            {"tenant_id": self.tenant_id, "id": doc_id},
        )
        # Die Nummer geht in den Pool, damit der Kreis lueckenlos bleibt. Der geloeschte Kopf gibt sie dafuer frei:
        # uq_docflow_header_number gilt auch fuer geloeschte Koepfe, die naechste Anlage mit dieser Nummer scheiterte
        # sonst mit 500 (EK-07-Browserabnahme 26.12.2026). Die alte Nummer steht im Protokoll.
        from app.services.beleg_nummernreservierung import zurueckgeben

        zurueckgeben(self.db, self.tenant_id, doc_id)
        geloescht = {"status": header.get("status"), "doc_number": header.get("doc_number")}
        self._protokolliere("delete_draft", doc_id, geloescht)
        self.best_effort_audit(
            "docflow_delete_draft",
            "docflow_document",
            doc_id,
            geloescht,
        )
        self.db.commit()

    # ── bootstrap ─────────────────────────────────────────────────────────────

    def bootstrap_doc(self, doc_id: str) -> Optional[dict[str, Any]]:
        """Der Beleg, wenn es ihn in DocFlow gibt. Aus Altspeichern wird nichts mehr nachgeladen (BELEG-052)."""
        return self.fetch_header(doc_id)

    # ── number series ─────────────────────────────────────────────────────────

    def allocate_doc_number(self, doc_type: str, now: datetime) -> str:
        """Bare Zaehlerstufe. Belege ziehen Nummern ueber ``beleg_nummernreservierung`` (Pool zuerst, lueckenlos)."""
        from app.services.beleg_nummernreservierung import vom_zaehler

        return vom_zaehler(self.db, self.tenant_id, doc_type, now.year)[1]

    # ── idempotency ───────────────────────────────────────────────────────────

    def load_create_idempotency(self, idempotency_key: str) -> Optional[str]:
        row = self.db.execute(
            text("SELECT doc_id FROM domain_docflow.create_request_idempotency WHERE tenant_id=:t AND idempotency_key=:k"),
            {"t": self.tenant_id, "k": idempotency_key},
        ).mappings().first()
        return str(row["doc_id"]) if row and row.get("doc_id") else None

    def store_create_idempotency(self, idempotency_key: str, doc_id: str) -> None:
        self.db.execute(
            text("""
                INSERT INTO domain_docflow.create_request_idempotency
                (id, tenant_id, idempotency_key, doc_id, created_at)
                VALUES (:id, :tenant_id, :k, :doc_id, NOW())
                ON CONFLICT ON CONSTRAINT uq_docflow_create_idempotency DO NOTHING
            """),
            {"id": str(uuid4()), "tenant_id": self.tenant_id, "k": idempotency_key, "doc_id": doc_id},
        )

    def _wer(self, angabe: Optional[str]) -> Optional[str]:
        return self.akteur or angabe

    def _sperre(self, doc_id: str) -> None:
        """Sperrt den Beleg bis zum Ende der Transaktion: Zwei Kommandos auf demselben Beleg laufen nacheinander.

        Erst danach wird die Idempotenz geprueft — sonst saehen zwei gleichzeitige Wiederholungen beide „neu“.
        """
        self.db.execute(
            text("SELECT id FROM domain_docflow.document_headers WHERE id = :id AND tenant_id = :t FOR UPDATE"),
            {"id": doc_id, "t": self.tenant_id},
        )

    @staticmethod
    def _anfrage_hash(inhalt: Optional[dict[str, Any]]) -> Optional[str]:
        if inhalt is None:
            return None
        return hashlib.sha256(json.dumps(inhalt, sort_keys=True, default=str).encode("utf-8")).hexdigest()

    def load_idempotent_response(self, command_name: str, resource_id: str, idempotency_key: str,
                                 inhalt: Optional[dict[str, Any]] = None) -> Optional[dict[str, Any]]:
        """Die Antwort auf denselben Auftrag — oder ``None``. Derselbe Schluessel mit anderem Inhalt ist ein Konflikt."""
        row = self.db.execute(
            text("""
                SELECT response_payload, request_hash FROM domain_docflow.command_idempotency_keys
                WHERE tenant_id=:t AND command_name=:c AND resource_id=:r AND idempotency_key=:k
            """),
            {"t": self.tenant_id, "c": command_name, "r": resource_id, "k": idempotency_key},
        ).mappings().first()
        if not row or not row.get("response_payload"):
            return None
        neu = self._anfrage_hash(inhalt)
        if neu is not None and row.get("request_hash") and row["request_hash"] != neu:
            raise ConflictError(
                "Der Idempotenzschlüssel wurde bereits mit anderem Inhalt verwendet; für eine andere Anfrage einen neuen Schlüssel nehmen."
            )
        return dict(row["response_payload"])

    def store_idempotent_response(self, command_name: str, resource_id: str, idempotency_key: str,
                                  response_payload: dict[str, Any], inhalt: Optional[dict[str, Any]] = None) -> None:
        self.db.execute(
            text("""
                INSERT INTO domain_docflow.command_idempotency_keys
                (id, tenant_id, command_name, resource_id, idempotency_key, response_payload, request_hash, created_at)
                VALUES (:id, :t, :c, :r, :k, CAST(:p AS jsonb), :h, NOW())
                ON CONFLICT ON CONSTRAINT uq_docflow_command_idempotency
                DO UPDATE SET response_payload = EXCLUDED.response_payload, request_hash = EXCLUDED.request_hash
            """),
            {"id": str(uuid4()), "t": self.tenant_id, "c": command_name, "r": resource_id, "k": idempotency_key,
             "p": json.dumps(response_payload), "h": self._anfrage_hash(inhalt)},
        )

    def _protokolliere(self, command: str, doc_id: str, payload: dict[str, Any], *, akteur: Optional[str] = None) -> None:
        """Haelt das Kommando verbindlich fest — in dieser Transaktion. Scheitert der Eintrag, scheitert das Kommando.

        ``best_effort_audit`` spiegelt zusaetzlich ins zentrale Audit-Log, wo es eines gibt; verlassen kann sich
        der Beleg nur auf dieses Protokoll.
        """
        self.db.execute(
            text(
                "INSERT INTO domain_docflow.document_command_log (tenant_id, header_id, command, actor, payload) "
                "VALUES (:t, :h, :c, :a, CAST(:p AS jsonb))"
            ),
            {"t": self.tenant_id, "h": doc_id, "c": command, "a": akteur or self.akteur, "p": json.dumps(payload, default=str)},
        )

    def fetch_command_log(self, doc_id: str) -> list[dict[str, Any]]:
        zeilen = self.db.execute(
            text(
                "SELECT command, actor, payload, logged_at FROM domain_docflow.document_command_log "
                "WHERE tenant_id = :t AND header_id = :id ORDER BY logged_at, id"
            ),
            {"t": self.tenant_id, "id": doc_id},
        ).mappings().all()
        return [dict(z) for z in zeilen]

    # ── outbox & audit ────────────────────────────────────────────────────────

    def upsert_outbox_event(self, event_type: str, aggregate_id: str, payload: dict[str, Any]) -> str:
        event_id = str(uuid4())
        self.db.execute(
            text("""
                INSERT INTO outbox_events
                (id, event_type, aggregate_id, payload, timestamp, published, retry_count, tenant_id)
                VALUES (:id, :event_type, :aggregate_id, :payload, NOW(), FALSE, 0, :tenant_id)
            """),
            {"id": event_id, "event_type": event_type, "aggregate_id": aggregate_id, "payload": json.dumps(payload), "tenant_id": self.tenant_id},
        )
        return event_id

    def _kommando(self, name: str, grund: Optional[str] = None) -> None:
        """Nennt der Statushistorie Kommando und Grund dieser Transaktion.

        Die Historie selbst schreibt ein Trigger auf ``document_headers`` — sie kann nicht vergessen werden
        und nicht still ausfallen. Hier kommt nur dazu, *welches* Kommando den Wechsel ausloest.
        """
        self.db.execute(
            text("SELECT set_config('valeo.docflow_command', :n, true), set_config('valeo.docflow_reason', :g, true)"),
            {"n": name, "g": grund or ""},
        )

    # ── Freigabe (APPROVAL-001) ───────────────────────────────────────────────

    def _freigabe_vor_buchung(self, doc_id: str, header: dict[str, Any]) -> None:
        """Braucht die Buchung eine zweite Person, muss ihre Freigabe vorliegen — in jedem Zugang.

        Erst die Pruefung von Finance: Ein Beleg, der sich nicht buchen laesst, meldet das und nicht die fehlende
        Freigabe. Die Freigabe wird in dieser Transaktion verbraucht; scheitert die Buchung, bleibt sie erteilt.
        """
        art = str(header.get("doc_type") or "")
        variante = BELEGARTEN.get(art)
        if variante is None or not variante.bucht:
            return
        nummer = str(header["doc_number"])
        if variante.richtung == "einkauf":
            self._vorsteuergruppen_des_belegs(doc_id, nummer)
        else:
            self._steuergruppen_der_rechnung(doc_id, nummer)
        from app.services.docflow_freigabe import DocflowFreigabe
        DocflowFreigabe(self.db, self.tenant_id).verlange(header, "post", self.akteur)

    def _freigabe_vor_storno(self, header: dict[str, Any]) -> None:
        """Der Storno eines gebuchten Belegs braucht die Freigabe einer zweiten Person mit erhoehter Berechtigung."""
        art, stand = str(header.get("doc_type") or ""), str(header.get("status") or "")
        variante = BELEGARTEN.get(art)
        # Nur wo der Storno sachlich moeglich ist: Eine gebuchte Gutschrift wird noch gar nicht storniert.
        if variante is None or not variante.bucht or stand != "posted" or art.endswith("_credit_memo"):
            return
        from app.services.docflow_freigabe import DocflowFreigabe
        DocflowFreigabe(self.db, self.tenant_id).verlange(header, "reverse", self.akteur)

    def _aktive_folgebelege(self, doc_id: str, relation_type: str) -> int:
        return int(self.db.execute(
            text(
                """
                SELECT count(*) FROM domain_docflow.document_header_links k
                JOIN domain_docflow.document_headers z ON z.id = k.to_header_id AND z.tenant_id = k.tenant_id
                WHERE k.tenant_id = :t AND k.from_header_id = :f AND k.relation_type = :r
                  AND z.deleted_at IS NULL AND z.status NOT IN ('reversed', 'cancelled')
                """
            ),
            {"t": self.tenant_id, "f": doc_id, "r": relation_type},
        ).scalar() or 0)

    @staticmethod
    def _kein_kassenbon(source: dict[str, Any]) -> None:
        """Bons der Kasse werden nicht umgewandelt: Den Erloes bucht der Tagesabschluss - eine Rechnung oder Gutschrift
        daraus buchte ihn ein zweites Mal, und zwar als Forderung, obwohl bezahlt ist. Storno und Rueckgabe sind eigene
        Vorgaenge mit eigener TSE-Signatur (§ 2 KassenSichV, ADR kasse-neuaufbau-20261221)."""
        if source.get("source_system") == "kasse":
            raise ValidationFailedError(
                "Ein Kassenbon wird nicht umgewandelt: Seinen Erlös bucht der Tagesabschluss. Storno und Rückgabe "
                "brauchen eine eigene TSE-Signatur und laufen über die Kasse.")

    def _pruefe_rechnungsweg(self, doc_id: str, source_type: str, relation_type: str) -> None:
        """Ein Auftrag wird direkt fakturiert oder ueber seine Lieferungen — nicht beides.

        Die Restmenge gilt je Folgeart; ohne diese Regel liesse sich derselbe Auftrag einmal direkt und noch
        einmal ueber den Lieferschein berechnen.
        """
        for auftragsart, (lieferart, direkt, ueber_lieferung) in RECHNUNGSWEGE.items():
            if source_type == auftragsart and relation_type == direkt:
                if self._aktive_folgebelege(doc_id, TRANSITIONS[auftragsart][lieferart]):
                    raise ConflictError(
                        "Der Auftrag hat bereits Lieferungen; berechnet wird dann aus der Lieferung, nicht aus dem Auftrag."
                    )
            if source_type == lieferart and relation_type == ueber_lieferung:
                auftraege = self.db.execute(
                    text(
                        "SELECT from_header_id FROM domain_docflow.document_header_links "
                        "WHERE tenant_id = :t AND to_header_id = :z AND relation_type = :r"
                    ),
                    {"t": self.tenant_id, "z": doc_id, "r": TRANSITIONS[auftragsart][lieferart]},
                ).fetchall()
                for (auftrag_id,) in auftraege:
                    if self._aktive_folgebelege(str(auftrag_id), direkt):
                        raise ConflictError(
                            "Der Auftrag dieser Lieferung ist bereits direkt berechnet; eine zweite Rechnung aus der "
                            "Lieferung waere eine Doppelberechnung."
                        )

    def _bezugsnummer(self, doc_id: str, relation_type: str) -> Optional[str]:
        """Die Nummer des Belegs, aus dem dieser entstanden ist (Rechnung einer Gutschrift)."""
        return self.db.execute(
            text(
                "SELECT q.doc_number FROM domain_docflow.document_header_links k "
                "JOIN domain_docflow.document_headers q ON q.id = k.from_header_id AND q.tenant_id = k.tenant_id "
                "WHERE k.tenant_id = :t AND k.to_header_id = :z AND k.relation_type = :r LIMIT 1"
            ),
            {"t": self.tenant_id, "z": doc_id, "r": relation_type},
        ).scalar()

    def _vorsteuergruppen_des_belegs(self, doc_id: str, nummer: str) -> list[Any]:
        """Aufwand und Vorsteuer des Einkaufsbelegs je Steuerschluessel und Aufwandskonto — oder der Pruefgrund.

        Wie im Verkauf: Die Steuer je Gruppe ist die Summe der Positionssteuern des Belegs.
        """
        items = self.fetch_items(doc_id)
        # Gutschrift (Selbstfakturierung): Schluessel gueltig am Belegdatum = Lieferdatum - wie die Steuerfindung, die
        # ihn zum Lieferdatum gewaehlt hat (historischer § 24-Satz ueber eine Jahresgrenze).
        kopf = self.db.execute(text(
            "SELECT source_system, document_date FROM domain_docflow.document_headers WHERE tenant_id = :t AND id = :id"),
            {"t": self.tenant_id, "id": doc_id}).mappings().first() or {}
        stichtag = None
        if kopf.get("source_system") == "self_billing" and kopf.get("document_date") is not None:
            stichtag = kopf["document_date"].date() if hasattr(kopf["document_date"], "date") else kopf["document_date"]
        try:
            gruppen = vorsteuergruppen(self.db, self.tenant_id, [
                (int(i.get("line_number") or 0), i.get("tax_code"), i.get("tax_rate"),
                 Decimal(str(i.get("line_total_net") or 0)), i.get("expense_account"))
                for i in items
            ], stichtag)
        except Steuerklaerung as klaerung:
            raise ConflictError(f"Beleg {nummer} nicht gebucht, bitte prüfen: {klaerung}") from klaerung
        # Eine Position ohne eigenes Aufwandskonto gehoert zur Gruppe des Kontos ihres Steuerschluessels.
        schluesselkonto = {
            str(z[0]): (z[1] or "").strip()
            for z in self.db.execute(
                text("SELECT code, expense_account FROM domain_erp.tax_keys WHERE tenant_id = :t AND code = ANY(:codes)"),
                {"t": self.tenant_id, "codes": sorted({g.tax_code for g in gruppen})},
            ).fetchall()
        }
        for gruppe in gruppen:
            eigene = [
                i for i in items
                if str(i.get("tax_code") or "").strip() == gruppe.tax_code
                and ((i.get("expense_account") or "").strip() or schluesselkonto.get(gruppe.tax_code, "")) == gruppe.aufwandskonto
            ]
            gruppe.netto = _money(sum((Decimal(str(i.get("line_total_net") or 0)) for i in eigene), Decimal("0")))
            gruppe.steuer = _money(sum((Decimal(str(i.get("line_total_tax") or 0)) for i in eigene), Decimal("0")))
        return gruppen

    def umgewandelte_mengen(self, doc_id: str, relation_type: str) -> dict[str, Decimal]:
        """Je Quellposition die Menge, die schon in Folgebelege dieser Art gegangen ist.

        Stornierte, abgebrochene und geloeschte Folgebelege zaehlen nicht: Ihre Menge ist wieder frei.
        """
        zeilen = self.db.execute(
            text(
                """
                SELECT l.from_item_id, COALESCE(SUM(l.quantity_linked), 0)
                FROM domain_docflow.document_links l
                JOIN domain_docflow.document_headers z ON z.id = l.to_header_id AND z.tenant_id = l.tenant_id
                WHERE l.tenant_id = :t AND l.from_header_id = :f AND l.relation_type = :r
                  AND z.deleted_at IS NULL AND z.status NOT IN ('reversed', 'cancelled')
                GROUP BY l.from_item_id
                """
            ),
            {"t": self.tenant_id, "f": doc_id, "r": relation_type},
        ).fetchall()
        return {str(z[0]): Decimal(str(z[1])) for z in zeilen}

    def fetch_status_history(self, doc_id: str) -> list[dict[str, Any]]:
        zeilen = self.db.execute(
            text(
                """
                SELECT from_status, to_status, command, actor, reason, changed_at
                FROM domain_docflow.document_status_history
                WHERE tenant_id = :t AND header_id = :id ORDER BY changed_at, id
                """
            ),
            {"t": self.tenant_id, "id": doc_id},
        ).mappings().all()
        return [dict(z) for z in zeilen]

    def best_effort_audit(self, action: str, resource_type: str, resource_id: str, payload: dict[str, Any]) -> None:
        try:
            with self.db.begin_nested():
                self.db.execute(
                    text("""
                        INSERT INTO infrastructure.audit_log
                        (id, user_id, action, resource_type, resource_id, old_values, new_values, ip_address, user_agent, timestamp)
                        VALUES (CAST(:id AS uuid), NULL, :action, :resource_type, CAST(:resource_id AS uuid), '{}'::jsonb, CAST(:new_values AS jsonb), NULL, NULL, NOW())
                    """),
                    {
                        "id": str(uuid4()), "action": action, "resource_type": resource_type,
                        "resource_id": str(uuid5(NAMESPACE_URL, f"{resource_type}:{resource_id}")),
                        "new_values": json.dumps({"tenant_id": self.tenant_id, **payload}),
                    },
                )
        except Exception:  # noqa: BLE001 — Audit-Log-Eintrag fehlgeschlagen; Hauptoperation wird fortgesetzt
            pass

    # ── POS compliance ────────────────────────────────────────────────────────

    def upsert_pos_compliance(self, header_id: str, pos: Any) -> None:
        if pos is None:
            return
        self.db.execute(
            text("""
                INSERT INTO domain_docflow.pos_receipt_compliance
                (id, tenant_id, header_id, terminal_id, cash_register_id, transaction_type, payment_breakdown,
                 tse_transaction_id, tse_signature, tse_signature_counter, transaction_started_at, transaction_ended_at,
                 receipt_issued_at, dsfinvk_export_batch_id, correction_type, original_header_id, created_at, updated_at)
                VALUES (:id, :tenant_id, :header_id, :terminal_id, :cash_register_id, :transaction_type,
                 CAST(:payment_breakdown AS jsonb), :tse_transaction_id, :tse_signature, :tse_signature_counter,
                 :transaction_started_at, :transaction_ended_at, :receipt_issued_at, :dsfinvk_export_batch_id,
                 :correction_type, :original_header_id, NOW(), NOW())
                ON CONFLICT ON CONSTRAINT uq_pos_tse_header DO UPDATE SET
                  terminal_id=EXCLUDED.terminal_id, cash_register_id=EXCLUDED.cash_register_id,
                  transaction_type=EXCLUDED.transaction_type, payment_breakdown=EXCLUDED.payment_breakdown,
                  tse_transaction_id=EXCLUDED.tse_transaction_id, tse_signature=EXCLUDED.tse_signature,
                  tse_signature_counter=EXCLUDED.tse_signature_counter,
                  transaction_started_at=EXCLUDED.transaction_started_at, transaction_ended_at=EXCLUDED.transaction_ended_at,
                  receipt_issued_at=EXCLUDED.receipt_issued_at, dsfinvk_export_batch_id=EXCLUDED.dsfinvk_export_batch_id,
                  correction_type=EXCLUDED.correction_type, original_header_id=EXCLUDED.original_header_id, updated_at=NOW()
            """),
            {
                "id": str(uuid4()), "tenant_id": self.tenant_id, "header_id": header_id,
                "terminal_id": pos.terminal_id, "cash_register_id": pos.cash_register_id,
                "transaction_type": pos.transaction_type,
                "payment_breakdown": json.dumps(pos.payment_breakdown or {}),
                "tse_transaction_id": pos.tse_transaction_id, "tse_signature": pos.tse_signature,
                "tse_signature_counter": pos.tse_signature_counter,
                "transaction_started_at": pos.transaction_started_at,
                "transaction_ended_at": pos.transaction_ended_at,
                "receipt_issued_at": pos.receipt_issued_at,
                "dsfinvk_export_batch_id": pos.dsfinvk_export_batch_id,
                "correction_type": pos.correction_type, "original_header_id": pos.original_header_id,
            },
        )

    # ── line helpers ──────────────────────────────────────────────────────────

    def _steuer_der_position(
        self,
        nr: int,
        line: Any,
        saetze: dict[str, Decimal],
        richtung: str = "verkauf",
        am: Optional[date] = None,
    ) -> tuple[Optional[str], Decimal]:
        """Steuerschluessel und Satz der Position. Mit Schluessel kommt der Satz aus ``tax_keys``.

        Der Schluessel muss zur Belegart passen: Umsatzsteuerschluessel im Verkauf, Vorsteuerschluessel im Einkauf.
        ``am`` = Belegdatum fuer historische Schluesselgueltigkeit.
        """
        code = (getattr(line, "tax_code", None) or "").strip() or None
        angegeben = getattr(line, "tax_rate", None)
        if code is None:
            return None, Decimal(str(angegeben or 0))
        if code not in saetze:
            try:
                saetze[code] = satz_des_schluessels(self.db, self.tenant_id, code, richtung, am=am)
            except Steuerklaerung as klaerung:
                raise ValidationFailedError(f"Position {nr}: {klaerung}") from klaerung
        if angegeben is not None and Decimal(str(angegeben)) != saetze[code]:
            raise ValidationFailedError(
                f"Position {nr}: Steuersatz {Decimal(str(angegeben)).normalize():f} % widerspricht dem "
                f"Steuerschlüssel {code} ({saetze[code].normalize():f} %)."
            )
        return code, saetze[code]

    def _insert_items(
        self,
        header_id: str,
        items: list[Any],
        richtung: str = "verkauf",
        am: Optional[date] = None,
    ) -> tuple[Decimal, Decimal, Decimal]:
        total_net = total_tax = total_gross = Decimal("0")
        saetze: dict[str, Decimal] = {}
        kopf = self.fetch_header(header_id) if items else None
        for idx, line in enumerate(items, start=1):
            line = self._schluessel_aus_zuordnung(kopf, line)
            qty = _qty(Decimal(str(line.quantity)))
            price = Decimal(str(line.unit_price))
            discount = Decimal(str(line.discount_percent))
            price_unit_quantity = Decimal(str(getattr(line, "price_unit_quantity", None) or 1))
            tax_code, tax_rate = self._steuer_der_position(idx, line, saetze, richtung, am=am)
            line_net, line_tax, line_gross = _line_amounts(qty, price, discount, tax_rate, price_unit_quantity)
            total_net += line_net
            total_tax += line_tax
            total_gross += line_gross
            self.db.execute(
                text("""
                    INSERT INTO domain_docflow.document_items
                    (id, tenant_id, header_id, line_number, source_line_id, article_number, description, quantity, unit,
                     unit_price, price_unit_quantity, discount_percent, tax_code, tax_rate, line_total_net, line_total_tax, line_total_gross, batch_id, charge, expense_account, contract_ref, metadata, created_at, updated_at)
                    VALUES (:id, :tenant_id, :header_id, :line_number, NULL, :article_number, :description, :quantity, :unit,
                     :unit_price, :price_unit_quantity, :discount_percent, :tax_code, :tax_rate, :line_total_net, :line_total_tax, :line_total_gross, :batch_id, :charge, :expense_account, :contract_ref, CAST(:metadata AS jsonb), NOW(), NOW())
                """),
                {
                    "id": str(uuid4()), "tenant_id": self.tenant_id, "header_id": header_id,
                    "line_number": idx, "article_number": line.article_number, "description": line.description,
                    "quantity": qty, "unit": line.unit, "unit_price": price, "price_unit_quantity": price_unit_quantity, "discount_percent": discount,
                    "tax_code": tax_code, "tax_rate": tax_rate, "line_total_net": line_net, "line_total_tax": line_tax,
                    "line_total_gross": line_gross, "batch_id": getattr(line, "batch_id", None),
                    "charge": getattr(line, "charge", None),
                    "expense_account": (getattr(line, "expense_account", None) or "").strip() or None,
                    "contract_ref": self._kontrakt_der_position(idx, getattr(line, "contract_ref", None)),
                    "metadata": self._positionsmerkmale(idx, line),
                },
            )
        if items:
            schreibe_preisbezug(self.db, self.tenant_id, header_id)
            schreibe_saatgut(self.db, self.tenant_id, header_id)
        return total_net, total_tax, total_gross

    def _schluessel_aus_zuordnung(self, kopf: Optional[dict[str, Any]], line: Any) -> Any:
        """Position ohne Steuerschluessel: den der freigegebenen Steuerzuordnung uebernehmen (Wave D2). Ein gewaehlter
        Schluessel bleibt - Abweichungen meldet die Steuerpruefung.

        Ein mitgegebener Satz ohne Schluessel ist keine Steuerentscheidung (26.12.2026: per API angelegte Positionen
        behielten 0 % des Aufrufers, obwohl die Zuordnung 19 % ergab). 0 gilt als nicht angegeben, der Satz kommt aus
        dem Schluessel; ein anderer Satz bleibt stehen und wird gegen den Schluessel geprueft (Widerspruch = Fehler).
        """
        if kopf is None or (getattr(line, "tax_code", None) or "").strip():
            return line
        from app.finance.steuerfindung.beleg import schluesselvorschlag

        code = schluesselvorschlag(self.db, self.tenant_id, kopf, str(getattr(line, "article_number", "") or ""))
        if not code or not hasattr(line, "model_copy"):
            return line
        update: dict[str, Any] = {"tax_code": code}
        angegeben = getattr(line, "tax_rate", None)
        if angegeben is not None and Decimal(str(angegeben)) == 0:
            update["tax_rate"] = None
        return line.model_copy(update=update)

    def _positionsmerkmale(self, idx: int, line: Any) -> Optional[str]:
        """Merkmale ohne eigene Spalte (``metadata``): der Lagerplatz, geprueft gegen die Lager des Mandanten."""
        from app.services.beleg_positionsauswahl import lagerplatz_pruefen

        from app.finance.steuerfindung.kategorien import RC_TATBESTAENDE

        lagerplatz = lagerplatz_pruefen(self.db, self.tenant_id, idx, getattr(line, "lagerplatz", None))
        tatbestand = (getattr(line, "rc_tatbestand", None) or "").strip() or None
        if tatbestand and tatbestand not in {k for k, _l in RC_TATBESTAENDE}:
            raise ValidationFailedError(f"Position {idx}: § 13b-Tatbestand {tatbestand} ist nicht zulaessig.")
        merkmale = {k: v for k, v in (("lagerplatz", lagerplatz), ("rc_tatbestand", tatbestand)) if v}
        return json.dumps(merkmale) if merkmale else None

    def _steuerentscheidung_festhalten(self, doc_id: str, header: dict[str, Any], akteur: Optional[str] = None) -> None:
        """Steuerfindung je Position bei der Freigabe festhalten (Steuer-Wave C1): Entscheidung an der Position,
        Abweichungen zum gewaehlten Schluessel ins Belegprotokoll. Sperrt nicht (Verhaeltnismaessigkeit)."""
        from app.finance.steuerfindung.beleg import steuerpruefung

        pruefung = steuerpruefung(
            self.db, self.tenant_id, header, self.fetch_items(doc_id), meldedaten_festhalten=True,
        )
        for p in pruefung:
            self.db.execute(text(
                "UPDATE domain_docflow.document_items SET metadata = coalesce(metadata, '{}'::jsonb) || "
                "jsonb_build_object('steuerentscheidung', CAST(:e AS jsonb)) "
                "WHERE tenant_id = :t AND header_id = :h AND line_number = :n"),
                {"e": json.dumps(p), "t": self.tenant_id, "h": doc_id, "n": p["pos"]})
        from app.finance.steuerfindung.dreieck import rechnung_freigabefaehig

        rechnung_freigabefaehig(header, pruefung)
        abweichungen = [{k: v for k, v in p.items() if k != "zm_nachweis"} for p in pruefung if p["abweichung"]]
        if abweichungen:
            self._protokolliere("steuerpruefung", doc_id, {"abweichungen": abweichungen})
        # Ausstehender Nachweis (Gelangens-/Ausfuhrnachweis) mit Frist und Verantwortlichem - nur Verkaufsseite,
        # auch fuer den Lieferschein ohne Preise.
        from app.core.belegvertrag import BELEGARTEN
        from app.finance.steuerfindung.beleg import nachweisbedarf
        from app.finance.steuerfindung.nachweise import anlegen

        variante = BELEGARTEN.get(str(header.get("doc_type")))
        art = nachweisbedarf(self.db, self.tenant_id, header) if variante and variante.richtung == "verkauf" else None
        if art:
            anlegen(self.db, self.tenant_id, header, art, akteur)

    def _streckenpositionen(self, auswahl: list[dict[str, Any]], am: date) -> list[dict[str, Any]]:
        """Auftragspositionen als Positionen der Streckenbestellung: Einkaufsseite statt Verkaufsseite.

        Preis = Einkaufspreis des Artikelstamms als Vorschlag (sonst 0 - die Bewertung der Lieferung wird dann
        Klaerung, nie eine Nullbewertung); Vorsteuerschluessel des Artikels; kein Verkaufskontrakt, kein Rabatt.
        """
        neu = []
        saetze: dict[str, Decimal] = {}
        for eintrag in auswahl:
            src = dict(eintrag["item"])
            artikel = self.db.execute(text(
                "SELECT purchase_price, steuerschluessel_einkauf FROM domain_inventory.articles WHERE tenant_id = :t "
                "AND article_number = :nr"), {"t": self.tenant_id, "nr": src.get("article_number")}).mappings().first()
            code = (artikel or {}).get("steuerschluessel_einkauf") or None
            satz = Decimal(0)
            if code:
                if code not in saetze:
                    try:
                        saetze[code] = satz_des_schluessels(self.db, self.tenant_id, str(code), "einkauf", am=am)
                    except Steuerklaerung:
                        saetze[code], code = Decimal(0), None
                satz = saetze.get(code, Decimal(0)) if code else Decimal(0)
            src.update(unit_price=Decimal(str((artikel or {}).get("purchase_price") or 0)), tax_code=code,
                       tax_rate=satz, contract_ref=None, discount_percent=Decimal(0))
            neu.append({**eintrag, "item": src})
        return neu

    def _kontrakt_der_position(self, idx: int, nummer: Optional[str]) -> Optional[str]:
        """Ein Kontraktbezug muss ein offener Kontrakt des Mandanten sein - sonst Pruefgrund, nicht stilles Verwerfen."""
        nummer = (nummer or "").strip()
        if not nummer:
            return None
        stand = self.db.execute(text(
            "SELECT status FROM domain_ops.kon_contract WHERE tenant_id = :t AND contract_no = :nr"),
            {"t": self.tenant_id, "nr": nummer}).scalar()
        if stand is None:
            raise ValidationFailedError(f"Position {idx}: Kontrakt {nummer} ist im Mandanten nicht bekannt.")
        if stand != "OFFEN":
            raise ValidationFailedError(f"Position {idx}: Kontrakt {nummer} ist nicht offen ({stand}).")
        return nummer

    def _kontrakt_abrufe_buchen(self, header: dict[str, Any], akteur: Optional[str]) -> None:
        """Lieferschein freigegeben: je Position mit Kontrakt ein Abruf (``kon_contract_movement``) in derselben
        Transaktion. Menge in der Kontrakteinheit (agrar_units); ueber die Restmenge nur mit erlaubter Mehrlieferung."""
        from app.core.agrar_units import globaler_faktor

        for item in self.fetch_items(str(header["id"])):
            nummer = item.get("contract_ref")
            if not nummer:
                continue
            kontrakt = self.db.execute(text(
                "SELECT contract_id, unit, total_quantity, allow_overdelivery, status FROM domain_ops.kon_contract "
                "WHERE tenant_id = :t AND contract_no = :nr FOR UPDATE"), {"t": self.tenant_id, "nr": nummer}).mappings().first()
            if not kontrakt or kontrakt["status"] != "OFFEN":
                raise ValidationFailedError(f"Position {item['line_number']}: Kontrakt {nummer} ist nicht offen.")
            faktor = Decimal("1") if (item.get("unit") or kontrakt["unit"]) == kontrakt["unit"] else \
                globaler_faktor(item.get("unit") or "", kontrakt["unit"] or "")
            if faktor is None:
                raise ValidationFailedError(
                    f"Position {item['line_number']}: {item.get('unit')} laesst sich nicht in die Kontrakteinheit "
                    f"{kontrakt['unit']} umrechnen.")
            menge = Decimal(str(item["quantity"])) * faktor
            schon = Decimal(str(self.db.execute(text(
                "SELECT COALESCE(SUM(quantity), 0) FROM domain_ops.kon_contract_movement "
                "WHERE tenant_id = :t AND contract_id = :k AND NOT COALESCE(is_archived, false) "
                "AND NOT COALESCE(is_storniert, false)"),
                {"t": self.tenant_id, "k": kontrakt["contract_id"]}).scalar() or 0))
            rest = Decimal(str(kontrakt["total_quantity"] or 0)) - schon
            if menge > rest and not kontrakt["allow_overdelivery"]:
                raise ValidationFailedError(
                    f"Position {item['line_number']}: Abruf {menge} {kontrakt['unit']} ueber der Restmenge "
                    f"{rest} {kontrakt['unit']} von Kontrakt {nummer}.")
            from app.services.kontrakt_movement_sync import _find_matching_line

            linie = _find_matching_line(self.db, self.tenant_id, kontrakt["contract_id"], item.get("article_number"))
            self.db.execute(text("""
                INSERT INTO domain_ops.kon_contract_movement
                    (movement_id, contract_id, line_id, delivery_note_no, movement_date, quantity, unit_price,
                     is_invoiced, is_archived, is_storniert, tenant_id, created_by)
                VALUES (:id, :k, :linie, :ls, NOW(), :menge, :preis, false, false, false, :t, :von)
            """), {"id": str(uuid4()), "k": kontrakt["contract_id"], "linie": linie.line_id if linie else None,
                   "ls": str(header["doc_number"]), "menge": menge,
                   "preis": Decimal(str(item.get("unit_price") or 0)) / (faktor or 1), "t": self.tenant_id,
                   "von": akteur})

    # ── commands ──────────────────────────────────────────────────────────────

    def create_document(self, payload: Any) -> str:
        return str(self.create_document_snapshot(payload)['header']['id'])

    def create_document_snapshot(self, payload: Any) -> dict[str, Any]:
        from app.services.docflow_create_command import create_snapshot
        return create_snapshot(self, payload)

    def update_document(self, doc_id: str, payload: Any) -> dict[str, Any]:
        from app.services.docflow_update_command import update_document
        return update_document(self, doc_id, payload)

    def release(self, doc_id: str, idempotency_key: str, expected_version: Optional[int], released_by: Optional[str],
                *, commit: bool = True) -> dict[str, Any]:
        """``commit=False``: Teil einer umfassenden Transaktion (Erntefreigabe erzeugt ihre Gutschrift); der Aufrufer
        schreibt fest oder rollt zurueck."""
        self._sperre(doc_id)
        cached = self.load_idempotent_response("release", doc_id, idempotency_key, {})
        if cached:
            # Die Belegsperre nicht ueber die Rueckkehr hinaus halten: Der naechste Aufruf wartete sonst darauf.
            # Ohne eigenen Abschluss gehoert die Transaktion dem Aufrufer - sie wird hier nicht zurueckgerollt.
            if commit:
                self.db.rollback()
            return {**cached, "idempotent_hit": True}
        header = self.fetch_header(doc_id)
        if not header:
            raise EntityNotFoundError("DocflowDocument", doc_id)
        if expected_version and int(header.get("version") or 1) != expected_version:
            raise ConflictError("Version conflict")
        if str(header.get("status")) != "draft":
            raise ValidationFailedError("Nur Dokumente im Status Entwurf (draft) können freigegeben werden")
        now = datetime.now(timezone.utc)
        self._kommando("release")
        # Pflanzenschutz (ADR artikelvarianten-katalogquellen-20261215, Punkt 23): ein nicht mehr verkehrsfaehiges
        # Mittel sperrt die Freigabe von Auftrag, Lieferschein, Rechnung und Bon; Hinweise sperren nicht.
        from app.services.psm_fristen import freigabe_pruefen

        freigabe_pruefen(self.db, self.tenant_id, doc_id)
        # Sachkunde des Erwerbers (Paragraf 23 Abs. 1 PflSchG, Schritt P1): Mittel nur fuer die berufliche Anwendung
        # sperren Lieferschein, Bon und Rechnung ohne Nachweis; die Pruefentscheidung wird am Beleg festgehalten.
        from app.services import psm_sachkunde

        psm_sachkunde.freigabe_pruefen(self.db, self.tenant_id, doc_id,
                                       self._wer(released_by) or "Freigabe ohne Benutzerangabe")
        # Fremde Waehrung: steuerlichen Kurs und Euro-Betraege festhalten (§ 16 Abs. 6 UStG, beleg_umrechnung); fehlt
        # der BMF-Monatskurs noch, ist die Umrechnung vorlaeufig - die Freigabe wird nicht gesperrt.
        from app.services.beleg_umrechnung import umrechnung

        umgerechnet = umrechnung(self.db, self.tenant_id, header)
        # Die beim Einstieg reservierte und an den Entwurf gebundene Nummer bleibt (Nutzervorgabe 02.12.2026).
        from app.services.beleg_nummernreservierung import vergeben

        new_number = vergeben(self.db, self.tenant_id, doc_id, str(header.get("doc_type") or ""), now)
        self.db.execute(
            text("UPDATE domain_docflow.document_headers SET doc_number=:doc_number, status='open', updated_at=NOW(), version=version+1, updated_by=:updated_by, "
                 "bausteine = CASE WHEN CAST(:umrechnung AS jsonb) IS NULL THEN bausteine "
                 "ELSE coalesce(bausteine, '{}'::jsonb) || jsonb_build_object('umrechnung', CAST(:umrechnung AS jsonb)) END "
                 "WHERE id=:id AND tenant_id=:tenant_id"),
            {"id": doc_id, "tenant_id": self.tenant_id, "doc_number": new_number, "updated_by": self._wer(released_by),
             "umrechnung": json.dumps(umgerechnet) if umgerechnet else None},
        )
        if str(header.get("doc_type")) == "sales_delivery":
            self._kontrakt_abrufe_buchen({**header, "doc_number": new_number}, self._wer(released_by))
        self._steuerentscheidung_festhalten(doc_id, {**header, "doc_number": new_number}, self._wer(released_by))
        response = {"command": "release", "source_doc_id": doc_id, "target_doc_id": None, "status": "ok",
                    "payload": {"doc_number": new_number, "doc_type": str(header.get("doc_type") or "")}}
        self.store_idempotent_response("release", doc_id, idempotency_key, response, {})
        self._protokolliere("release", doc_id, {"doc_number": new_number})
        self.best_effort_audit("docflow_release", "docflow_document", doc_id, {"doc_number": new_number, "released_by": self._wer(released_by)})
        if commit:
            self.db.commit()
        else:
            self.db.flush()
        return response

    def confirm(self, doc_id: str, idempotency_key: str, expected_version: Optional[int],
                confirmed_by: Optional[str] = None) -> dict[str, Any]:
        """Auftragsbestaetigung: ein freigegebener Auftrag (``open``) wird ``confirmed`` (BELEG-052, 09.11.2026).

        Nur Verkaufsauftraege. Folgebelege und Storno bleiben danach moeglich; Loeschen und Bearbeiten nicht.
        """
        self._sperre(doc_id)
        cached = self.load_idempotent_response("confirm", doc_id, idempotency_key, {})
        if cached:
            self.db.rollback()
            return {**cached, "idempotent_hit": True}
        header = self.fetch_header(doc_id)
        if not header:
            raise EntityNotFoundError("DocflowDocument", doc_id)
        if expected_version and int(header.get("version") or 1) != expected_version:
            raise ConflictError("Version conflict")
        if str(header.get("doc_type")) != "sales_order":
            raise ValidationFailedError("Bestätigt wird nur ein Verkaufsauftrag.")
        if str(header.get("status")) != "open":
            raise ValidationFailedError("Bestätigt wird nur ein freigegebener, offener Auftrag.")
        self._kommando("confirm")
        self.db.execute(
            text("UPDATE domain_docflow.document_headers SET status='confirmed', updated_at=NOW(), version=version+1, "
                 "updated_by=:updated_by WHERE id=:id AND tenant_id=:tenant_id"),
            {"id": doc_id, "tenant_id": self.tenant_id, "updated_by": self._wer(confirmed_by)},
        )
        response = {"command": "confirm", "source_doc_id": doc_id, "target_doc_id": None, "status": "ok",
                    "payload": {"doc_number": str(header["doc_number"]), "doc_type": "sales_order"}}
        self.store_idempotent_response("confirm", doc_id, idempotency_key, response, {})
        self._protokolliere("confirm", doc_id, {"doc_number": str(header["doc_number"])})
        self.best_effort_audit("docflow_confirm", "docflow_document", doc_id,
                               {"doc_number": str(header["doc_number"]), "confirmed_by": self._wer(confirmed_by)})
        self.db.commit()
        return response

    def einlagern(self, doc_id: str, lager: str, idempotency_key: str, expected_version: Optional[int],
                  eingelagert_von: Optional[str] = None, *, commit: bool = True) -> dict[str, Any]:
        """Wareneingang eingelagert: Zugang je Position ins Lager, Beleg ``completed`` (BELEG-052 Phase 3b).

        Nur ein freigegebener Wareneingang (``open``). Bestand und Belegstand gelten zusammen; ``commit=False`` laesst
        die Transaktion beim Aufrufer (Wareneingang aus dem Anlieferavis).
        """
        from app.services.docflow_lagerzugang import buche_lagerzugang

        self._sperre(doc_id)
        cached = self.load_idempotent_response("store", doc_id, idempotency_key, {"lager": lager})
        if cached:
            if commit:
                self.db.rollback()
            return {**cached, "idempotent_hit": True}
        header = self.fetch_header(doc_id)
        if not header or str(header.get("doc_type")) != "goods_receipt":
            raise EntityNotFoundError("DocflowDocument", doc_id)
        if expected_version and int(header.get("version") or 1) != expected_version:
            raise ConflictError("Version conflict")
        if str(header.get("status")) != "open":
            raise ValidationFailedError("Eingelagert wird nur ein freigegebener Wareneingang.")
        from app.finance.we_re import bestellung_der_lieferung, ist_direktlieferung

        if ist_direktlieferung(bestellung_der_lieferung(self.db, self.tenant_id, doc_id)):
            raise ValidationFailedError("Direktlieferung (Strecke) wird nicht eingelagert - kein eigener Bestand; "
                                        "Streckenlieferung bestaetigen.")
        wer = self._wer(eingelagert_von)
        lager_id = buche_lagerzugang(self.db, self.tenant_id, header, self.fetch_items(doc_id), lager, wer)
        self._kommando("store", f"Lager {lager}")
        self.db.execute(
            text("UPDATE domain_docflow.document_headers SET status='completed', updated_at=NOW(), version=version+1, "
                 "updated_by=:wer, bausteine = COALESCE(bausteine, '{}'::jsonb) || jsonb_build_object('lager', "
                 "jsonb_build_object('lager', CAST(:lager AS text))) WHERE id=:id AND tenant_id=:tenant_id"),
            {"id": doc_id, "tenant_id": self.tenant_id, "wer": wer, "lager": lager},
        )
        response = {"command": "store", "source_doc_id": doc_id, "target_doc_id": None, "status": "ok",
                    "payload": {"doc_number": header.get("doc_number"), "warehouse_id": lager_id}}
        self.store_idempotent_response("store", doc_id, idempotency_key, response, {"lager": lager})
        self._protokolliere("store", doc_id, {"lager": lager_id})
        if commit:
            self.db.commit()
        return response

    #: Folgebelege, die Positionen aus mehreren Quellen sammeln duerfen (Sammelrechnung, 08.12.2026).
    SAMMELBAR: frozenset[str] = frozenset({"receipt_to_purchase_invoice", "delivery_to_invoice"})

    def quelle_uebernehmen(self, ziel_id: str, quelle_id: str, mengen: Optional[dict[str, Any]],
                           idempotency_key: str, uebernommen_von: Optional[str] = None,
                           expected_version: Optional[int] = None) -> dict[str, Any]:
        """Sammelrechnung (08.12.2026): Positionen eines weiteren Vorgaengerbelegs in einen **ungebuchten** Folgebeleg
        uebernehmen - mehrere Wareneingaenge in eine Eingangsrechnung, mehrere Lieferscheine in eine Ausgangsrechnung.

        Gleiche Belegkette, gleicher Partner, gleiche Waehrung; Restmengen und Rechnungsweg wie bei der Umwandlung,
        Positions- und Kopfverknuepfung je Quelle. Leitbild ERPNext ‚Get Items From' (nur Konzept).
        """
        self._sperre(ziel_id)
        inhalt = {"quelle": quelle_id, "mengen": {str(k): str(Decimal(str(v)).normalize())
                                                   for k, v in (mengen or {}).items()}}
        cached = self.load_idempotent_response("quelle_uebernehmen", ziel_id, idempotency_key, inhalt)
        if cached:
            self.db.rollback()
            return {**cached, "idempotent_hit": True}
        ziel = self.fetch_header(ziel_id)
        if not ziel:
            raise EntityNotFoundError("DocflowDocument", ziel_id)
        if expected_version and int(ziel.get("version") or 1) != expected_version:
            raise ConflictError("Version conflict")
        # Die Maske erlaubt Kennung oder Nummer. Dieselbe Zeile auflösen und sperren,
        # bevor wir Restmengen lesen. Nummern sind nur je Belegart eindeutig.
        treffer = self.db.execute(text("""
            SELECT * FROM domain_docflow.document_headers
            WHERE tenant_id = :t AND deleted_at IS NULL AND (id = :ref OR doc_number = :ref)
            ORDER BY (id = :ref) DESC, id LIMIT 2 FOR UPDATE
        """), {"t": self.tenant_id, "ref": quelle_id}).mappings().all()
        if not treffer:
            raise EntityNotFoundError("DocflowDocument", quelle_id)
        if len(treffer) > 1 and str(treffer[0]["id"]) != quelle_id:
            raise ConflictError("Belegnummer ist mehrdeutig. Bitte die interne Kennung verwenden.")
        quelle = dict(treffer[0])
        quelle_id = str(quelle["id"])
        relation = TRANSITIONS.get(str(quelle["doc_type"]), {}).get(str(ziel["doc_type"]))
        if relation not in self.SAMMELBAR:
            raise ValidationFailedError(f"Sammeln ist fuer {quelle['doc_type']} -> {ziel['doc_type']} nicht vorgesehen.")
        if str(ziel.get("status")) not in {"draft", "open"}:
            raise ValidationFailedError("Gesammelt wird nur in einen ungebuchten Folgebeleg.")
        for feld in ("supplier_id", "customer_id"):
            if str(ziel.get(feld) or "") != str(quelle.get(feld) or ""):
                raise ValidationFailedError("Sammelbeleg und Quelle gehoeren zu verschiedenen Partnern.")
        if (ziel.get("currency") or "EUR") != (quelle.get("currency") or "EUR"):
            raise ValidationFailedError("Sammelbeleg und Quelle haben verschiedene Waehrungen.")
        if self.db.execute(text("SELECT 1 FROM domain_docflow.document_header_links WHERE tenant_id = :t "
                                "AND from_header_id = :q AND to_header_id = :z"),
                           {"t": self.tenant_id, "q": quelle_id, "z": ziel_id}).first():
            raise ConflictError("Diese Quelle ist schon in den Sammelbeleg uebernommen.")
        self._pruefe_rechnungsweg(quelle_id, str(quelle["doc_type"]), relation)
        schon = self.umgewandelte_mengen(quelle_id, relation)
        auswahl: list[tuple[dict[str, Any], Decimal]] = []
        for item in self.fetch_items(quelle_id):
            rest = max(Decimal(str(item.get("quantity") or 0)) - schon.get(str(item["id"]), Decimal(0)), Decimal(0))
            menge = rest if mengen is None else Decimal(str(mengen.get(str(item["id"]), 0)))
            if menge > rest:
                raise ValidationFailedError(f"Position {item.get('line_number')}: Menge {_qty(menge).normalize():f} "
                                            f"uebersteigt die Restmenge {_qty(rest).normalize():f}.")
            if menge > 0:
                auswahl.append((item, _qty(menge)))
        if not auswahl:
            raise ConflictError("Die Quelle hat keine offene Restmenge.")
        naechste = int(self.db.execute(text("SELECT coalesce(max(line_number), 0) FROM domain_docflow.document_items "
                                            "WHERE tenant_id = :t AND header_id = :z"),
                                       {"t": self.tenant_id, "z": ziel_id}).scalar()) + 1
        self._kommando("quelle_uebernehmen", f"aus {quelle['doc_type']} {quelle.get('doc_number')}")
        self.db.execute(text("""
            INSERT INTO domain_docflow.document_header_links (id, tenant_id, from_header_id, to_header_id, relation_type,
                created_at) VALUES (:id, :t, :q, :z, :r, NOW())
        """), {"id": str(uuid4()), "t": self.tenant_id, "q": quelle_id, "z": ziel_id, "r": relation})
        for zeile, (src, menge) in enumerate(auswahl, start=naechste):
            netto, steuer, brutto = _line_amounts(menge, Decimal(str(src.get("unit_price") or 0)),
                                                  Decimal(str(src.get("discount_percent") or 0)),
                                                  Decimal(str(src.get("tax_rate") or 0)),
                                                  Decimal(str(src.get("price_unit_quantity") or 1)))
            neu_id = str(uuid4())
            self.db.execute(text("""
                INSERT INTO domain_docflow.document_items
                (id, tenant_id, header_id, line_number, source_line_id, article_number, description, quantity, unit,
                 unit_price, price_unit_quantity, discount_percent, tax_code, tax_rate, line_total_net, line_total_tax,
                 line_total_gross, expense_account, batch_id, charge, contract_ref, metadata, created_at, updated_at)
                VALUES (:id, :t, :z, :nr, :src, :art, :beschr, :menge, :einheit, :preis, :pe, :rabatt, :code, :satz,
                        :netto, :steuer, :brutto, :konto, :batch, :charge, :kontrakt, CAST(:meta AS jsonb), NOW(), NOW())
            """), {"id": neu_id, "t": self.tenant_id, "z": ziel_id, "nr": zeile, "src": str(src["id"]),
                   "art": src.get("article_number") or "", "beschr": src.get("description"), "menge": menge,
                   "einheit": src.get("unit"), "preis": Decimal(str(src.get("unit_price") or 0)),
                   "pe": Decimal(str(src.get("price_unit_quantity") or 1)),
                   "rabatt": Decimal(str(src.get("discount_percent") or 0)), "code": src.get("tax_code"),
                   "satz": Decimal(str(src.get("tax_rate") or 0)), "netto": netto, "steuer": steuer, "brutto": brutto,
                   "konto": src.get("expense_account"), "batch": src.get("batch_id"), "charge": src.get("charge"),
                   "kontrakt": src.get("contract_ref"),
                   "meta": json.dumps({"converted_from": str(src["id"]), "gesammelt_aus": quelle_id})})
            self.db.execute(text("""
                INSERT INTO domain_docflow.document_links (id, tenant_id, from_header_id, to_header_id, relation_type,
                    from_item_id, to_item_id, quantity_linked, created_at)
                VALUES (:id, :t, :q, :z, :r, :von, :nach, :menge, NOW())
            """), {"id": str(uuid4()), "t": self.tenant_id, "q": quelle_id, "z": ziel_id, "r": relation,
                   "von": str(src["id"]), "nach": neu_id, "menge": menge})
        self.db.execute(text("""
            UPDATE domain_docflow.document_headers h SET
                total_net = s.n, total_tax = s.st, total_gross = s.b, version = h.version + 1, updated_at = NOW(),
                updated_by = :wer
            FROM (SELECT coalesce(sum(line_total_net), 0) AS n, coalesce(sum(line_total_tax), 0) AS st,
                         coalesce(sum(line_total_gross), 0) AS b
                  FROM domain_docflow.document_items WHERE tenant_id = :t AND header_id = :z) s
            WHERE h.tenant_id = :t AND h.id = :z
        """), {"t": self.tenant_id, "z": ziel_id, "wer": self._wer(uebernommen_von)})
        schreibe_preisbezug(self.db, self.tenant_id, ziel_id)
        schreibe_saatgut(self.db, self.tenant_id, ziel_id)
        response = {"command": "quelle_uebernehmen", "source_doc_id": quelle_id, "target_doc_id": ziel_id,
                    "status": "ok", "payload": {"positionen": len(auswahl), "relation_type": relation}}
        self.store_idempotent_response("quelle_uebernehmen", ziel_id, idempotency_key, response, inhalt)
        self._protokolliere("quelle_uebernehmen", ziel_id, {"quelle": quelle_id, "positionen": len(auswahl)})
        self.db.commit()
        return response

    def position_korrigieren(self, doc_id: str, item_id: str, *, unit_price: Optional[Decimal] = None,
                             quantity: Optional[Decimal] = None, expected_version: Optional[int] = None,
                             grund: str, korrigiert_von: Optional[str] = None, commit: bool = True) -> dict[str, Any]:
        """Positionsbezogene Fachkorrektur (Z2d-2, 08.12.2026): Preis und/oder Menge einer Position eines Entwurfs oder
        einer freigegebenen, ungebuchten Eingangsrechnung; der Bezug zur Vorgaengerposition bleibt (Preis laut
        Lieferantenrechnung, Mengenabweichung). Statushistorie und Belegprotokoll halten vorher/nachher fest.

        Bis dahin liess sich eine aus Lieferung oder Bestellung erzeugte Position nicht aendern - die tatsaechliche
        Rechnung war nicht erfassbar, ohne den Bezug zur Lieferung zu verlieren.
        """
        if unit_price is None and quantity is None:
            raise ValidationFailedError("Preis oder Menge angeben.")
        if (unit_price is not None and unit_price < 0) or (quantity is not None and quantity <= 0):
            raise ValidationFailedError("Preis darf nicht negativ, Menge muss positiv sein.")
        self._sperre(doc_id)
        header = self.fetch_header(doc_id)
        if not header:
            raise EntityNotFoundError("DocflowDocument", doc_id)
        if expected_version and int(header.get("version") or 1) != expected_version:
            raise ConflictError("Version conflict")
        stand, art = str(header.get("status")), str(header.get("doc_type"))
        # Eingangsbelege werden zwischen Freigabe und Buchung geprueft (Rechnungspruefung): dort gilt der Preis der
        # Lieferantenrechnung. Ausgangsbelege und alle gebuchten Belege bleiben unveraenderlich.
        if not (stand == "draft" or (stand == "open" and art in {"purchase_invoice", "purchase_credit_memo",
                                                                  "purchase_order"})):
            raise ValidationFailedError("Positionen werden nur im Entwurf oder in einer ungebuchten Eingangsrechnung "
                                        "korrigiert.")
        pos = next((i for i in self.fetch_items(doc_id) if str(i["id"]) == str(item_id)), None)
        if not pos:
            raise EntityNotFoundError("DocflowItem", item_id)
        menge = _qty(Decimal(str(quantity if quantity is not None else pos["quantity"])))
        preis = Decimal(str(unit_price if unit_price is not None else pos["unit_price"]))
        netto, steuer, brutto = _line_amounts(menge, preis, Decimal(str(pos.get("discount_percent") or 0)),
                                              Decimal(str(pos.get("tax_rate") or 0)),
                                              Decimal(str(pos.get("price_unit_quantity") or 1)))
        wer = self._wer(korrigiert_von)
        self._kommando("position_korrigieren", grund)
        self.db.execute(text(
            "UPDATE domain_docflow.document_items SET quantity = :m, unit_price = :p, line_total_net = :n, "
            "line_total_tax = :s, line_total_gross = :b, updated_at = NOW() WHERE tenant_id = :t AND id = :id"),
            {"m": menge, "p": preis, "n": netto, "s": steuer, "b": brutto, "t": self.tenant_id, "id": item_id})
        self.db.execute(text("""
            UPDATE domain_docflow.document_headers h SET
                total_net = s.n, total_tax = s.st, total_gross = s.b, version = h.version + 1, updated_at = NOW(),
                updated_by = :wer
            FROM (SELECT coalesce(sum(line_total_net), 0) AS n, coalesce(sum(line_total_tax), 0) AS st,
                         coalesce(sum(line_total_gross), 0) AS b
                  FROM domain_docflow.document_items WHERE tenant_id = :t AND header_id = :id) s
            WHERE h.tenant_id = :t AND h.id = :id
        """), {"t": self.tenant_id, "id": doc_id, "wer": wer})
        schreibe_preisbezug(self.db, self.tenant_id, doc_id)
        schreibe_saatgut(self.db, self.tenant_id, doc_id)
        vorher = {"menge": str(pos["quantity"]), "preis": str(pos["unit_price"])}
        self._protokolliere("position_korrigieren", doc_id, {"position": item_id, "vorher": vorher,
                                                             "nachher": {"menge": str(menge), "preis": str(preis)},
                                                             "grund": grund})
        if commit:
            self.db.commit()
        return {"command": "position_korrigieren", "source_doc_id": doc_id, "target_doc_id": None, "status": "ok",
                "payload": {"position": item_id, "netto": str(netto), "steuer": str(steuer), "brutto": str(brutto)}}

    def positionen_korrigieren(self, doc_id: str, positionen: list[dict[str, Any]], *, grund: str,
                               expected_version: Optional[int] = None, idempotency_key: Optional[str] = None,
                               korrigiert_von: Optional[str] = None) -> dict[str, Any]:
        """Mehrere Positionen in einem Schritt (Maske: Preis/Menge laut Rechnung). Nur geaenderte Werte; alles oder
        nichts in einer Transaktion; Version einmal geprueft."""
        inhalt = {"positionen": [{k: str(v) for k, v in p.items()} for p in positionen], "grund": grund}
        if idempotency_key:
            cached = self.load_idempotent_response("positionen_korrigieren", doc_id, idempotency_key, inhalt)
            if cached:
                self.db.rollback()
                return {**cached, "idempotent_hit": True}
        header = self.fetch_header(doc_id)
        if not header:
            raise EntityNotFoundError("DocflowDocument", doc_id)
        if expected_version and int(header.get("version") or 1) != expected_version:
            raise ConflictError("Version conflict")
        bisher = {str(i["id"]): i for i in self.fetch_items(doc_id)}
        geaendert = 0
        for p in positionen:
            alt = bisher.get(str(p.get("item_id")))
            if alt is None:
                raise EntityNotFoundError("DocflowItem", str(p.get("item_id")))
            preis = p.get("unit_price")
            menge = p.get("quantity")
            preis = None if preis is None or Decimal(str(preis)) == Decimal(str(alt["unit_price"])) else Decimal(str(preis))
            menge = None if menge is None or Decimal(str(menge)) == Decimal(str(alt["quantity"])) else Decimal(str(menge))
            if preis is None and menge is None:
                continue
            self.position_korrigieren(doc_id, str(alt["id"]), unit_price=preis, quantity=menge, grund=grund,
                                      korrigiert_von=korrigiert_von, commit=False)
            geaendert += 1
        if not geaendert:
            raise ValidationFailedError("Keine Position geaendert.")
        response = {"command": "positionen_korrigieren", "source_doc_id": doc_id, "target_doc_id": None,
                    "status": "ok", "payload": {"geaendert": geaendert}}
        if idempotency_key:
            self.store_idempotent_response("positionen_korrigieren", doc_id, idempotency_key, response, inhalt)
        self.db.commit()
        return response

    def qualitaetsabrechnung_uebernehmen(self, doc_id: str, item_id: str, *, abrechnungsmenge: Optional[Decimal],
                                         positionen: list[dict[str, Any]], regelversion: str, nachweis_hash: str,
                                         grund: str, idempotency_key: str, expected_version: Optional[int] = None,
                                         uebernommen_von: Optional[str] = None) -> dict[str, Any]:
        """Qualitaetsabrechnung zur Warenposition uebernehmen (Abrechnungsmodell A-D, 08.12.2026).

        * **B** ``abrechnungsmenge``: wird die Menge der Warenposition (Feuchte, Besatz, Schwund rechnerisch). Der
          Lagerbestand bleibt unberuehrt; die Differenz zur gelieferten Menge gleicht die Schlussabrechnung aus.
        * **C** Preis-/Qualitaetskorrektur (Einkauf: ``anschaffungspreiskorrektur``): wirkt als **Preis je Einheit** der
          Warenposition - Docflow-Positionen sind nie negativ, ein Abschlag laesst sich nicht als eigene Zeile fuehren.
          Ausgangspreis, C-Betraege, Sollnetto und Rundungsdifferenz stehen in den Metadaten der Warenposition.
        * **D** Dienstleistung/Nebenkosten: eigene Position mit **eigenem** Steuerschluessel (Leistung, nicht Ware),
          ``anschaffungsnebenkosten`` (dem Erwerb zurechenbar) oder ``dienstleistung``.

        Alles traegt Regelversion und Nachweis-Hash (GoBD: reproduzierbar). Eine erneute Uebernahme (nachtraegliche
        Laborwerte) rechnet vom Ausgangspreis neu und ersetzt die D-Positionen dieser Warenposition - nur im Entwurf
        bzw. in der ungebuchten Eingangsrechnung; danach nur Folgebelege.
        """
        from app.core.abrechnungskategorien import Behandlung, Kategorie, pruefe

        inhalt = {"item_id": item_id, "menge": str(abrechnungsmenge), "regelversion": regelversion,
                  "hash": nachweis_hash, "positionen": [{k: str(v) for k, v in p.items()} for p in positionen]}
        cached = self.load_idempotent_response("qualitaetsabrechnung_uebernehmen", doc_id, idempotency_key, inhalt)
        if cached:
            self.db.rollback()
            return {**cached, "idempotent_hit": True}
        if not (regelversion or "").strip() or not (nachweis_hash or "").strip():
            raise ValidationFailedError("Qualitaetsabrechnung braucht Regelversion und Nachweis-Hash.")
        self._sperre(doc_id)
        header = self.fetch_header(doc_id)
        if not header:
            raise EntityNotFoundError("DocflowDocument", doc_id)
        if expected_version and int(header.get("version") or 1) != expected_version:
            raise ConflictError("Version conflict")
        art, stand = str(header.get("doc_type")), str(header.get("status"))
        if art not in {"purchase_invoice", "purchase_credit_memo"} or stand not in {"draft", "open"}:
            raise ValidationFailedError("Qualitaetsabrechnung wird in einen Eingangsrechnungs- oder Gutschrift-Entwurf "
                                        "bzw. eine ungebuchte Eingangsrechnung uebernommen.")
        ware = next((i for i in self.fetch_items(doc_id) if str(i["id"]) == str(item_id)), None)
        if not ware:
            raise EntityNotFoundError("DocflowItem", item_id)
        meta_ware = dict(ware.get("metadata") or {})
        if meta_ware.get("kategorie") == "D":
            raise ValidationFailedError("Bezug muss die Warenposition sein, nicht eine Dienstleistungsposition.")
        am = header.get("document_date")
        am = am.date() if hasattr(am, "date") else am
        c_betraege: list[dict[str, str]] = []
        d_neu: list[dict[str, Any]] = []
        for nr, p in enumerate(positionen, start=1):
            try:
                kat, beh = Kategorie(str(p.get("kategorie"))), Behandlung(str(p.get("behandlung")))
            except ValueError as fehler:
                raise ValidationFailedError(f"Qualitaetsposition {nr}: {fehler}") from fehler
            if kat not in (Kategorie.PREISKORREKTUR, Kategorie.DIENSTLEISTUNG):
                raise ValidationFailedError(f"Qualitaetsposition {nr}: nur C und D sind Betragspositionen; B ist die "
                                            f"Abrechnungsmenge, A die gelieferte Menge.")
            try:
                pruefe(kat, beh)
            except ValueError as fehler:
                raise ValidationFailedError(f"Qualitaetsposition {nr}: {fehler}") from fehler
            if beh == Behandlung.ERLOESSCHMAELERUNG:
                raise ValidationFailedError(f"Qualitaetsposition {nr}: im Einkauf ist eine Preis-/Qualitaetskorrektur "
                                            f"eine Anschaffungspreiskorrektur, keine Erloesschmaelerung.")
            betrag = _money(Decimal(str(p.get("betrag"))))
            bezeichnung = str(p.get("bezeichnung") or "").strip()
            if not betrag or not bezeichnung:
                raise ValidationFailedError(f"Qualitaetsposition {nr}: Bezeichnung und Betrag ungleich 0 angeben.")
            if kat == Kategorie.PREISKORREKTUR:
                c_betraege.append({"bezeichnung": bezeichnung, "betrag": str(betrag)})
                continue
            if betrag < 0:
                raise ValidationFailedError(f"Qualitaetsposition {nr}: eine Dienstleistung/Nebenkosten ist positiv; "
                                            f"Gutschriften dafuer sind eigene Folgebelege.")
            code = str(p.get("tax_code") or "").strip()
            if not code:
                raise ValidationFailedError(f"Qualitaetsposition {nr}: eine Dienstleistung braucht ihren eigenen "
                                            f"Steuerschluessel.")
            try:
                satz = satz_des_schluessels(self.db, self.tenant_id, code, "einkauf", am=am)
            except Steuerklaerung as klaerung:
                raise ValidationFailedError(f"Qualitaetsposition {nr}: {klaerung}") from klaerung
            netto, steuer, brutto = _line_amounts(Decimal(1), betrag, Decimal(0), satz)
            d_neu.append({"artikel": str(p.get("artikel_nr") or ""), "beschr": bezeichnung, "code": code,
                          "satz": satz, "preis": betrag, "netto": netto, "steuer": steuer, "brutto": brutto,
                          "meta": {"kategorie": kat.value, "behandlung": beh.value, "bezug_position": str(item_id),
                                   "regelversion": regelversion, "nachweis_hash": nachweis_hash, "grund": grund}})

        # B und C an der Warenposition - immer vom Ausgangspreis (vor jeder Qualitaetsabrechnung) aus.
        alt_q = meta_ware.get("qualitaet") or {}
        ausgangspreis = Decimal(str(alt_q.get("ausgangspreis", ware["unit_price"])))
        menge = _qty(Decimal(str(abrechnungsmenge if abrechnungsmenge is not None else ware["quantity"])))
        if menge <= 0:
            raise ValidationFailedError("Die Abrechnungsmenge (B) muss positiv sein.")
        rabatt, pe = Decimal(str(ware.get("discount_percent") or 0)), Decimal(str(ware.get("price_unit_quantity") or 1))
        satz_ware = Decimal(str(ware.get("tax_rate") or 0))
        basis_netto = _line_amounts(menge, ausgangspreis, rabatt, satz_ware, pe)[0]
        c_summe = sum((Decimal(c["betrag"]) for c in c_betraege), Decimal(0))
        soll_netto = basis_netto + c_summe
        if soll_netto <= 0:
            raise ValidationFailedError("Preis-/Qualitaetskorrekturen ergeben keinen positiven Warenwert - klaeren.")
        preis = ausgangspreis if not c_summe else (
            soll_netto * pe / (menge * (1 - rabatt / 100))).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
        netto, steuer, brutto = _line_amounts(menge, preis, rabatt, satz_ware, pe)
        meta_ware["qualitaet"] = {"ausgangspreis": str(ausgangspreis), "c": c_betraege, "c_summe": str(c_summe),
                                  "soll_netto": str(soll_netto), "rundung": str(netto - soll_netto),
                                  "abrechnungsmenge": str(menge), "regelversion": regelversion,
                                  "nachweis_hash": nachweis_hash, "behandlung": "anschaffungspreiskorrektur"}
        self._kommando("qualitaetsabrechnung_uebernehmen", grund)
        self.db.execute(text(
            "UPDATE domain_docflow.document_items SET quantity = :m, unit_price = :p, line_total_net = :n, "
            "line_total_tax = :s, line_total_gross = :b, metadata = CAST(:meta AS jsonb), updated_at = NOW() "
            "WHERE tenant_id = :t AND id = :id"),
            {"m": menge, "p": preis, "n": netto, "s": steuer, "b": brutto, "meta": json.dumps(meta_ware),
             "t": self.tenant_id, "id": item_id})
        ersetzt = self.db.execute(text("""
            DELETE FROM domain_docflow.document_items
            WHERE tenant_id = :t AND header_id = :h AND metadata->>'bezug_position' = :b AND metadata->>'kategorie' = 'D'
        """), {"t": self.tenant_id, "h": doc_id, "b": str(item_id)}).rowcount
        naechste = int(self.db.execute(text("SELECT coalesce(max(line_number), 0) FROM domain_docflow.document_items "
                                            "WHERE tenant_id = :t AND header_id = :h"),
                                       {"t": self.tenant_id, "h": doc_id}).scalar()) + 1
        for zeile, q in enumerate(d_neu, start=naechste):
            self.db.execute(text("""
                INSERT INTO domain_docflow.document_items
                (id, tenant_id, header_id, line_number, source_line_id, article_number, description, quantity, unit,
                 unit_price, price_unit_quantity, discount_percent, tax_code, tax_rate, line_total_net, line_total_tax,
                 line_total_gross, contract_ref, metadata, created_at, updated_at)
                VALUES (:id, :t, :h, :nr, NULL, :art, :beschr, 1, 'pauschal', :preis, 1, 0, :code, :satz, :netto,
                        :steuer, :brutto, :kontrakt, CAST(:meta AS jsonb), NOW(), NOW())
            """), {"id": str(uuid4()), "t": self.tenant_id, "h": doc_id, "nr": zeile, "art": q["artikel"],
                   "beschr": q["beschr"], "preis": q["preis"], "code": q["code"], "satz": q["satz"],
                   "netto": q["netto"], "steuer": q["steuer"], "brutto": q["brutto"],
                   "kontrakt": ware.get("contract_ref"), "meta": json.dumps(q["meta"])})
        self.db.execute(text("""
            UPDATE domain_docflow.document_headers h SET
                total_net = s.n, total_tax = s.st, total_gross = s.b, version = h.version + 1, updated_at = NOW(),
                updated_by = :wer
            FROM (SELECT coalesce(sum(line_total_net), 0) AS n, coalesce(sum(line_total_tax), 0) AS st,
                         coalesce(sum(line_total_gross), 0) AS b
                  FROM domain_docflow.document_items WHERE tenant_id = :t AND header_id = :h) s
            WHERE h.tenant_id = :t AND h.id = :h
        """), {"t": self.tenant_id, "h": doc_id, "wer": self._wer(uebernommen_von)})
        schreibe_preisbezug(self.db, self.tenant_id, doc_id)
        schreibe_saatgut(self.db, self.tenant_id, doc_id)
        response = {"command": "qualitaetsabrechnung_uebernehmen", "source_doc_id": doc_id, "target_doc_id": None,
                    "status": "ok", "payload": {"preis": str(preis), "abrechnungsmenge": str(menge),
                                                "dienstleistungen": len(d_neu), "ersetzt": ersetzt}}
        self.store_idempotent_response("qualitaetsabrechnung_uebernehmen", doc_id, idempotency_key, response, inhalt)
        self._protokolliere("qualitaetsabrechnung_uebernehmen", doc_id,
                            {"bezug": item_id, "vorher": {"menge": str(ware["quantity"]),
                                                          "preis": str(ware["unit_price"])},
                             "ware": meta_ware["qualitaet"],
                             "dienstleistungen": [q["meta"] | {"betrag": str(q["preis"])} for q in d_neu],
                             "ersetzt": ersetzt})
        self.db.commit()
        return response

    def strecke_bestaetigen(self, doc_id: str, liefer_datum: Optional[date], idempotency_key: str,
                            expected_version: Optional[int], bestaetigt_von: Optional[str] = None) -> dict[str, Any]:
        """Streckenlieferung bestaetigt (Z2d, 08.12.2026): Wareneingang einer **Direktlieferung** ohne eigenen Bestand.

        Je Position bewertet und Wareneinsatz an WE/RE gebucht (``app/finance/we_re.py``); ohne belastbare Bewertung
        oder Kontierung bleibt die Position als Klaerung sichtbar. Beleg ``completed``, Buchung und WE/RE-Positionen
        in einer Transaktion.
        """
        from app.core.business_time import business_today
        from app.finance import we_re

        self._sperre(doc_id)
        cached = self.load_idempotent_response("strecke_bestaetigen", doc_id, idempotency_key, {})
        if cached:
            self.db.rollback()
            return {**cached, "idempotent_hit": True}
        header = self.fetch_header(doc_id)
        if not header or str(header.get("doc_type")) != "goods_receipt":
            raise EntityNotFoundError("DocflowDocument", doc_id)
        if expected_version and int(header.get("version") or 1) != expected_version:
            raise ConflictError("Version conflict")
        if str(header.get("status")) != "open":
            raise ValidationFailedError("Bestaetigt wird nur ein freigegebener Wareneingang.")
        bestellung = we_re.bestellung_der_lieferung(self.db, self.tenant_id, doc_id)
        if not we_re.ist_direktlieferung(bestellung):
            raise ValidationFailedError("Nur ein Wareneingang zu einer Bestellung mit Bestellfall Direktlieferung ist "
                                        "eine Streckenlieferung - sonst einlagern.")
        wer = self._wer(bestaetigt_von)
        tag = liefer_datum or business_today()
        ergebnis = we_re.lieferung_bestaetigen(self.db, self.tenant_id, header, self.fetch_items(doc_id),
                                               bestellung or {}, tag, wer)
        self._kommando("strecke_bestaetigen", f"Lieferung {tag.isoformat()}")
        self.db.execute(
            text("UPDATE domain_docflow.document_headers SET status='completed', updated_at=NOW(), version=version+1, "
                 "updated_by=:wer WHERE id=:id AND tenant_id=:tenant_id"),
            {"id": doc_id, "tenant_id": self.tenant_id, "wer": wer},
        )
        kundenseite = self._kundenlieferung_planen(doc_id, bestellung or {})
        response = {"command": "strecke_bestaetigen", "source_doc_id": doc_id, "target_doc_id": None, "status": "ok",
                    "payload": {"doc_number": header.get("doc_number"), **ergebnis,
                                "kundenlieferung": kundenseite.get("hinweis")}}
        if kundenseite.get("auftrag"):
            # Kundenseite in derselben Transaktion: Lieferschein aus dem Auftrag mit den bestaetigten Mengen, ohne
            # Lagerabgang (Versandart direkt). Die Umwandlung schreibt alles gemeinsam fest.
            lieferung = self.convert(kundenseite["auftrag"], DocflowConvertRequestIntern(
                target_doc_type="sales_delivery", idempotency_key=f"strecke-{doc_id}"[:120],
                quantities_by_source_item_id=kundenseite["mengen"], created_by=wer))
            self.db.execute(text(
                "UPDATE domain_docflow.document_headers SET bausteine = coalesce(bausteine, '{}'::jsonb) || "
                "jsonb_build_object('lieferung', coalesce(bausteine->'lieferung', '{}'::jsonb) || "
                "jsonb_build_object('versandart', 'direkt')) WHERE tenant_id = :t AND id = :id"),
                {"t": self.tenant_id, "id": lieferung["target_doc_id"]})
            response["target_doc_id"] = lieferung["target_doc_id"]
            response["payload"]["kundenlieferung"] = lieferung["payload"]["target_doc_number"]
        self.store_idempotent_response("strecke_bestaetigen", doc_id, idempotency_key, response, {})
        self._protokolliere("strecke_bestaetigen", doc_id, {**ergebnis, "kundenlieferung": response["target_doc_id"]})
        self.db.commit()
        return response

    def _kundenlieferung_planen(self, lieferung_id: str, bestellung: dict[str, Any]) -> dict[str, Any]:
        """Kundenseite der Strecke (Z2d-5): Auftrag zur Streckenbestellung und die bestaetigten Mengen je
        Auftragsposition. Ohne Auftrag (reine Einkaufsstrecke) nichts; ist der Auftrag schon direkt berechnet, kein
        Lieferschein (sonst doppelt fakturierbar) - nur ein Hinweis."""
        if not bestellung.get("id"):
            return {}
        auftraege = self.db.execute(text(
            "SELECT DISTINCT from_header_id FROM domain_docflow.document_links WHERE tenant_id = :t "
            "AND to_header_id = :b AND relation_type = 'order_to_drop_ship'"),
            {"t": self.tenant_id, "b": bestellung["id"]}).scalars().all()
        if len(auftraege) != 1:
            return {"hinweis": "Streckenbestellung ohne eindeutigen Auftrag - kein Kundenlieferschein."} if auftraege else {}
        auftrag = str(auftraege[0])
        if any(menge > 0 for menge in self.umgewandelte_mengen(auftrag, "order_to_invoice").values()):
            return {"hinweis": "Auftrag ist bereits direkt berechnet - kein Kundenlieferschein."}
        mengen: dict[str, Decimal] = {}
        for zeile in self.db.execute(text("""
            SELECT ai.id AS auftragsposition, gi.quantity
            FROM domain_docflow.document_items gi
            JOIN domain_docflow.document_items bi ON bi.tenant_id = gi.tenant_id AND bi.id = gi.source_line_id
            JOIN domain_docflow.document_items ai ON ai.tenant_id = bi.tenant_id AND ai.id = bi.source_line_id
            WHERE gi.tenant_id = :t AND gi.header_id = :l AND ai.header_id = :a
        """), {"t": self.tenant_id, "l": lieferung_id, "a": auftrag}).mappings():
            mengen[str(zeile["auftragsposition"])] = mengen.get(str(zeile["auftragsposition"]), Decimal(0)) +                 Decimal(str(zeile["quantity"]))
        return {"auftrag": auftrag, "mengen": {k: float(v) for k, v in mengen.items()}} if mengen else {}

    def lieferung_abschliessen(self, doc_id: str, pickliste: str) -> None:
        """Lieferschein ausgeliefert: die Pickliste ist vollstaendig bestaetigt, der Bestand ausgebucht.

        Kein eigener Commit - laeuft in der Transaktion der Pickliste, damit Bestand und Belegstand zusammen gelten.
        Wiederholt (schon abgeschlossen) ist es ohne Wirkung.
        """
        header = self.fetch_header(doc_id)
        if not header or str(header.get("doc_type")) != "sales_delivery":
            raise EntityNotFoundError("DocflowDocument", doc_id)
        if str(header.get("status")) == "completed":
            return
        if str(header.get("status")) != "open":
            raise ValidationFailedError("Ausgeliefert wird nur ein freigegebener Lieferschein.")
        self._kommando("deliver", f"Pickliste {pickliste} bestaetigt")
        self.db.execute(
            text("UPDATE domain_docflow.document_headers SET status='completed', updated_at=NOW(), version=version+1, "
                 "updated_by=:wer WHERE id=:id AND tenant_id=:tenant_id"),
            {"id": doc_id, "tenant_id": self.tenant_id, "wer": self._wer("wms")},
        )
        self._protokolliere("deliver", doc_id, {"pickliste": pickliste})

    def _original_archivieren(self, doc_id: str) -> None:
        """Das Original der gebuchten Ausgangsrechnung/-gutschrift (PDF aus dem Belegvertrag) ins GoBD-Archiv - in der
        Transaktion der Buchung: Scheitert der Archiveintrag, scheitert die Buchung (vorher fehlte das Original)."""
        from app.core.gobd_artifact import register_artifact, sha256_hex
        from app.services.beleg_druck import beleg_pdf
        from app.services.docflow_belegadapter import lies_beleg

        beleg = lies_beleg(self, doc_id)
        if beleg is None:
            raise ValidationFailedError("Beleg fuer das Archiv nicht lesbar.")
        inhalt = beleg_pdf(beleg)
        register_artifact(db=self.db, tenant_id=self.tenant_id, doc_number=beleg.beleg_nr, artifact_type="pdf",
                          content_hash_sha256=sha256_hex(inhalt), storage_key=f"beleg/{beleg.belegart}/{beleg.beleg_nr}",
                          file_name=f"{beleg.belegart}_{beleg.beleg_nr}.pdf".replace("/", "-"),
                          created_by=self.akteur, doc_type=beleg.belegart, content=inhalt)

    def record_print(self, doc_id: str, printed_by: Optional[str]) -> None:
        if not self.fetch_header(doc_id):
            raise EntityNotFoundError("DocflowDocument", doc_id)
        self.db.execute(
            text("UPDATE domain_docflow.document_headers SET printed_at=NOW(), printed_by=:printed_by, print_count=COALESCE(print_count,0)+1, updated_at=NOW() WHERE id=:id AND tenant_id=:tenant_id"),
            {"id": doc_id, "tenant_id": self.tenant_id, "printed_by": self._wer(printed_by)},
        )
        self._protokolliere("record_print", doc_id, {})
        self.best_effort_audit("docflow_record_print", "docflow_document", doc_id, {"printed_by": self._wer(printed_by)})
        self.db.commit()

    def druck_vermerken(self, doc_id: str, *, subjekt: str, aussteller: Optional[str], grund: Optional[str]) -> int:
        """Vermerkt einen Druck (GoBD): zaehlt, und ein Nachdruck braucht eine Begruendung, die mit der gepruefteten
        Identitaet in ``domain_audit.attestations`` steht. Kein eigener Commit (Transaktion der Maskenaktion).

        Gibt die Nummer dieses Drucks zurueck (1 = Erstdruck).
        """
        from app.core.akteur import bekannter_nutzer

        header = self.fetch_header(doc_id)
        if not header:
            raise EntityNotFoundError("DocflowDocument", doc_id)
        bisher = int(header.get("print_count") or 0)
        grund = (grund or "").strip()
        if bisher > 0 and len(grund) < 3:
            raise ValidationFailedError("Ein Nachdruck braucht eine Begründung.")
        # Jeder Druck braucht eine eindeutige lokale Nutzerzuordnung - auch der erste (kein Systemakteur, kein Raten).
        lokal = bekannter_nutzer(self.db, subjekt, tenant_id=self.tenant_id)
        if grund:
            self.db.execute(text("""
                INSERT INTO domain_audit.attestations
                    (id, tenant_id, entity_type, entity_id, action, reason, changes, created_by, created_at)
                VALUES (:id, :t, :typ, :eid, :aktion, :grund, CAST(:changes AS jsonb), :von, NOW())
            """), {
                "id": str(uuid4()), "t": self.tenant_id, "typ": f"beleg_{header['doc_type']}", "eid": doc_id,
                "aktion": "print", "grund": grund,  # ck_attestations_action kennt print; Nachdruck steht in changes
                "changes": json.dumps({"actor": {"subject": subjekt, "issuer": aussteller, "tenant_id": self.tenant_id},
                                       "druck": bisher + 1, "nachdruck": bisher > 0}),
                "von": lokal,
            })
        self.db.execute(
            text("UPDATE domain_docflow.document_headers SET printed_at=NOW(), printed_by=:von, "
                 "print_count=COALESCE(print_count,0)+1 WHERE id=:id AND tenant_id=:tenant_id"),
            {"id": doc_id, "tenant_id": self.tenant_id, "von": lokal},
        )
        self._protokolliere("record_print", doc_id, {"druck": bisher + 1, "nachdruck": bisher > 0}, akteur=lokal)
        return bisher + 1

    def record_export(self, doc_id: str, exported_by: Optional[str]) -> None:
        if not self.fetch_header(doc_id):
            raise EntityNotFoundError("DocflowDocument", doc_id)
        self.db.execute(
            text("UPDATE domain_docflow.document_headers SET exported_at=NOW(), exported_by=:exported_by, updated_at=NOW() WHERE id=:id AND tenant_id=:tenant_id"),
            {"id": doc_id, "tenant_id": self.tenant_id, "exported_by": self._wer(exported_by)},
        )
        self._protokolliere("record_export", doc_id, {})
        self.best_effort_audit("docflow_record_export", "docflow_document", doc_id, {"exported_by": self._wer(exported_by)})
        self.db.commit()

    def conversion_options(self, doc_id: str, target_doc_type: str) -> dict[str, Any]:
        """Lesender Mengenstand fuer eine moegliche Umwandlung; keine Bootstrap-Nebenwirkung."""
        source = self.fetch_header(doc_id)
        if not source:
            raise EntityNotFoundError("DocflowDocument", doc_id)
        source_type = str(source["doc_type"])
        relation = TRANSITIONS.get(source_type, {}).get(target_doc_type)
        if not relation:
            raise ValidationFailedError(f"Transition not allowed: {source_type} -> {target_doc_type}")
        self._kein_kassenbon(source)
        self._pruefe_rechnungsweg(doc_id, source_type, relation)
        schon = self.umgewandelte_mengen(doc_id, relation)
        items = []
        for item in self.fetch_items(doc_id):
            item_id = str(item["id"])
            quantity = Decimal(str(item.get("quantity") or 0))
            remaining = max(Decimal("0"), quantity - schon.get(item_id, Decimal("0")))
            items.append({"source_item_id": item_id, "line_number": item.get("line_number"),
                          "article_number": item.get("article_number"), "description": item.get("description"),
                          "unit": item.get("unit"), "quantity": float(quantity),
                          "remaining_quantity": float(remaining)})
        return {"source_doc_id": doc_id, "source_doc_type": source_type, "target_doc_type": target_doc_type,
                "version": int(source.get("version") or 1), "items": items}

    def convert(self, doc_id: str, payload: Any, *, commit: bool = True) -> dict[str, Any]:
        """``commit=False``: der Aufrufer fuehrt die Transaktion weiter (z. B. Rueckforderung: Umwandlung und
        Preiskorrektur zusammen) und schreibt selbst fest."""
        # Erst nach einer eventuellen Wartezeit die aktuelle Version und den Kunden lesen.
        self._sperre(doc_id)
        source = self.bootstrap_doc(doc_id)
        if not source:
            raise EntityNotFoundError("DocflowDocument", doc_id)
        inhalt = {
            "target_doc_type": payload.target_doc_type,
            "quantities": {str(k): str(Decimal(str(v)).normalize()) for k, v in (payload.quantities_by_source_item_id or {}).items()},
        }
        cached = None if payload.dry_run else self.load_idempotent_response("convert", doc_id, payload.idempotency_key, inhalt)
        if cached:
            # Die Belegsperre nicht ueber die Rueckkehr hinaus halten: Der naechste Aufruf wartete sonst darauf.
            self.db.rollback()
            return {**cached, "idempotent_hit": True}
        if payload.target_doc_type == "sales_invoice":
            self._assert_invoice_customer_allowed(source.get("customer_id"))
        if payload.expected_version and int(source.get("version") or 1) != payload.expected_version:
            raise ConflictError("Version conflict")
        source_type = str(source["doc_type"])
        relation_type = TRANSITIONS.get(source_type, {}).get(payload.target_doc_type)
        if not relation_type:
            raise ValidationFailedError(f"Transition not allowed: {source_type} -> {payload.target_doc_type}")
        self._kein_kassenbon(source)
        self._pruefe_rechnungsweg(doc_id, source_type, relation_type)
        # Ein Auftrag kann mehrere Teillieferscheine und mehrere Rechnungen haben.
        schon = self.umgewandelte_mengen(doc_id, relation_type)
        if any(menge > 0 for menge in schon.values()) and not payload.quantities_by_source_item_id:
            # Ein blosser Wiederholungsaufruf erzeugt keinen weiteren Folgebeleg: Teilmengen werden ausdruecklich verlangt.
            raise ConflictError(
                f"Der Beleg ist für {payload.target_doc_type} bereits (teilweise) umgewandelt. Für einen weiteren "
                "Folgebeleg die Mengen je Position ausdrücklich angeben."
            )
        if payload.target_doc_type in POS_TYPES:
            # Bis 21.12.2026 uebernahm der Folgebon die TSE-Signatur des Originals. Storno und Retoure sind eigene
            # Vorgaenge mit eigener Signatur (§ 2 KassenSichV) - ADR kasse-neuaufbau-20261221, Schritt K3.
            raise ValidationFailedError(
                "Storno und Rückgabe eines Kassenbons brauchen eine eigene TSE-Signatur und laufen über die Kasse.")
        source_items = self.fetch_items(doc_id)
        unbekannt = set(payload.quantities_by_source_item_id) - {str(item["id"]) for item in source_items}
        if unbekannt:
            raise ValidationFailedError("Mengen enthalten unbekannte Positionen des Quellbelegs.")
        selected_items: list[dict[str, Any]] = []
        rest_gesamt = Decimal("0")
        for item in source_items:
            src_qty = Decimal(str(item.get("quantity") or 0))
            rest = src_qty - schon.get(str(item["id"]), Decimal("0"))
            if rest < 0:
                rest = Decimal("0")
            rest_gesamt += rest
            # Ohne Mengenangabe geht der ganze Rest in den Folgebeleg.
            target_qty = rest
            if payload.quantities_by_source_item_id:
                raw = payload.quantities_by_source_item_id.get(str(item["id"]))
                if raw is None:
                    continue
                target_qty = Decimal(str(raw))
                if target_qty < 0:
                    raise ValidationFailedError("Negative quantity in partial conversion")
                # Ueberlieferung: Der Wareneingang nimmt auf, was tatsaechlich kam (22 t auf 20 t bestellt). Der Abgleich
                # zeigt die Mehrmenge als ueberliefert; berechnet wird sie aus dem Wareneingang. Alle anderen Folgebelege
                # bleiben begrenzt.
                if target_qty > rest and relation_type not in UEBERLIEFERUNG_ERLAUBT:
                    raise ValidationFailedError(
                        f"Position {item.get('line_number')}: Menge {_qty(target_qty).normalize():f} übersteigt die "
                        f"Restmenge {_qty(rest).normalize():f} (Beleg {_qty(src_qty).normalize():f}, bereits umgewandelt "
                        f"{_qty(src_qty - rest).normalize():f})."
                    )
            if target_qty > 0:
                selected_items.append({"item": item, "target_qty": _qty(target_qty)})
        if source_items and rest_gesamt <= 0:
            raise ConflictError(
                f"Der Beleg ist für {payload.target_doc_type} vollständig umgewandelt; es gibt keine Restmenge."
            )
        if not selected_items:
            raise ValidationFailedError("No convertible item quantities provided")
        strecke = relation_type == "order_to_drop_ship"
        if strecke:
            from app.core.business_time import business_today

            selected_items = self._streckenpositionen(selected_items, am=business_today())
            lieferant = str(getattr(payload, "supplier_id", None) or "").strip()
            if not lieferant or not self.db.execute(text(
                    "SELECT 1 FROM domain_einkauf.lieferanten WHERE tenant_id = :t AND id::text = :l"),
                    {"t": self.tenant_id, "l": lieferant}).first():
                raise ValidationFailedError("Streckenbestellung braucht einen Lieferanten des Mandanten.")
        total_net = total_tax = total_gross = Decimal("0")
        for entry in selected_items:
            src = entry["item"]
            qty = entry["target_qty"]
            line_net, line_tax, line_gross = _line_amounts(
                qty, Decimal(str(src.get("unit_price") or 0)),
                Decimal(str(src.get("discount_percent") or 0)), Decimal(str(src.get("tax_rate") or 0)),
                Decimal(str(src.get("price_unit_quantity") or 1)),
            )
            total_net += line_net
            total_tax += line_tax
            total_gross += line_gross
        if payload.dry_run:
            self.db.rollback()  # Trockenlauf: nichts geschrieben, Sperre frei
            return {"command": "convert", "source_doc_id": doc_id, "target_doc_id": None, "status": "dry_run",
                    "payload": {"source_doc_type": source_type, "target_doc_type": payload.target_doc_type,
                                "relation_type": relation_type, "item_count": len(selected_items),
                                "total_net": float(_money(total_net)), "total_tax": float(_money(total_tax)),
                                "total_gross": float(_money(total_gross))}}
        now = datetime.now(timezone.utc)
        target_id = str(uuid4())
        self._kommando("convert", f"aus {source_type} {source.get('doc_number')}")
        # Der Folgebeleg entsteht offen: Nummer aus dem Kreis (Pool zuerst), sofort vergeben.
        from app.services.beleg_nummernreservierung import anbinden, nummer_fuer_neuen_beleg, vergeben

        ziel_nummer = nummer_fuer_neuen_beleg(self.db, self.tenant_id, payload.target_doc_type, None, now)
        target_number = ziel_nummer["doc_number"]
        self.db.execute(
            text("""
                INSERT INTO domain_docflow.document_headers
                (id, tenant_id, doc_type, doc_number, status, source_system, source_ref, customer_id, supplier_id,
                 currency, total_net, total_tax, total_gross, document_date, version, created_by, updated_by, created_at, updated_at,
                 bausteine)
                VALUES (:id, :tenant_id, :doc_type, :doc_number, 'open', 'docflow.convert', :source_ref, :customer_id, :supplier_id,
                 :currency, :total_net, :total_tax, :total_gross, :document_date, 1, :created_by, :updated_by, NOW(), NOW(),
                 CAST(:bausteine AS jsonb))
            """),
            {
                "id": target_id, "tenant_id": self.tenant_id, "doc_type": payload.target_doc_type,
                "doc_number": target_number, "source_ref": doc_id,
                "customer_id": None if strecke else source.get("customer_id"),
                "supplier_id": lieferant if strecke else source.get("supplier_id"),
                "currency": source.get("currency") or "EUR",
                "total_net": _money(total_net), "total_tax": _money(total_tax), "total_gross": _money(total_gross),
                "document_date": now, "created_by": self._wer(payload.created_by), "updated_by": self._wer(payload.created_by),
                "bausteine": json.dumps({**_geerbte_bausteine(source.get("bausteine"), payload.target_doc_type),
                                         **({"bestellfall": {"bestellfall": "direktlieferung",
                                                             "hinweis": f"Strecke zu Auftrag {source.get('doc_number')}"}}
                                            if strecke else {})}, default=str),
            },
        )
        anbinden(self.db, self.tenant_id, ziel_nummer["id"], target_id)
        vergeben(self.db, self.tenant_id, target_id, payload.target_doc_type, now)  # Folgebeleg entsteht offen
        self.db.execute(
            text("""
                INSERT INTO domain_docflow.document_header_links
                (id, tenant_id, from_header_id, to_header_id, relation_type, created_at)
                VALUES (:id, :tenant_id, :from_header_id, :to_header_id, :relation_type, NOW())
            """),
            {"id": str(uuid4()), "tenant_id": self.tenant_id, "from_header_id": doc_id, "to_header_id": target_id, "relation_type": relation_type},
        )
        if strecke:  # KS-14: die Akte des Auftrags mit Streckennummer (eine je Auftrag)
            from app.services.streckengeschaeft import zum_auftrag

            zum_auftrag(self.db, self.tenant_id, doc_id, self._wer(payload.created_by))
        for line_no, entry in enumerate(selected_items, start=1):
            src = entry["item"]
            qty = entry["target_qty"]
            price = Decimal(str(src.get("unit_price") or 0))
            discount = Decimal(str(src.get("discount_percent") or 0))
            tax_rate = Decimal(str(src.get("tax_rate") or 0))
            price_unit_quantity = Decimal(str(src.get("price_unit_quantity") or 1))
            line_net, line_tax, line_gross = _line_amounts(qty, price, discount, tax_rate, price_unit_quantity)
            target_item_id = str(uuid4())
            self.db.execute(
                text("""
                    INSERT INTO domain_docflow.document_items
                    (id, tenant_id, header_id, line_number, source_line_id, article_number, description, quantity,
                     unit, unit_price, price_unit_quantity, discount_percent, tax_code, tax_rate, line_total_net, line_total_tax, line_total_gross, expense_account, batch_id, charge, contract_ref, metadata, created_at, updated_at)
                    VALUES (:id, :tenant_id, :header_id, :line_number, :source_line_id, :article_number, :description, :quantity,
                     :unit, :unit_price, :price_unit_quantity, :discount_percent, :tax_code, :tax_rate, :line_total_net, :line_total_tax, :line_total_gross, :expense_account, :batch_id, :charge, :contract_ref, CAST(:metadata AS jsonb), NOW(), NOW())
                """),
                {
                    "id": target_item_id, "tenant_id": self.tenant_id, "header_id": target_id,
                    "line_number": line_no, "source_line_id": str(src["id"]),
                    "article_number": src.get("article_number") or "", "description": src.get("description"),
                    "quantity": qty, "unit": src.get("unit"), "unit_price": price, "price_unit_quantity": price_unit_quantity, "discount_percent": discount,
                    "tax_code": src.get("tax_code"), "expense_account": src.get("expense_account"),
                    # Rueckverfolgbarkeit: Charge, Batch und Kontrakt gehen in den Folgebeleg mit.
                    "batch_id": src.get("batch_id"), "charge": src.get("charge"), "contract_ref": src.get("contract_ref"),
                    "tax_rate": tax_rate, "line_total_net": line_net,
                    "line_total_tax": line_tax,
                    "line_total_gross": line_gross,
                    # Der Lagerplatz geht mit, wie Charge und Kontrakt.
                    "metadata": json.dumps({"converted_from": str(src["id"]),
                                            **({"lagerplatz": (src.get("metadata") or {}).get("lagerplatz")}
                                               if (src.get("metadata") or {}).get("lagerplatz") else {})}),
                },
            )
            self.db.execute(
                text("""
                    INSERT INTO domain_docflow.document_links
                    (id, tenant_id, from_header_id, to_header_id, relation_type, from_item_id, to_item_id, quantity_linked, created_at)
                    VALUES (:id, :tenant_id, :from_header_id, :to_header_id, :relation_type, :from_item_id, :to_item_id, :quantity_linked, NOW())
                """),
                {
                    "id": str(uuid4()), "tenant_id": self.tenant_id, "from_header_id": doc_id, "to_header_id": target_id,
                    "relation_type": relation_type, "from_item_id": str(src["id"]),
                    "to_item_id": target_item_id, "quantity_linked": qty,
                },
            )
        schreibe_preisbezug(self.db, self.tenant_id, target_id)
        schreibe_saatgut(self.db, self.tenant_id, target_id)
        # Der Folgebeleg entsteht offen, ohne Freigabe: die Pflanzenschutz-Pruefung der Freigabe gilt auch hier.
        from app.services.psm_fristen import freigabe_pruefen
        freigabe_pruefen(self.db, self.tenant_id, target_id)
        event_id = self.upsert_outbox_event("docflow.document.converted", target_id, {
            "source_doc_id": doc_id, "target_doc_id": target_id, "source_doc_type": source_type,
            "target_doc_type": payload.target_doc_type, "relation_type": relation_type,
            "idempotency_key": payload.idempotency_key,
        })
        self.db.execute(
            text("UPDATE domain_docflow.document_headers SET updated_at=NOW(), version=version+1, updated_by=:updated_by WHERE id=:id AND tenant_id=:tenant_id"),
            {"id": doc_id, "tenant_id": self.tenant_id, "updated_by": self._wer(payload.created_by)},
        )
        response = {"command": "convert", "source_doc_id": doc_id, "target_doc_id": target_id, "status": "ok",
                    "payload": {"target_doc_number": target_number, "target_doc_type": payload.target_doc_type,
                                "outbox_event_id": event_id, "total_gross": float(_money(total_gross)), "item_count": len(selected_items)}}
        self.store_idempotent_response("convert", doc_id, payload.idempotency_key, response, inhalt)
        self._protokolliere("convert", doc_id, {"target_doc_id": target_id, "target_doc_type": payload.target_doc_type,
                                                "quantities": {str(e["item"]["id"]): str(e["target_qty"]) for e in selected_items}})
        self._protokolliere("create", target_id, {"aus": doc_id, "doc_type": payload.target_doc_type})
        self.best_effort_audit("docflow_convert", "docflow_document", target_id, response)
        if commit:
            self.db.commit()
        return response

    def _steuergruppen_der_rechnung(self, doc_id: str, nummer: str) -> list[Any]:
        """Erloes und Umsatzsteuer der Rechnung je Steuerschluessel — oder der Grund, warum nicht gebucht wird.

        Bis zum 13.10.2026 gingen die Kopfsummen fest auf 8400 und 1776, gleich welcher Satz in den Positionen
        stand. Finance ist die Buchungsautoritaet: Konten und Satz kommen aus ``tax_keys``; der Beleg nennt je
        Position nur den Schluessel. Beleg und Buchung stimmen auf den Cent — die Steuer je Schluessel ist die
        Summe der Positionssteuern des Belegs, nicht neu gerechnet.
        """
        items = self.fetch_items(doc_id)
        try:
            gruppen = steuergruppen(self.db, self.tenant_id, [
                (int(i.get("line_number") or 0), i.get("tax_code"), i.get("tax_rate"), Decimal(str(i.get("line_total_net") or 0)))
                for i in items
            ])
        except Steuerklaerung as klaerung:
            raise ConflictError(f"Rechnung {nummer} nicht gebucht, bitte prüfen: {klaerung}") from klaerung
        for gruppe in gruppen:
            eigene = [i for i in items if str(i.get("tax_code") or "").strip() == gruppe.tax_code]
            gruppe.netto = _money(sum((Decimal(str(i.get("line_total_net") or 0)) for i in eigene), Decimal("0")))
            gruppe.steuer = _money(sum((Decimal(str(i.get("line_total_tax") or 0)) for i in eigene), Decimal("0")))
        return gruppen

    def post_document(self, doc_id: str, payload: Any, *, commit: bool = True) -> dict[str, Any]:
        """``commit=False`` wie bei ``release``: Buchung und Beleg gehen mit der Transaktion des Aufrufers."""
        self._sperre(doc_id)
        cached = self.load_idempotent_response("post", doc_id, payload.idempotency_key, {"posting_date": str(payload.posting_date or "")})
        if cached:
            # Die Belegsperre nicht ueber die Rueckkehr hinaus halten: Der naechste Aufruf wartete sonst darauf.
            # Ohne eigenen Abschluss gehoert die Transaktion dem Aufrufer - sie wird hier nicht zurueckgerollt.
            if commit:
                self.db.rollback()
            return {**cached, "idempotent_hit": True}
        header = self.bootstrap_doc(doc_id)
        if not header:
            raise EntityNotFoundError("DocflowDocument", doc_id)
        if payload.expected_version and int(header.get("version") or 1) != payload.expected_version:
            raise ConflictError("Version conflict")
        if str(header.get("status")) == "posted":
            raise ConflictError("Document already posted")
        if str(header.get("status")) in {"reversed", "cancelled"}:
            raise ValidationFailedError("Document cannot be posted in current status")
        if str(header.get("doc_type") or "") in POS_TYPES:
            if not self.fetch_pos_compliance(doc_id):
                raise ValidationFailedError("POS posting requires POS/TSE compliance payload")
        self._freigabe_vor_buchung(doc_id, header)
        finance_result: dict[str, str] = {}
        if str(header.get("doc_type") or "") == "sales_invoice":
            customer_id = str(header.get("customer_id") or "")
            if not customer_id:
                raise ValidationFailedError("Sales invoice posting requires customer_id")
            gruppen = self._steuergruppen_der_rechnung(doc_id, str(header["doc_number"]))
            from app.finance.steuerfindung.anzahlung import verrechnung as anzahlungen_verrechnen

            verrechnung = anzahlungen_verrechnen(self.db, self.tenant_id, header)
            # Kein eigener Commit: Buchung, Buchungsnachweis und Belegstatus werden gemeinsam festgeschrieben.
            finance_result = SalesPostingService(
                self.db, self.tenant_id, commit=False
            ).post_ausgangsrechnung_with_op(
                invoice_number=str(header["doc_number"]),
                invoice_date=header.get("document_date"),
                customer_id=customer_id,
                net_amount=Decimal(str(header.get("total_net") or 0)),
                tax_amount=Decimal(str(header.get("total_tax") or 0)),
                gross_amount=Decimal(str(header.get("total_gross") or 0)),
                posted_by=self._wer(payload.posted_by),
                steuergruppen=gruppen,
                docflow_beleg_id=doc_id,
                verrechnung=verrechnung,
            )
            # ERS (10.12.2026): Leistungsrechnung zur Ernteannahme wird gegen deren Gutschrift aufgerechnet - in
            # derselben Transaktion, ohne Auswahl durch den Anwender.
            from app.core.business_time import business_today
            from app.finance.aufrechnung import ers_aufrechnen

            aufrechnung = ers_aufrechnen(self.db, self.tenant_id, header, tag=payload.posting_date or business_today(),
                                         bediener=self._wer(payload.posted_by))
            if aufrechnung:
                finance_result = {**finance_result, "aufrechnung_journal_id": aufrechnung["journal_entry_id"]}
        doc_type = str(header.get("doc_type") or "")
        nummer = str(header["doc_number"])
        wer = self._wer(payload.posted_by)
        try:
            if doc_type == "sales_credit_memo":
                gruppen = self._steuergruppen_der_rechnung(doc_id, nummer)
                finance_result = {"journal_entry_id": buche_verkaufsgutschrift(
                    self.db, self.tenant_id, nummer=nummer, datum=header.get("document_date"), gruppen=gruppen,
                    rechnungsnummer=self._bezugsnummer(doc_id, "invoice_to_credit_memo"), posted_by=wer,
                    kunden_id=header.get("customer_id"), docflow_beleg_id=doc_id)}
            elif doc_type in {"purchase_invoice", "purchase_credit_memo"}:
                if not str(header.get("supplier_id") or ""):
                    raise ValidationFailedError("Ein Einkaufsbeleg wird nur mit Lieferant gebucht.")
                gruppen = self._vorsteuergruppen_des_belegs(doc_id, nummer)
                beleg = {"number": nummer, "date": str(header.get("document_date") or "")[:10] or None,
                         "customerId": header.get("supplier_id"), "currency": header.get("currency")}
                if doc_type == "purchase_invoice":
                    journal_id, _gruppen = buche_eingangsrechnung(
                        self.db, self.tenant_id, invoice_id=doc_id, invoice=beleg, posted_by=wer,
                        # Gutschriftsverfahren (ERS): eigene Quelle - Zahlungslauf und Aufrechnung erkennen sie daran.
                        quelle="self_billing" if str(header.get("source_system") or "") == "self_billing"
                        else "purchase_invoice", gruppen=gruppen)
                else:
                    journal_id = buche_einkaufsgutschrift(
                        self.db, self.tenant_id, nummer=nummer, datum=header.get("document_date"), gruppen=gruppen,
                        rechnungsnummer=self._bezugsnummer(doc_id, "purchase_invoice_to_credit_memo"),
                        posted_by=wer, beleg=beleg, docflow_beleg_id=doc_id)
                finance_result = {"journal_entry_id": journal_id}
        except Steuerklaerung as klaerung:
            raise ConflictError(f"Beleg {nummer} nicht gebucht, bitte prüfen: {klaerung}") from klaerung
        self._kommando("post")
        posting_id = str(uuid4())
        outbox_event_id = self.upsert_outbox_event("docflow.document.posted", doc_id, {
            "doc_id": doc_id, "doc_type": header.get("doc_type"), "idempotency_key": payload.idempotency_key,
        })
        self.db.execute(
            text("""
                INSERT INTO domain_docflow.document_postings
                (id, tenant_id, header_id, posting_type, journal_entry_id, amount, currency, idempotency_key, outbox_event_id, posted_by, posted_at)
                VALUES (:id, :tenant_id, :header_id, 'post', :journal_entry_id, :amount, :currency, :idempotency_key, :outbox_event_id, :posted_by, NOW())
            """),
            {
                "id": posting_id, "tenant_id": self.tenant_id, "header_id": doc_id,
                "amount": Decimal(str(header.get("total_gross") or 0)),
                "currency": header.get("currency") or "EUR",
                "journal_entry_id": finance_result.get("journal_entry_id"),
                "idempotency_key": payload.idempotency_key, "outbox_event_id": outbox_event_id,
                "posted_by": self._wer(payload.posted_by),
            },
        )
        self.db.execute(
            text("UPDATE domain_docflow.document_headers SET status='posted', posting_date=:posting_date, updated_at=NOW(), updated_by=:updated_by, version=version+1 WHERE id=:id AND tenant_id=:tenant_id"),
            {"id": doc_id, "tenant_id": self.tenant_id, "posting_date": payload.posting_date or date.today(), "updated_by": self._wer(payload.posted_by)},
        )
        if str(header.get("doc_type") or "") in ("sales_invoice", "sales_credit_memo"):
            self._original_archivieren(doc_id)
        response = {"command": "post", "source_doc_id": doc_id, "posting_id": posting_id, "status": "ok",
                    "payload": {"outbox_event_id": outbox_event_id, "posting_date": str(payload.posting_date or date.today()),
                                **finance_result}}
        self.store_idempotent_response("post", doc_id, payload.idempotency_key, response, {"posting_date": str(payload.posting_date or "")})
        self._protokolliere("post", doc_id, {"posting_id": posting_id, **finance_result})
        self.best_effort_audit("docflow_post", "docflow_document", doc_id, response)
        if commit:
            self.db.commit()
        else:
            self.db.flush()
        return response

    def reverse_document(self, doc_id: str, payload: Any) -> dict[str, Any]:
        self._sperre(doc_id)
        cached = self.load_idempotent_response("reverse", doc_id, payload.idempotency_key, {"reason": payload.reason})
        if cached:
            # Die Belegsperre nicht ueber die Rueckkehr hinaus halten: Der naechste Aufruf wartete sonst darauf.
            self.db.rollback()
            return {**cached, "idempotent_hit": True}
        header = self.fetch_header(doc_id)
        if not header:
            raise EntityNotFoundError("DocflowDocument", doc_id)
        if payload.expected_version and int(header.get("version") or 1) != payload.expected_version:
            raise ConflictError("Version conflict")
        if str(header.get("status")) == "reversed":
            raise ConflictError("Document already reversed")
        self._freigabe_vor_storno(header)
        finance_result: dict[str, str] = {}
        if str(header.get("doc_type") or "") == "sales_invoice":
            if str(header.get("status")) != "posted":
                raise ValidationFailedError("Only posted sales invoices can be reversed")
            # Aufrechnungen zuerst gegenbuchen: der Gegenposten (z. B. Ernte-Gutschrift) ist danach wieder offen.
            from app.finance.aufrechnung import storniere_aufrechnungen

            storniere_aufrechnungen(self.db, self.tenant_id, str(header["doc_number"]), grund=payload.reason)
            # Kein eigener Commit: Stornobuchung, Nachweis, Statushistorie und Belegstatus gemeinsam.
            finance_result = SalesPostingService(
                self.db, self.tenant_id, commit=False
            ).reverse_ausgangsrechnung(
                invoice_number=str(header["doc_number"]),
                reason=payload.reason,
            )
        doc_type = str(header.get("doc_type") or "")
        if doc_type == "purchase_invoice":
            if str(header.get("status")) != "posted":
                raise ValidationFailedError("Nur eine gebuchte Eingangsrechnung wird storniert.")
            finance_result = storniere_eingangsrechnung(
                self.db, self.tenant_id, nummer=str(header["doc_number"]), grund=payload.reason)
        elif doc_type in {"sales_credit_memo", "purchase_credit_memo"} and str(header.get("status")) == "posted":
            # Ohne Gegenbuchung waere der Beleg „storniert“ und die Buchung stuende weiter.
            raise ValidationFailedError(
                "Eine gebuchte Gutschrift wird hier noch nicht storniert: Die Gegenbuchung dafür fehlt."
            )
        self._kommando("reverse", payload.reason)
        if doc_type == "goods_receipt" and str(header.get("status")) == "completed":
            from app.services.docflow_lagerzugang import storniere_lagerzugang
            storniere_lagerzugang(self.db, self.tenant_id, header, payload.reason, self._wer(payload.reversed_by))
        if doc_type == "sales_delivery":
            # Der Lieferschein ist storniert: seine Kontrakt-Abrufe auch (gekennzeichnet, nicht geloescht - GoBD).
            self.db.execute(text(
                "UPDATE domain_ops.kon_contract_movement SET is_storniert = true, storno_grund = :g "
                "WHERE tenant_id = :t AND delivery_note_no = :nr AND NOT COALESCE(is_storniert, false)"),
                {"g": payload.reason, "t": self.tenant_id, "nr": str(header["doc_number"])})
        posting_id = str(uuid4())
        outbox_event_id = self.upsert_outbox_event("docflow.document.reversed", doc_id, {
            "doc_id": doc_id, "doc_type": header.get("doc_type"), "reason": payload.reason, "idempotency_key": payload.idempotency_key,
        })
        self.db.execute(
            text("""
                INSERT INTO domain_docflow.document_postings
                (id, tenant_id, header_id, posting_type, journal_entry_id, amount, currency, idempotency_key, outbox_event_id, posted_by, posted_at)
                VALUES (:id, :tenant_id, :header_id, 'reverse', :journal_entry_id, :amount, :currency, :idempotency_key, :outbox_event_id, :posted_by, NOW())
            """),
            {
                "id": posting_id, "tenant_id": self.tenant_id, "header_id": doc_id,
                "amount": Decimal(str(header.get("total_gross") or 0)),
                "currency": header.get("currency") or "EUR",
                "journal_entry_id": finance_result.get("reversal_entry_id"),
                "idempotency_key": payload.idempotency_key, "outbox_event_id": outbox_event_id,
                "posted_by": self._wer(payload.reversed_by),
            },
        )
        self.db.execute(
            text("UPDATE domain_docflow.document_headers SET status='reversed', updated_at=NOW(), updated_by=:updated_by, version=version+1 WHERE id=:id AND tenant_id=:tenant_id"),
            {"id": doc_id, "tenant_id": self.tenant_id, "updated_by": self._wer(payload.reversed_by)},
        )
        response = {"command": "reverse", "source_doc_id": doc_id, "posting_id": posting_id, "status": "ok",
                    "payload": {"reason": payload.reason, "outbox_event_id": outbox_event_id,
                                **finance_result}}
        self.store_idempotent_response("reverse", doc_id, payload.idempotency_key, response, {"reason": payload.reason})
        self._protokolliere("reverse", doc_id, {"posting_id": posting_id, "reason": payload.reason, **finance_result})
        self.best_effort_audit("docflow_reverse", "docflow_document", doc_id, response)
        self.db.commit()
        return response


def _geerbte_bausteine(quelle: Any, zielart: str) -> dict[str, Any]:
    """Kopfbausteine, die der Folgebeleg vom Vorgaenger erbt: nur die der Zielbelegart (Belegvertrag), nie
    Systembausteine wie ``umrechnung`` - z. B. traegt die Rechnung die Warenbewegung des Lieferscheins weiter."""
    from app.core.belegvertrag import KOPFBAUSTEINE

    erlaubt = set(KOPFBAUSTEINE.get(zielart, ()))
    return {name: inhalt for name, inhalt in (quelle or {}).items() if name in erlaubt and isinstance(inhalt, dict)}
