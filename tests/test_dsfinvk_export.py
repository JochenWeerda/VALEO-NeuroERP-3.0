"""Eigener DSFinV-K-Export (anbieterneutral, Entscheidung 23.12.2026): beide Pruefstrecken muessen ihn bestehen."""
import io
import json
import subprocess
import sys
import zipfile
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal as D
from pathlib import Path

import pytest

from app.services.fiscalization.dsfinvk_export import (
    Abschluss,
    Bezug,
    Bon,
    ExportFehler,
    Position,
    Signatur,
    Tse,
    Unternehmen,
    Zahlung,
    als_zip,
    erzeugen,
    zeilen,
)
from app.services.fiscalization.dsfinvk_vorpruefung import pruefe

pytestmark = pytest.mark.unit
ROOT = Path(__file__).resolve().parents[1]
WERKZEUG = ROOT / "tools/dsfinvk_check/dsfinvk_check.py"
AMTLICH = ROOT / "config/dsfinvk/v2_4/index.xml"
TAG = datetime(2026, 12, 23, tzinfo=timezone(timedelta(hours=1)))


def _signatur(nr: int, um: datetime) -> Signatur:
    return Signatur(tse_id=1, transaktionsnummer=nr, start=um, ende=um + timedelta(seconds=30), signaturzaehler=nr,
                    signatur="c2lnbmF0dXI=")


def _bon(nr, stunde, positionen, zahlungen, brutto, **weiter) -> Bon:
    start = TAG.replace(hour=stunde)
    return Bon(bon_id=str(nr), bon_nr=nr, start=start, ende=start + timedelta(minutes=1), positionen=tuple(positionen),
               zahlungen=tuple(zahlungen), brutto=D(brutto), terminal_id="T1", bediener_id="B1",
               bediener_name="Kasse", signatur=_signatur(nr, start), **weiter)


def abschluss(**aenderung) -> Abschluss:
    """Barverkauf zu 19 % und 7 %, Kartenzahlung mit Storno, Einlage und Entnahme - wie TSE04-DS-01."""
    erde = Position(1, "Gartenerde", D("1"), "Sack", D("19"), D("23.80"), D("20.00"), D("3.80"), artikelnummer="A-3")
    bons = (
        _bon(1, 9, [Position(1, "Kartoffeln 5 kg", D("1"), "Stk", D("19"), D("11.90"), D("10.00"), D("1.90")),
                    Position(2, "Eier 10 St", D("2"), "Pack", D("7"), D("10.70"), D("10.00"), D("0.70"))],
             [Zahlung("bar", D("22.60"))], "22.60"),
        _bon(2, 10, [erde], [Zahlung("karte", D("23.80"), "Girocard")], "23.80"),
        _bon(3, 11, [Position(1, "Gartenerde", D("-1"), "Sack", D("19"), D("-23.80"), D("-20.00"), D("-3.80"))],
             [Zahlung("karte", D("-23.80"), "Girocard")], "-23.80", storno=True,
             bezug=Bezug(bon_id="2", z_nr=1, datum=TAG.replace(hour=10))),
        _bon(4, 8, [Position(1, "Einlage", D("1"), "Stk", None, D("50.00"), D("50.00"), D("0"),
                             gv_typ="Privateinlage")], [Zahlung("bar", D("50.00"))], "50.00"),
        _bon(5, 17, [Position(1, "Entnahme", D("1"), "Stk", None, D("-20.00"), D("-20.00"), D("0"),
                              gv_typ="Privatentnahme")], [Zahlung("bar", D("-20.00"))], "-20.00"),
    )
    werte = dict(kasse_id="VALEO-KASSE-1", z_nr=1, erstellung=TAG.replace(hour=18), buchungstag=date(2026, 12, 23),
                 unternehmen=Unternehmen("Musterhof eG", "Hauptstr. 1", "26789", "Leer", stnr="2345678901234"),
                 standort="Hofladen", kasse_seriennummer="VALEO-KASSE-1", software_version="3.0", bons=bons,
                 tses=(Tse(1, "abc123", "ecdsa-plain-SHA384", "unixTime", "cHVi", "Y2VydA=="),),
                 terminals=("T1",))
    return Abschluss(**{**werte, **aenderung})


def test_eigener_export_besteht_die_vorpruefung():
    dateien = erzeugen([abschluss()])
    assert pruefe(dateien).bestanden
    assert len([n for n in dateien if n.endswith(".csv")]) == 20
    assert dateien["index.xml"] == AMTLICH.read_bytes()


def test_eigener_export_besteht_die_unabhaengige_pruefstrecke(tmp_path):
    pfad = tmp_path / "export.zip"
    pfad.write_bytes(als_zip(erzeugen([abschluss()])))
    lauf = subprocess.run([sys.executable, str(WERKZEUG), "validate", str(pfad), "--index", str(AMTLICH)],
                          capture_output=True, text=True, check=False)
    ausgabe = json.loads(lauf.stdout)
    assert lauf.returncode == 0, ausgabe["errors"]
    assert ausgabe["valid"] is True and ausgabe["files"] == 20 and ausgabe["warnings"] == []


def test_summen_des_abschlusses_kommen_aus_den_bons():
    d = zeilen(abschluss())
    (kopf,) = d["cashpointclosing.csv"]
    assert kopf["Z_SE_ZAHLUNGEN"] == D("52.60") and kopf["Z_SE_BARZAHLUNGEN"] == D("52.60")
    assert (kopf["Z_START_ID"], kopf["Z_ENDE_ID"]) == ("1", "5")
    assert {(z["ZAHLART_TYP"], z["Z_ZAHLART_BETRAG"]) for z in d["payment.csv"]} == {("Bar", D("52.60")),
                                                                                     ("ECKarte", D("0.00"))}
    assert {(v["UST_SCHLUESSEL"], v["UST_SATZ"]) for v in d["vat.csv"]} == {(1, D("19")), (2, D("7")), (5, D("0"))}
    umsatz = {(g["GV_TYP"], g["UST_SCHLUESSEL"]): g["Z_UMS_BRUTTO"] for g in d["businesscases.csv"]}
    assert umsatz == {("Umsatz", 1): D("11.90"), ("Umsatz", 2): D("10.70"), ("Privateinlage", 5): D("50.00"),
                      ("Privatentnahme", 5): D("-20.00")}
    assert d["references.csv"][0]["REF_BON_ID"] == "2"
    assert d["lines.csv"][1]["STK_BR"] == D("5.35")  # Stueckpreis aus Positionsbrutto / Menge


def test_amtliches_zahlenformat_und_zeilenende():
    dateien = erzeugen([abschluss()])
    kopf, erste = dateien["transactions_vat.csv"].decode("utf-8").split("\r\n")[:2]
    assert kopf.startswith("Z_KASSE_ID;Z_ERSTELLUNG;Z_NR;BON_ID;UST_SCHLUESSEL")
    assert erste == "VALEO-KASSE-1;2026-12-23T18:00:00+01:00;1;1;1;11,90000;10,00000;1,90000"


def test_gespeicherter_bonbetrag_wird_nicht_neu_gerechnet_und_ein_widerspruch_verhindert_den_export():
    falsch = abschluss()
    bons = list(falsch.bons)
    bons[0] = Bon(**{**bons[0].__dict__, "brutto": D("22.70")})
    with pytest.raises(ExportFehler) as fehler:
        erzeugen([abschluss(bons=tuple(bons))])
    assert any(m.klasse == "summe" for m in fehler.value.ergebnis.meldungen)


def test_unbekannter_steuersatz_wird_nicht_still_zugeordnet():
    bons = list(abschluss().bons)
    bons[0] = Bon(**{**bons[0].__dict__, "positionen": (
        Position(1, "Altware", D("1"), "Stk", D("16"), D("11.60"), D("10.00"), D("1.60")),)})
    with pytest.raises(ValueError, match="16"):
        zeilen(abschluss(bons=tuple(bons)))


def test_zip_ist_reproduzierbar():
    erster_lauf = als_zip(erzeugen([abschluss()]))
    zweiter_lauf = als_zip(erzeugen([abschluss()]))
    assert erster_lauf == zweiter_lauf  # zwei unabhaengige Laeufe, byte-gleich
    with zipfile.ZipFile(io.BytesIO(erster_lauf)) as archiv:
        assert {"index.xml", "gdpdu-01-09-2004.dtd", "cashpointclosing.csv"} <= set(archiv.namelist())


def test_mehrere_abschluesse_in_einem_export():
    zweiter = abschluss(z_nr=2, erstellung=TAG.replace(day=24, hour=18), buchungstag=date(2026, 12, 24))
    dateien = erzeugen([abschluss(), zweiter])
    assert pruefe(dateien).bestanden
    assert dateien["cashpointclosing.csv"].count(b"\r\n") == 3
