"""Barverkauf an der Kasse (ADR kasse-neuaufbau-20261221, Schritt K1).

Der Bon ist ein DocFlow-Beleg ``pos_receipt``: Mit der ersten Position entstehen Entwurf, Nummer und die
TSE-Transaktion (Kennung = Belegkennung, § 2 KassenSichV). Parken heisst, der Entwurf bleibt offen; ein Abbruch wird
signiert und bleibt als ``cancelled`` erhalten.

Preis, Steuersatz und Summen kommen vom Server. An der Kasse gilt der Bruttopreis je Einheit auf den Cent; Netto und
Steuer werden je Position herausgerechnet, damit die Summe der Positionen der bezahlte Betrag ist.

Bezahlen: Probelauf von Freigabe (Pflanzenschutzfrist, Sachkunde) und Lagerabgang in einem Sicherungspunkt, dann die
Signatur, dann dieselben Schritte endgueltig. Der Fiskaldienst schreibt die Signatur selbst fest; scheitert danach
etwas, ist der Bon signiert und unveraenderlich, und erneutes Abschliessen holt den Rest ohne zweite Signatur nach.
Den Erloes bucht der Tagesabschluss.
"""
from __future__ import annotations

import json
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.business_time import business_today
from app.core.exceptions import ConflictError, EntityNotFoundError, ValidationFailedError
from app.core.kaufmaennisch import geld
from app.finance.steuerschluessel import Steuerklaerung, satz_des_schluessels
from app.services import psm_sachkunde
from app.services.docflow_service import DocflowService
from app.services.fiscalization.contracts import FinishTransactionCommand, FiscalLine, PaymentLine
from app.services.fiscalization.service import AUSFALL, FiscalizationService
from app.services.pos_gutschein import KassenGutscheine, code_normalisieren
from app.services.pos_kassentag import Kassentage

BELEGART = "pos_receipt"
STORNO, RETOURE = "pos_storno", "pos_retoure"
#: Belegart -> Name an der Kasse; Storno und Rueckgabe (``pos_ruecknahme``) stehen auf dem Bon mit negativen Betraegen.
ART = {BELEGART: "verkauf", STORNO: "storno", RETOURE: "retoure"}
KASSENBELEGE = tuple(ART)
HUNDERT = Decimal("100")


def tse_angaben(tse: Optional[dict[str, Any]]) -> Optional[dict[str, Any]]:
    """TSE-Angaben fuer den Druck (Bon, Gutschein) aus der gespeicherten Transaktion."""
    if tse is None:
        return None
    antwort = tse["provider_response"] or {}
    return {
        "zustand": tse["state"], "transaktion": tse["transaction_id"],
        # Die TSE vergibt eine eigene Transaktionsnummer; ohne sie steht die Kennung des Vorgangs auf dem Bon.
        "transaktionsnummer": str(antwort.get("number") or antwort.get("transaction_number") or tse["transaction_id"]),
        "kasse": tse["client_id"], "seriennummer": tse["serial_number"], "signatur": tse["signature"],
        "signaturzaehler": tse["signature_counter"], "qr_code": tse["qr_code_data"], "beginn": tse["started_at"],
        "ende": tse["finished_at"], "simuliert": bool(tse["simulated"]), "ausfall": tse["state"] == AUSFALL,
        # MOCK (Simulation), TEST (Sandbox des Anbieters) oder LIVE; der Bon kennzeichnet MOCK und TEST als Testbeleg.
        "umgebung": "LIVE" if not tse["simulated"] else "MOCK" if antwort.get("explicit_simulation")
        else str(antwort.get("_env") or "MOCK").upper()}
#: Zahlarten der Kasse -> Zahlart der Fiskalisierung. Kauf auf Rechnung laeuft ueber Lieferschein und Rechnung.
ZAHLARTEN = {"bar": "CASH", "karte": "NON_CASH"}
#: Eingeloester Gutschein, intern ``gutschein:<Code>``: keine Zahlung an der TSE, sondern eine negative Zeile (K6a).
GUTSCHEIN = "gutschein"


def ist_gutschein(art: str) -> bool:
    return art.startswith(GUTSCHEIN + ":")


def zahlung_gespeichert(art: str, betrag: Decimal) -> dict[str, Any]:
    """Zahlung, wie sie am Bon steht: Gutscheine mit ihrem Code."""
    if ist_gutschein(art):
        return {"art": GUTSCHEIN, "code": art.split(":", 1)[1], "betrag": str(betrag)}
    return {"art": art, "betrag": str(betrag)}


def zahlung_gelesen(z: dict[str, Any]) -> tuple[str, Decimal]:
    art = f"{GUTSCHEIN}:{z['code']}" if z["art"] == GUTSCHEIN else str(z["art"])
    return art, Decimal(str(z["betrag"]))


MAX_POSITIONEN = 200
MAX_KACHELN = 24
#: Pflichtangaben des Verkaeufers auf dem Bon (§ 6 Satz 1 Nr. 1 KassenSichV), gepflegt am Mandanten.
VERKAEUFER_PFLICHT = {"strasse": "Straße", "plz": "PLZ", "ort": "Ort"}

_SQL_OFFEN = (
    "SELECT h.id, h.doc_type, h.doc_number, h.total_gross, h.created_by, h.created_at, h.customer_id, c.company_name AS kunde, "
    "h.bausteine->'kasse'->>'notiz' AS notiz, "
    "(SELECT count(*) FROM domain_docflow.document_items i WHERE i.header_id = h.id AND i.tenant_id = h.tenant_id) "
    "AS positionen, f.state = 'FINISHED' AS signiert "
    "FROM domain_docflow.document_headers h "
    "JOIN domain_docflow.pos_fiscal_transactions f ON f.tenant_id = h.tenant_id AND f.transaction_id = h.id "
    "LEFT JOIN domain_crm.customers c ON c.id = h.customer_id AND c.tenant_id = h.tenant_id "
    "WHERE h.tenant_id = :t AND h.doc_type IN ('pos_receipt', 'pos_storno', 'pos_retoure') "
    "AND h.source_system = 'kasse' AND h.status = 'draft' AND h.deleted_at IS NULL ORDER BY h.created_at, h.doc_number LIMIT 200")
_SQL_BONS = (
    "SELECT h.id, h.doc_number AS nummer, h.doc_type, h.status, h.total_gross, h.document_date AS datum, "
    "h.created_by AS kassiert_von, c.company_name AS kunde, o.doc_number AS original_nummer, "
    "h.bausteine->'kasse'->>'grund' AS grund FROM domain_docflow.document_headers h "
    "LEFT JOIN domain_crm.customers c ON c.id = h.customer_id AND c.tenant_id = h.tenant_id "
    "LEFT JOIN domain_docflow.document_headers o ON o.id = h.source_ref AND o.tenant_id = h.tenant_id "
    "WHERE h.tenant_id = :t AND h.source_system = 'kasse' AND h.doc_type = ANY(:arten) "
    "AND h.status IN ('completed', 'reversed') AND h.deleted_at IS NULL "
    "AND (CAST(:suche AS text) IS NULL OR h.doc_number ILIKE :suche OR c.company_name ILIKE :suche) "
    "ORDER BY h.document_date DESC, h.doc_number DESC LIMIT :grenze")
_SQL_POSITION_BRUTTO = (
    "UPDATE domain_docflow.document_items SET line_total_net = :netto, line_total_tax = :steuer, "
    "line_total_gross = :brutto, metadata = COALESCE(metadata, '{}'::jsonb) || CAST(:kasse AS jsonb) "
    "WHERE header_id = :h AND tenant_id = :t AND line_number = :nr")
_SQL_KOPF = (
    "UPDATE domain_docflow.document_headers SET total_net = :netto, total_tax = :steuer, total_gross = :brutto, "
    "updated_at = NOW(), updated_by = :wer, version = version + 1 WHERE id = :h AND tenant_id = :t")
_SQL_KASSE = (
    "UPDATE domain_docflow.document_headers SET bausteine = COALESCE(bausteine, '{}'::jsonb) || "
    "jsonb_build_object('kasse', COALESCE(bausteine->'kasse', '{}'::jsonb) || CAST(:werte AS jsonb)), "
    "updated_at = NOW(), updated_by = :wer, version = version + 1 WHERE id = :h AND tenant_id = :t")
_SQL_STATUS = ("UPDATE domain_docflow.document_headers SET status = :status, updated_at = NOW(), updated_by = :wer, "
               "version = version + 1 WHERE id = :h AND tenant_id = :t")
_SQL_POSITIONEN_WEG = "DELETE FROM domain_docflow.document_items WHERE header_id = :h AND tenant_id = :t"
_SQL_LAGER = ("SELECT id::text AS id FROM domain_inventory.warehouses "
              "WHERE tenant_id = :t AND deleted_at IS NULL LIMIT 2")


#: Kacheln: was an dieser Kasse zuletzt oft verkauft wurde, steht vorn.
_SQL_KACHELN = (
    "SELECT a.article_number, a.name, a.unit, a.image_url, a.current_stock, "
    "COALESCE(NULLIF(a.warengruppe, ''), a.category) AS warengruppe, COALESCE(v.anzahl, 0) AS anzahl "
    "FROM domain_inventory.articles a LEFT JOIN ("
    "  SELECT i.article_number, count(*) AS anzahl FROM domain_docflow.document_items i "
    "  JOIN domain_docflow.document_headers h ON h.id = i.header_id AND h.tenant_id = i.tenant_id "
    "  WHERE h.tenant_id = :t AND h.doc_type = 'pos_receipt' AND h.status = 'completed' "
    "  AND h.created_at > NOW() - INTERVAL '90 days' GROUP BY i.article_number) v "
    "ON v.article_number = a.article_number "
    "WHERE a.tenant_id = :t AND a.deleted_at IS NULL AND COALESCE(a.is_active, TRUE) "
    "AND (CAST(:gruppe AS text) IS NULL OR COALESCE(NULLIF(a.warengruppe, ''), a.category) = :gruppe) "
    "AND (CAST(:suche AS text) IS NULL OR a.name ILIKE :suche OR a.article_number ILIKE :suche "
    "     OR a.suchbegriff ILIKE :suche) "
    "ORDER BY COALESCE(v.anzahl, 0) DESC, a.name, a.article_number LIMIT :grenze")
_SQL_WARENGRUPPEN = (
    "SELECT COALESCE(NULLIF(warengruppe, ''), category) AS warengruppe, count(*) AS artikel "
    "FROM domain_inventory.articles WHERE tenant_id = :t AND deleted_at IS NULL AND COALESCE(is_active, TRUE) "
    "AND COALESCE(NULLIF(warengruppe, ''), category) <> '' GROUP BY 1 ORDER BY 1 LIMIT 100")


def brutto_je_einheit(netto: Decimal, satz: Decimal) -> Decimal:
    """Auszeichnungspreis der Kasse: Nettopreis der Preisfindung zuzueglich Umsatzsteuer, auf den Cent."""
    return geld(netto * (HUNDERT + satz) / HUNDERT)


def position_aus_brutto(menge: Decimal, brutto_preis: Decimal, rabatt: Decimal, satz: Decimal
                        ) -> tuple[Decimal, Decimal, Decimal]:
    """(netto, steuer, brutto) einer Position; die Steuer ist im Bruttobetrag enthalten."""
    brutto = geld(menge * brutto_preis * (HUNDERT - rabatt) / HUNDERT)
    netto = geld(brutto * HUNDERT / (HUNDERT + satz))
    return netto, brutto - netto, brutto


def _vorzeichen(doc_type: str) -> int:
    return 1 if doc_type == BELEGART else -1


def _woertlich(suche: Optional[str]) -> str:
    """Suchbegriff fuer ILIKE; Platzhalterzeichen suchen sich selbst."""
    return (suche or "").strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class KassenVerkauf:
    """Ein Barverkauf von der ersten Position bis zum Bon."""

    def __init__(self, db: Session, tenant_id: str, akteur: str, *, rabatt_frei: bool = False) -> None:
        self.db = db
        self.tenant_id = tenant_id
        self.akteur = akteur
        #: Verkaufsleitung: Rabatt ohne die Grenze der Kassenkonfiguration.
        self.rabatt_frei = rabatt_frei
        self.belege = DocflowService(db, tenant_id, akteur)
        self.fiskal = FiscalizationService(db, tenant_id)

    # ── Artikel und Preis ─────────────────────────────────────────────────────

    async def artikel(self, code: str, menge: Decimal = Decimal("1"), kunde: Optional[str] = None) -> dict[str, Any]:
        """Artikel zu Nummer oder Strichcode mit Bruttopreis, Steuersatz und Hinweisen fuer die Kasse."""
        from fastapi import HTTPException

        from app.api.v1.endpoints.pricing import calculate_price
        from app.services.artikel_kennungen import artikel_zu_code, kennung_von
        from app.services.beleg_artikel import vorbelegung

        treffer = artikel_zu_code(self.db, self.tenant_id, code)
        nummer = self.db.execute(text(
            "SELECT article_number FROM domain_inventory.articles WHERE id = :a AND tenant_id = :t "
            "AND deleted_at IS NULL AND COALESCE(is_active, TRUE)"),
            {"a": treffer["artikel_id"], "t": self.tenant_id}).scalar() if treffer else None
        daten = vorbelegung(self.db, self.tenant_id, "sales_invoice", nummer, kunde) if nummer else None
        if treffer is None or daten is None:
            raise EntityNotFoundError("Artikel", code)
        if not daten["tax_code"]:
            raise ValidationFailedError(f"Artikel {nummer} hat keinen Steuerschlüssel für den Verkauf.")
        try:
            satz = satz_des_schluessels(self.db, self.tenant_id, daten["tax_code"], "verkauf")
        except Steuerklaerung as grund:
            raise ValidationFailedError(f"Artikel {nummer}: {grund}") from grund
        try:
            preis = await calculate_price(article_id=daten["artikel_id"], customer_id=kunde, quantity=menge,
                                          contract_id=None, user_role=None, tenant_id=self.tenant_id, db=self.db)
        except HTTPException as grund:
            raise ValidationFailedError(f"Artikel {nummer}: Preis nicht ermittelbar ({grund.detail}).") from grund
        netto = Decimal(str(preis.list_price))
        if netto <= 0:
            raise ValidationFailedError(f"Artikel {nummer} hat keinen Verkaufspreis.")
        kennr = kennung_von(self.db, self.tenant_id, daten["artikel_id"], "bvl_kennnummer")
        return {
            "artikelnummer": nummer, "bezeichnung": daten["description"], "einheit": daten["unit"],
            # Ein Strichcode der Verpackung nennt seine Mengeneinheit; umgerechnet wird sie nicht stillschweigend.
            "code_einheit": treffer.get("mengeneinheit"),
            "steuerschluessel": daten["tax_code"], "steuersatz": satz, "preis_netto": netto,
            "preis_brutto": brutto_je_einheit(netto, satz), "rabatt_prozent": Decimal(str(preis.discount or 0)),
            "preisquelle": preis.source, "chargenpflicht": daten["chargenpflicht"], "charge": daten["charge"],
            # Charge aus dem gescannten GS1-/QR-Code (Datenbezeichner 10); die Kasse setzt sie an die Position.
            "charge_aus_code": treffer.get("charge"),
            "sachkunde_noetig": bool(kennr) and psm_sachkunde.nur_beruflich(self.db, self.tenant_id, str(kennr)),
            "rabatt_sperrgrund": preis.rabatt_sperrgrund if preis.rabatt_gesperrt else None,
        }

    async def kacheln(self, suche: Optional[str] = None, warengruppe: Optional[str] = None,
                      kunde: Optional[str] = None) -> list[dict[str, Any]]:
        """Verkaufskacheln mit demselben Preis wie auf dem Bon; was nicht verkaeuflich ist, nennt den Grund."""
        begriff = _woertlich(suche)
        zeilen = self.db.execute(text(_SQL_KACHELN), {
            "t": self.tenant_id, "gruppe": warengruppe or None, "suche": f"%{begriff}%" if begriff else None,
            "grenze": MAX_KACHELN}).mappings().all()
        kacheln = []
        for z in zeilen:
            kachel = {"artikelnummer": z["article_number"], "bezeichnung": z["name"], "einheit": z["unit"],
                      "warengruppe": z["warengruppe"], "bild": z["image_url"], "bestand": z["current_stock"],
                      "preis_brutto": None, "sachkunde_noetig": False, "hinderung": None}
            try:
                artikel = await self.artikel(str(z["article_number"]), kunde=kunde)
                kachel.update(preis_brutto=artikel["preis_brutto"], einheit=artikel["einheit"],
                              sachkunde_noetig=artikel["sachkunde_noetig"])
            except (ValidationFailedError, EntityNotFoundError) as grund:
                kachel["hinderung"] = str(grund.detail)
            kacheln.append(kachel)
        return sorted(kacheln, key=lambda kachel: kachel["hinderung"] is not None)  # Verkaeufliches zuerst

    def warengruppen(self) -> list[dict[str, Any]]:
        return [dict(z) for z in self.db.execute(text(_SQL_WARENGRUPPEN), {"t": self.tenant_id}).mappings()]

    # ── Bon ───────────────────────────────────────────────────────────────────

    async def beginnen(self, positionen: list[dict[str, Any]], kunde: Optional[str] = None) -> dict[str, Any]:
        """Erste Position: Entwurf anlegen und die TSE-Transaktion starten. Ohne TSE entsteht kein Bon."""
        from app.api.v1.schemas.docflow_schemas import DocflowCreateRequest
        from app.services.docflow_create_command import _apply_create

        Kassentage(self.db, self.tenant_id, self.akteur).fuer_verkauf()
        if not positionen:
            raise ValidationFailedError("Ein Bon beginnt mit der ersten Position.")
        self._kunde_pruefen(kunde)
        doc_id = _apply_create(self.belege, DocflowCreateRequest(
            doc_type=BELEGART, source_system="kasse", customer_id=kunde, currency="EUR"))
        await self._positionen_schreiben(doc_id, positionen, kunde)
        # schreibt Entwurf und begonnene Transaktion gemeinsam fest; antwortet die TSE nicht: ohne Signatur (K5)
        self.fiskal.start(self._kommando(doc_id, []), bei_ausfall=True)
        return self.bon(doc_id)

    async def positionen_setzen(self, doc_id: str, positionen: list[dict[str, Any]],
                                version: Optional[int] = None) -> dict[str, Any]:
        """Ersetzt die Positionen des offenen Bons (Menge, Rabatt, Reihenfolge)."""
        kopf = self._offen(doc_id, version)
        if not positionen:
            raise ValidationFailedError("Ein Bon ohne Position wird abgebrochen, nicht geleert.")
        self._nur_geprueftes_profimittel(doc_id, positionen)
        erteilt = self._erteilte_rabatte(self.belege.fetch_items(doc_id))
        self.db.execute(text(_SQL_POSITIONEN_WEG), {"h": doc_id, "t": self.tenant_id})
        await self._positionen_schreiben(doc_id, positionen, kopf["customer_id"], erteilt)
        self.db.commit()
        return self.bon(doc_id)

    async def kunde_setzen(self, doc_id: str, kunde: Optional[str], version: Optional[int] = None) -> dict[str, Any]:
        """Kunde zuordnen oder entfernen; Preise werden fuer ihn neu ermittelt, gewaehlte Rabatte bleiben."""
        self._offen(doc_id, version)
        self._kunde_pruefen(kunde)
        bisher = self.belege.fetch_items(doc_id)
        zeilen = [{"artikelnummer": i["article_number"], "menge": Decimal(str(i["quantity"])),
                   "rabatt_prozent": self._rabatt_gewaehlt(i), "charge": i.get("charge")} for i in bisher]
        self.db.execute(text("UPDATE domain_docflow.document_headers SET customer_id = :k WHERE id = :h "
                             "AND tenant_id = :t"), {"k": kunde, "h": doc_id, "t": self.tenant_id})
        self.db.execute(text(_SQL_POSITIONEN_WEG), {"h": doc_id, "t": self.tenant_id})
        await self._positionen_schreiben(doc_id, zeilen, kunde, self._erteilte_rabatte(bisher))
        self.db.commit()
        return self.bon(doc_id)

    def sachkunde_vorlage(self, doc_id: str, **angaben: Any) -> dict[str, Any]:
        """Sachkundenachweis am Tresen vorgelegt (§ 23 Abs. 1 PflSchG)."""
        self._offen(doc_id)
        psm_sachkunde.vorlage_erfassen(self.db, self.tenant_id, doc_id, self.akteur, **angaben)
        self.db.commit()
        return self.bon(doc_id)

    def parken(self, doc_id: str, notiz: Optional[str]) -> dict[str, Any]:
        """Bon zuruecklegen: er bleibt offen, die Notiz hilft beim Wiederfinden."""
        self._offen(doc_id)
        self._kasse_merken(doc_id, {"notiz": (notiz or "").strip()[:200] or None})
        self.db.commit()
        return self.bon(doc_id)

    def abbrechen(self, doc_id: str, grund: str) -> dict[str, Any]:
        """Belegabbruch: signiert, Beleg ``cancelled``; Nummer und Positionen bleiben erhalten."""
        if self._kopf(doc_id, sperren=True)["status"] == "cancelled":
            return self.bon(doc_id)
        self._offen(doc_id, arten=KASSENBELEGE)  # auch eine angefangene Ruecknahme laesst sich abbrechen
        grund = (grund or "").strip()[:300]
        if len(grund) < 3:
            raise ValidationFailedError("Der Abbruch braucht einen Grund.")
        self._kasse_merken(doc_id, {"abbruch_grund": grund})
        self._status(doc_id, "cancelled", "cancel", grund)
        self.fiskal.cancel(self._kommando(doc_id, []))  # schreibt Abbruch und Beleg gemeinsam fest
        return self.bon(doc_id)

    def abschliessen(self, doc_id: str, zahlungen: list[dict[str, Any]], gegeben: Optional[Decimal] = None
                     ) -> dict[str, Any]:
        """Bezahlen: Probelauf, Signatur, Freigabe mit Lagerabgang. Wiederholbar ohne zweite Signatur."""
        kopf = self._kopf(doc_id, sperren=True, arten=(BELEGART,))
        if kopf["status"] == "completed":
            return self.bon(doc_id)
        if kopf["status"] != "draft":
            raise ConflictError("Der Bon ist nicht mehr offen.")
        if not self._festgehalten(doc_id):
            self._signieren(kopf, zahlungen, gegeben)
            if self._kopf(doc_id, sperren=True)["status"] == "completed":  # die Signatur beendet die Transaktion
                return self.bon(doc_id)
        self._freigeben_und_ausbuchen(doc_id)
        self._tse_nachweis(doc_id)
        self._status(doc_id, "completed", "complete")
        self.db.commit()
        return self.bon(doc_id)

    # ── Lesen ─────────────────────────────────────────────────────────────────

    def offene(self) -> list[dict[str, Any]]:
        """Offene und geparkte Bons; ein signierter Bon hier wartet nur auf seinen Abschluss."""
        return [{**z, "art": ART[z["doc_type"]]}
                for z in self.db.execute(text(_SQL_OFFEN), {"t": self.tenant_id}).mappings()]

    def bons(self, suche: Optional[str] = None, art: Optional[str] = None, grenze: int = 50) -> list[dict[str, Any]]:
        """Abgeschlossene Bons, neueste zuerst: zum Nachdrucken und als Grundlage der Ruecknahme."""
        begriff = _woertlich(suche)
        arten = {"verkauf": [BELEGART], "ruecknahme": [STORNO, RETOURE]}.get(art or "", list(KASSENBELEGE))
        zeilen = self.db.execute(text(_SQL_BONS), {"t": self.tenant_id, "arten": arten, "grenze": grenze,
                                                   "suche": f"%{begriff}%" if begriff else None}).mappings()
        return [{**z, "art": ART[z["doc_type"]], "gesamt": _vorzeichen(z["doc_type"]) * Decimal(str(z["total_gross"]))}
                for z in zeilen]

    def bon(self, doc_id: str) -> dict[str, Any]:
        """Stand des Bons mit Steuer je Satz und den TSE-Angaben nach § 6 KassenSichV."""
        kopf = self._kopf(doc_id)
        v = _vorzeichen(kopf["doc_type"])
        kasse = (kopf.get("bausteine") or {}).get("kasse") or {}
        positionen: list[dict[str, Any]] = []
        je_satz: dict[Decimal, dict[str, Decimal]] = {}
        for i in self.belege.fetch_items(doc_id):
            merkmale = (i.get("metadata") or {}).get("kasse") or {}
            satz = Decimal(str(i["tax_rate"]))
            positionen.append({
                "position": i["line_number"], "artikelnummer": i["article_number"], "bezeichnung": i["description"],
                "menge": v * Decimal(str(i["quantity"])), "einheit": i["unit"],
                "preis_brutto": Decimal(str(merkmale.get("preis_brutto") or 0)),
                "rabatt_prozent": Decimal(str(i["discount_percent"])), "rabatt_gewaehlt": self._rabatt_gewaehlt(i),
                "steuersatz": satz,
                "gesamt_brutto": v * Decimal(str(i["line_total_gross"])), "charge": i.get("charge"),
                "charge_fehlt": bool(merkmale.get("chargenpflicht")) and not i.get("charge")})
            summe = je_satz.setdefault(satz, {"steuersatz": satz, "netto": Decimal("0"), "steuer": Decimal("0"),
                                              "brutto": Decimal("0")})
            for feld, spalte in (("netto", "line_total_net"), ("steuer", "line_total_tax"),
                                 ("brutto", "line_total_gross")):
                summe[feld] += v * Decimal(str(i[spalte]))
        tse = self.fiskal.stored_transaction(doc_id)
        sachkunde = psm_sachkunde.beleg_status(self.db, self.tenant_id, doc_id)
        return {
            "id": doc_id, "nummer": kopf["doc_number"], "status": kopf["status"], "version": int(kopf["version"]),
            "art": ART[kopf["doc_type"]], "grund": kasse.get("grund"), "original_id": kopf["source_ref"],
            "original_nummer": kasse.get("original_nummer"),
            "kunde_id": kopf["customer_id"], "kunde": self._kundenname(kopf["customer_id"]),
            "notiz": kasse.get("notiz"), "positionen": positionen,
            "steuern": [je_satz[s] for s in sorted(je_satz, reverse=True)],
            "netto": v * Decimal(str(kopf["total_net"] or 0)), "steuer": v * Decimal(str(kopf["total_tax"] or 0)),
            "gesamt": v * Decimal(str(kopf["total_gross"] or 0)),
            "zahlungen": [{"art": z["art"], "betrag": v * Decimal(z["betrag"]),
                           **{f: z[f] for f in ("code", "terminal_beleg") if z.get(f)}}
                          for z in kasse.get("zahlungen") or []],
            "gegeben": kasse.get("gegeben"), "rueckgeld": kasse.get("rueckgeld"),
            "sachkunde": {"erforderlich": sachkunde["erforderlich"], "erfuellt": sachkunde["erfuellt"],
                          "positionen": sachkunde["positionen"]},
            "tse": tse_angaben(tse),
        }

    def beleg(self, doc_id: str) -> dict[str, Any]:
        """Druckdaten des bezahlten Bons nach § 6 KassenSichV; fehlende Pflichtangaben werden benannt."""
        bon = self.bon(doc_id)
        if bon["status"] not in ("completed", "reversed"):  # auch der stornierte Bon bleibt nachdruckbar
            raise ConflictError("Gedruckt wird der bezahlte Bon.")
        verkaeufer = self.verkaeufer()
        fehlend = [f"{titel} des Unternehmens" for feld, titel in VERKAEUFER_PFLICHT.items() if not verkaeufer[feld]]
        # Im TSE-Ausfall fehlen Signaturangaben zu Recht; der Bon weist den Ausfall aus.
        pflicht = (("ende", "Ende des Vorgangs"),) if bon["tse"]["ausfall"] else (
            ("seriennummer", "Seriennummer der TSE"), ("signatur", "Prüfwert"),
            ("signaturzaehler", "Signaturzähler"), ("ende", "Ende des Vorgangs"))
        for feld, titel in pflicht:
            if bon["tse"][feld] is None:
                fehlend.append(titel)
        return {**bon, "verkaeufer": verkaeufer, "fehlende_angaben": fehlend}

    def verkaeufer(self) -> dict[str, Any]:
        """Name und Anschrift des Unternehmens fuer Bon und Z-Bon."""
        name, einstellungen = self.db.execute(text(
            "SELECT name, COALESCE(settings, '{}'::jsonb) FROM domain_shared.tenants WHERE id = :t"),
            {"t": self.tenant_id}).one()
        anschrift = einstellungen.get("anschrift") or einstellungen.get("standort") or {}
        return {"name": name, "strasse": anschrift.get("strasse") or None, "plz": anschrift.get("plz") or None,
                "ort": anschrift.get("ort") or None, "ust_id": einstellungen.get("ust_id") or None,
                "steuernummer": einstellungen.get("steuernummer") or None}

    # ── intern ────────────────────────────────────────────────────────────────

    @staticmethod
    def _rabatt_gewaehlt(position: dict[str, Any]) -> Optional[Decimal]:
        wert = ((position.get("metadata") or {}).get("kasse") or {}).get("rabatt_gewaehlt")
        return None if wert is None else Decimal(str(wert))

    def _erteilte_rabatte(self, positionen: list[dict[str, Any]]) -> dict[str, Decimal]:
        """Schon gewaehrte Rabatte des Bons: was die Verkaufsleitung gab, bleibt beim Weiterkassieren erhalten."""
        erteilt: dict[str, Decimal] = {}
        for i in positionen:
            wert = self._rabatt_gewaehlt(i)
            if wert is not None:
                erteilt[i["article_number"]] = max(wert, erteilt.get(i["article_number"], Decimal("0")))
        return erteilt

    def _rabatt_pruefen(self, nr: int, artikel: dict[str, Any], rabatt: Decimal, erteilt: Decimal) -> None:
        """Handrabatt: nie auf gesperrte Artikel, sonst bis zur Grenze der Kasse (Verkaufsleitung ohne Grenze)."""
        if not Decimal("0") <= rabatt <= HUNDERT:
            raise ValidationFailedError(f"Position {nr}: Rabatt zwischen 0 und 100 %.")
        if rabatt <= artikel["rabatt_prozent"]:
            return
        if artikel["rabatt_sperrgrund"]:
            raise ValidationFailedError(f"Position {nr}: {artikel['rabatt_sperrgrund']}")
        if self.rabatt_frei or rabatt <= erteilt:
            return
        grenze = Decimal(str((self._kasse().get("settings") or {}).get("rabatt_max_prozent") or 0))
        if rabatt > grenze:
            raise ValidationFailedError(
                f"Position {nr}: {rabatt.normalize():f} % Rabatt liegt über der Grenze dieser Kasse "
                f"({grenze.normalize():f} %). Höhere Rabatte gibt die Verkaufsleitung.")

    def _kundenname(self, kunde: Optional[str]) -> Optional[str]:
        return self.db.execute(text("SELECT company_name FROM domain_crm.customers WHERE id = :k AND tenant_id = :t"),
                               {"k": kunde, "t": self.tenant_id}).scalar() if kunde else None

    def _kasse(self) -> dict[str, Any]:
        return self.fiskal.require_config("cash_register_id", "client_id")

    def _kopf(self, doc_id: str, *, sperren: bool = False, arten: tuple[str, ...] = KASSENBELEGE) -> dict[str, Any]:
        if sperren:
            self.belege._sperre(doc_id)
        kopf = self.belege.fetch_header(doc_id)
        # Nur Bons dieser Kasse: importierte Kassenbelege tragen ihre Signatur schon mit.
        if kopf is None or kopf["doc_type"] not in arten or kopf["source_system"] != "kasse":
            raise EntityNotFoundError("Kassenbon", doc_id)
        return kopf

    def _zustand(self, doc_id: str) -> Optional[str]:
        zeile = self.fiskal.stored_transaction(doc_id)
        return zeile["state"] if zeile else None

    def _festgehalten(self, doc_id: str) -> bool:
        """Bezahlt und unveraenderlich: signiert oder im TSE-Ausfall ohne Signatur abgeschlossen."""
        zeile = self.fiskal.stored_transaction(doc_id)
        return zeile is not None and (zeile["state"] == "FINISHED"
                                      or (zeile["state"] == AUSFALL and zeile["finished_at"] is not None))

    def _offen(self, doc_id: str, version: Optional[int] = None,
               arten: tuple[str, ...] = (BELEGART,)) -> dict[str, Any]:
        kopf = self._kopf(doc_id, sperren=True, arten=arten)
        if kopf["status"] != "draft":
            raise ConflictError("Der Bon ist nicht mehr offen.")
        if self._festgehalten(doc_id):
            raise ConflictError("Der Bon ist bereits signiert; bitte den Abschluss wiederholen.")
        if version is not None and int(kopf["version"]) != version:
            raise ConflictError("Der Bon wurde inzwischen an anderer Stelle geändert.")
        return kopf

    def _status(self, doc_id: str, status: str, kommando: str, grund: Optional[str] = None) -> None:
        self.belege._kommando(kommando, grund)
        self.db.execute(text(_SQL_STATUS), {"status": status, "wer": self.akteur, "h": doc_id, "t": self.tenant_id})
        self.belege._protokolliere(kommando, doc_id, {"kasse": True, **({"grund": grund} if grund else {})})

    def _kunde_pruefen(self, kunde: Optional[str]) -> None:
        if kunde and not self.db.execute(text("SELECT 1 FROM domain_crm.customers WHERE id = :k AND tenant_id = :t"),
                                         {"k": kunde, "t": self.tenant_id}).first():
            raise EntityNotFoundError("Kunde", kunde)

    def _nur_geprueftes_profimittel(self, doc_id: str, positionen: list[dict[str, Any]]) -> None:
        """Die Pruefentscheidung ist unveraenderlich und nennt ihre Mittel; ein weiteres braucht einen neuen Bon."""
        from app.services.artikel_kennungen import artikel_zu_code, kennung_von

        pruefung = psm_sachkunde.beleg_status(self.db, self.tenant_id, doc_id)["pruefung"]
        if not pruefung:
            return
        for pos in positionen:
            treffer = artikel_zu_code(self.db, self.tenant_id, str(pos["artikelnummer"]))
            kennr = kennung_von(self.db, self.tenant_id, treffer["artikel_id"], "bvl_kennnummer") if treffer else None
            if (kennr and kennr not in pruefung["kennnummern"]
                    and psm_sachkunde.nur_beruflich(self.db, self.tenant_id, kennr)):
                raise ValidationFailedError(f"Die Sachkunde ist für diesen Bon schon geprüft; Artikel "
                                            f"{pos['artikelnummer']} braucht einen eigenen Bon.")

    async def _positionen_schreiben(self, doc_id: str, positionen: list[dict[str, Any]],
                                    kunde: Optional[str], erteilt: Optional[dict[str, Decimal]] = None) -> None:
        from app.api.v1.schemas.docflow_schemas import DocflowLineInput

        if len(positionen) > MAX_POSITIONEN:
            raise ValidationFailedError(f"Ein Bon hat höchstens {MAX_POSITIONEN} Positionen.")
        zeilen, betraege = [], []
        for nr, pos in enumerate(positionen, start=1):
            menge = Decimal(str(pos["menge"]))
            if menge <= 0 or menge != menge.quantize(Decimal("0.001")):
                raise ValidationFailedError(f"Position {nr}: Menge größer 0 mit höchstens drei Nachkommastellen.")
            artikel = await self.artikel(str(pos["artikelnummer"]), menge, kunde)
            if pos.get("preis_brutto_bezahlt") is not None:  # Notbon: der Kunde hat diesen Preis bezahlt (K5)
                bezahlt = Decimal(str(pos["preis_brutto_bezahlt"]))
                artikel = {**artikel, "preis_brutto": bezahlt,
                           "preis_netto": bezahlt * HUNDERT / (HUNDERT + artikel["steuersatz"])}
            gewaehlt = pos.get("rabatt_prozent")
            rabatt = artikel["rabatt_prozent"] if gewaehlt is None else Decimal(str(gewaehlt))
            self._rabatt_pruefen(nr, artikel, rabatt, (erteilt or {}).get(artikel["artikelnummer"], Decimal("0")))
            zeilen.append(DocflowLineInput(
                article_number=artikel["artikelnummer"], description=artikel["bezeichnung"], quantity=float(menge),
                unit=artikel["einheit"], unit_price=float(artikel["preis_netto"]), discount_percent=float(rabatt),
                tax_code=artikel["steuerschluessel"], charge=(pos.get("charge") or "").strip() or None))
            betraege.append((*position_aus_brutto(menge, artikel["preis_brutto"], rabatt, artikel["steuersatz"]), {
                "preis_brutto": str(artikel["preis_brutto"]), "preisquelle": artikel["preisquelle"],
                "chargenpflicht": artikel["chargenpflicht"],
                "rabatt_gewaehlt": None if gewaehlt is None else str(rabatt)}))
        self.belege._insert_items(doc_id, zeilen, "verkauf", am=business_today())
        for nr, (netto, steuer, brutto, merkmale) in enumerate(betraege, start=1):
            self.db.execute(text(_SQL_POSITION_BRUTTO), {
                "netto": netto, "steuer": steuer, "brutto": brutto, "kasse": json.dumps({"kasse": merkmale}),
                "h": doc_id, "t": self.tenant_id, "nr": nr})
        self._summen_schreiben(doc_id, sum((b[0] for b in betraege), Decimal("0")),
                               sum((b[1] for b in betraege), Decimal("0")),
                               sum((b[2] for b in betraege), Decimal("0")))

    def _summen_schreiben(self, doc_id: str, netto: Decimal, steuer: Decimal, brutto: Decimal) -> None:
        self.db.execute(text(_SQL_KOPF), {"netto": netto, "steuer": steuer, "brutto": brutto,
                                          "wer": self.akteur, "h": doc_id, "t": self.tenant_id})

    def _kommando(self, doc_id: str, zahlungen: list[tuple[str, Decimal]],
                  nummer: Optional[str] = None) -> FinishTransactionCommand:
        kasse, v = self._kasse(), _vorzeichen(self._kopf(doc_id)["doc_type"])
        kommando = FinishTransactionCommand(
            terminal_id=(kasse.get("settings") or {}).get("terminal_id") or kasse["client_id"],
            cash_register_id=kasse["cash_register_id"], client_id=kasse["client_id"], transaction_id=doc_id,
            transaction_type="RECEIPT", receipt_number=nummer,
            lines=[FiscalLine(text=i["description"] or i["article_number"], quantity=v * Decimal(str(i["quantity"])),
                              gross_amount=v * Decimal(str(i["line_total_gross"])), vat_rate=Decimal(str(i["tax_rate"])))
                   for i in self.belege.fetch_items(doc_id)],
            payments=[PaymentLine(method=ZAHLARTEN[art], amount=betrag) for art, betrag in zahlungen
                      if not ist_gutschein(art)])
        # Ein eingeloester Gutschein mindert den Bon als nicht steuerbare Zeile; die Ware traegt ihren Satz.
        kommando.lines.extend(FiscalLine(text=f"Gutschein {art.split(':', 1)[1]}", gross_amount=-betrag,
                                         vat_rate=Decimal("0"), gutschein="einloesung")
                              for art, betrag in zahlungen if ist_gutschein(art))
        return kommando

    def _signieren(self, kopf: dict[str, Any], zahlungen: list[dict[str, Any]], gegeben: Optional[Decimal]) -> None:
        """Zahlung pruefen, alles Weitere zur Probe ausfuehren und zurueckrollen, dann signieren."""
        doc_id = str(kopf["id"])
        zeilen = self._zahlungen_pruefen(zahlungen, Decimal(str(kopf["total_gross"] or 0)), mit_gutschein=True)
        rueckgeld = self._rueckgeld(zeilen, gegeben)
        probe = self.db.begin_nested()
        try:
            self._freigeben_und_ausbuchen(doc_id)
        finally:
            probe.rollback()
        gutscheine = KassenGutscheine(self.db, self.tenant_id, self.akteur)
        for art, betrag in zeilen:  # gesperrt bis zur Signatur; scheitert sie, rollt die Abbuchung mit zurueck
            if ist_gutschein(art):
                gutscheine.einloesen(art.split(":", 1)[1], betrag, doc_id)
        gespeichert = [zahlung_gespeichert(art, betrag) for art, betrag in zeilen]
        # Belegnummer des Kartenterminals (von Hand, K6b): steht auf dem Bon und hilft beim Kassenschnitt.
        terminal = iter([str(z.get("terminal_beleg") or "").strip()[:40] or None
                         for z in zahlungen if str(z.get("art")) == "karte"])
        for z in gespeichert:
            if z["art"] == "karte":
                beleg = next(terminal, None)
                if beleg:
                    z["terminal_beleg"] = beleg
        self._kasse_merken(doc_id, {
            "zahlungen": gespeichert,
            "gegeben": str(gegeben) if gegeben is not None else None, "rueckgeld": str(rueckgeld)})
        ergebnis = self.fiskal.finish(self._kommando(doc_id, zeilen, str(kopf["doc_number"])), bei_ausfall=True)
        if ergebnis.state not in ("FINISHED", AUSFALL):
            raise ConflictError(f"Signatur nicht abgeschlossen (Status {ergebnis.state}).")

    @staticmethod
    def _zahlungen_pruefen(zahlungen: list[dict[str, Any]], gesamt: Decimal,
                           mit_gutschein: bool = False) -> list[tuple[str, Decimal]]:
        """``mit_gutschein``: nur mit Netz - offline laesst sich kein Restwert pruefen (Notbetrieb, K5)."""
        zeilen: list[tuple[str, Decimal]] = []
        for z in zahlungen:
            art, betrag = str(z["art"]), Decimal(str(z["betrag"]))
            if art == GUTSCHEIN and mit_gutschein:
                art = f"{GUTSCHEIN}:{code_normalisieren(str(z.get('code') or ''))}"
                if any(a == art for a, _b in zeilen):
                    raise ValidationFailedError("Derselbe Gutschein steht zweimal in der Zahlung.")
            elif art not in ZAHLARTEN:
                erlaubt = "bar, karte, gutschein" if mit_gutschein else "bar, karte"
                raise ValidationFailedError(f"Zahlart {art!r} gibt es hier nicht ({erlaubt}).")
            if betrag < 0 or betrag != geld(betrag) or (betrag == 0 and gesamt != 0):
                raise ValidationFailedError("Zahlbeträge sind größer als 0 und auf den Cent genau.")
            zeilen.append((art, betrag))
        summe = sum((b for _a, b in zeilen), Decimal("0"))
        if not zeilen or summe != gesamt:
            raise ValidationFailedError(f"Die Zahlungen ({summe:.2f} €) decken den Bon ({gesamt:.2f} €) nicht genau.")
        return zeilen

    @staticmethod
    def _rueckgeld(zeilen: list[tuple[str, Decimal]], gegeben: Optional[Decimal]) -> Decimal:
        bar = sum((b for a, b in zeilen if a == "bar"), Decimal("0"))
        if gegeben is None:
            return Decimal("0.00")
        if gegeben < bar or gegeben != geld(gegeben):
            raise ValidationFailedError(f"Gegeben {gegeben:.2f} € reicht für {bar:.2f} € bar nicht aus.")
        return geld(gegeben - bar)

    def _freigeben_und_ausbuchen(self, doc_id: str) -> None:
        """Gemeinsame Belegfreigabe (Fristen, Sachkunde, Nummer) und Lagerabgang je Position; ohne Commit."""
        from app.services.docflow_lagerzugang import _bewegung, pruefe_lagerzugang

        self.belege.release(doc_id, f"kasse-{doc_id}", None, self.akteur, commit=False)
        nummer = str(self._kopf(doc_id)["doc_number"])
        lager, vorhaben = pruefe_lagerzugang(self.db, self.tenant_id, self.belege.fetch_items(doc_id), self._lager())
        for pos, artikel, menge in vorhaben:
            _bewegung(self.db, self.tenant_id, artikel, lager, "abgang", menge, business_today(), nummer, doc_id,
                      pos.get("charge"), self.akteur, f"Barverkauf {nummer} Pos. {pos['line_number']}",
                      schluessel=f"{BELEGART}:{doc_id}:{pos['id']}:abgang", quelle=BELEGART)

    def _lager(self) -> str:
        """Lager der Kasse: ``settings.lager`` der Kassenkonfiguration, sonst das einzige Lager des Mandanten."""
        lager = (self._kasse().get("settings") or {}).get("lager")
        if lager:
            return str(lager)
        alle = self.db.execute(text(_SQL_LAGER), {"t": self.tenant_id}).scalars().all()
        if len(alle) != 1:
            raise ValidationFailedError(
                "Für die Kasse ist kein Lager festgelegt (Kassenkonfiguration, Einstellung 'lager').")
        return str(alle[0])

    def _kasse_merken(self, doc_id: str, werte: dict[str, Any]) -> None:
        self.db.execute(text(_SQL_KASSE), {"werte": json.dumps(werte), "wer": self.akteur, "h": doc_id,
                                           "t": self.tenant_id})

    def _tse_nachweis(self, doc_id: str) -> None:
        from app.api.v1.schemas.docflow_schemas import PosComplianceInput

        tse, kopf = self.fiskal.stored_transaction(doc_id), self._kopf(doc_id)
        if tse["state"] == AUSFALL:
            return  # ohne Signatur gibt es keinen TSE-Nachweis; der Ausfall steht in pos_tse_ausfaelle
        korrektur = None if kopf["doc_type"] == BELEGART else ART[kopf["doc_type"]]
        self.belege.upsert_pos_compliance(doc_id, PosComplianceInput(
            terminal_id=str(tse["terminal_id"])[:60], cash_register_id=str(tse["cash_register_id"])[:60],
            transaction_type=korrektur or "sale", correction_type=korrektur,
            original_header_id=kopf["source_ref"] if korrektur else None, payment_breakdown=tse["payment_breakdown"],
            tse_transaction_id=tse["transaction_id"], tse_signature=tse["signature"],
            tse_signature_counter=tse["signature_counter"], transaction_started_at=tse["started_at"],
            transaction_ended_at=tse["finished_at"], receipt_issued_at=tse["finished_at"]))
