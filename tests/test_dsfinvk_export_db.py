"""Eigener DSFinV-K-Export aus einem echten Kassentag (Pruefstand): Leitfaden ist das TSE-Journal der Kasse."""
from __future__ import annotations

import json
import subprocess
import sys
from decimal import Decimal as D
from pathlib import Path

import pytest
from test_pos_kassentag import _abschliessen, _bewegen, tage  # noqa: F401 - tage ist die Fixture
from test_pos_ruecknahme import _verkauft, _zurueck, r  # noqa: F401 - r ist die Fixture
from test_pos_verkauf import _beginnen, k  # noqa: F401 - k ist die Fixture

from app.core.business_time import business_today
from app.core.exceptions import EntityNotFoundError
from app.services.fiscalization.dsfinvk_export import ExportFehler, als_zip, erzeugen, zeilen
from app.services.fiscalization.dsfinvk_quelle import DsfinvkQuelle
from app.services.fiscalization.dsfinvk_vorpruefung import pruefe

pytestmark = pytest.mark.integration
ROOT = Path(__file__).resolve().parents[1]


def _tag(k, tage, r):  # noqa: F811
    _bewegen(tage, "einlage", 50)
    bar = _verkauft(k, ("SYN-FUTTER", 2))
    _verkauft(k, ("SYN-ZANGE", 1), zahlungen=None)
    karte_bon = _beginnen(k, ("SYN-FUTTER", 1))
    k["kasse"].abschliessen(karte_bon["id"], [{"art": "karte", "betrag": karte_bon["gesamt"]}])
    _zurueck(r, bar, (1, 1))
    abbruch = _beginnen(k, ("SYN-ZANGE", 1))
    k["kasse"].abbrechen(abbruch["id"], "Kunde kauft nicht")
    _bewegen(tage, "entnahme", 5, zweck="privat")
    return bar, karte_bon, abbruch


def test_kassentag_wird_vollstaendig_und_pruefbar_exportiert(k, tage, r, tmp_path):  # noqa: F811
    k["sql"]("UPDATE domain_shared.tenants SET settings = COALESCE(settings, '{}'::jsonb) || "
             "'{\"steuernummer\": \"2345678901234\"}'::jsonb WHERE id = :t")
    k["db"].commit()
    bar, karte_bon, abbruch = _tag(k, tage, r)
    _abschliessen(tage, tage.bestand(tage.fuer_verkauf()))

    (abschluss,) = DsfinvkQuelle(k["db"], k["t"]).abschluesse(business_today(), business_today())
    d = zeilen(abschluss)
    typen = {b["BON_ID"]: b["BON_TYP"] for b in d["transactions.csv"]}
    assert typen[abbruch["id"]] == "AVBelegabbruch"
    assert {g["GV_TYP"] for g in d["businesscases.csv"]} >= {"Umsatz", "Anfangsbestand", "Geldtransit",
                                                             "Privatentnahme"}
    assert any(z["ZAHLART_TYP"] == "ECKarte" for z in d["datapayment.csv"] if z["BON_ID"] == karte_bon["id"])
    (bezug,) = d["references.csv"]
    assert bezug["REF_BON_ID"] == bar["id"] and bezug["REF_NAME"] == "Retoure"

    dateien = erzeugen([abschluss])  # wirft, wenn die Vorpruefung nicht besteht
    assert pruefe(dateien).bestanden
    pfad = tmp_path / "export.zip"
    pfad.write_bytes(als_zip(dateien))
    lauf = subprocess.run([sys.executable, str(ROOT / "tools/dsfinvk_check/dsfinvk_check.py"), "validate", str(pfad),
                           "--index", str(ROOT / "config/dsfinvk/v2_4/index.xml")],
                          capture_output=True, text=True, check=False)
    assert lauf.returncode == 0, json.loads(lauf.stdout)["errors"]

    bar_summe = sum((D(str(z["BASISWAEH_BETRAG"])) for z in d["datapayment.csv"] if z["ZAHLART_TYP"] == "Bar"), D(0))
    assert d["cashpointclosing.csv"][0]["Z_SE_BARZAHLUNGEN"] == bar_summe


def test_ohne_steuernummer_wird_kein_export_ausgeliefert(k, tage, r):  # noqa: F811
    _tag(k, tage, r)
    _abschliessen(tage, tage.bestand(tage.fuer_verkauf()))
    with pytest.raises(ExportFehler, match="Steuernummer oder USt-IdNr"):
        erzeugen(DsfinvkQuelle(k["db"], k["t"]).abschluesse(business_today(), business_today()))


def test_ohne_abschluss_im_zeitraum_kein_export(k):  # noqa: F811
    with pytest.raises(EntityNotFoundError):
        DsfinvkQuelle(k["db"], k["t"]).abschluesse(business_today(), business_today())


def test_download_ueber_die_schnittstelle(k, tage, r):  # noqa: F811
    """ZIP bei bestandener Pruefung; 422 mit Meldungen statt fehlerhafter Datei; 404 ohne Abschluss."""
    import io
    import zipfile

    from fastapi.testclient import TestClient

    from app.core.database import get_db
    from app.main import app

    _tag(k, tage, r)
    _abschliessen(tage, tage.bestand(tage.fuer_verkauf()))
    heute = business_today().isoformat()
    app.dependency_overrides[get_db] = lambda: k["db"]
    try:
        weg = TestClient(app, headers={"Authorization": "Bearer dev-token", "X-Tenant-Id": k["t"]})
        pfad = f"/api/v1/pos/dsfinvk/export-datei?von={heute}&bis={heute}"
        ohne_stnr = weg.get(pfad)
        assert ohne_stnr.status_code == 422, ohne_stnr.text
        assert any(f["spalte"] == "STNR" for f in ohne_stnr.json()["detail"]["fehler"])
        k["sql"]("UPDATE domain_shared.tenants SET settings = COALESCE(settings, '{}'::jsonb) || "
                 "'{\"ust_id\": \"DE123456789\"}'::jsonb WHERE id = :t")
        datei = weg.get(pfad)
        assert datei.status_code == 200, datei.text
        assert datei.headers["content-type"] == "application/zip"
        with zipfile.ZipFile(io.BytesIO(datei.content)) as archiv:
            assert len([n for n in archiv.namelist() if n.endswith(".csv")]) == 20
        assert weg.get("/api/v1/pos/dsfinvk/export-datei?von=2020-01-01&bis=2020-01-02").status_code == 404
        assert weg.get(f"/api/v1/pos/dsfinvk/export-datei?von={heute}&bis=2020-01-01").status_code == 422
    finally:
        app.dependency_overrides.pop(get_db, None)
