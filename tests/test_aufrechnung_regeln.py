"""Aufrechnung Kreditor/Debitor ohne Datenbank: Fehlerwege, bevor gebucht wird (ERS Schnitt 2, 10.12.2026)."""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.core.exceptions import ValidationFailedError
from app.finance import aufrechnung


class _Db:
    """Fake-Session: beantwortet die Postenabfrage je Kontotyp, sonst leer."""

    def __init__(self, posten=None, skalar=None):
        self.posten = posten or {}
        self.skalar = skalar

    def execute(self, sql, params=None):
        params = params or {}
        zeilen = self.posten.get(params.get("k"), [])
        return SimpleNamespace(mappings=lambda: SimpleNamespace(all=lambda: zeilen),
                               scalar=lambda: self.skalar, scalars=lambda: SimpleNamespace(all=lambda: []))


def _op(**werte):
    return {"id": "op", "rechnungsnr": "R", "kunde_id": None, "lieferant_id": None, "offen": Decimal("10"),
            "st": "offen", **werte}


def _aufrechnen(db):
    return aufrechnung.rechne_auf(db, "t", kreditor_rechnungsnr="GS1", debitor_rechnungsnr="RE1",
                                  tag=date(2026, 12, 10), bediener="x")


def test_ohne_beide_posten_keine_aufrechnung():
    with pytest.raises(ValidationFailedError, match="Kreditor- und den Debitorposten"):
        _aufrechnen(_Db({"kreditoren": [_op(lieferant_id="P")]}))


def test_nur_zwischen_posten_desselben_partners():
    db = _Db({"kreditoren": [_op(lieferant_id="P1")], "debitoren": [_op(kunde_id="P2")]})
    with pytest.raises(ValidationFailedError, match="desselben Geschaeftspartners"):
        _aufrechnen(db)


def test_ausgezifferter_posten_wird_nicht_aufgerechnet():
    db = _Db({"kreditoren": [_op(lieferant_id="P", offen=Decimal("0"), st="ausgeziffert")],
              "debitoren": [_op(kunde_id="P")]})
    assert _aufrechnen(db) is None


def test_ohne_personenkonten_klaerfall(monkeypatch):
    import app.finance.personenkonto as pk

    monkeypatch.setattr(pk, "kreditorkonto_fuer_lieferant", lambda *_: "70001")
    monkeypatch.setattr(pk, "debitorkonto_fuer_kunde", lambda *_: None)
    db = _Db({"kreditoren": [_op(lieferant_id="P")], "debitoren": [_op(kunde_id="P")]})
    with pytest.raises(ValidationFailedError, match="Debitorenkonto"):
        _aufrechnen(db)


def test_mehrdeutiger_posten_wird_abgelehnt():
    from app.core.exceptions import ConflictError

    db = _Db({"kreditoren": [_op(lieferant_id="P"), _op(lieferant_id="P")]})
    with pytest.raises(ConflictError, match="nicht eindeutig"):
        _aufrechnen(db)


def test_ers_zugang_nur_fuer_leistungsrechnungen_der_ernte():
    assert aufrechnung.ers_aufrechnen(_Db(), "t", {"source_system": "lagergeld", "source_ref": "x"},
                                      tag=date(2026, 12, 10), bediener="x") is None
    with pytest.raises(ValidationFailedError, match="ohne gebuchte Gutschrift"):
        aufrechnung.ers_aufrechnen(_Db(skalar=None), "t", {"source_system": "ernte_leistung", "source_ref": "HA:1",
                                                           "doc_number": "RE1"}, tag=date(2026, 12, 10), bediener="x")


def test_zahlbar_ohne_posten_prueft_nichts():
    aufrechnung.pruefe_zahlbar(_Db(), "t", op_ids=[], rechnungsnummern=[])
