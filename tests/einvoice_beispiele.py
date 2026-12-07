"""Synthetische Referenzrechnungen je Steuerfall fuer EN 16931/XRechnung (keine echten Partner, Konten, Betraege).

Die Steuerangaben entstehen ueber denselben Weg wie im Betrieb (``erechnung_steuer.steuerangaben``) aus einer
Steuerentscheidung; so prueft der offizielle Validator genau das, was VALEO erzeugt.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from types import SimpleNamespace
from typing import Any

from app.services.erechnung_steuer import pruefe_dreieck, steuerangaben

VERKAEUFER = {"name": "Testhandel eG", "street": "Testweg 1", "postal_code": "26000", "city": "Teststadt",
              "country_code": "DE", "vat_id": "DE123456789", "email": "rechnung@example.org",
              "endpoint": "rechnung@example.org", "contact_name": "Buchhaltung", "phone": "+49 4941 12345",
              "iban": "DE02120300000000202051"}
DREIECK = {"rolle": "erster_abnehmer", "ust_id_erster_lieferer": "NL123456789B01", "ust_id_erster_abnehmer": "DE123456789",
           "ust_id_letzter_abnehmer": "DK12345678", "transport_durch": "erster_lieferer"}


def kunde(land: str, ust_id: str | None) -> dict[str, Any]:
    return {"name": f"Testkunde {land}", "street": "Teststrasse 2", "postal_code": "1000", "city": "Testort",
            "country_code": land, "email": "einkauf@example.org", "endpoint": "einkauf@example.org",
            **({"vat_id": ust_id} if ust_id else {})}


def rechnung(kategorie: str, kunde_: dict[str, Any], satz: float = 0.0, bausteine: dict | None = None,
             nummer: str = "RE-T-1") -> dict[str, Any]:
    netto, steuer = Decimal("1000.00"), (Decimal("1000.00") * Decimal(str(satz)) / 100).quantize(Decimal("0.01"))
    zeilen = [{"line_id": "1", "article": "W-1", "description": "Weizen", "quantity": 10.0, "unit_code": "DTN",
               "unit_price_net": 100.0, "line_net_amount": float(netto), "vat_rate_percent": satz,
               "vat_category_code": "S" if satz else "E"}]
    beleg = SimpleNamespace(positionen=[SimpleNamespace(pos_nr=1, steuer=steuer)], bausteine=bausteine or {},
                            belegdatum=date(2026, 11, 30))
    verkaeufer, kunde_ = dict(VERKAEUFER), dict(kunde_)
    zusatz = steuerangaben(beleg, {1: {"kategorie": kategorie}}, zeilen, verkaeufer, kunde_)
    daten = {**zusatz, "invoice_number": nummer, "invoice_date": "2026-11-30", "invoice_type_code": "380",
             "currency": "EUR", "buyer_reference": nummer, "payment_due_date": "2026-12-30",
             "payment_terms_text": "Zahlbar innerhalb von 30 Tagen", "supplier": verkaeufer, "customer": kunde_,
             "lines": zeilen, "total_net": float(netto), "total_vat": float(steuer), "total_gross": float(netto + steuer)}
    pruefe_dreieck(daten, (bausteine or {}).get("dreiecksgeschaeft") or {})
    return daten


def schlussrechnung() -> dict[str, Any]:
    daten = rechnung("EU_INTRA_COMMUNITY_SUPPLY", kunde("NL", "NL123456789B01"), nummer="RE-T-2",
                     bausteine={"warenbewegung": {"abgangsland": "DE", "bestimmungsland": "NL"}})
    return {**daten, "prepaid_amount": 300.0, "preceding_invoices": [{"id": "AZ-T-1", "date": "2026-10-15"}]}


BEISPIELE: dict[str, dict[str, Any]] = {
    "inland-s": rechnung("DE_DOMESTIC_STANDARD", kunde("DE", "DE987654321"), satz=19.0),
    "eu-lieferung-k": rechnung("EU_INTRA_COMMUNITY_SUPPLY", kunde("NL", "NL123456789B01"),
                               bausteine={"warenbewegung": {"abgangsland": "DE", "bestimmungsland": "NL"}}),
    "ausfuhr-g": rechnung("THIRD_COUNTRY_EXPORT", kunde("CH", None),
                          bausteine={"warenbewegung": {"abgangsland": "DE", "bestimmungsland": "CH"}}),
    "dreieck-ae": rechnung("EU_TRIANGULAR_INTERMEDIARY_SALE", kunde("DK", "DK99999999"),
                           bausteine={"warenbewegung": {"abgangsland": "NL", "bestimmungsland": "DK"},
                                      "dreiecksgeschaeft": DREIECK}),
    "schlussrechnung-k": schlussrechnung(),
}
