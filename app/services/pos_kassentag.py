"""Kassentag: oeffnen, Einlage und Entnahme, Kassensturz und Tagesabschluss (ADR kasse-neuaufbau-20261221, Schritt K4).

Alle Betraege rechnet der Server aus den signierten Vorgaengen; vom Kassierer kommt nur, was er gezaehlt hat. Der
Anfangsbestand ist der gezaehlte Endbestand des Vortags. Anfangsbestand, Einlage und Entnahme bekommen wie jeder
Kassenvorgang eine eigene TSE-Transaktion (§ 146a AO).

Abschluss: alles pruefen und die Buchung zur Probe ausfuehren, Zaehlung festhalten, DSFinV-K-Abschluss uebermitteln,
buchen. Nach einem Abbruch setzt derselbe Aufruf mit der festgehaltenen Zaehlung fort. Ein Tag mit simulierter TSE wird
abgeschlossen, aber nie in die Finanzbuchhaltung gebucht.
"""
from __future__ import annotations

import json
import uuid
from datetime import date
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.business_time import business_today
from app.core.exceptions import ConflictError, DomainError, EntityNotFoundError, ValidationFailedError
from app.services.fiscalization.contracts import (
    CashPointClosingCommand,
    FinishTransactionCommand,
    FiscalLine,
    PaymentLine,
)
from app.services.fiscalization.service import FiscalizationService
from app.services.pos_accounting_service import (
    PosClosingAmounts,
    Transit,
    build_pos_closing_lines,
    kassenkonten,
    pos_buchungszeilen_mit_ust,
)
from app.services.pos_geldtransit import mit_transitreferenz

NULL = Decimal("0.00")
CENT = Decimal("0.01")
VORGANG = {"ANFANGSBESTAND": "Anfangsbestand", "EINLAGE": "Einlage", "ENTNAHME": "Entnahme",
           "GUTSCHEIN": "Gutscheinverkauf"}
SIGNATURSTAND = {"ACTIVE": "Begonnen", "FINISHED": "Signiert", "CANCELLED": "Abgebrochen", "AUSFALL": "TSE-Ausfall"}
ZAHLART = {"BAR": "Bar", "KARTE": "Karte"}

_TAG = (
    "SELECT id::text AS id, kasse_id, datum, status, z_nr, z_bon_nr, simuliert, anfangsbestand, umsatz_brutto_eur, "
    "umsatz_bar, umsatz_karte, einlagen, entnahmen, soll_bestand, gezaehlt, differenz, karte_abgerechnet, begruendung, "
    "zaehlung, vorgaenge, steuern, operator, created_at, abgeschlossen_von, abgeschlossen_am, journal_id, "
    "gutscheine_ausgegeben, gutscheine_eingeloest "
    "FROM domain_pos.pos_tagesabschluesse WHERE tenant_id = :t ")
_SQL_OFFENER_TAG = _TAG + "AND kasse_id = :k AND status <> 'ABGESCHLOSSEN' ORDER BY datum LIMIT 1"
_SQL_VERKAUFSTAG = _SQL_OFFENER_TAG + " FOR SHARE"
_SQL_TAG_SPERREN = _SQL_OFFENER_TAG + " FOR UPDATE"
_SQL_TAG = _TAG + "AND id = CAST(:id AS uuid)"
_SQL_ABSCHLUESSE = _TAG + "AND status = 'ABGESCHLOSSEN' ORDER BY datum DESC LIMIT :grenze"
_SQL_VORTAG = (
    _TAG + "AND kasse_id = :k AND status = 'ABGESCHLOSSEN' AND simuliert = :simuliert ORDER BY datum DESC LIMIT 1")
_SQL_OEFFNEN = (
    "INSERT INTO domain_pos.pos_tagesabschluesse (id, tenant_id, kasse_id, datum, status, anfangsbestand, simuliert, "
    "operator, created_at) VALUES (CAST(:id AS uuid), :t, :k, :datum, 'OFFEN', :betrag, :simuliert, :wer, NOW()) "
    "ON CONFLICT DO NOTHING RETURNING id")
_SQL_ZAEHLUNG = (
    "UPDATE domain_pos.pos_tagesabschluesse SET status = 'IN_ABSCHLUSS', umsatz_brutto_eur = :umsatz, "
    "umsatz_bar = :bar, umsatz_karte = :karte, einlagen = :einlagen, entnahmen = :entnahmen, soll_bestand = :soll, "
    "gezaehlt = :gezaehlt, differenz = :differenz, karte_abgerechnet = :abgerechnet, begruendung = :grund, "
    "zaehlung = CAST(:zaehlung AS jsonb), vorgaenge = :vorgaenge, steuern = CAST(:steuern AS jsonb), "
    "gutscheine_ausgegeben = :ausgegeben, gutscheine_eingeloest = :eingeloest, "
    "abgeschlossen_von = :wer, updated_at = NOW() WHERE id = CAST(:id AS uuid) AND tenant_id = :t")
_SQL_WIEDER_OFFEN = (
    "UPDATE domain_pos.pos_tagesabschluesse SET status = 'OFFEN', updated_at = NOW() "
    "WHERE id = CAST(:id AS uuid) AND tenant_id = :t AND status = 'IN_ABSCHLUSS'")
_SQL_ABGESCHLOSSEN = (
    "UPDATE domain_pos.pos_tagesabschluesse SET status = 'ABGESCHLOSSEN', z_bon_nr = :beleg, tse_signatur = :referenz, "
    "journal_id = :journal, abgeschlossen_am = NOW(), updated_at = NOW(), "
    "z_nr = (SELECT COALESCE(MAX(z.z_nr), 0) + 1 FROM domain_pos.pos_tagesabschluesse z "
    "        WHERE z.tenant_id = :t AND z.kasse_id = :k) WHERE id = CAST(:id AS uuid) AND tenant_id = :t")
_SQL_BEWEGUNGEN = (
    "SELECT b.id::text AS id, b.kassentag_id::text AS kassentag_id, b.vorgang, b.art, b.zweck, b.betrag, b.grund, "
    "b.erstellt_von, b.erstellt_am, COALESCE(f.state = 'FINISHED', FALSE) AS signiert "
    "FROM domain_pos.pos_kassenbewegungen b LEFT JOIN domain_docflow.pos_fiscal_transactions f "
    "ON f.tenant_id = b.tenant_id AND f.transaction_id = b.id::text WHERE b.tenant_id = :t ")
_SQL_BEWEGUNG_NEU = (
    "INSERT INTO domain_pos.pos_kassenbewegungen (id, tenant_id, kassentag_id, vorgang, art, zweck, betrag, grund, "
    "erstellt_von) VALUES (CAST(:id AS uuid), :t, CAST(:tag AS uuid), :vorgang, :art, :zweck, :betrag, :grund, :wer)")
_SQL_JOURNAL = (
    # Ein abgebrochener Bon hat keine signierte Bonnummer; seine Belegnummer steht am Kassenbeleg.
    "SELECT f.transaction_id AS id, f.started_at, f.finished_at, f.transaction_type, f.state, "
    "COALESCE(f.receipt_number, h.doc_number) AS receipt_number, "
    "f.gross_total, f.payment_breakdown, f.signature_counter, f.serial_number, f.simulated "
    "FROM domain_docflow.pos_fiscal_transactions f LEFT JOIN domain_docflow.document_headers h "
    "ON h.tenant_id = f.tenant_id AND h.id::text = f.transaction_id WHERE f.tenant_id = :t "
    "AND (CAST(:tag AS date) IS NULL OR f.business_date = :tag) ORDER BY f.started_at DESC LIMIT :grenze")
_SQL_BEWEGUNGEN_DES_TAGS = _SQL_BEWEGUNGEN + "AND b.kassentag_id = CAST(:tag AS uuid) ORDER BY b.lfd"  # Erfassungsfolge statt Serveruhr
_SQL_BEWEGUNG_ZUM_VORGANG = _SQL_BEWEGUNGEN + "AND b.vorgang = :vorgang"
_SQL_BEWEGUNG_NACH_ID = _SQL_BEWEGUNGEN + "AND b.id = CAST(:id AS uuid)"


def _deutsch(betrag: Decimal) -> str:
    return f"{betrag:.2f} €".replace(".", ",")


class Kassentage:
    """Oeffnen, Bewegen und Abschliessen des Kassentags eines Mandanten."""

    def __init__(self, db: Session, tenant_id: str, akteur: str) -> None:
        self.db, self.tenant_id, self.akteur = db, tenant_id, akteur
        self.fiskal = FiscalizationService(db, tenant_id)

    # ── Stand ─────────────────────────────────────────────────────────────────

    def stand(self) -> dict[str, Any]:
        """Was gerade gilt: offener Kassentag, sein Bestand, seine Bewegungen - oder der Vorschlag zum Oeffnen."""
        kasse = self._kasse()
        tag = self._tag(_SQL_OFFENER_TAG, k=kasse["cash_register_id"])
        vortag = None if tag else self._vortag(kasse)
        heute = business_today()
        geschlossen = tag is None and vortag is not None and vortag["datum"] >= heute.isoformat()
        return {
            "kasse": kasse["cash_register_id"], "heute": heute, "simuliert": self._simuliert(kasse),
            "tag": self._mit_bestand(tag) if tag else None,
            "heute_abgeschlossen": geschlossen,
            "vortag_bestand": vortag["gezaehlt"] if vortag else None,
            "hinderung": self._hinderung(tag, heute) if tag else None,
            "tse_ausfall": self.fiskal.ausfall_offen(kasse["cash_register_id"])}

    def abschluesse(self, grenze: int = 100) -> list[dict[str, Any]]:
        zeilen = self.db.execute(text(_SQL_ABSCHLUESSE), {"t": self.tenant_id, "grenze": grenze}).mappings()
        return [dict(z) for z in zeilen]

    def bericht(self, tag_id: str) -> dict[str, Any]:
        """Abgeschlossener Kassentag mit Bewegungen und Unternehmensangaben fuer den Z-Bon."""
        from app.services.pos_verkauf import KassenVerkauf

        tag = self._tag(_SQL_TAG, id=tag_id) if _ist_uuid(tag_id) else None
        if tag is None or tag["status"] != "ABGESCHLOSSEN":
            raise EntityNotFoundError("Tagesabschluss", tag_id)
        return {**tag, "bewegungen": self._bewegungen(tag["id"]),
                "ohne_tse": int(self.fiskal.daily_summary(date.fromisoformat(tag["datum"]))["ausfall_count"]),
                "verkaeufer": KassenVerkauf(self.db, self.tenant_id, self.akteur).verkaeufer()}

    def journal(self, tag: Optional[date] = None, grenze: int = 200) -> list[dict[str, Any]]:
        """Signierte Vorgaenge der Kasse, neueste zuerst."""
        zeilen = self.db.execute(text(_SQL_JOURNAL), {"t": self.tenant_id, "tag": tag, "grenze": grenze}).mappings()
        return [{**z, "zahlarten": ", ".join(ZAHLART.get(art, art) for art in sorted(z["payment_breakdown"] or {})),
                 "vorgang": VORGANG.get(z["transaction_type"]) or ("Abbruch" if z["state"] == "CANCELLED" else
                                                                   "Rücknahme" if z["gross_total"] < 0 else "Verkauf"),
                 "signatur": SIGNATURSTAND.get(z["state"], z["state"])} for z in zeilen]

    def fuer_verkauf(self) -> dict[str, Any]:
        """Der offene Kassentag von heute. Die geteilte Sperre haelt den Abschluss auf, bis der neue Vorgang
        festgeschrieben ist; danach sieht ihn der Abschluss als offenen Vorgang."""
        tag = self._tag(_SQL_VERKAUFSTAG, k=self._kasse()["cash_register_id"])
        if tag is None:
            raise ConflictError("Die Kasse ist nicht geöffnet.")
        hinderung = self._hinderung(tag, business_today())
        if hinderung:
            raise ConflictError(hinderung)
        return tag

    def bestand(self, tag: dict[str, Any]) -> Decimal:
        """Rechnerischer Bargeldbestand aus Anfangsbestand, Barumsatz, Einlagen und Entnahmen."""
        einlagen, entnahmen = self._summen(self._bewegungen(tag["id"]))
        umsatz = self.fiskal.daily_summary(date.fromisoformat(tag["datum"]))
        return tag["anfangsbestand"] + Decimal(str(umsatz["cash_total"])) + einlagen - entnahmen

    # ── Oeffnen und Bewegungen ────────────────────────────────────────────────

    def oeffnen(self, anfangsbestand: Optional[Decimal] = None) -> dict[str, Any]:
        kasse, heute = self._kasse(), business_today()
        kasse_id = kasse["cash_register_id"]
        offen = self._tag(_SQL_OFFENER_TAG, k=kasse_id)
        if offen:
            raise ConflictError(self._hinderung(offen, heute) or "Die Kasse ist schon geöffnet.")
        vortag = self._vortag(kasse)
        if vortag:
            if anfangsbestand is not None and anfangsbestand != vortag["gezaehlt"]:
                raise ValidationFailedError(
                    f"Der Anfangsbestand ist der gezählte Endbestand vom Vortag ({_deutsch(vortag['gezaehlt'])}). "
                    "Änderungen als Einlage oder Entnahme buchen.")
            anfangsbestand = vortag["gezaehlt"]
        betrag = self._betrag(anfangsbestand if anfangsbestand is not None else NULL, "Anfangsbestand", ab_null=True)
        tag_id = str(uuid.uuid4())
        neu = self.db.execute(text(_SQL_OEFFNEN), {
            "id": tag_id, "t": self.tenant_id, "k": kasse_id, "datum": heute.isoformat(), "betrag": betrag,
            "simuliert": self._simuliert(kasse), "wer": self.akteur}).first()
        if neu is None:
            raise ConflictError("Der heutige Kassentag ist schon abgeschlossen; morgen kann wieder geöffnet werden.")
        if betrag:
            self._bewegung_anlegen(tag_id, "anfangsbestand", "bestand", betrag, "Anfangsbestand", f"tag:{tag_id}")
        self.db.commit()
        return self.stand()

    def bewegen(self, *, art: str, zweck: str, betrag: Decimal, grund: str, vorgang: str) -> dict[str, Any]:
        """Einlage oder Entnahme; dieselbe Vorgangskennung bucht nur einmal."""
        tag = self.fuer_verkauf()
        vorhanden = self._bewegung(_SQL_BEWEGUNG_ZUM_VORGANG, vorgang=vorgang)
        if vorhanden:
            self._signieren(vorhanden)
            return self.stand()
        betrag = self._betrag(betrag, "Betrag")
        grund = (grund or "").strip()[:300]
        if len(grund) < 3:
            raise ValidationFailedError("Einlage und Entnahme brauchen einen Grund.")
        if art == "einlage" and zweck != "bank":
            raise ValidationFailedError("Eine Einlage kommt von der Bank oder aus dem Tresor.")
        if art == "entnahme" and betrag > self.bestand(tag):
            raise ValidationFailedError(f"In der Kasse sind nur {_deutsch(self.bestand(tag))}.")
        self._bewegung_anlegen(tag["id"], art, zweck, betrag, grund, vorgang)
        self.db.commit()
        return self.stand()

    def nachsignieren(self, bewegung_id: str) -> dict[str, Any]:
        """Nach einem Ausfall der TSE: die begonnene Transaktion der Bewegung abschliessen."""
        bewegung = self._bewegung(_SQL_BEWEGUNG_NACH_ID, id=bewegung_id) if _ist_uuid(bewegung_id) else None
        if bewegung is None:
            raise EntityNotFoundError("Kassenbewegung", bewegung_id)
        self._signieren(bewegung)
        return self.stand()

    # ── Abschluss ─────────────────────────────────────────────────────────────

    async def abschliessen(self, *, gezaehlt: Decimal, zaehlung: Optional[dict[str, int]] = None,
                           karte_abgerechnet: Optional[Decimal] = None, begruendung: Optional[str] = None,
                           ) -> dict[str, Any]:
        kasse = self._kasse()
        tag = self._tag(_SQL_TAG_SPERREN, k=kasse["cash_register_id"])
        if tag is None:
            raise ConflictError("Es ist kein Kassentag offen.")
        tagesdatum = date.fromisoformat(tag["datum"])
        umsatz = self.fiskal.daily_summary(tagesdatum)
        if tag["status"] == "OFFEN":
            self._zaehlung_festhalten(tag, umsatz, gezaehlt, zaehlung, karte_abgerechnet, begruendung)
            tag = self._tag(_SQL_TAG, id=tag["id"])
        beleg = f"KA-{tag['datum']}"
        if not tag["simuliert"]:  # was sich nicht buchen laesst, wird gar nicht erst uebermittelt
            probe = self.db.begin_nested()
            try:
                self._buchen(tag, umsatz, kasse, beleg)
            finally:
                probe.rollback()
        self.db.commit()  # ab hier steht die Zaehlung fest und die Kasse ist gesperrt
        try:
            abschluss = self.fiskal.close_cash_point(self._abschlussmeldung(tag, umsatz, kasse, beleg))
        except Exception:
            self.db.rollback()
            self.db.execute(text(_SQL_WIEDER_OFFEN), {"id": tag["id"], "t": self.tenant_id})
            self.db.commit()
            raise
        if abschluss.simulated and not tag["simuliert"]:
            raise ConflictError("Der Tagesabschluss ist nur simuliert übermittelt; gebucht wird er so nicht.")
        if self._tag(_SQL_TAG_SPERREN, k=tag["kasse_id"]) is None:
            return self.bericht(tag["id"])  # ein zweiter Aufruf war schneller; gebucht wird nur einmal
        journal = None if tag["simuliert"] else self._buchen(tag, umsatz, kasse, beleg)
        self.db.execute(text(_SQL_ABGESCHLOSSEN), {
            "id": tag["id"], "t": self.tenant_id, "k": tag["kasse_id"], "beleg": beleg, "journal": journal,
            "referenz": abschluss.provider_reference})
        if journal:
            await self._ereignis(tag, beleg)
        self.db.commit()
        return self.bericht(tag["id"])

    def _zaehlung_festhalten(self, tag: dict[str, Any], umsatz: dict[str, Any], gezaehlt: Decimal,
                             zaehlung: Optional[dict[str, int]], karte_abgerechnet: Optional[Decimal],
                             begruendung: Optional[str]) -> None:
        from app.services.pos_verkauf import KassenVerkauf

        offene = len(KassenVerkauf(self.db, self.tenant_id, self.akteur).offene())
        if offene:
            raise ConflictError(f"{offene} Bon(s) sind noch offen: erst abschließen oder abbrechen.")
        bewegungen = self._bewegungen(tag["id"])
        if any(not b["signiert"] for b in bewegungen) or int(umsatz["incomplete_count"]):
            raise ConflictError("Es gibt Vorgänge ohne abgeschlossene TSE-Signatur.")
        bar, karte, brutto = (Decimal(str(umsatz[f])) for f in ("cash_total", "card_total", "gross_total"))
        if bar + karte != brutto:
            raise ConflictError("Der Umsatz enthält eine Zahlart, die der Tagesabschluss nicht kennt.")
        gezaehlt = self._betrag(gezaehlt, "Gezählter Bestand", ab_null=True)
        if zaehlung and sum((Decimal(wert) * anzahl for wert, anzahl in zaehlung.items()), NULL) != gezaehlt:
            raise ValidationFailedError("Die Stückelung ergibt nicht den gezählten Bestand.")
        einlagen, entnahmen = self._summen(bewegungen)
        soll = tag["anfangsbestand"] + bar + einlagen - entnahmen
        differenz = gezaehlt - soll
        begruendung = (begruendung or "").strip()[:500] or None
        if differenz and begruendung is None:
            raise ValidationFailedError(
                f"Kassendifferenz {_deutsch(differenz)} (Soll {_deutsch(soll)}): bitte begründen.")
        if karte_abgerechnet is not None and karte_abgerechnet != karte and begruendung is None:
            raise ValidationFailedError(
                f"Das Kartenterminal meldet {_deutsch(karte_abgerechnet)}, kassiert sind {_deutsch(karte)}: "
                "bitte begründen.")
        self.db.execute(text(_SQL_ZAEHLUNG), {
            "id": tag["id"], "t": self.tenant_id, "umsatz": brutto, "bar": bar, "karte": karte, "einlagen": einlagen,
            "entnahmen": entnahmen, "soll": soll, "gezaehlt": gezaehlt, "differenz": differenz,
            "abgerechnet": karte_abgerechnet, "grund": begruendung, "wer": self.akteur,
            "zaehlung": json.dumps(zaehlung) if zaehlung else None, "vorgaenge": int(umsatz["transaction_count"]),
            "ausgegeben": umsatz["gutscheine_ausgegeben"], "eingeloest": umsatz["gutscheine_eingeloest"],
            "steuern": json.dumps({format(satz, "f"): str(betrag) for satz, betrag in umsatz["gross_by_rate"].items()})})

    def _buchen(self, tag: dict[str, Any], umsatz: dict[str, Any], kasse: dict[str, Any], beleg: str) -> Optional[str]:
        """Sammelbuchung des Kassentags: Umsatz je Satz, Einlagen, Entnahmen, Differenz. Ohne Betraege keine Buchung."""
        from app.services.finance_transaction_service import FinanceTransactionService

        entnahmen = {"bank": NULL, "privat": NULL}
        transite: list[Transit] = []  # Bargeld zwischen Kasse und Bank je Vorgang mit Referenz (ADR-FIN-CASH-001 GT-01)
        for b in self._bewegungen(tag["id"]):
            if b["art"] == "entnahme":
                entnahmen[b["zweck"]] += b["betrag"]
            if b["zweck"] == "bank":
                transite.append(Transit(b["transitreferenz"], b["betrag"] if b["art"] == "entnahme" else -b["betrag"]))
        buchung = FinanceTransactionService(self.db, self.tenant_id, commit_on_success=False)
        datum = date.fromisoformat(tag["datum"])
        try:
            # Verkaufte Gutscheine stehen in Bar oder Karte; die Kassenzeile nimmt sie als ``voucher_issues`` wieder auf.
            zeilen = build_pos_closing_lines(PosClosingAmounts(
                cash_sales=tag["umsatz_bar"] - tag["gutscheine_ausgegeben"], card_sales=tag["umsatz_karte"],
                voucher_issues=tag["gutscheine_ausgegeben"], voucher_redemptions=tag["gutscheine_eingeloest"],
                bank_withdrawals=tag["einlagen"],
                bank_deposits=entnahmen["bank"], cash_withdrawals=entnahmen["privat"],
                cash_difference=-tag["differenz"]), kassenkonten(self.db, self.tenant_id, kasse.get("settings") or {}),
                tuple(transite))
            zeilen, konten = pos_buchungszeilen_mit_ust(self.db, self.tenant_id, buchung, zeilen, umsatz, datum)
            if not zeilen:
                return None
            eintrag = buchung.create(
                entry_number=beleg, description=f"Tagesabschluss Kasse {datum:%d.%m.%Y}", entry_date=datum,
                lines=[{"account_id": konten[z.account_number], "debit_amount": z.debit, "credit_amount": z.credit,
                        "description": z.description} | ({"reference": z.reference} if z.reference else {})
                       for z in zeilen], reference=beleg, source="POS")
            buchung.post(str(eintrag.id))
        except (ValueError, DomainError) as fehler:
            raise ConflictError(f"Tagesabschluss nicht buchbar: {getattr(fehler, 'detail', fehler)}") from fehler
        return str(eintrag.id)

    def _abschlussmeldung(self, tag: dict[str, Any], umsatz: dict[str, Any], kasse: dict[str, Any],
                          beleg: str) -> CashPointClosingCommand:
        return CashPointClosingCommand(
            closing_id=beleg, cash_register_id=tag["kasse_id"], terminal_id=self._terminal(kasse),
            business_date=date.fromisoformat(tag["datum"]), transaction_count=int(umsatz["transaction_count"]),
            gross_total=tag["umsatz_brutto_eur"],
            payments=[PaymentLine(method="BAR", amount=tag["umsatz_bar"]),
                      PaymentLine(method="KARTE", amount=tag["umsatz_karte"])],
            payload={feld: str(tag[wert]) for feld, wert in (
                ("opening_cash", "anfangsbestand"), ("cash_in", "einlagen"), ("cash_out", "entnahmen"),
                ("counted_cash", "gezaehlt"), ("cash_difference", "differenz"))}
            | {"transactions_without_tse": str(umsatz["ausfall_count"])})

    async def _ereignis(self, tag: dict[str, Any], beleg: str) -> None:
        from app.services.compat_helpers import enqueue_event

        await enqueue_event(self.db, event_type="cash_closing.posted", aggregate_id=tag["id"], tenant_id=self.tenant_id,
                            payload={"cash_closing_id": tag["id"], "belegnummer": beleg, "datum": tag["datum"],
                                     "kassierer": tag["abgeschlossen_von"],
                                     "umsatz_gesamt": float(tag["umsatz_brutto_eur"])})

    # ── intern ────────────────────────────────────────────────────────────────

    def _kasse(self) -> dict[str, Any]:
        return self.fiskal.require_config("cash_register_id", "client_id")

    def _simuliert(self, kasse: dict[str, Any]) -> bool:
        # Mock- und Sandbox-TSE (fiskaly TEST) sind Testbetrieb: kein Buchen, kein Bestand fuer den Echtbetrieb.
        return self.fiskal.testbetrieb(kasse)

    @staticmethod
    def _terminal(kasse: dict[str, Any]) -> str:
        return (kasse.get("settings") or {}).get("terminal_id") or kasse["client_id"]

    @staticmethod
    def _hinderung(tag: dict[str, Any], heute: date) -> Optional[str]:
        """Warum in diesem Kassentag kein neuer Vorgang beginnt."""
        if tag["status"] == "IN_ABSCHLUSS":
            return "Der Kassentag wird gerade abgeschlossen."
        if tag["datum"] != heute.isoformat():
            return f"Der Kassentag vom {date.fromisoformat(tag['datum']):%d.%m.%Y} ist noch nicht abgeschlossen."
        return None

    @staticmethod
    def _betrag(wert: Decimal, name: str, ab_null: bool = False) -> Decimal:
        if wert < 0 or (wert == 0 and not ab_null) or wert != wert.quantize(CENT):
            raise ValidationFailedError(f"{name}: Betrag {'ab' if ab_null else 'über'} 0,00 € auf den Cent angeben.")
        return wert.quantize(CENT)

    def _tag(self, sql: str, **werte: Any) -> Optional[dict[str, Any]]:
        zeile = self.db.execute(text(sql), {"t": self.tenant_id, **werte}).mappings().first()
        return dict(zeile) if zeile else None

    def _vortag(self, kasse: dict[str, Any]) -> Optional[dict[str, Any]]:
        """Letzter Abschluss dieser Kasse; ein Testtag mit simulierter TSE vererbt keinen Bestand an den Echtbetrieb."""
        return self._tag(_SQL_VORTAG, k=kasse["cash_register_id"], simuliert=self._simuliert(kasse))

    def _mit_bestand(self, tag: dict[str, Any]) -> dict[str, Any]:
        umsatz = self.fiskal.daily_summary(date.fromisoformat(tag["datum"]))
        return {**tag, "bestand": self.bestand(tag), "bewegungen": self._bewegungen(tag["id"]),
                "karte": Decimal(str(umsatz["card_total"]))}

    def _bewegungen(self, tag_id: str) -> list[dict[str, Any]]:
        zeilen = self.db.execute(text(_SQL_BEWEGUNGEN_DES_TAGS),
                                 {"t": self.tenant_id, "tag": tag_id}).mappings()
        return [mit_transitreferenz(dict(z)) for z in zeilen]

    def _bewegung(self, abfrage: str, **werte: Any) -> Optional[dict[str, Any]]:
        """Eine Kassenbewegung; ``abfrage`` ist eine der festen Abfragen ``_SQL_BEWEGUNG_*``."""
        zeile = self.db.execute(text(abfrage), {"t": self.tenant_id, **werte}).mappings().first()
        return mit_transitreferenz(dict(zeile)) if zeile else None

    @staticmethod
    def _summen(bewegungen: list[dict[str, Any]]) -> tuple[Decimal, Decimal]:
        """Einlagen und Entnahmen; der Anfangsbestand steht am Kassentag."""
        return tuple(sum((b["betrag"] for b in bewegungen if b["art"] == art), NULL)  # type: ignore[return-value]
                     for art in ("einlage", "entnahme"))

    def _bewegung_anlegen(self, tag_id: str, art: str, zweck: str, betrag: Decimal, grund: str, vorgang: str) -> None:
        bewegung_id = str(uuid.uuid4())
        self.db.execute(text(_SQL_BEWEGUNG_NEU), {
            "id": bewegung_id, "t": self.tenant_id, "tag": tag_id, "vorgang": vorgang, "art": art, "zweck": zweck,
            "betrag": betrag, "grund": grund, "wer": self.akteur})
        self._signieren({"id": bewegung_id, "art": art, "betrag": betrag, "signiert": False})

    def _signieren(self, bewegung: dict[str, Any]) -> None:
        if bewegung["signiert"]:
            return
        kasse = self._kasse()
        betrag = -bewegung["betrag"] if bewegung["art"] == "entnahme" else bewegung["betrag"]
        kommando = FinishTransactionCommand(
            terminal_id=self._terminal(kasse), cash_register_id=kasse["cash_register_id"], client_id=kasse["client_id"],
            transaction_id=bewegung["id"], transaction_type=bewegung["art"].upper(),
            lines=[FiscalLine(text=bewegung["art"].capitalize(), gross_amount=betrag, vat_rate=Decimal("0"))],
            payments=[PaymentLine(method="CASH", amount=betrag)])
        self.fiskal.start(kommando)  # schreibt Bewegung und begonnene Transaktion gemeinsam fest
        ergebnis = self.fiskal.finish(kommando)
        if ergebnis.state != "FINISHED":
            raise ConflictError(f"Signatur nicht abgeschlossen (Status {ergebnis.state}).")


def _ist_uuid(wert: str) -> bool:
    try:
        uuid.UUID(wert)
    except ValueError:
        return False
    return True
