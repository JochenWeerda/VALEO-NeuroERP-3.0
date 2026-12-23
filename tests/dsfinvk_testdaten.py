"""Reproduzierbarer DSFinV-K-Testdatensatz (TSE-04), Referenz ``TSE04-DS-01``.

Ein Kassenabschluss mit Barverkauf (19 % und 7 %), Kartenzahlung, Storno der Kartenzahlung, Privateinlage und
Privatentnahme. Kopfzeilen und Spaltenreihenfolge kommen aus der amtlichen Referenz, nie aus diesem Modul.

    Bon 1  Beleg     Bar       11,90 (19 %) + 10,70 (7 %) = 22,60
    Bon 2  Beleg     ECKarte   23,80 (19 %)
    Bon 3  Beleg     ECKarte  -23,80 Storno von Bon 2 (BON_STORNO 1, references.csv)
    Bon 4  Beleg     Bar       50,00 Privateinlage (nicht steuerbar)
    Bon 5  Beleg     Bar      -20,00 Privatentnahme (nicht steuerbar)
    Abschluss 1: Zahlungen 52,60, davon bar 52,60
"""
from __future__ import annotations

import csv
import io

from app.services.fiscalization.dsfinvk_vorpruefung import lade_referenz

REFERENZ = "TSE04-DS-01"
Z = {"Z_KASSE_ID": "VALEO-KASSE-1", "Z_ERSTELLUNG": "2026-12-23T18:00:00+01:00", "Z_NR": "1"}


def _bon(nr, start, ende, brutto, storno="0", bon_typ="Beleg"):
    return {**Z, "BON_ID": str(nr), "BON_NR": str(nr), "BON_TYP": bon_typ, "BON_NAME": "", "TERMINAL_ID": "T1",
            "BON_STORNO": storno, "BON_START": start, "BON_ENDE": ende, "BEDIENER_ID": "B1",
            "BEDIENER_NAME": "Kasse", "UMS_BRUTTO": brutto}


def _pos(bon, zeile, gv, text, br):
    return {**Z, "BON_ID": str(bon), "POS_ZEILE": str(zeile), "ARTIKELTEXT": text, "GV_TYP": gv, "GV_NAME": gv,
            "INHAUS": "0", "P_STORNO": "0", "MENGE": "1,000", "FAKTOR": "1,000", "EINHEIT": "Stk", "STK_BR": br}


def _ust(bon, zeile, schluessel, brutto, netto, ust):
    werte = {**Z, "BON_ID": str(bon), "UST_SCHLUESSEL": str(schluessel)}
    if zeile is None:
        return {**werte, "BON_BRUTTO": brutto, "BON_NETTO": netto, "BON_UST": ust}
    return {**werte, "POS_ZEILE": str(zeile), "POS_BRUTTO": brutto, "POS_NETTO": netto, "POS_UST": ust}


def _zahlung(bon, typ, betrag):
    return {**Z, "BON_ID": str(bon), "ZAHLART_TYP": typ, "ZAHLART_NAME": typ, "ZAHLWAEH_CODE": "EUR",
            "ZAHLWAEH_BETRAG": betrag, "BASISWAEH_BETRAG": betrag}


def _tse(bon, nr):
    return {**Z, "BON_ID": str(bon), "TSE_ID": "1", "TSE_TANR": str(nr), "TSE_TA_START": "2026-12-23T09:00:00.000Z",
            "TSE_TA_ENDE": "2026-12-23T09:01:00.000Z", "TSE_TA_VORGANGSART": "Kassenbeleg-V1",
            "TSE_TA_SIGZ": str(nr), "TSE_TA_SIG": "c2lnbmF0dXI=", "TSE_TA_FEHLER": "", "TSE_VORGANGSDATEN": ""}


def zeilen() -> dict[str, list[dict]]:
    """Fachliche Zeilen je Datei; fehlende Spalten bleiben leer."""
    return {
        "cashpointclosing.csv": [{**Z, "Z_BUCHUNGSTAG": "2026-12-23", "TAXONOMIE_VERSION": "2.4", "Z_START_ID": "1",
                                  "Z_ENDE_ID": "5", "NAME": "Musterhof eG", "STRASSE": "Hauptstr. 1", "PLZ": "26789",
                                  "ORT": "Leer", "LAND": "DEU", "STNR": "2345678901234", "USTID": "",
                                  "Z_SE_ZAHLUNGEN": "52,60", "Z_SE_BARZAHLUNGEN": "52,60"}],
        "location.csv": [{**Z, "LOC_NAME": "Hofladen", "LOC_STRASSE": "Hauptstr. 1", "LOC_PLZ": "26789",
                          "LOC_ORT": "Leer", "LOC_LAND": "DEU"}],
        "cashregister.csv": [{**Z, "KASSE_BRAND": "VALEO", "KASSE_MODELL": "NeuroERP Kasse",
                              "KASSE_SERIENNR": "VALEO-KASSE-1", "KASSE_SW_BRAND": "VALEO",
                              "KASSE_SW_VERSION": "3.0", "KASSE_BASISWAEH_CODE": "EUR", "KEINE_UST_ZUORDNUNG": "0"}],
        "slaves.csv": [], "pa.csv": [], "subitems.csv": [], "itemamounts.csv": [], "allocation_groups.csv": [],
        "tse.csv": [{**Z, "TSE_ID": "1", "TSE_SERIAL": "abc123", "TSE_SIG_ALGO": "ecdsa-plain-SHA384",
                     "TSE_ZEITFORMAT": "utcTime", "TSE_PD_ENCODING": "UTF-8", "TSE_PUBLIC_KEY": "cHVi",
                     "TSE_ZERTIFIKAT_I": "Y2VydA==", "TSE_ZERTIFIKAT_II": ""}],
        "vat.csv": [{**Z, "UST_SCHLUESSEL": "1", "UST_SATZ": "19,00", "UST_BESCHR": "Regelsteuersatz"},
                    {**Z, "UST_SCHLUESSEL": "2", "UST_SATZ": "7,00", "UST_BESCHR": "Ermaessigter Steuersatz"},
                    {**Z, "UST_SCHLUESSEL": "5", "UST_SATZ": "0,00", "UST_BESCHR": "Nicht steuerbar"}],
        "businesscases.csv": [
            {**Z, "GV_TYP": "Umsatz", "GV_NAME": "Umsatz", "UST_SCHLUESSEL": "1", "Z_UMS_BRUTTO": "11,90000",
             "Z_UMS_NETTO": "10,00000", "Z_UST": "1,90000"},
            {**Z, "GV_TYP": "Umsatz", "GV_NAME": "Umsatz", "UST_SCHLUESSEL": "2", "Z_UMS_BRUTTO": "10,70000",
             "Z_UMS_NETTO": "10,00000", "Z_UST": "0,70000"},
            {**Z, "GV_TYP": "Privateinlage", "GV_NAME": "Einlage", "UST_SCHLUESSEL": "5", "Z_UMS_BRUTTO": "50,00000",
             "Z_UMS_NETTO": "50,00000", "Z_UST": "0,00000"},
            {**Z, "GV_TYP": "Privatentnahme", "GV_NAME": "Entnahme", "UST_SCHLUESSEL": "5",
             "Z_UMS_BRUTTO": "-20,00000", "Z_UMS_NETTO": "-20,00000", "Z_UST": "0,00000"}],
        "payment.csv": [{**Z, "ZAHLART_TYP": "Bar", "ZAHLART_NAME": "Bar", "Z_ZAHLART_BETRAG": "52,60"},
                        {**Z, "ZAHLART_TYP": "ECKarte", "ZAHLART_NAME": "Girocard", "Z_ZAHLART_BETRAG": "0,00"}],
        "cash_per_currency.csv": [{**Z, "ZAHLART_WAEH": "EUR", "ZAHLART_BETRAG_WAEH": "52,60"}],
        "transactions.csv": [
            _bon(1, "2026-12-23T09:00:00", "2026-12-23T09:01:00", "22,60"),
            _bon(2, "2026-12-23T10:00:00", "2026-12-23T10:01:00", "23,80"),
            _bon(3, "2026-12-23T10:05:00", "2026-12-23T10:05:30", "-23,80", storno="1"),
            _bon(4, "2026-12-23T08:00:00", "2026-12-23T08:00:10", "50,00"),
            _bon(5, "2026-12-23T17:50:00", "2026-12-23T17:50:10", "-20,00")],
        "datapayment.csv": [_zahlung(1, "Bar", "22,60"), _zahlung(2, "ECKarte", "23,80"),
                            _zahlung(3, "ECKarte", "-23,80"), _zahlung(4, "Bar", "50,00"),
                            _zahlung(5, "Bar", "-20,00")],
        "lines.csv": [_pos(1, 1, "Umsatz", "Kartoffeln 5 kg", "11,90000"), _pos(1, 2, "Umsatz", "Eier 10 St",
                                                                                "10,70000"),
                      _pos(2, 1, "Umsatz", "Gartenerde", "23,80000"), _pos(3, 1, "Umsatz", "Gartenerde",
                                                                            "-23,80000"),
                      _pos(4, 1, "Privateinlage", "Einlage", "50,00000"),
                      _pos(5, 1, "Privatentnahme", "Entnahme", "-20,00000")],
        "transactions_vat.csv": [_ust(1, None, 1, "11,90000", "10,00000", "1,90000"),
                                 _ust(1, None, 2, "10,70000", "10,00000", "0,70000"),
                                 _ust(2, None, 1, "23,80000", "20,00000", "3,80000"),
                                 _ust(3, None, 1, "-23,80000", "-20,00000", "-3,80000"),
                                 _ust(4, None, 5, "50,00000", "50,00000", "0,00000"),
                                 _ust(5, None, 5, "-20,00000", "-20,00000", "0,00000")],
        "lines_vat.csv": [_ust(1, 1, 1, "11,90000", "10,00000", "1,90000"),
                          _ust(1, 2, 2, "10,70000", "10,00000", "0,70000"),
                          _ust(2, 1, 1, "23,80000", "20,00000", "3,80000"),
                          _ust(3, 1, 1, "-23,80000", "-20,00000", "-3,80000"),
                          _ust(4, 1, 5, "50,00000", "50,00000", "0,00000"),
                          _ust(5, 1, 5, "-20,00000", "-20,00000", "0,00000")],
        "transactions_tse.csv": [_tse(bon, bon) for bon in range(1, 6)],
        "references.csv": [{**Z, "BON_ID": "3", "POS_ZEILE": "1", "REF_TYP": "Transaktion", "REF_NAME": "Storno",
                            "REF_DATUM": Z["Z_ERSTELLUNG"], "REF_Z_KASSE_ID": Z["Z_KASSE_ID"], "REF_Z_NR": "1",
                            "REF_BON_ID": "2"}],
    }


def als_dateien(daten: dict[str, list[dict]] | None = None, referenz: dict | None = None) -> dict[str, bytes]:
    """Schreibt die Zeilen im amtlichen Format: UTF-8, ``;``, ``"``, CRLF, Kopfzeile in amtlicher Reihenfolge."""
    ref = referenz or lade_referenz()
    daten = zeilen() if daten is None else daten
    dateien = {}
    for tabelle in ref["tabellen"]:
        if tabelle["datei"] not in daten:
            continue
        namen = [spalte["name"] for spalte in tabelle["spalten"]]
        puffer = io.StringIO(newline="")
        schreiber = csv.writer(puffer, delimiter=";", quotechar='"', lineterminator="\r\n")
        schreiber.writerow(namen)
        for zeile in daten[tabelle["datei"]]:
            schreiber.writerow([zeile.get(name, "") for name in namen])
        dateien[tabelle["datei"]] = puffer.getvalue().encode("utf-8")
    return dateien
