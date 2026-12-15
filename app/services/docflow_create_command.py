"""Atomic, actor/content-bound DocFlow creation using existing replay storage."""
from __future__ import annotations

import json as _json
import json
from typing import Any, Optional
from uuid import NAMESPACE_URL, uuid5, uuid4
from datetime import date, datetime, timezone
from decimal import Decimal
from sqlalchemy import text
from app.core.exceptions import ConflictError, ValidationFailedError


def create_snapshot(service: Any, payload: Any) -> dict[str, Any]:
    key = payload.idempotency_key
    if key is not None and (not isinstance(key, str) or not 8 <= len(key.strip()) <= 120):
        raise ValidationFailedError('Ein gueltiger Idempotenzschluessel ist erforderlich.')
    if key and not service.akteur:
        raise ValidationFailedError('Ein gepruefter Akteur ist erforderlich.')
    content = payload.model_dump(mode='json', exclude={'idempotency_key', 'created_by'})
    if getattr(payload, 'screen_context', None) is None:
        content.pop('screen_context', None)  # Keep hashes of pre-provenance requests stable.
    content['actor'] = service.akteur
    resource = str(uuid5(NAMESPACE_URL, json.dumps([service.tenant_id, key])))
    try:
        if key:
            # No row exists yet: a transaction-scoped lock serializes this tenant/key.
            service.db.execute(text('SELECT pg_advisory_xact_lock(hashtextextended(:scope, 0))'),
                               {'scope': 'docflow.create:' + resource})
            cached = service.load_idempotent_response('create', resource, key, content)
            if cached:
                service.db.rollback()
                return cached
            if service.load_create_idempotency(key):
                raise ConflictError('Alter Auftrag ohne Inhaltsnachweis; neuer Schluessel erforderlich.')
        if payload.doc_type == 'sales_invoice':
            service._assert_invoice_customer_allowed(payload.customer_id)
        from app.services.docflow_screen_provenance import resolve_screen_context
        context = resolve_screen_context(getattr(payload, 'screen_context', None), payload.doc_type, service.tenant_id)
        if context is not None:
            from app.services.docflow_creation_context import validate_partner
            validate_partner(service.db, service.tenant_id, payload)
        doc_id = _apply_create(service, payload, context)
        snapshot = json.loads(json.dumps({'header': service.fetch_header(doc_id),
            'items': service.fetch_items(doc_id), 'pos_compliance': service.fetch_pos_compliance(doc_id),
            'screen_context': context}, default=str))
        service.upsert_outbox_event('docflow.document.created', doc_id, {
            'tenant_id': service.tenant_id, 'doc_id': doc_id, 'actor': service.akteur,
            'version': snapshot['header']['version'], 'idempotency_key': key})
        if key:
            service.store_create_idempotency(key, doc_id)
            service.store_idempotent_response('create', resource, key, snapshot, content)
        service.db.commit()
        return snapshot
    except BaseException:
        service.db.rollback()
        raise


def _eigene_reservierung(db: Any, tenant_id: str, belegart: str, akteur: Optional[str],
                         nummer: str) -> Optional[dict]:
    if not akteur:
        return None
    zeile = db.execute(text(
        "SELECT id, doc_number FROM domain_docflow.number_reservations WHERE tenant_id = :t AND doc_type = :d "
        "AND doc_number = :n AND reserved_by = :a AND header_id IS NULL FOR UPDATE"),
        {"t": tenant_id, "d": belegart, "n": nummer, "a": akteur}).mappings().first()
    return dict(zeile) if zeile else None


def _apply_create(self: Any, payload: Any, context=None) -> str:
    from app.services.docflow_service import _money, steuerrichtung
    if payload.status in {"posted", "reversed", "cancelled"}:
        raise ValidationFailedError(
            f"Ein Beleg wird nicht im Status {payload.status} angelegt; gebucht und storniert wird über die Kommandos."
        )
    now = datetime.now(timezone.utc)
    doc_id = str(uuid4())
    # Belegnummer aus dem Kreis (Nutzervorgabe 02.12.2026): ohne Angabe die beim Einstieg reservierte Nummer der
    # Person, sonst eine gezogene; sie bleibt bis zur Freigabe. Eine mitgeschickte Nummer gilt, wenn sie die eigene
    # Reservierung ist; jede andere Angabe bleibt eine Fremdbezeichnung (Import, Kasse), die Freigabe nummeriert dann.
    from app.services.beleg_nummernreservierung import anbinden, nummer_fuer_neuen_beleg

    angabe = (payload.doc_number or "").strip()
    reservierung = nummer_fuer_neuen_beleg(self.db, self.tenant_id, payload.doc_type, self.akteur, now) if not angabe \
        else _eigene_reservierung(self.db, self.tenant_id, payload.doc_type, self.akteur, angabe)
    doc_number = reservierung["doc_number"] if reservierung else angabe
    self._kommando("create")
    total_net, total_tax, total_gross = Decimal("0"), Decimal("0"), Decimal("0")
    from datetime import date as date_cls

    document_date = payload.document_date or now
    stichtag = document_date.date() if isinstance(document_date, datetime) else document_date
    if not isinstance(stichtag, date_cls):
        stichtag = None
    self.db.execute(
        text("""
            INSERT INTO domain_docflow.document_headers
            (id, tenant_id, doc_type, doc_number, status, source_system, source_ref, customer_id, supplier_id,
             currency, total_net, total_tax, total_gross, document_date, posting_date, version, created_by, updated_by, created_at, updated_at,
             bausteine)
            VALUES (:id, :tenant_id, :doc_type, :doc_number, :status, :source_system, :source_ref, :customer_id, :supplier_id,
             :currency, :total_net, :total_tax, :total_gross, :document_date, :posting_date, 1, :created_by, :updated_by, NOW(), NOW(),
             CAST(:bausteine AS jsonb))
        """),
        {
            "id": doc_id, "tenant_id": self.tenant_id, "doc_type": payload.doc_type,
            "doc_number": doc_number, "status": payload.status,
            "source_system": payload.source_system or "docflow.ui",
            "source_ref": payload.source_ref, "customer_id": payload.customer_id,
            "supplier_id": payload.supplier_id,
            "currency": payload.currency or _belegwaehrung(self.db, self.tenant_id, payload.doc_type,
                                                           payload.customer_id or payload.supplier_id),
            "total_net": _money(total_net), "total_tax": _money(total_tax), "total_gross": _money(total_gross),
            "bausteine": _json.dumps(_kopf_aus_stamm(self.db, self.tenant_id, payload.doc_type,
                                                     payload.customer_id or payload.supplier_id,
                                                     _kopf_vorbelegen(self.db, self.tenant_id, payload.doc_type,
                                                                      payload.customer_id or payload.supplier_id,
                                                                      _kopfbausteine(payload.doc_type,
                                                                                     getattr(payload, "bausteine", None)),
                                                                      getattr(self, "bediener", None), document_date),
                                                     document_date),
                                     default=str),
            "document_date": document_date,
            "posting_date": payload.posting_date,
            "created_by": self._wer(payload.created_by), "updated_by": self._wer(payload.created_by),
        },
    )
    if reservierung:
        anbinden(self.db, self.tenant_id, reservierung["id"], doc_id)
        if payload.status != "draft":
            from app.services.beleg_nummernreservierung import vergeben

            vergeben(self.db, self.tenant_id, doc_id, payload.doc_type, now)
    total_net, total_tax, total_gross = self._insert_items(
        doc_id, payload.items, steuerrichtung(payload.doc_type), am=stichtag
    )
    self.db.execute(
        text("UPDATE domain_docflow.document_headers SET total_net=:n, total_tax=:t, total_gross=:g WHERE id=:id AND tenant_id=:tenant_id"),
        {"id": doc_id, "tenant_id": self.tenant_id, "n": _money(total_net), "t": _money(total_tax), "g": _money(total_gross)},
    )
    self.upsert_pos_compliance(doc_id, payload.pos_compliance)
    self._protokolliere("create", doc_id, {"doc_type": payload.doc_type, "doc_number": doc_number,
                                           "status": payload.status, "screen_context": context})
    self.best_effort_audit("docflow_create", "docflow_document", doc_id,
                           {"doc_type": payload.doc_type, "doc_number": doc_number, "status": payload.status})
    return doc_id



def _kopf_vorbelegen(db: Any, tenant_id: str, belegart: str, partner: Any, bausteine: dict,
                     bediener: Optional[str], belegdatum: Any) -> dict:
    """Neuer Beleg wie in L3 (Vorgabe 14.12.2026): was der Stamm und die Anmeldung wissen, steht schon im Kopf.

    * Bediener = Kuerzel der angemeldeten Person (Systemfeld, nie Eingabe).
    * Vertreter aus dem Stamm des Partners, solange keiner gewaehlt ist.
    * Abladestelle = Standard-Lieferanschrift des Partners (Lieferanschrift mit Standardkennzeichen, sonst die
      Standardanschrift), solange weder Abladestelle noch abweichende Lieferadresse erfasst sind; den Adresstext schreibt
      ``abladestelle_aufloesen``.
    * Lieferschein: Liefertermin = Geschaeftsdatum des Belegs.
    Die Niederlassung (Hauptgeschaeftsstelle 0) gibt ``_kopf_aus_stamm`` vor.
    """
    from app.core.belegvertrag import KOPFBAUSTEINE
    from app.core.business_time import business_date_at, business_today
    from app.services.beleg_abladestellen import geschaeftspartner

    erlaubt = KOPFBAUSTEINE.get(belegart, ())
    ergebnis = {name: dict(werte or {}) for name, werte in (bausteine or {}).items()}
    bp = geschaeftspartner(db, tenant_id, belegart, str(partner) if partner else None)
    if "organisation" in erlaubt:
        organisation = ergebnis.get("organisation", {})
        organisation.pop("bediener", None)
        if bediener:
            organisation["bediener"] = bediener
        if not organisation.get("vertreter") and bp:
            vertreter = db.execute(text(
                "SELECT b.vertreter_nr FROM domain_crm.business_partners b JOIN domain_shared.crm_vertreter v "
                "ON v.tenant_id = b.tenant_id AND v.vertreter_nr = b.vertreter_nr AND coalesce(v.aktiv, true) "
                "WHERE b.tenant_id = :t AND b.partner_id = :bp"), {"t": tenant_id, "bp": bp}).scalar()
            if vertreter:
                organisation["vertreter"] = vertreter
        if organisation:
            ergebnis["organisation"] = organisation
    if "lieferung" in erlaubt:
        lieferung = ergebnis.get("lieferung", {})
        if bp and not lieferung.get("abladestelle") and not str(lieferung.get("lieferadresse") or "").strip():
            standard = db.execute(text(
                "SELECT id::text FROM domain_crm.business_partner_addresses WHERE tenant_id = :t "
                "AND partner_id::text = :bp ORDER BY (address_type = 'shipping' AND is_default) DESC, "
                "is_default DESC, (address_type = 'shipping') DESC, created_at LIMIT 1"),
                {"t": tenant_id, "bp": bp}).scalar()
            if standard:
                lieferung["abladestelle"] = standard
        if belegart == "sales_delivery" and not lieferung.get("liefertermin"):
            tag = business_date_at(belegdatum) if isinstance(belegdatum, datetime) else (belegdatum or business_today())
            lieferung["liefertermin"] = tag.isoformat()
        if lieferung:
            ergebnis["lieferung"] = lieferung
    return ergebnis


def _kopf_aus_stamm(db: Any, tenant_id: str, belegart: str, partner: Any, bausteine: dict, belegdatum: Any,
                    niederlassung_vorgeben: bool = True) -> dict:
    """Auswahlfelder des Kopfs gegen den Stamm pruefen und Systemfelder fuellen: Abladestelle -> Adresstext
    (beleg_abladestellen), Zahlungsbedingung/Niederlassung/Kostenstelle/Lager (beleg_kopfauswahl)."""
    from app.services.beleg_abladestellen import abladestelle_aufloesen
    from app.services import beleg_kopfauswahl

    if niederlassung_vorgeben:
        bausteine = beleg_kopfauswahl.niederlassung_vorgeben(db, tenant_id, bausteine)
    stichtag = belegdatum.date() if hasattr(belegdatum, "date") and callable(belegdatum.date) else belegdatum
    geprueft = abladestelle_aufloesen(db, tenant_id, belegart, str(partner) if partner else None, bausteine)
    return beleg_kopfauswahl.kopfauswahl_pruefen(db, tenant_id, geprueft,
                                                 stichtag if isinstance(stichtag, date) else None)


def _belegwaehrung(db: Any, tenant_id: str, belegart: str, partner: Any) -> str:
    """Ohne Angabe: Waehrung des Geschaeftspartners (Stamm), sonst Standardwaehrung des Mandanten."""
    from app.core.belegvertrag import WAEHRUNGEN
    from app.services.beleg_abladestellen import geschaeftspartner
    from app.services.waehrungskurse import standardwaehrung

    bp = geschaeftspartner(db, tenant_id, belegart, str(partner)) if partner else None
    eigene = db.execute(text("SELECT upper(currency_code) FROM domain_crm.business_partners WHERE tenant_id = :t "
                             "AND partner_id::text = :bp"), {"t": tenant_id, "bp": bp}).scalar() if bp else None
    return eigene if eigene in {c for c, _n in WAEHRUNGEN} else standardwaehrung(db, tenant_id)


def _kopfbausteine(belegart: str, werte: Any) -> dict:
    """Kopfbausteine der Belegart (Belegvertrag); Unbekanntes ist ein Pruefgrund, kein stilles Verwerfen."""
    from app.core.belegvertrag import pruefe_kopfbausteine
    from app.core.exceptions import ValidationFailedError

    try:
        return pruefe_kopfbausteine(belegart, werte)
    except ValueError as fehler:
        raise ValidationFailedError(str(fehler)) from fehler
