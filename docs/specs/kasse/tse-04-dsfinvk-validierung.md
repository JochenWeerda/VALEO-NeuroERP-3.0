# TSE-04 – DSFinV-K-Validierung

Stand 23.12.2026 · Bezug [ADR-FIN-CASH-001](../../adr/adr-fin-cash-001-kasse-steuerfachlich-20261222.md), PR #493,
Exposé des Nutzers vom 23.12.2026.

## Befund: kein amtliches Prüfwerkzeug

Das Exposé setzte ein amtliches Prüfwerkzeug voraus. Die Seite des BZSt zur DSFinV-K
(`bzst.de/…/digitaleschnittstellefinv_node.html`, gelesen 23.12.2026) bietet **keines** an: nur die
„Dateiensammlung des Bundesministeriums der Finanzen“ je Version. Die Sammlung 2.4 enthält die Beschreibung (PDF),
Rechtsgrundlagen, Beispiele (Excel) und als einzigen maschinenlesbaren Teil die **`index.xml`** mit der DTD
`gdpdu-01-09-2004.dtd`. Sie legt verbindlich die 20 Dateien, Spalten, Datentypen, Nachkommastellen, Längen und das
CSV-Format fest; mit ihr liest die Außenprüfung den Export ein.

TSE-04 prüft deshalb gegen diese amtliche Strukturbeschreibung und gegen die Regeln der Beschreibung, nicht gegen ein
Werkzeug. Ob die Finanzverwaltung ein Prüfprogramm bereitstellt, kann bei `IVD2@bmf.bund.de` erfragt werden (vom
Nutzer, nicht automatisiert).

## Version

| | |
|---|---|
| DSFinV-K | **2.4** (Stand Januar 2024, Beschreibung `20231215_DSFinV_K_2_4.pdf`) |
| Quelle | `https://www.bzst.de/SharedDocs/Downloads/DE/Aussenpruefung/dsfinv_k_v_2_4.zip` |
| SHA-256 Sammlung | `efd6816f95d86d773015c38e8a80fd0c9eca1bc2bba9968b900cfd9564e7b1a7` |
| SHA-256 `index.xml` | `d0b1fed31a50dc6370d7a54528034a1e0ac2f982f82e3c0a9250a15c64c85160` |
| SHA-256 DTD | `af3d4c5a19e991f2d8c53995bc708680bbd7ff9326fde539c55b7e2c63f848a2` |
| Referenz im Repo | `config/dsfinvk/v2_4/referenz.json` (erzeugt von `scripts/dsfinvk_referenz.py`) |

DSFinV-K 3.0 (Stand Oktober 2026) gilt laut BZSt für Aufzeichnungen nach dem 31.12.2028 und darf ab dem 31.12.2027
verwendet werden; 3.0.1 (Dezember 2026) ist redaktionell. Der Wechsel wird als eigene Referenz `v3_0` angelegt und
als Entscheidung protokolliert; eine neue Prüfsumme der 2.4-Sammlung bricht den Abgleich ab, statt still zu
aktualisieren.

## Ablauf

1. **Vorprüfung** `app/services/fiscalization/dsfinvk_vorpruefung.py`, Kommandozeile
   `python scripts/dsfinvk_pruefen.py EXPORT --bericht pruefung.json` (Exit 0 bestanden, 1 Fehler, 2 unlesbar).
   Meldungsklassen: Schema/Dateistruktur, Pflichtfeld, Wertebereich, Zeitbezug, Zahlungsart, Umsatzsteuer,
   Summe, Kassenabschluss, Referenz – je mit Datei, Zeile und Spalte. Die Ergebnisdatei ist normalisiert
   (gleicher Export → gleiche Datei).
2. **Regeln** aus der amtlichen `index.xml`: alle 20 Dateien, Kopfzeile in amtlicher Reihenfolge, UTF-8, `;`, `"`,
   CRLF, Dezimalkomma mit genau den amtlichen Nachkommastellen, Textlängen. Aus der Beschreibung: Verknüpfung jeder
   Zeile über `Z_KASSE_ID`/`Z_ERSTELLUNG`/`Z_NR`, Bon- und Positionsbezug, Steuerschlüssel in `vat.csv`, TSE in
   `tse.csv`, Brutto = Netto + USt, Bon-Brutto = Steuerzeilen = Positionen, Zahlungen = Bon-Brutto,
   `Z_SE_ZAHLUNGEN`/`Z_SE_BARZAHLUNGEN` = Zahlarten, `Z_START_ID`/`Z_ENDE_ID` im Abschluss, BON_TYP (Anhang B),
   GV_TYP (Anhang C), ZAHLART_TYP (Anhang D), Zeitstempel ISO 8601/RFC 3339, Steuernummer oder USt-IdNr.
3. **Workflow** `.github/workflows/dsfinvk-validierung.yml`: Referenzabgleich mit dem BZSt, Offline-Tests, echter
   Export nur mit Secret `DSFINVK_EXPORT_URL`; Bericht als Artefakt (90 Tage).

## Zweite Prüfstrecke `tools/dsfinvk_check` (Nutzerauftrag 23.12.2026)

Vorbild war die Bewertung von `tweecore/dsfinvk` (Go-Bibliothek, Apache 2.0, ohne CLI und ohne Releases): als
gepinntes, vom ERP getrenntes Prüfprogramm mit JSON-Ausgabe, auf Wunsch in Python oder Rust statt Go. Umgesetzt in
**Python**, weil hier keine Rust-Toolchain vorhanden ist und das Werkzeug lokal und in der CI gleich laufen muss. Es
übernimmt keinen Code aus `tweecore/dsfinvk`.

Unabhängigkeit vom ERP:

- nur Standardbibliothek, kein Import aus `app/`, eigene Regelumsetzung (Test `test_werkzeug_ist_unabhaengig_vom_erp`);
- liest die **amtliche** `index.xml` selbst (`--sammlung` BMF-ZIP oder `--index`), Prüfsumme im Werkzeug
  festgeschrieben, nicht die vom ERP abgeleitete Referenz;
- gleicht zusätzlich die `index.xml` **im Export** mit der amtlichen ab (das tut die ERP-Vorprüfung nicht).

```text
python tools/dsfinvk_check/dsfinvk_check.py validate EXPORT --sammlung dsfinv_k_v_2_4.zip
python tools/dsfinvk_check/dsfinvk_check.py read-index EXPORT
python tools/dsfinvk_check/dsfinvk_check.py list-files EXPORT
```

Ausgabe `{"tool", "valid", "version", "files", "errors": [{"code", "file", "line", "column", "message"}],
"warnings"}`; Exit 0 gültig, 1 ungültig, 2 Aufruf- oder Lesefehler. Werkzeugversion 1.0.0.

**Golden Fixtures** `tests/fixtures/dsfinvk/` (Generator `erzeuge.py`, `--check` gegen Drift): `gueltig`,
`fehlende_datei`, `falsche_kopfzeile`, `falsche_spaltenanzahl`, `unbekannte_zahlart`, `falscher_ust_bezug`,
`unaufgeloeste_tse`, `fehlerhafte_summe`, `fehlender_kassenabschluss`, `inkonsistente_index`. Jede mit
`erwartet.json` – von Hand festgelegt, nie aus einem Prüfprogramm abgeleitet. Beide Strecken müssen sie treffen
(`tests/test_dsfinvk_check.py`). Die Dateien sind byte-genau eingecheckt (`.gitattributes`: `-text`, CRLF und
amtliche Prüfsummen bleiben erhalten).

Ertrag des ersten Laufs: die Fixtures fanden drei Schwächen der ERP-Vorprüfung – Folgefehler bei kaputter
Kopfzeile, Folgefehler bei falscher Feldzahl und eine echte Lücke: fehlten die Positions-Steuerzeilen eines
Schlüssels ganz, wurde die Summe nicht verglichen. Behoben, je mit Regressionstest.

## Eigener Export (anbieterneutral, Entscheidung des Nutzers 23.12.2026)

„Da das Produkt TSE Anbieter Neutral vertrieben werden soll …“ – der DSFinV-K-Export ist Pflicht des
Kassensystems, nicht der TSE. VALEO erzeugt ihn deshalb selbst, mit jeder TSE; der Weg über ein DSFinV-K-Produkt eines
Anbieters bleibt nur als Option.

- `app/services/fiscalization/dsfinvk_export.py`: fachliches Modell (Abschluss, Bon, Position, Zahlung, Signatur,
  Bezug) → 20 Dateien im amtlichen Format, `index.xml` und DTD byte-genau aus `config/dsfinvk/v2_4/`. Bonwerte
  kommen aus den gespeicherten Belegen, nur die Abschlusssummen werden gebildet. **Jeder Export wird vor der
  Ausgabe geprüft; besteht er nicht, wird er nicht ausgeliefert.**
- `app/services/fiscalization/dsfinvk_quelle.py`: lädt abgeschlossene Kassentage. Leitfaden ist das TSE-Journal:
  Verkauf, Storno, Retoure (mit `references.csv`), Anfangsbestand, Geldtransit, Privatentnahme, Gutscheinverkauf
  (`MehrzweckgutscheinKauf`), eingelöster Gutschein (`MehrzweckgutscheinEinloesung`, nicht steuerbar), Abbruch
  (`AVBelegabbruch`), TSE-Ausfall mit `TSE_TA_FEHLER`. TSE-Angaben aus der gespeicherten Antwort jedes Anbieters.
- `GET /api/v1/pos/dsfinvk/export-datei?von=&bis=&kasse=`: ZIP; 422 mit den Meldungen statt fehlerhafter Datei,
  404 ohne abgeschlossenen Kassentag, höchstens ein Jahr.
- Nachweis: `tests/test_dsfinvk_export.py` (Modell, beide Prüfstrecken) und `tests/test_dsfinvk_export_db.py`
  (echter Kassentag auf dem Prüfstand: Einlage, Bar- und Kartenverkauf, Retoure, Abbruch, Privatentnahme → besteht
  beide Prüfstrecken; ohne Steuernummer/USt-IdNr. kein Export).

Grenzen: Steuersätze nur nach Anhang I (19, 7, 10,7, 5,5 %, nicht steuerbar); ein anderer Satz bricht den Export
ab, statt still zugeordnet zu werden.

TSE-Zertifikat in `tse.csv` (24.12.2026, anbieterneutral): `TSE_ZERTIFIKAT_I/II` kommen zuerst aus der gespeicherten
Transaktionsantwort (`certificate`/`tss_certificate`, falls der Anbieter es mitgibt), sonst von der eingerichteten TSE
über `FiscalProvider.tse_zertifikat(tss_id)` → `FiscalizationService.tse_zertifikate()` (Seriennummer → Zertifikat).
Der Standard liefert `None`; fiskaly liest die TSS (`certificate`, Base64-DER). Ein weiterer Anbieter überschreibt nur
diese Methode. Geschrieben wird Base64 ohne PEM-Kopf und Umbrüche; ein Zertifikat über 2000 Zeichen bricht den Export
ab statt still gekürzt zu werden. Ohne Antwort des Anbieters bleibt das Feld leer (ergänzend, kein Exportabbruch).
Nachweis: `tests/test_dsfinvk_tse_zertifikat.py`.

## Testdatensatz `TSE04-DS-01`

`tests/dsfinvk_testdaten.py`: ein Abschluss mit Barverkauf zu 19 % und 7 %, Kartenzahlung, Storno der Kartenzahlung
(mit `references.csv`), Privateinlage, Privatentnahme; Zahlungen 52,60 EUR, davon bar 52,60 EUR.

## Testmatrix

| ID | Fall | Test |
|---|---|---|
| TSE04-OFF-01 | gültiger Datensatz besteht | `test_off_01_…` |
| TSE04-OFF-02 | fehlende Pflichtspalte, lokalisiert | `test_off_02_…` |
| TSE04-OFF-03 | falsche Betragssumme | `test_off_03_…`, `test_off_03b_…` |
| TSE04-OFF-04 | unaufgelöste Referenz | `test_off_04_…` |
| TSE04-OFF-05 | falscher Abschlussbezug | `test_off_05_…` |
| TSE04-E2E-01/02 | echter TEST-Export lädt und besteht | `tests/test_dsfinvk_validation.py` (nur mit Export) |
| TSE04-E2E-03 | Rohprotokoll als Artefakt | Workflow, Artefakt `dsfinvk-pruefbericht` |
| TSE04-CI-01 | ohne Export kein falsches Grün | Test übersprungen mit Grund, Workflow-Hinweis „keine Abnahme“ |
| TSE04-CI-02 | Validatorfehler macht rot | `test_ci_02_…` (Exit 1) |
| TSE04-CI-03 | Wiederholung gleich | `test_ci_03_…`, `test_zip_variante_und_wiederholung_liefern_dasselbe` |
| TSE04-GF-* | Golden Fixtures, beide Prüfstrecken | `tests/test_dsfinvk_check.py` |

## Stand der Abnahme

| Kriterium | Stand |
|---|---|
| Version, Werkzeug, Prüfsumme dokumentiert | erledigt (kein Werkzeug vorhanden, Referenz `index.xml`) |
| Reproduzierbarer Testdatensatz | erledigt (`TSE04-DS-01`) |
| Offline-Vorprüfung und Regressionstests grün | erledigt |
| Echter Export erzeugt und geprüft | **erledigt mit eigenem Export** (23.12.2026): ein echter Kassentag auf dem Prüfstand besteht beide Prüfstrecken. Ein fiskaly-DSFINVK-Vertrag ist nach der Entscheidung „anbieterneutral“ nicht nötig. Offen: derselbe Lauf mit Daten aus dem Betrieb (Abnahme) |
| Prüfbericht mit Export-ID, Zeitraum, Version | nach dem ersten echten Lauf (Artefakt) |

Eine bestandene Vorprüfung ist eine technische Entwicklungsabnahme, keine steuerliche Freigabe, keine
KassenSichV-/GoBD-Abnahme und keine Produktionsfreigabe. TSE-Export (SIGN DE, TAR) und DSFinV-K-Export werden
getrennt geprüft und protokolliert.
