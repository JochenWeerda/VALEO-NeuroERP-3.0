"""Offene Posten entstehen und aendern sich nur mit einer Buchung (Z2, Zahlungsverkehr-Konsolidierung, 08.12.2026).

Wer ``domain_erp.offene_posten`` anlegt oder aendert, muss das im selben Vorgang wie die Hauptbuchbuchung tun -
sonst laufen Nebenbuch und Hauptbuch auseinander. Diese Liste darf nur schrumpfen; ein neuer Schreiber gehoert in
einen Buchungsdienst, nicht in einen Endpunkt.
"""
import re
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

WURZEL = Path(__file__).resolve().parents[1]
MUSTER = re.compile(r"(INSERT\s+INTO|UPDATE)\s+domain_erp\.offene_posten\b", re.IGNORECASE)

BUCHUNGSDIENSTE = {
    "app/services/agrar_settlement_service.py",
    "app/services/finance_belegbuchung.py",
    "app/services/finance_clearing_service.py",
    "app/services/finance_eingangsrechnung_buchung.py",
    "app/services/sales_posting_service.py",
    "app/services/self_billing_buchung.py",
    "app/services/einkauf_compat_service.py",
    "app/api/v1/endpoints/erechnung_import.py",
    "app/api/v1/endpoints/payment_matching.py",
    "app/api/v1/endpoints/payment_runs.py",
    "app/api/v1/endpoints/rohware_sammelabrechnung.py",
    "app/api/v1/endpoints/zinsabrechnung.py",
    "app/services/finance_dunning_service.py",  # nur Mahnstufe, kein Betrag
}
# Altlast Z2c: legen Kreditoren-OPs ohne Buchung an - nur entfernen, nie ergaenzen. Strecke bleibt, bis die
# wirtschaftliche Verpflichtung aus bestaetigter Lieferung ohne Rechnung anders sichtbar ist (Nutzervorgabe 08.12.2026:
# ein fehlerhafter Weg darf nicht entfernt werden, wenn damit eine entstandene Verpflichtung verschwindet).
OFFEN_Z2C = {
    "app/api/v1/endpoints/strecke.py",
    "app/api/v1/endpoints/ers_settlement.py",
    "app/api/v1/endpoints/purchase_invoice_verification.py",
}


def _schreiber() -> set[str]:
    return {p.relative_to(WURZEL).as_posix() for p in (WURZEL / "app").rglob("*.py")
            if MUSTER.search(p.read_text(encoding="utf-8", errors="ignore"))}


def test_kein_neuer_op_schreiber_ohne_buchung():
    neu = _schreiber() - BUCHUNGSDIENSTE - OFFEN_Z2C
    assert not neu, f"OP-Schreiber ausserhalb der Buchungswege: {sorted(neu)}"


def test_altlast_liste_schrumpft_nur():
    erledigt = OFFEN_Z2C - _schreiber()
    assert not erledigt, f"Aus OFFEN_Z2C entfernen (erledigt): {sorted(erledigt)}"


def test_muster_trifft():
    assert MUSTER.search("UPDATE domain_erp.offene_posten SET offen = 0")
    assert MUSTER.search("insert into domain_erp.offene_posten (id)")
    assert not MUSTER.search("SELECT * FROM domain_erp.offene_posten")
