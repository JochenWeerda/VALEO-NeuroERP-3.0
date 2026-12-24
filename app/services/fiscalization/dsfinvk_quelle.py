"""Kassenabschluesse fuer den eigenen DSFinV-K-Export aus der Datenbank laden (anbieterneutral, 23.12.2026).

Leitfaden ist das TSE-Journal (``pos_fiscal_transactions``): Jeder Vorgang, den die Kasse an die TSE gegeben hat, wird
ein Bon - Verkauf, Storno und Retoure mit ihren Positionen aus dem Kassenbeleg, Anfangsbestand, Einlage, Entnahme und
Gutscheinverkauf als Geldbewegung, abgebrochene Vorgaenge als ``AVBelegabbruch``. Vorgaenge im TSE-Ausfall stehen mit
``TSE_TA_FEHLER`` statt Signatur im Export (AEAO zu § 146a, Nr. 1.14).

Die TSE-Angaben (Seriennummer, Algorithmus, oeffentlicher Schluessel) liest der Export aus der gespeicherten Antwort
jedes Anbieters, nicht aus einem anbieterspezifischen Aufruf.
"""
from __future__ import annotations

from datetime import date, datetime, time, timezone
from decimal import Decimal
from typing import Any, Mapping, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.exceptions import EntityNotFoundError, ValidationFailedError
from app.services.fiscalization.providers import zertifikat_base64
from app.services.fiscalization.dsfinvk_export import (
    Abschluss,
    Bezug,
    Bon,
    Position,
    Signatur,
    Tse,
    Unternehmen,
    Zahlung,
)

SOFTWARE_VERSION = "3.0"
AUSFALL = "AUSFALL"
_KASSENBELEGE = ("pos_receipt", "pos_storno", "pos_retoure")
#: Geldbewegung der Kasse -> GV_TYP (Anhang C) je Zweck
_GELDBEWEGUNG = {("ANFANGSBESTAND", None): "Anfangsbestand", ("EINLAGE", "bank"): "Geldtransit",
                 ("ENTNAHME", "bank"): "Geldtransit", ("ENTNAHME", "privat"): "Privatentnahme",
                 ("EINLAGE", "privat"): "Privateinlage"}
_ZAHLWEG = {"CASH": "bar", "NON_CASH": "karte", "BAR": "bar", "KARTE": "karte"}

_SQL_TAGE = (
    "SELECT id::text AS id, kasse_id, datum, z_nr, abgeschlossen_am FROM domain_pos.pos_tagesabschluesse "
    "WHERE tenant_id = :t AND status = 'ABGESCHLOSSEN' AND datum BETWEEN :von AND :bis "
    "AND (CAST(:kasse AS text) IS NULL OR kasse_id = :kasse) ORDER BY kasse_id, z_nr")
_SQL_VORGAENGE = (
    "SELECT transaction_id, terminal_id, transaction_type, state, receipt_number, gross_total, payment_breakdown, "
    "signature, signature_counter, serial_number, started_at, finished_at, provider_response, created_at "
    "FROM domain_docflow.pos_fiscal_transactions WHERE tenant_id = :t AND cash_register_id = :kasse "
    "AND business_date = :tag AND state IN ('FINISHED', 'CANCELLED', 'AUSFALL') ORDER BY started_at, created_at")
_SQL_BELEG = (
    "SELECT id::text AS id, doc_type, doc_number, total_gross, created_by, customer_id, source_ref, "
    "COALESCE(bausteine->'kasse', '{}'::jsonb) AS kasse FROM domain_docflow.document_headers "
    "WHERE tenant_id = :t AND id::text = :id")
_SQL_POSITIONEN = (
    "SELECT line_number, article_number, description, quantity, unit, tax_rate, line_total_net, line_total_tax, "
    "line_total_gross FROM domain_docflow.document_items WHERE header_id::text = :id ORDER BY line_number")
_SQL_BEWEGUNG = "SELECT zweck, grund FROM domain_pos.pos_kassenbewegungen WHERE tenant_id = :t AND id::text = :id"
_SQL_UNTERNEHMEN = "SELECT name, COALESCE(settings, '{}'::jsonb) AS s FROM domain_shared.tenants WHERE id = :t"
_SQL_FRUEHERER_BON = (
    "SELECT f.business_date, z.z_nr, f.started_at FROM domain_docflow.pos_fiscal_transactions f "
    "LEFT JOIN domain_pos.pos_tagesabschluesse z ON z.tenant_id = f.tenant_id AND z.kasse_id = f.cash_register_id "
    "AND z.datum = f.business_date::text WHERE f.tenant_id = :t AND f.transaction_id = :id")


def _d(wert: Any) -> Decimal:
    return Decimal(str(wert if wert not in (None, "") else 0))


def _utc(wert: Optional[datetime], ersatz: datetime) -> datetime:
    wert = wert or ersatz
    return wert if wert.tzinfo else wert.replace(tzinfo=timezone.utc)


class DsfinvkQuelle:
    def __init__(self, db: Session, tenant_id: str, zertifikate: Optional[Mapping[str, str]] = None) -> None:
        # Zertifikate je TSE-Seriennummer vom Anbieter (FiscalizationService.tse_zertifikate); anbieterneutral.
        self.db, self.tenant_id, self.zertifikate = db, tenant_id, dict(zertifikate or {})

    def abschluesse(self, von: date, bis: date, kasse: Optional[str] = None) -> list[Abschluss]:
        if bis < von:
            raise ValidationFailedError("Der Zeitraum endet vor seinem Beginn.")
        # ``datum`` ist ISO-Text: der Textvergleich ordnet wie das Datum
        tage = self.db.execute(text(_SQL_TAGE), {"t": self.tenant_id, "von": von.isoformat(), "bis": bis.isoformat(),
                                                 "kasse": kasse}).mappings().all()
        if not tage:
            raise EntityNotFoundError("Kassenabschluss", f"{von.isoformat()} bis {bis.isoformat()}")
        unternehmen = self._unternehmen()
        return [self._abschluss(dict(tag), unternehmen) for tag in tage]

    # --- intern -------------------------------------------------------------------------------------------------

    def _unternehmen(self) -> tuple[Unternehmen, str]:
        zeile = self.db.execute(text(_SQL_UNTERNEHMEN), {"t": self.tenant_id}).mappings().one()
        s = zeile["s"] or {}
        anschrift = s.get("anschrift") or s.get("standort") or {}
        u = Unternehmen(name=zeile["name"], strasse=anschrift.get("strasse") or "", plz=anschrift.get("plz") or "",
                        ort=anschrift.get("ort") or "", land=anschrift.get("land") or "DEU",
                        stnr=s.get("steuernummer") or "", ustid=s.get("ust_id") or "")
        return u, (s.get("standort") or {}).get("name") or zeile["name"]

    def _abschluss(self, tag: dict[str, Any], unternehmen: tuple[Unternehmen, str]) -> Abschluss:
        datum = tag["datum"] if isinstance(tag["datum"], date) else date.fromisoformat(str(tag["datum"]))
        erstellung = _utc(tag["abgeschlossen_am"], datetime.combine(datum, time(23, 59), timezone.utc))
        vorgaenge = self.db.execute(text(_SQL_VORGAENGE), {"t": self.tenant_id, "kasse": tag["kasse_id"],
                                                           "tag": datum}).mappings().all()
        tses: dict[str, Tse] = {}
        bons = [self._bon(nr, dict(v), tses, erstellung) for nr, v in enumerate(vorgaenge, start=1)]
        return Abschluss(kasse_id=tag["kasse_id"], z_nr=int(tag["z_nr"]), erstellung=erstellung, buchungstag=datum,
                         unternehmen=unternehmen[0], standort=unternehmen[1], kasse_seriennummer=tag["kasse_id"],
                         software_version=SOFTWARE_VERSION, bons=tuple(bons), tses=tuple(tses.values()),
                         terminals=tuple(sorted({b.terminal_id for b in bons if b.terminal_id})))

    def _tse(self, v: dict[str, Any], tses: dict[str, Tse]) -> Optional[int]:
        seriennummer = v["serial_number"]
        if not seriennummer:
            return None
        if seriennummer not in tses:
            antwort = v["provider_response"] or {}
            zertifikat = zertifikat_base64(antwort.get("certificate") or antwort.get("tss_certificate")
                                           or self.zertifikate.get(seriennummer))
            # TSE_ZERTIFIKAT_I und _II fassen je 1000 Zeichen; ein laengeres Zertifikat wuerde still gekuerzt.
            if len(zertifikat) > 2000:
                raise ValidationFailedError(f"Das Zertifikat der TSE {seriennummer} ist laenger als die 2000 Zeichen, "
                                            "die die DSFinV-K in tse.csv vorsieht.")
            signatur = antwort.get("signature") if isinstance(antwort.get("signature"), dict) else {}
            tses[seriennummer] = Tse(
                tse_id=len(tses) + 1, seriennummer=seriennummer,
                signaturalgorithmus=str(signatur.get("algorithm") or antwort.get("signature_algorithm") or ""),
                zeitformat=str((antwort.get("log") or {}).get("timestamp_format")
                               or antwort.get("signature_timestamp_format") or "unixTime"),
                oeffentlicher_schluessel=str(signatur.get("public_key") or antwort.get("public_key") or ""),
                zertifikat=zertifikat)
        return tses[seriennummer].tse_id

    def _signatur(self, nr: int, v: dict[str, Any], tses: dict[str, Tse], ende: datetime) -> Optional[Signatur]:
        tse_id = self._tse(v, tses)
        antwort = v["provider_response"] or {}
        if v["state"] == AUSFALL:
            return Signatur(tse_id=tse_id or 1, transaktionsnummer=nr, start=_utc(v["started_at"], ende),
                            ende=_utc(v["finished_at"], ende), signaturzaehler=0, signatur="",
                            fehler=str(antwort.get("ausfall") or "TSE ausgefallen")[:200])
        if tse_id is None or not v["signature"]:
            return None
        return Signatur(tse_id=tse_id, transaktionsnummer=int(antwort.get("number") or nr),
                        start=_utc(v["started_at"], ende), ende=_utc(v["finished_at"], ende),
                        signaturzaehler=int(v["signature_counter"] or 0), signatur=v["signature"],
                        vorgangsart=str(antwort.get("process_type") or "Kassenbeleg-V1"))

    def _bon(self, nr: int, v: dict[str, Any], tses: dict[str, Tse], erstellung: datetime) -> Bon:
        start, ende = _utc(v["started_at"], erstellung), _utc(v["finished_at"] or v["started_at"], erstellung)
        grund = dict(bon_id=str(v["transaction_id"]), bon_nr=nr, start=start, ende=ende,
                     terminal_id=v["terminal_id"] or "", signatur=self._signatur(nr, v, tses, erstellung))
        if v["state"] == "CANCELLED":
            return Bon(**grund, bon_typ="AVBelegabbruch", positionen=(), zahlungen=(), brutto=Decimal(0))
        art = str(v["transaction_type"]).upper()
        if art in ("ANFANGSBESTAND", "EINLAGE", "ENTNAHME", "GUTSCHEIN"):
            return self._geldbewegung(grund, v, art)
        return self._kassenbeleg(grund, v)

    def _geldbewegung(self, grund: dict[str, Any], v: dict[str, Any], art: str) -> Bon:
        betrag = _d(v["gross_total"])
        if art == "GUTSCHEIN":
            gv, text_ = "MehrzweckgutscheinKauf", f"Gutschein {v['receipt_number'] or ''}".strip()
        else:
            bewegung = self.db.execute(text(_SQL_BEWEGUNG), {"t": self.tenant_id,
                                                             "id": v["transaction_id"]}).mappings().first() or {}
            zweck = None if art == "ANFANGSBESTAND" else bewegung.get("zweck") or "bank"
            gv, text_ = _GELDBEWEGUNG[(art, zweck)], bewegung.get("grund") or art.capitalize()
        zahlungen = tuple(Zahlung(_ZAHLWEG.get(str(weg).upper(), str(weg).lower()), _d(b))
                          for weg, b in sorted((v["payment_breakdown"] or {}).items())) or (Zahlung("bar", betrag),)
        position = Position(1, text_[:255], Decimal(1), "Stk", None, betrag, betrag, Decimal(0), gv_typ=gv)
        return Bon(**grund, positionen=(position,), zahlungen=zahlungen, brutto=betrag)

    def _kassenbeleg(self, grund: dict[str, Any], v: dict[str, Any]) -> Bon:
        kopf = self.db.execute(text(_SQL_BELEG), {"t": self.tenant_id, "id": v["transaction_id"]}).mappings().first()
        if kopf is None or kopf["doc_type"] not in _KASSENBELEGE:
            raise EntityNotFoundError("Kassenbeleg", str(v["transaction_id"]))
        vz = -1 if kopf["doc_type"] != "pos_receipt" else 1
        positionen = [Position(int(p["line_number"]), (p["description"] or p["article_number"] or "")[:255],
                               vz * _d(p["quantity"]), p["unit"] or "Stk", _d(p["tax_rate"]),
                               vz * _d(p["line_total_gross"]), vz * _d(p["line_total_net"]),
                               vz * _d(p["line_total_tax"]), artikelnummer=p["article_number"] or "")
                      for p in self.db.execute(text(_SQL_POSITIONEN), {"id": kopf["id"]}).mappings()]
        zahlungen: list[Zahlung] = []
        zeile = len(positionen)
        for z in (kopf["kasse"] or {}).get("zahlungen") or []:
            betrag = vz * _d(z.get("betrag"))
            if z.get("art") == "gutschein":  # eingeloester Gutschein: nicht steuerbare Minderung, keine Zahlung (K6a)
                zeile += 1
                positionen.append(Position(zeile, f"Gutschein {z.get('code') or ''}".strip(), Decimal(1), "Stk", None,
                                           -betrag, -betrag, Decimal(0), gv_typ="MehrzweckgutscheinEinloesung"))
            else:
                zahlungen.append(Zahlung(str(z.get("art")), betrag, "Girocard" if z.get("art") == "karte" else ""))
        # Gespeicherter Bonbetrag, nicht neu gerechnet: Warenwert des Belegs abzueglich eingeloester Gutscheine.
        eingeloest = sum((p.brutto for p in positionen if p.gv_typ == "MehrzweckgutscheinEinloesung"), Decimal(0))
        brutto = vz * _d(kopf["total_gross"]) + eingeloest
        bezug = None
        if kopf["doc_type"] != "pos_receipt" and kopf["source_ref"]:
            frueher = self.db.execute(text(_SQL_FRUEHERER_BON), {"t": self.tenant_id,
                                                                 "id": str(kopf["source_ref"])}).mappings().first()
            if frueher:
                bezug = Bezug(bon_id=str(kopf["source_ref"]), z_nr=int(frueher["z_nr"] or 0),
                              datum=_utc(frueher["started_at"], grund["start"]),
                              art="Storno" if kopf["doc_type"] == "pos_storno" else "Retoure")
        return Bon(**grund, positionen=tuple(positionen), zahlungen=tuple(zahlungen), brutto=brutto,
                   storno=kopf["doc_type"] == "pos_storno", bediener_id=str(kopf["created_by"] or "")[:50],
                   kunde_id=str(kopf["customer_id"] or "")[:50], bezug=bezug)
