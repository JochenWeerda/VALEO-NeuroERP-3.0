"""Gutscheine der Kasse (ADR kasse-neuaufbau-20261221, Schritt K6a).

Verkauft wird nur der Mehrzweckgutschein (Paragraf 3 Abs. 15 UStG): ein Geldwert, einloesbar fuer jede Ware. Er ist
bei Ausgabe nicht steuerbar; die Umsatzsteuer entsteht erst mit der Ware, fuer die er eingeloest wird.

- **Verkauf** ist ein eigener TSE-Vorgang ``GUTSCHEIN`` (kein DocFlow-Beleg: keine Lieferung, kein Lager) mit einer
  nicht steuerbaren Zeile. Der Gutschein gilt erst, wenn der Vorgang signiert oder im TSE-Ausfall festgehalten ist.
- **Einloesung** ist eine Zahlart des Bons. Auf der TSE steht sie als negative nicht steuerbare Zeile, die Ware mit
  ihrem Satz; so decken die Zahlungen den Bon weiter genau.
- **Storno** eines so bezahlten Bons bucht den Betrag auf den Gutschein zurueck.

Das Konto je Gutschein (``pos_gutschein_bewegungen``) wird nur fortgeschrieben. Der Restwert ist seine Summe.
Gueltig ist ein Gutschein bis zum Ende des dritten Jahres nach der Ausgabe (regelmaessige Verjaehrung, Paragrafen
195 und 199 BGB). Ausgezahlt wird er an der Kasse nicht.
"""
from __future__ import annotations

import re
import secrets
import uuid
from datetime import date
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.business_time import business_today
from app.core.exceptions import ConflictError, EntityNotFoundError, ValidationFailedError
from app.core.kaufmaennisch import geld
from app.services.fiscalization.contracts import FinishTransactionCommand, FiscalLine, PaymentLine
from app.services.fiscalization.service import AUSFALL, FiscalizationService
from app.services.pos_kassentag import Kassentage

VORGANGSART = "GUTSCHEIN"
HOECHSTWERT = Decimal("10000")
ZAHLWEG = {"bar": "CASH", "karte": "NON_CASH"}
#: ohne 0/O und 1/I/L: am Telefon und von Hand eindeutig
_ZEICHEN = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
_CODE = re.compile(r"^[A-Z0-9]{4}(-[A-Z0-9]{4}){2}$")
_GUELTIG = ("FINISHED", AUSFALL)

_SQL_GUTSCHEIN = (
    "SELECT g.id::text AS id, g.code, g.wert, g.gueltig_bis, g.kasse, g.vorgang, g.ausgegeben_am, g.ausgegeben_von, "
    "COALESCE((SELECT SUM(b.betrag) FROM domain_pos.pos_gutschein_bewegungen b "
    "          WHERE b.tenant_id = g.tenant_id AND b.gutschein_id = g.id), 0) AS restwert, "
    "t.state AS tse_zustand, (t.state = 'AUSFALL' AND t.finished_at IS NULL) AS tse_offen "
    "FROM domain_pos.pos_gutscheine g "
    "LEFT JOIN domain_docflow.pos_fiscal_transactions t "
    "       ON t.tenant_id = g.tenant_id AND t.transaction_id = g.id::text "
    "WHERE g.tenant_id = :t ")
_SQL_LISTE = _SQL_GUTSCHEIN + "ORDER BY g.ausgegeben_am DESC LIMIT :grenze"
_SQL_NACH_VORGANG = _SQL_GUTSCHEIN + "AND g.vorgang = :v"
_SQL_NACH_CODE = _SQL_GUTSCHEIN + "AND g.code = :code"
_SQL_NACH_ID = _SQL_GUTSCHEIN + "AND g.id::text = :id"
_SQL_NEU = (
    "INSERT INTO domain_pos.pos_gutscheine (id, tenant_id, code, wert, gueltig_bis, kasse, vorgang, ausgegeben_von) "
    "VALUES (CAST(:id AS uuid), :t, :code, :wert, :bis, :kasse, :vorgang, :wer) ON CONFLICT (tenant_id, code) DO NOTHING "
    "RETURNING id")
_SQL_BEWEGUNG = (
    "INSERT INTO domain_pos.pos_gutschein_bewegungen (id, tenant_id, gutschein_id, art, betrag, vorgang, erstellt_von) "
    "VALUES (CAST(:id AS uuid), :t, CAST(:g AS uuid), :art, :betrag, :vorgang, :wer) "
    "ON CONFLICT (tenant_id, gutschein_id, vorgang, art) DO NOTHING")
_SQL_SPERREN = "SELECT id FROM domain_pos.pos_gutscheine WHERE tenant_id = :t AND code = :code FOR UPDATE"
_SQL_BEWEGUNGEN = (
    "SELECT art, betrag, vorgang, erstellt_am, erstellt_von FROM domain_pos.pos_gutschein_bewegungen "
    "WHERE tenant_id = :t AND gutschein_id = CAST(:g AS uuid) ORDER BY erstellt_am, art")


def code_normalisieren(roh: str) -> str:
    """Grossbuchstaben, ohne Leerzeichen und Striche, dann in Vierergruppen: ``ab12 cd34ef56`` -> ``AB12-CD34-EF56``."""
    zeichen = re.sub(r"[\s-]", "", str(roh or "")).upper()
    code = "-".join(zeichen[i:i + 4] for i in range(0, len(zeichen), 4))
    if not _CODE.match(code):
        raise ValidationFailedError("Ein Gutscheincode hat zwölf Zeichen, z. B. AB2C-D3EF-4GH5.")
    return code


def gueltig_bis(ausgabe: date) -> date:
    """Ende des dritten Jahres nach der Ausgabe."""
    return date(ausgabe.year + 3, 12, 31)


class KassenGutscheine:
    def __init__(self, db: Session, tenant_id: str, akteur: str) -> None:
        self.db, self.tenant_id, self.akteur = db, tenant_id, akteur
        self.fiskal = FiscalizationService(db, tenant_id)

    # ── Lesen ─────────────────────────────────────────────────────────────────

    def pruefen(self, code: str) -> dict[str, Any]:
        """Stand eines Gutscheins fuer die Kasse: Restwert, Frist und ob er einloesbar ist."""
        gutschein = self._laden(code_normalisieren(code))
        return {**gutschein, "bewegungen": [dict(b) for b in self.db.execute(
            text(_SQL_BEWEGUNGEN), {"t": self.tenant_id, "g": gutschein["id"]}).mappings()]}

    def liste(self, offen: bool = False, grenze: int = 500) -> list[dict[str, Any]]:
        zeilen = self.db.execute(text(_SQL_LISTE),
                                 {"t": self.tenant_id, "grenze": grenze}).mappings().all()
        alle = [self._zustand(dict(z)) for z in zeilen]
        return [g for g in alle if g["einloesbar"]] if offen else alle

    def druck(self, gutschein_id: str) -> dict[str, Any]:
        """Druckdaten des verkauften Gutscheins mit TSE-Angaben (Belegausgabe nach Paragraf 146a Abs. 2 AO)."""
        from app.services.pos_verkauf import KassenVerkauf, tse_angaben

        gutschein = self._nach_id(gutschein_id)
        tse = self.fiskal.stored_transaction(gutschein["id"])
        zahlungen = {art: Decimal(str(betrag)) for art, betrag in ((tse or {}).get("payment_breakdown") or {}).items()}
        return {**gutschein, "tse": tse_angaben(tse),
                "zahlungen": [{"art": {"BAR": "bar", "KARTE": "karte"}.get(art, art.lower()), "betrag": betrag}
                              for art, betrag in zahlungen.items()],
                "verkaeufer": KassenVerkauf(self.db, self.tenant_id, self.akteur).verkaeufer()}

    # ── Verkaufen ─────────────────────────────────────────────────────────────

    def verkaufen(self, *, wert: Decimal, zahlart: str, vorgang: str) -> dict[str, Any]:
        """Gutschein ausgeben und signieren. Dieselbe Vorgangskennung setzt einen unterbrochenen Verkauf fort."""
        vorgang = (vorgang or "").strip()
        if not 8 <= len(vorgang) <= 100:
            raise ValidationFailedError("Der Gutscheinverkauf braucht eine Vorgangskennung.")
        vorhanden = self.db.execute(text(_SQL_NACH_VORGANG),
                                    {"t": self.tenant_id, "v": vorgang}).mappings().first()
        if vorhanden:
            return self._signieren(self._zustand(dict(vorhanden)))
        wert = Decimal(str(wert))
        if wert <= 0 or wert != geld(wert) or wert > HOECHSTWERT:
            raise ValidationFailedError("Ein Gutschein ist mehr als 0 € und höchstens 10.000 € wert, auf den Cent genau.")
        if zahlart not in ZAHLWEG:
            raise ValidationFailedError("Ein Gutschein wird bar oder mit Karte bezahlt.")
        tage = Kassentage(self.db, self.tenant_id, self.akteur)
        tage.fuer_verkauf()
        kasse = tage._kasse()
        gutschein_id, heute = str(uuid.uuid4()), business_today()
        for _ in range(5):
            code = "-".join("".join(secrets.choice(_ZEICHEN) for _ in range(4)) for _ in range(3))
            if self.db.execute(text(_SQL_NEU), {
                    "id": gutschein_id, "t": self.tenant_id, "code": code, "wert": wert, "bis": gueltig_bis(heute),
                    "kasse": kasse["cash_register_id"], "vorgang": vorgang, "wer": self.akteur}).first():
                break
        else:  # pragma: no cover - 31^12 Codes; fuenf Kollisionen hintereinander sind ein Fehler im Zufall
            raise ConflictError("Es konnte kein freier Gutscheincode gezogen werden.")
        self._bewegung(gutschein_id, "ausgabe", wert, vorgang)
        kommando = self._kommando(kasse, gutschein_id, code, wert, zahlart)
        self.fiskal.start(kommando, bei_ausfall=True)  # schreibt Gutschein und begonnene Transaktion gemeinsam fest
        return self._signieren(self._nach_id(gutschein_id), kommando)

    def _signieren(self, gutschein: dict[str, Any],
                   kommando: Optional[FinishTransactionCommand] = None) -> dict[str, Any]:
        if gutschein["signiert"]:
            return self.druck(gutschein["id"])
        tse = self.fiskal.stored_transaction(gutschein["id"])
        if kommando is None:
            if tse is None:
                raise ConflictError("Zu diesem Gutschein gibt es keinen TSE-Vorgang.")
            art = next(iter(tse["payment_breakdown"] or {"BAR": 0}))
            kommando = self._kommando(Kassentage(self.db, self.tenant_id, self.akteur)._kasse(), gutschein["id"],
                                      gutschein["code"], Decimal(str(gutschein["wert"])),
                                      "karte" if art == "KARTE" else "bar")
        ergebnis = self.fiskal.finish(kommando, bei_ausfall=True)
        if ergebnis.state not in _GUELTIG:
            raise ConflictError(f"Signatur nicht abgeschlossen (Status {ergebnis.state}); bitte wiederholen.")
        self.db.commit()
        return self.druck(gutschein["id"])

    def _kommando(self, kasse: dict[str, Any], gutschein_id: str, code: str, wert: Decimal,
                  zahlart: str) -> FinishTransactionCommand:
        return FinishTransactionCommand(
            terminal_id=Kassentage._terminal(kasse), cash_register_id=kasse["cash_register_id"],
            client_id=kasse["client_id"], transaction_id=gutschein_id, transaction_type=VORGANGSART,
            receipt_number=code, lines=[FiscalLine(text=f"Gutschein {code}", gross_amount=wert, vat_rate=Decimal("0"),
                                                   gutschein="ausgabe")],
            payments=[PaymentLine(method=ZAHLWEG[zahlart], amount=wert)])

    # ── Einloesen und zurueckbuchen (im Bon; ohne Commit) ─────────────────────

    def einloesen(self, code: str, betrag: Decimal, vorgang: str) -> str:
        """Betrag vom Gutschein abbuchen, gesperrt bis zum Commit des Bons. Liefert den normalisierten Code."""
        code = code_normalisieren(code)
        if self.db.execute(text(_SQL_SPERREN), {"t": self.tenant_id, "code": code}).first() is None:
            raise ValidationFailedError(f"Den Gutschein {code} gibt es nicht.")
        gutschein = self._laden(code)
        if not gutschein["einloesbar"]:
            raise ValidationFailedError(f"Gutschein {code}: {gutschein['hinweis']}")
        if betrag > gutschein["restwert"]:
            raise ValidationFailedError(
                f"Gutschein {code} hat noch {gutschein['restwert']:.2f} €; mehr lässt sich nicht einlösen.")
        self._bewegung(gutschein["id"], "einloesung", -betrag, vorgang)
        return code

    def zurueckbuchen(self, code: str, betrag: Decimal, vorgang: str) -> None:
        """Storno eines mit dem Gutschein bezahlten Bons: der Betrag steht wieder auf dem Gutschein."""
        code = code_normalisieren(code)
        if self.db.execute(text(_SQL_SPERREN), {"t": self.tenant_id, "code": code}).first() is None:
            raise ValidationFailedError(f"Den Gutschein {code} gibt es nicht.")
        self._bewegung(self._laden(code)["id"], "rueckbuchung", betrag, vorgang)

    # ── intern ────────────────────────────────────────────────────────────────

    def _bewegung(self, gutschein_id: str, art: str, betrag: Decimal, vorgang: str) -> None:
        self.db.execute(text(_SQL_BEWEGUNG), {"id": str(uuid.uuid4()), "t": self.tenant_id, "g": gutschein_id,
                                              "art": art, "betrag": betrag, "vorgang": vorgang, "wer": self.akteur})

    def _laden(self, code: str) -> dict[str, Any]:
        zeile = self.db.execute(text(_SQL_NACH_CODE),
                                {"t": self.tenant_id, "code": code}).mappings().first()
        if zeile is None:
            raise EntityNotFoundError("Gutschein", code)
        return self._zustand(dict(zeile))

    def _nach_id(self, gutschein_id: str) -> dict[str, Any]:
        zeile = self.db.execute(text(_SQL_NACH_ID),
                                {"t": self.tenant_id, "id": gutschein_id}).mappings().first()
        if zeile is None:
            raise EntityNotFoundError("Gutschein", gutschein_id)
        return self._zustand(dict(zeile))

    @staticmethod
    def _zustand(g: dict[str, Any]) -> dict[str, Any]:
        g["restwert"] = Decimal(str(g["restwert"]))
        g["signiert"] = g.pop("tse_zustand") in _GUELTIG and not g.pop("tse_offen")
        g.pop("tse_offen", None)
        if not g["signiert"]:
            hinweis = "Der Verkauf ist noch nicht signiert."
        elif g["gueltig_bis"] < business_today():
            hinweis = f"abgelaufen am {g['gueltig_bis']:%d.%m.%Y}."
        elif g["restwert"] <= 0:
            hinweis = "vollständig eingelöst."
        else:
            hinweis = None
        g["einloesbar"], g["hinweis"] = hinweis is None, hinweis
        g["status"] = ("offen" if hinweis is None else "unsigniert" if not g["signiert"] else
                       "abgelaufen" if g["gueltig_bis"] < business_today() else "eingelöst")
        return g
