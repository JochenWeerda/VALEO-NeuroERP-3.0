"""Gescannte Codes lesen (app/services/scancode.py): Strichcode, GS1-Code und QR-Code (GS1 Digital Link)."""
import pytest

from app.services.scancode import lesen

pytestmark = pytest.mark.unit

EAN13 = "4006381333931"  # gueltige Pruefziffer
GTIN14 = "0" + EAN13


@pytest.fixture(scope="session", autouse=True)
def _seed_contract_test_tenants():
    """Reine Funktion, keine Datenbank."""
    yield


def test_strichcode_in_allen_laengen():
    scan = lesen(EAN13)
    assert scan.gtin == GTIN14 and scan.charge is None
    assert scan.kandidaten == [GTIN14, EAN13]
    assert lesen(GTIN14).kandidaten == [GTIN14, EAN13]  # GTIN-14 findet den EAN-13 im Stamm
    assert lesen("96385074").kandidaten == ["00000096385074", "0000096385074", "000096385074", "96385074"]  # EAN-8
    assert lesen("036000291452").kandidaten[:3] == ["00036000291452", "0036000291452", "036000291452"]  # UPC-A


@pytest.mark.parametrize("roh", [
    f"(01){GTIN14}(10)P-42",
    f"01{GTIN14}10P-42",
    f"01{GTIN14}10P-42\x1d17271231",
    f"01{GTIN14}1727123110P-42",
    f"]d201{GTIN14}10P-42",
    f"]Q3(01){GTIN14}(17)271231(10)P-42",
    f"https://id.gs1.org/01/{GTIN14}/10/P-42",
    f"https://scan.example.test/produkt/01/{GTIN14}/10/P%2D42?17=271231",
    f"HTTPS://ID.GS1.ORG/01/{EAN13}/10/P-42",
])
def test_gs1_und_qr_code_bringen_gtin_und_charge(roh):
    scan = lesen(roh)
    assert scan.gtin == GTIN14
    assert scan.charge == "P-42"
    assert scan.kandidaten[:2] == [GTIN14, EAN13]


def test_verfall_bleibt_eigenes_feld_und_klammerform_ist_streng():
    scan = lesen(f"(01){GTIN14}(10)P-42(17)271231")
    assert scan.charge == "P-42" and scan.werte["17"] == "271231"
    assert lesen(f"01{GTIN14}10P-42\x1d17271231").werte["17"] == "271231"
    assert lesen("(01)123 Kaputt").gtin is None  # keine gueltige GTIN: bleibt Text


@pytest.mark.parametrize("roh, erwartet", [
    ("HY-ABNAHME", ["HY-ABNAHME"]),
    ("  SYN-K-ZANGE\r\n", ["SYN-K-ZANGE"]),
    ("]C1SYN-K-ZANGE", ["SYN-K-ZANGE"]),
    ("4006381333932", ["4006381333932"]),  # falsche Pruefziffer: Artikelnummer, keine GTIN
    ("0112345", ["0112345"]),  # beginnt mit 01, ist aber kein GS1-Code
    ("https://example.test/artikel/42", ["https://example.test/artikel/42"]),
    ("", []),
])
def test_alles_andere_bleibt_text(roh, erwartet):
    scan = lesen(roh)
    assert scan.kandidaten == erwartet
    assert scan.gtin is None and scan.charge is None


def test_falsche_pruefziffer_im_gs1_code_ist_kein_treffer():
    scan = lesen("(01)04006381333932(10)P-42")
    assert scan.gtin is None and scan.charge is None
