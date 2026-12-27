"""Kunden-Zusammenführung (DOM-CRM-004.2).

Führt eine Dublette (Verlierer) in einen Master-Kunden zusammen: die 1:n-CRM-
Historie wird umgehängt, der Verlierer per `geloescht=true` + `merged_into`
markiert (nicht physisch gelöscht → revisionssicher), und der Vorgang in
public.crm_merge_log protokolliert. Alles in EINER Transaktion.

Bewusst nur die CRM-Historie (Kontakte/Ansprechpartner/Präsente/…) — Finanz-/
Belegdaten hängen an business_partner_id und bleiben unberührt (separater
Business-Partner-Merge). 1:1-Profilsatelliten des Verlierers werden nicht
umgehängt (PK-Konflikt-Gefahr); sie verbleiben am soft-gelöschten Verlierer.
"""

from __future__ import annotations

import json
import uuid
from typing import Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

# 1:n-Historientabellen, deren kunden_nr auf den Master umgehängt wird. kunden_freitext ist ein 1:1-Satellit
# (Primaerschluessel kunden_nr) und bleibt am Verlierer - umhaengen brach mit Schluesselkonflikt ab, sobald der
# Master selbst Freitext hatte. kunden_email_verteiler legt nur das Altmodell an (keine Migration): in einer
# frischen Installation fehlt die Tabelle, sie wird dann uebersprungen statt den ganzen Merge abzubrechen.
_MOVABLE = [
    "kunden_kontakte", "kunden_ansprechpartner", "crm_gifts", "crm_capture_inbox",
    "crm_notifications", "crm_contact_marketing_prefs", "tapi_calls",
    "whatsapp_bestellungen", "kunden_adressen", "kunden_email_verteiler",
]


class MergeError(Exception):
    """Fachlicher Fehler bei der Zusammenführung (→ HTTP 422)."""


class CrmMergeService:
    def __init__(self, db: Session, tenant_id: str) -> None:
        # Mandant nur aus der Identitaet; kein Rueckfall auf den Standardmandanten (RLS-DOMAIN-CRM).
        if not tenant_id:
            raise ValueError("tenant_id required")
        self.db = db
        self.tenant_id = tenant_id

    def _kunde(self, nr: str) -> Optional[dict]:
        from app.core.public_kunden_mandant import public_kunde_im_mandanten

        return public_kunde_im_mandanten(db=self.db, kunden_nr=nr, tenant_id=self.tenant_id)

    def _vorhandene(self) -> dict[str, str]:
        """Die Tabellen aus _MOVABLE, die dieses Schema hat, je mit ihrer Mandantenbedingung. Fehlt eine Tabelle, ist
        das ein bekannter Installationsstand (Altmodell ohne Migration) - kein Fehler, der verschluckt werden muesste.
        Satelliten mit ``tenant_id`` (seit kunden_satelliten_mandant_20261226) werden zusaetzlich am Mandanten
        begrenzt; die Kundennummer ist zwar systemweit eindeutig, die Grenze soll aber nicht allein daran haengen."""
        zeilen = self.db.execute(text(
            "SELECT c.relname, EXISTS (SELECT 1 FROM pg_attribute a WHERE a.attrelid = c.oid "
            "AND a.attname = 'tenant_id' AND NOT a.attisdropped) FROM pg_class c "
            "JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname = 'public' AND c.relname = ANY(:t)"),
            {"t": _MOVABLE}).all()
        mit_mandant = dict(zeilen)
        return {t: (" AND tenant_id::text = :tid" if mit_mandant[t] else "") for t in _MOVABLE if t in mit_mandant}

    def _count(self, table: str, grenze: str, nr: str) -> int:
        # reviewed-safe: table/grenze stammen ausschliesslich aus der Allowlist _MOVABLE bzw. _vorhandene. Ein
        # SQL-Fehler hier ist echt (Vorschau und Merge sehen dieselben Tabellen) und wird nicht als 0 verschluckt.
        return int(self.db.execute(
            text(f"SELECT count(*) FROM public.{table} WHERE kunden_nr = :nr{grenze}"),  # nosec B608  # reviewed-safe: Bezeichner stammen aus einer Allowlist im Code, Werte sind gebunden
            {"nr": nr, "tid": self.tenant_id},
        ).scalar() or 0)

    def _validate(self, master_nr: str, duplicate_nr: str) -> tuple[dict, dict]:
        if master_nr == duplicate_nr:
            raise MergeError("Master und Dublette sind identisch.")
        master = self._kunde(master_nr)
        dup = self._kunde(duplicate_nr)
        if not master:
            raise MergeError(f"Master-Kunde nicht gefunden: {master_nr}")
        if not dup:
            raise MergeError(f"Dublette nicht gefunden: {duplicate_nr}")
        if master["geloescht"]:
            raise MergeError("Master-Kunde ist gelöscht/zusammengeführt.")
        if dup["geloescht"]:
            raise MergeError("Dublette ist bereits gelöscht/zusammengeführt.")
        return master, dup

    def preview(self, master_nr: str, duplicate_nr: str) -> dict:
        master, dup = self._validate(master_nr, duplicate_nr)
        moved = {t: self._count(t, grenze, duplicate_nr) for t, grenze in self._vorhandene().items()}
        return {
            "ok": True,
            "master": master, "duplicate": dup,
            "verschiebt": {t: c for t, c in moved.items() if c > 0},
            "summe_datensaetze": sum(moved.values()),
        }

    def merge(self, master_nr: str, duplicate_nr: str, bediener: str) -> dict:
        """``bediener`` ist der gepruefte Urheber aus dem Token (nie aus dem Anfragekoerper)."""
        if not (bediener or "").strip():
            raise MergeError("Gepruefter Bearbeiter fehlt.")
        master, dup = self._validate(master_nr, duplicate_nr)
        moved: dict[str, int] = {}
        try:
            for table, grenze in self._vorhandene().items():
                # reviewed-safe: table/grenze come exclusively from the module-owned _MOVABLE allowlist.
                res = self.db.execute(
                    text(f"UPDATE public.{table} SET kunden_nr = :m WHERE kunden_nr = :d{grenze}"),  # nosec B608  # reviewed-safe: Bezeichner stammen aus einer Allowlist im Code, Werte sind gebunden
                    {"m": master_nr, "d": duplicate_nr, "tid": self.tenant_id},
                )
                if res.rowcount:
                    moved[table] = int(res.rowcount)
            self.db.execute(
                text("UPDATE public.kunden SET geloescht = true, merged_into = :m, geaendert_am = now() "
                     "WHERE kunden_nr = :d AND tenant_id = :t"),
                {"m": master_nr, "d": duplicate_nr, "t": self.tenant_id},
            )
            self.db.execute(
                text("INSERT INTO public.crm_merge_log (id, tenant_id, master_nr, duplicate_nr, moved, bediener) "
                     "VALUES (:id, :t, :m, :d, CAST(:moved AS JSONB), :by)"),
                {"id": str(uuid.uuid4()), "t": self.tenant_id, "m": master_nr, "d": duplicate_nr,
                 "moved": json.dumps(moved), "by": bediener},
            )
            self.db.commit()
        except Exception as exc:  # noqa: BLE001 — atomar: bei Fehler kein Teil-Merge
            self.db.rollback()
            raise MergeError(f"Zusammenführung fehlgeschlagen: {exc}")
        return {"ok": True, "master_nr": master_nr, "duplicate_nr": duplicate_nr,
                "verschoben": moved, "summe_datensaetze": sum(moved.values())}
