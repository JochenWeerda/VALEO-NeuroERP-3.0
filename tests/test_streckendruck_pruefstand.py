"""KS-20: Streckendokumente aus der Akte - Lieferung und Rechnung der Kette, Frachtauftrag an die Spedition.

Echte Dienste gegen PostgreSQL in einer zurueckgerollten Transaktion auf dem Pruefstand (Fixture aus
``test_we_re_strecke.py``). Der Belegdruck selbst ist in den Belegdruck-Tests geprueft; hier die Auswahl des
Kettenbelegs und der Frachtauftrag.
"""
from __future__ import annotations

import uuid

import pytest

from test_streckengeschaeft_pruefstand import _auftrag, _streckenbestellung
from test_we_re_strecke import _bestaetigen, strecke  # noqa: F401 - Fixture


def test_streckendokumente_der_kette_und_frachtauftrag(strecke):  # noqa: F811
    from app.api.v1.schemas.docflow_schemas import DocflowConvertRequest
    from app.core.exceptions import ConflictError, EntityNotFoundError, ValidationFailedError
    from app.core.streckenfrachtauftrag_druck import dateiname, frachtauftrag_pdf
    from app.services import streckengeschaeft as dienst
    from app.services import streckengeschaeft_druck as druck

    db, t, lieferant = strecke
    svc, auftrag = _auftrag(db, t)
    bestellung = _streckenbestellung(svc, auftrag, lieferant)
    [akte] = dienst.liste(db, t)

    # Vor der Lieferung gibt es weder Lieferschein noch Rechnung, ohne Spedition keinen Frachtauftrag
    with pytest.raises(ConflictError, match="Kundenlieferschein"):
        druck.beleg_zum_druck(db, t, akte["id"], "lieferung")
    with pytest.raises(ConflictError, match="Ausgangsrechnung"):
        druck.beleg_zum_druck(db, t, akte["id"], "rechnung")
    with pytest.raises(ValidationFailedError, match="Spedition"):
        druck.frachtauftrag(db, t, akte["id"])
    with pytest.raises(ValidationFailedError, match="Dokument"):
        druck.beleg_zum_druck(db, t, akte["id"], "frachtbrief")

    dienst.festlegen(db, t, akte["id"], {"spedition": "L-1", "beladestelle": "Werk Nord, Rampe 2",
                                         "fracht_soll_eur": 480}, wer=None)
    daten = druck.frachtauftrag(db, t, akte["id"])
    assert (daten["nummer"], daten["spedition"], daten["beladestelle"]) == (
        "STR-2026-0001", "Testlieferant", "Werk Nord, Rampe 2")
    assert daten["entladestelle"].startswith("Testkunde")  # ohne Entladestelle die Kundenanschrift
    assert [(p["menge"], p["einheit"]) for p in daten["positionen"]] == [(25, "t")]
    assert daten["bestellung_nr"] and daten["auftrag_nr"]
    pdf = frachtauftrag_pdf(daten)
    assert pdf.startswith(b"%PDF") and dateiname(daten) == "Frachtauftrag_STR-2026-0001.pdf"

    eingang = str(svc.convert(bestellung, DocflowConvertRequest(
        target_doc_type="goods_receipt", idempotency_key=f"c-{uuid.uuid4().hex}"))["target_doc_id"])
    lieferschein = _bestaetigen(db, t, eingang)["target_doc_id"]
    assert druck.beleg_zum_druck(db, t, akte["id"], "lieferung") == ("sales_delivery", lieferschein)
    assert druck.beleg_zum_druck(db, t, akte["id"], "lieferung", lieferschein) == ("sales_delivery", lieferschein)
    with pytest.raises(EntityNotFoundError):  # ein Beleg ausserhalb der Kette wird nicht gedruckt
        druck.beleg_zum_druck(db, t, akte["id"], "lieferung", eingang)
    rechnung = str(svc.convert(lieferschein, DocflowConvertRequest(
        target_doc_type="sales_invoice", idempotency_key=f"c-{uuid.uuid4().hex}"))["target_doc_id"])
    assert druck.beleg_zum_druck(db, t, akte["id"], "rechnung") == ("sales_invoice", rechnung)


def test_druckweg_ist_registriert():
    from app.main import app

    assert "/api/v1/strecke/geschaefte/{akte_id}/druck/{dokument}" in {r.path for r in app.routes}
