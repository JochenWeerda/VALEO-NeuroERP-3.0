"""Notbetrieb der Kasse: Bons, die ohne Netz im Browser kassiert wurden, nachreichen (ADR kasse-neuaufbau, K5).

Ohne Verbindung zum Server kassiert die Kasse mit den zuletzt geladenen Preisen weiter und druckt einen Notbon
(„ohne TSE“). Sobald die Verbindung zurueck ist, reicht der Browser jeden Notbon hier ein:

* Der Notbon wird ein gewoehnlicher Kassenbon (``pos_receipt``) - mit dem Preis, den der Kunde bezahlt hat, der
  Verkaufszeit des Notbons und einem Vorgang ohne Signatur (``AUSFALL``). Er zaehlt zum offenen Kassentag.
* Was sich nicht glatt buchen laesst, landet in der Klaerliste: Preis weicht vom heutigen ab, Notbon aus einem
  anderen Kassentag, Artikel unbekannt oder ohne Steuerschluessel, Freigabe verweigert (zum Beispiel Sachkunde).
  Laesst sich der Bon gar nicht buchen, haelt der Klaerfall die Angaben des Notbons fest; die Kassendifferenz beim
  Abschluss erklaert sich daraus.
* Die Kennung des Notbons macht das Nachreichen wiederholbar: ein zweites Mal entsteht nichts Neues.
"""
from __future__ import annotations

import json
import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import text

from app.core.business_time import business_date_at, business_timezone
from app.core.exceptions import ConflictError, EntityNotFoundError, ValidationFailedError
from app.services.pos_kassentag import Kassentage
from app.services.pos_verkauf import BELEGART, KassenVerkauf, geld

GRUND = "Notbetrieb ohne Netz"
ANLASS = {"preis": "Preis", "sachkunde": "Sachkunde", "kassentag": "Kassentag", "artikel": "Artikel",
          "freigabe": "Freigabe"}

_SQL_KLAERFALL_NEU = (
    "INSERT INTO domain_pos.pos_klaerfaelle (id, tenant_id, beleg_id, offline_id, anlass, text) "
    "VALUES (CAST(:id AS uuid), :t, CAST(:beleg AS uuid), :offline, :anlass, :text)")
_SQL_KLAERFAELLE = (
    "SELECT k.id::text AS id, k.beleg_id::text AS beleg_id, h.doc_number AS beleg, k.offline_id, k.anlass, k.text, "
    "k.erstellt_am, k.erledigt_am, k.erledigt_von, k.erledigung FROM domain_pos.pos_klaerfaelle k "
    "LEFT JOIN domain_docflow.document_headers h ON h.id::text = k.beleg_id::text AND h.tenant_id = k.tenant_id "
    "WHERE k.tenant_id = :t AND (CAST(:offen AS boolean) IS NOT TRUE OR k.erledigt_am IS NULL) "
    "ORDER BY k.erstellt_am DESC LIMIT :grenze")
_SQL_KLAERFAELLE_DES_NOTBONS = (
    "SELECT k.id::text AS id, k.anlass, k.text FROM domain_pos.pos_klaerfaelle k "
    "WHERE k.tenant_id = :t AND k.offline_id = :offline ORDER BY k.erstellt_am")
_SQL_ERLEDIGEN = (
    "UPDATE domain_pos.pos_klaerfaelle SET erledigt_am = now(), erledigt_von = :wer, erledigung = :erledigung "
    "WHERE id = CAST(:id AS uuid) AND tenant_id = :t AND erledigt_am IS NULL")


def _euro(betrag: Decimal) -> str:
    return f"{betrag:.2f} €".replace(".", ",")


class KassenNotbetrieb(KassenVerkauf):
    """Nachreichen von Notbons und die Klaerliste dazu."""

    async def nachreichen(self, *, offline_id: str, zeit: datetime, positionen: list[dict[str, Any]],
                          zahlungen: list[dict[str, Any]], gegeben: Optional[Decimal] = None) -> dict[str, Any]:
        """Notbon buchen. Antwort: Bon (oder keiner) und die Klaerfaelle, die dabei entstanden."""
        offline_id = (offline_id or "").strip()
        if not 8 <= len(offline_id) <= 120:
            raise ValidationFailedError("Die Kennung des Notbons fehlt.")
        if not positionen:
            raise ValidationFailedError("Ein Notbon ohne Position gibt es nicht.")
        schluessel = f"kasse-notbon:{offline_id}"
        vorhanden = self.belege.load_create_idempotency(schluessel)
        if vorhanden or self._klaerfaelle_des_notbons(offline_id):
            return self._ergebnis(vorhanden, offline_id)
        tag = Kassentage(self.db, self.tenant_id, self.akteur).fuer_verkauf()  # ohne offene Kasse: spaeter erneut
        verkauft = business_date_at(zeit)
        probe = self.db.begin_nested()
        try:
            doc_id = await self._buchen(offline_id, zeit, tag, positionen, zahlungen, gegeben)
        except (ValidationFailedError, EntityNotFoundError, ConflictError) as grund:
            probe.rollback()
            anlass = "artikel" if isinstance(grund, EntityNotFoundError) or "Steuerschlüssel" in str(grund.detail) \
                else "sachkunde" if "Sachkunde" in str(grund.detail) else "freigabe"
            ortszeit = zeit.astimezone(business_timezone())
            self._klaerfall(None, offline_id, anlass, f"Notbon vom {ortszeit:%d.%m.%Y %H:%M} nicht gebucht: "
                            f"{str(grund.detail).rstrip('.')}. Angaben: {self._angaben(positionen, zahlungen)}")
            self.db.commit()
            return self._ergebnis(None, offline_id)
        probe.commit()
        self.belege.store_create_idempotency(schluessel, doc_id)
        if verkauft.isoformat() != tag["datum"]:
            self._klaerfall(doc_id, offline_id, "kassentag",
                            f"Notbon vom {verkauft:%d.%m.%Y} im Kassentag {date.fromisoformat(str(tag['datum'])):%d.%m.%Y} "
                            "nachgereicht.")
        self.db.commit()
        return self._ergebnis(doc_id, offline_id)

    async def _buchen(self, offline_id: str, zeit: datetime, tag: dict[str, Any], positionen: list[dict[str, Any]],
                      zahlungen: list[dict[str, Any]], gegeben: Optional[Decimal]) -> str:
        from datetime import date

        from app.api.v1.schemas.docflow_schemas import DocflowCreateRequest
        from app.services.docflow_create_command import _apply_create

        zeilen = [{"artikelnummer": str(p["artikelnummer"]), "menge": Decimal(str(p["menge"])),
                   "preis_brutto_bezahlt": Decimal(str(p["preis_brutto"])), "rabatt_prozent": Decimal("0")}
                  for p in positionen]
        for z in zeilen:
            if z["preis_brutto_bezahlt"] < 0 or z["preis_brutto_bezahlt"] != geld(z["preis_brutto_bezahlt"]):
                raise ValidationFailedError(f"Artikel {z['artikelnummer']}: Preis auf den Cent und nicht negativ.")
        doc_id = _apply_create(self.belege, DocflowCreateRequest(
            doc_type=BELEGART, source_system="kasse", currency="EUR"))
        await self._positionen_schreiben(doc_id, zeilen, None)
        for z in zeilen:
            heute = (await self.artikel(z["artikelnummer"], z["menge"]))
            if heute["sachkunde_noetig"]:
                raise ValidationFailedError(f"Artikel {z['artikelnummer']}: Abgabe nur mit Sachkundenachweis.")
            if heute["preis_brutto"] != z["preis_brutto_bezahlt"]:
                self._klaerfall(doc_id, offline_id, "preis",
                                f"Artikel {z['artikelnummer']}: bezahlt {_euro(z['preis_brutto_bezahlt'])}, "
                                f"heutiger Preis {_euro(heute['preis_brutto'])}.")
        kopf = self._kopf(doc_id, sperren=True, arten=(BELEGART,))
        zeilen_zahlung = self._zahlungen_pruefen(zahlungen, Decimal(str(kopf["total_gross"] or 0)))
        rueckgeld = self._rueckgeld(zeilen_zahlung, gegeben)
        self._kasse_merken(doc_id, {
            "zahlungen": [{"art": art, "betrag": str(betrag)} for art, betrag in zeilen_zahlung],
            "gegeben": str(gegeben) if gegeben is not None else None, "rueckgeld": str(rueckgeld),
            "notbon": {"kennung": offline_id, "zeit": zeit.isoformat()}})
        self._freigeben_und_ausbuchen(doc_id)
        kopf = self._kopf(doc_id)
        self.fiskal.nachtragen(self._kommando(doc_id, zeilen_zahlung, str(kopf["doc_number"])), beginn=zeit,
                               geschaeftstag=date.fromisoformat(tag["datum"]), grund=GRUND)
        self._status(doc_id, "completed", "complete")
        return doc_id

    # ── Klaerliste ────────────────────────────────────────────────────────────

    def klaerfaelle(self, nur_offene: bool = True, grenze: int = 200) -> list[dict[str, Any]]:
        zeilen = self.db.execute(text(_SQL_KLAERFAELLE), {"t": self.tenant_id, "offen": nur_offene,
                                                          "grenze": grenze}).mappings()
        return [{**z, "anlass_text": ANLASS[z["anlass"]], "erledigt": z["erledigt_am"] is not None} for z in zeilen]

    def erledigen(self, klaerfall_id: str, erledigung: str) -> dict[str, Any]:
        erledigung = (erledigung or "").strip()[:500]
        if len(erledigung) < 3:
            raise ValidationFailedError("Bitte kurz festhalten, wie der Fall erledigt wurde.")
        try:
            uuid.UUID(klaerfall_id)
        except ValueError as grund:
            raise EntityNotFoundError("Klärfall", klaerfall_id) from grund
        if not self.db.execute(text(_SQL_ERLEDIGEN), {"id": klaerfall_id, "t": self.tenant_id, "wer": self.akteur,
                                                      "erledigung": erledigung}).rowcount:
            raise ConflictError("Dieser Klärfall ist schon erledigt oder unbekannt.")
        self.db.commit()
        return next(z for z in self.klaerfaelle(nur_offene=False, grenze=500) if z["id"] == klaerfall_id)

    def _klaerfall(self, beleg_id: Optional[str], offline_id: str, anlass: str, inhalt: str) -> None:
        self.db.execute(text(_SQL_KLAERFALL_NEU), {"id": str(uuid.uuid4()), "t": self.tenant_id, "beleg": beleg_id,
                                                   "offline": offline_id, "anlass": anlass, "text": inhalt[:1000]})

    def _klaerfaelle_des_notbons(self, offline_id: str) -> list[dict[str, Any]]:
        return [dict(z) for z in self.db.execute(text(_SQL_KLAERFAELLE_DES_NOTBONS),
                                                  {"t": self.tenant_id, "offline": offline_id}).mappings()]

    def _ergebnis(self, doc_id: Optional[str], offline_id: str) -> dict[str, Any]:
        return {"kennung": offline_id, "bon": self.bon(doc_id) if doc_id else None,
                "klaerfaelle": self._klaerfaelle_des_notbons(offline_id)}

    @staticmethod
    def _angaben(positionen: list[dict[str, Any]], zahlungen: list[dict[str, Any]]) -> str:
        return json.dumps({"positionen": positionen, "zahlungen": zahlungen}, ensure_ascii=False, default=str)[:600]
