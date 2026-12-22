"""Rueckgabe und Storno an der Kasse (ADR kasse-neuaufbau-20261221, Schritt K3).

Grundlage ist immer der Originalbon: Artikel, Preis, Rabatt, Steuersatz und Charge kommen von dort, nie aus der Anfrage.
Der neue Beleg (``pos_retoure`` oder ``pos_storno``) ist ein eigener Vorgang mit eigener TSE-Signatur ueber negative
Betraege; der Originalbon und seine Signatur bleiben unveraendert. DocFlow fuehrt Mengen und Betraege positiv, wie bei
der Gutschrift; das Vorzeichen setzen Signatur und Bon.

Storno: der ganze Bon, solange nichts zurueckgegeben ist; erstattet wird auf den Zahlwegen des Bons, der Originalbon
wird ``reversed``. Rueckgabe: Mengen je Position bis zur Restmenge; erstattet wird bar oder, soweit mit Karte bezahlt
wurde, auf die Karte. Ware, die nicht wieder verkauft werden kann, geht nicht ins Lager.

Ablauf wie beim Bezahlen: Probelauf, Signatur, Freigabe mit Lagerzugang. Dieselbe Vorgangskennung bucht nur einmal.
"""
from __future__ import annotations

import json
import uuid
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import text

from app.core.business_time import business_today
from app.core.exceptions import ConflictError, ValidationFailedError
from app.core.kaufmaennisch import geld
from app.services.pos_kassentag import Kassentage
from app.services.fiscalization.service import AUSFALL
from app.services.pos_gutschein import KassenGutscheine
from app.services.pos_verkauf import (ART, BELEGART, HUNDERT, RETOURE, STORNO, KassenVerkauf, ist_gutschein,
                                     zahlung_gelesen, zahlung_gespeichert)

UEBERGANG = {STORNO: "receipt_to_storno", RETOURE: "receipt_to_retoure"}
NULL = Decimal("0")

_SQL_ZURUECK = (
    "SELECT i.source_line_id, SUM(i.quantity) AS menge, SUM(i.line_total_gross) AS brutto, "
    "SUM(i.line_total_net) AS netto FROM domain_docflow.document_items i "
    "JOIN domain_docflow.document_headers h ON h.id = i.header_id AND h.tenant_id = i.tenant_id "
    "WHERE h.tenant_id = :t AND h.source_ref = :original AND h.doc_type IN ('pos_storno', 'pos_retoure') "
    "AND h.status <> 'cancelled' AND h.deleted_at IS NULL GROUP BY i.source_line_id")
_SQL_BELEGE = (
    "SELECT id, doc_number, doc_type, status, total_gross, bausteine->'kasse' AS kasse "
    "FROM domain_docflow.document_headers WHERE tenant_id = :t AND source_ref = :original "
    "AND doc_type IN ('pos_storno', 'pos_retoure') AND status <> 'cancelled' AND deleted_at IS NULL "
    "ORDER BY created_at")
_SQL_KOPF_VERWEIS = (
    "INSERT INTO domain_docflow.document_header_links (id, tenant_id, from_header_id, to_header_id, relation_type, "
    "created_at) VALUES (:id, :t, :von, :nach, :art, NOW())")
_SQL_POSITION_VERWEIS = (
    "INSERT INTO domain_docflow.document_links (id, tenant_id, from_header_id, to_header_id, relation_type, "
    "from_item_id, to_item_id, quantity_linked, created_at) "
    "VALUES (:id, :t, :von, :nach, :art, :von_pos, :nach_pos, :menge, NOW())")
_SQL_POSITION = (
    "INSERT INTO domain_docflow.document_items (id, tenant_id, header_id, line_number, source_line_id, article_number, "
    "description, quantity, unit, unit_price, price_unit_quantity, discount_percent, tax_code, tax_rate, "
    "line_total_net, line_total_tax, line_total_gross, batch_id, charge, metadata, created_at, updated_at) "
    "SELECT :id, tenant_id, :ziel, :nr, id, article_number, description, :menge, unit, unit_price, "
    "price_unit_quantity, discount_percent, tax_code, tax_rate, :netto, :steuer, :brutto, batch_id, charge, "
    "jsonb_build_object('kasse', COALESCE(metadata->'kasse', '{}'::jsonb) || CAST(:kasse AS jsonb)), NOW(), NOW() "
    "FROM domain_docflow.document_items WHERE id = :quelle AND tenant_id = :t")


class KassenRuecknahme(KassenVerkauf):
    """Rueckgabe oder Storno zu einem bezahlten Kassenbon."""

    def stand(self, original_id: str) -> dict[str, Any]:
        """Originalbon mit Restmenge je Position und dem, was schon zurueckgenommen wurde."""
        kopf = self._kopf(original_id, arten=(BELEGART,))
        zurueck, belege = self._zurueck(original_id), self._belege(original_id)
        positionen = []
        for i in self.belege.fetch_items(original_id):
            schon = zurueck.get(str(i["id"]), {})
            menge, brutto = Decimal(str(i["quantity"])), Decimal(str(i["line_total_gross"]))
            positionen.append({
                "position": i["line_number"], "artikelnummer": i["article_number"], "bezeichnung": i["description"],
                "einheit": i["unit"], "charge": i.get("charge"), "menge": menge, "gesamt_brutto": brutto,
                "rest_menge": menge - schon.get("menge", NULL), "rest_brutto": brutto - schon.get("brutto", NULL)})
        hinderung = self._hinderung(kopf)
        if hinderung is None and all(p["rest_menge"] <= 0 for p in positionen):
            hinderung = "Dieser Bon ist vollständig zurückgegeben."
        return {
            "id": original_id, "nummer": kopf["doc_number"], "status": kopf["status"],
            "kunde": self._kundenname(kopf["customer_id"]), "gesamt": Decimal(str(kopf["total_gross"])),
            "bezahlt_am": kopf["document_date"], "positionen": positionen, "hinderung": hinderung,
            "storno_moeglich": hinderung is None and not belege, "karte_offen": self._karte_offen(kopf, belege),
            "ruecknahmen": [{"id": b["id"], "nummer": b["doc_number"], "art": ART[b["doc_type"]],
                             "status": b["status"], "gesamt": -Decimal(str(b["total_gross"]))} for b in belege]}

    def zuruecknehmen(self, original_id: str, *, art: str, grund: str, vorgang: str,
                      positionen: Optional[list[dict[str, Any]]] = None, erstattung: str = "bar") -> dict[str, Any]:
        """Beleg anlegen, signieren und buchen. Eine Wiederholung mit derselben Kennung setzt den Vorgang fort."""
        original = self._kopf(original_id, sperren=True, arten=(BELEGART,))
        schluessel = f"kasse-ruecknahme:{vorgang}"
        vorhanden = self.belege.load_create_idempotency(schluessel)
        if vorhanden:
            if self._kopf(vorhanden)["source_ref"] != original_id:
                raise ConflictError("Diese Vorgangskennung gehört zu einem anderen Bon.")
            return self.fortsetzen(vorhanden)
        kassentage = Kassentage(self.db, self.tenant_id, self.akteur)
        tag = kassentage.fuer_verkauf()
        grund = (grund or "").strip()[:300]
        if len(grund) < 3:
            raise ValidationFailedError("Die Rücknahme braucht einen Grund.")
        hinderung = self._hinderung(original)
        if hinderung:
            raise ConflictError(hinderung)
        doc_type = STORNO if art == "storno" else RETOURE
        belege = self._belege(original_id)
        if doc_type == STORNO and belege:
            raise ConflictError("Aus diesem Bon wurde schon Ware zurückgenommen; der Rest geht als Rückgabe.")
        if doc_type == RETOURE and not positionen:
            raise ValidationFailedError("Für die Rückgabe mindestens eine Position wählen.")
        zeilen = self._auswahl(original_id, None if doc_type == STORNO else positionen)
        summe = sum((z["brutto"] for z in zeilen), NULL)
        if doc_type == STORNO:
            zahlungen = [zahlung_gelesen(z) for z in self._zahlungen(original)]  # Gutscheine bekommen ihr Geld zurueck
        elif erstattung == "karte" and summe > self._karte_offen(original, belege):
            raise ValidationFailedError("Auf die Karte geht höchstens zurück, was mit Karte bezahlt wurde.")
        else:
            zahlungen = [(erstattung, summe)]
        bar = sum((betrag for weg, betrag in zahlungen if weg == "bar"), NULL)
        if bar > kassentage.bestand(tag):
            raise ValidationFailedError("So viel Bargeld ist nicht in der Kasse; vorher eine Einlage buchen.")
        doc_id = self._anlegen(original, doc_type, zeilen, summe, zahlungen, grund)
        self.belege.store_create_idempotency(schluessel, doc_id)
        self._probelauf(doc_id)  # was sich nicht buchen laesst, wird gar nicht erst signiert
        # schreibt Beleg und begonnene Transaktion gemeinsam fest; bei TSE-Ausfall ohne Signatur
        self.fiskal.start(self._kommando(doc_id, []), bei_ausfall=True)
        return self.fortsetzen(doc_id)

    def fortsetzen(self, doc_id: str) -> dict[str, Any]:
        """Signieren und buchen; nach einem Ausfall wiederholbar, ohne zweite Signatur."""
        kopf = self._kopf(doc_id, sperren=True, arten=(STORNO, RETOURE))
        if kopf["status"] == "completed":
            return self.bon(doc_id)
        if kopf["status"] != "draft":
            raise ConflictError("Diese Rücknahme ist abgebrochen.")
        if not self._festgehalten(doc_id):
            self._probelauf(doc_id)
            zeilen = [(art, -betrag) for art, betrag in map(zahlung_gelesen, self._zahlungen(kopf))]
            gutscheine = KassenGutscheine(self.db, self.tenant_id, self.akteur)
            for art, betrag in zeilen:  # mit der Signatur festgeschrieben, einmal je Ruecknahme
                if ist_gutschein(art):
                    gutscheine.zurueckbuchen(art.split(":", 1)[1], -betrag, doc_id)
            ergebnis = self.fiskal.finish(self._kommando(doc_id, zeilen, str(kopf["doc_number"])), bei_ausfall=True)
            if ergebnis.state not in ("FINISHED", AUSFALL):
                raise ConflictError(f"Signatur nicht abgeschlossen (Status {ergebnis.state}).")
            if self._kopf(doc_id, sperren=True)["status"] == "completed":  # die Signatur beendet die Transaktion
                return self.bon(doc_id)
        self._freigeben_und_einbuchen(doc_id)
        self._tse_nachweis(doc_id)
        self._status(doc_id, "completed", "complete")
        if kopf["doc_type"] == STORNO:
            self._status(str(kopf["source_ref"]), "reversed", "reverse", f"Storno {kopf['doc_number']}")
        self.db.commit()
        return self.bon(doc_id)

    # ── intern ────────────────────────────────────────────────────────────────

    @staticmethod
    def _hinderung(kopf: dict[str, Any]) -> Optional[str]:
        if kopf["status"] == "reversed":
            return "Dieser Bon ist storniert."
        if kopf["status"] != "completed":
            return "Zurückgenommen wird nur ein bezahlter Bon."
        return None

    def _zurueck(self, original_id: str) -> dict[str, dict[str, Decimal]]:
        zeilen = self.db.execute(text(_SQL_ZURUECK), {"t": self.tenant_id, "original": original_id}).mappings()
        return {str(z["source_line_id"]): {f: Decimal(str(z[f])) for f in ("menge", "brutto", "netto")}
                for z in zeilen}

    def _belege(self, original_id: str) -> list[dict[str, Any]]:
        """Ruecknahmen zu diesem Bon; auch eine angefangene zaehlt, ihre Menge ist vergeben."""
        return [dict(z) for z in self.db.execute(text(_SQL_BELEGE),
                                                 {"t": self.tenant_id, "original": original_id}).mappings()]

    @staticmethod
    def _zahlungen(kopf: dict[str, Any]) -> list[dict[str, Any]]:
        return ((kopf.get("bausteine") or {}).get("kasse") or {}).get("zahlungen") or []

    def _karte_offen(self, original: dict[str, Any], belege: list[dict[str, Any]]) -> Decimal:
        """Mit Karte bezahlt, abzueglich dessen, was schon auf die Karte zurueckging."""
        def karte(zahlungen: list[dict[str, Any]]) -> Decimal:
            return sum((Decimal(z["betrag"]) for z in zahlungen if z["art"] == "karte"), NULL)

        zurueck = sum((karte((b["kasse"] or {}).get("zahlungen") or []) for b in belege), NULL)
        return karte(self._zahlungen(original)) - zurueck

    def _auswahl(self, original_id: str, positionen: Optional[list[dict[str, Any]]]) -> list[dict[str, Any]]:
        """Gewaehlte Mengen mit Betrag (ohne Wahl: der ganze Bon)."""
        zurueck = self._zurueck(original_id)
        quellen = {int(i["line_number"]): i for i in self.belege.fetch_items(original_id)}
        if positionen is None:
            positionen = [{"position": nr, "menge": i["quantity"]} for nr, i in quellen.items()]
        if len({p["position"] for p in positionen}) != len(positionen):
            raise ValidationFailedError("Jede Position nur einmal angeben.")
        zeilen = []
        for wahl in positionen:
            nr, menge = int(wahl["position"]), Decimal(str(wahl["menge"]))
            quelle = quellen.get(nr)
            if quelle is None:
                raise ValidationFailedError(f"Position {nr} gibt es auf diesem Bon nicht.")
            schon = zurueck.get(str(quelle["id"]), {"menge": NULL, "brutto": NULL, "netto": NULL})
            gesamt = Decimal(str(quelle["quantity"]))
            rest = gesamt - schon["menge"]
            if menge <= 0 or menge != menge.quantize(Decimal("0.001")):
                raise ValidationFailedError(f"Position {nr}: Menge größer 0 mit höchstens drei Nachkommastellen.")
            if menge > rest:
                raise ValidationFailedError(
                    f"Position {nr}: Höchstens {rest.normalize():f} {quelle['unit'] or ''} sind noch zurückzugeben.")
            voll_brutto, voll_netto = (Decimal(str(quelle[f])) for f in ("line_total_gross", "line_total_net"))
            if menge == rest:  # die letzte Teilrueckgabe nimmt den Rest, damit kein Cent uebrig bleibt
                brutto, netto = voll_brutto - schon["brutto"], voll_netto - schon["netto"]
            else:
                brutto = geld(voll_brutto * menge / gesamt)
                netto = geld(brutto * HUNDERT / (HUNDERT + Decimal(str(quelle["tax_rate"]))))
            zeilen.append({"quelle": str(quelle["id"]), "menge": menge, "brutto": brutto, "netto": netto,
                           "einlagern": bool(wahl.get("einlagern", True))})
        return zeilen

    def _anlegen(self, original: dict[str, Any], doc_type: str, zeilen: list[dict[str, Any]], summe: Decimal,
                 zahlungen: list[tuple[str, Decimal]], grund: str) -> str:
        from app.api.v1.schemas.docflow_schemas import DocflowCreateRequest
        from app.services.docflow_create_command import _apply_create
        from app.services.preisbezug_position import schreibe_preisbezug
        from app.services.saatgut_position import schreibe_saatgut

        original_id = str(original["id"])
        doc_id = _apply_create(self.belege, DocflowCreateRequest(
            doc_type=doc_type, source_system="kasse", source_ref=original_id, customer_id=original["customer_id"],
            currency="EUR"))
        verweis = {"t": self.tenant_id, "von": original_id, "nach": doc_id, "art": UEBERGANG[doc_type]}
        self.db.execute(text(_SQL_KOPF_VERWEIS), {"id": str(uuid.uuid4()), **verweis})
        for nr, z in enumerate(zeilen, start=1):
            pos_id = str(uuid.uuid4())
            self.db.execute(text(_SQL_POSITION), {
                "id": pos_id, "ziel": doc_id, "nr": nr, "menge": z["menge"], "netto": z["netto"],
                "steuer": z["brutto"] - z["netto"], "brutto": z["brutto"], "quelle": z["quelle"], "t": self.tenant_id,
                "kasse": json.dumps({"einlagern": z["einlagern"]})})
            self.db.execute(text(_SQL_POSITION_VERWEIS), {
                "id": str(uuid.uuid4()), **verweis, "von_pos": z["quelle"], "nach_pos": pos_id, "menge": z["menge"]})
        netto = sum((z["netto"] for z in zeilen), NULL)
        self._summen_schreiben(doc_id, netto, summe - netto, summe)
        schreibe_preisbezug(self.db, self.tenant_id, doc_id)
        schreibe_saatgut(self.db, self.tenant_id, doc_id)
        self._kasse_merken(doc_id, {
            "grund": grund, "original_nummer": original["doc_number"],
            "zahlungen": [zahlung_gespeichert(a, betrag) for a, betrag in zahlungen]})
        return doc_id

    def _probelauf(self, doc_id: str) -> None:
        probe = self.db.begin_nested()
        try:
            self._freigeben_und_einbuchen(doc_id)
        finally:
            probe.rollback()

    def _freigeben_und_einbuchen(self, doc_id: str) -> None:
        """Belegfreigabe und Lagerzugang der wieder verkaeuflichen Ware; ohne Commit und ohne eigenen Einstandspreis
        (die Ware kommt zum gleitenden Durchschnitt zurueck)."""
        from app.services.docflow_lagerzugang import _bewegung, pruefe_lagerzugang

        self.belege.release(doc_id, f"kasse-{doc_id}", None, self.akteur, commit=False)
        kopf = self._kopf(doc_id)
        nummer, art = str(kopf["doc_number"]), str(kopf["doc_type"])
        zurueck = [i for i in self.belege.fetch_items(doc_id)
                   if ((i.get("metadata") or {}).get("kasse") or {}).get("einlagern")]
        if not zurueck:
            return
        lager, vorhaben = pruefe_lagerzugang(self.db, self.tenant_id, zurueck, self._lager())
        for pos, artikel, menge in vorhaben:
            _bewegung(self.db, self.tenant_id, artikel, lager, "einlagerung", menge, business_today(), nummer, doc_id,
                      pos.get("charge"), self.akteur, f"Rücknahme {nummer} Pos. {pos['line_number']}",
                      schluessel=f"{art}:{doc_id}:{pos['id']}:einlagerung", quelle=art)
