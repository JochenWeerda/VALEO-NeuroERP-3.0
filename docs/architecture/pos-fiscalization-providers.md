# POS-Fiskalisierung: fiskaly und Swissbit

Stand: 2026-12-22 (fiskaly SIGN DE v2 als Referenzprovider, ADR-FIN-CASH-001)

## Entscheidung

VALEO besitzt POS, Warenkorb, Zahlung, Beleg, Bestand und Fibu selbst. Externe
Provider liefern die technische Sicherheitseinrichtung und optionale
Compliance-Dienste.

Unterstuetzte Signaturprovider:

- `fiskaly`: SIGN DE API v2 (Referenzprovider, Freigabe 22.12.2026) und DSFINVK DE als getrennte API.
- `swissbit_cloud`: Swissbit Cloud TSE 2 per REST-Vertrag.
- `swissbit_gateway`: Swissbit Hardware-TSE 1/1.1/2 ueber einen lokalen,
  vom offiziellen Swissbit SDK gespeisten Gateway.
- `simulation`: Mock-TSE fuer lokale und CI-Tests ohne Kosten (Umgebung `MOCK`), in Produktion gesperrt.

Die Schnittstelle ist herstellerunabhaengig (`FiscalProvider` in `app/services/fiscalization/providers.py`):
Beginn, Ende und Abbruch einer Transaktion, Kassenabschluss und Export. Jeder Provider nennt seine
Umgebung `MOCK`, `TEST` oder `LIVE`.

## Umgebungen TEST und LIVE

fiskaly trennt TEST und LIVE nicht an der Adresse (`https://kassensichv-middleware.fiskaly.com/api/v2`), sondern
am Zugang: Schluessel entstehen in der TEST- oder LIVE-Umgebung des fiskaly HUB, Antworten tragen `_env`, das Token
`access_token_claims.env`. VALEO verlangt die erwartete Umgebung ausdruecklich:

| Einstellung | Wirkung |
|---|---|
| `FISKALY_ENV` fehlt | kein Aufruf; Bereitschaft meldet „FISKALY_ENV fehlt“ |
| `FISKALY_ENV=TEST` | nur ausserhalb der Produktion; jeder Beleg ist ein Testbeleg, kein Kassentag wird gebucht |
| `FISKALY_ENV=LIVE` | nur mit `APP_ENV=production` |
| Antwort aus anderer Umgebung | Abbruch (`FiscalKonfigurationsfehler`), kein Weiterverkauf |

Unabhaengig vom Provider laesst `FiscalizationService.provider()` in Produktion nur `LIVE` zu, auch wenn der Mandant
`simulation_allowed` setzt. Swissbit gilt ohne `SWISSBIT_ENV=LIVE` als Test.

## Zugangsdaten

Nur aus Umgebungsvariablen (`FISKALY_API_KEY`, `FISKALY_API_SECRET`), in der CI aus den GitHub Secrets gleichen
Namens. Nie im Repository, in der Datenbank, in Mandanteneinstellungen oder im Browser. Admin-PIN und Admin-PUK einer
TSS gibt `scripts/fiskaly_sandbox_einrichten.py` einmal aus; sie gehoeren in den Passwortspeicher.

## Kosten

Die Sandbox ist kostenlos. Eine LIVE-TSS ist kostenpflichtig: `tss_einrichten` legt sie nur mit
`FISKALY_LIVE_TSS_FREIGABE=ja` an. Kein Vertrag und keine kostenpflichtige Ressource ohne Freigabe des Nutzers.

## Testbelege

Belege aus `MOCK` und `TEST` tragen auf Bon und Z-Bon den Vermerk `TESTBELEG`, in der Maske einen Warnhinweis
(Sandbox: „Signiert von der Sandbox-TSE des Anbieters“). Ein Tag mit Test-TSE wird nie gebucht und vererbt keinen
Kassenbestand an den Echtbetrieb.

## Zertifikat und Export

- `GET /api/v1/pos/fiscalization/zertifikat`: Gueltigkeit aus dem Zertifikat der TSS (`notAfter`; SIGN DE v2 hat
  kein eigenes Ablauffeld). Status `GUELTIG`, `LAEUFT_AB` (Warnfrist, Vorgabe 30 Tage), `ABGELAUFEN`, `UNBEKANNT`.
- TSE-Export: `POST /exports` stoesst an (`PUT /tss/{id}/export/{export_id}`, Zeitraum in Unix-Sekunden),
  `POST /exports/{export_id}/pruefung` fragt den Stand ab und prueft die fertige TAR-Datei auf `info.csv`,
  Protokolle (`.log`) und Zertifikate nach BSI TR-03153. Die Strukturpruefung ersetzt kein amtliches Werkzeug.
- DSFinV-K: eigenes fiskaly-Produkt (DSFINVK DE). Ein amtliches Pruefwerkzeug gibt es nicht; die Vorpruefung
  (`dsfinvk_vorpruefung.py`, `scripts/dsfinvk_pruefen.py`) prueft gegen die amtliche `index.xml` der DSFinV-K 2.4
  (TSE-04, [Spezifikation](../specs/kasse/tse-04-dsfinvk-validierung.md)). Offen: echter Export aus TEST.

## Kassenmeldung (Paragraf 146a Abs. 4 AO)

`GET /api/v1/pos/fiscalization/kassenmeldung` stellt den Datensatz fuer die Mitteilung ueber ELSTER zusammen:
Unternehmen und Steuernummer, Betriebsstaette, TSE (Art, BSI-Zertifizierungs-ID, Seriennummer) und Kassensystem
(Software, Hersteller, Modell, Seriennummer, Anschaffung, Ausserbetriebnahme). Was nur der Mandant kennt, steht in
`settings.meldung` der Konfiguration (`hersteller`, `modell`, `seriennummer`, `softwareversion`,
`tse_bsi_zertifizierungs_id`, `tse_seriennummer`, `betriebsstaette`, `anschaffung`, `ausserbetriebnahme`,
`gemeldet_am`); Seriennummer und BSI-ID der TSE ergaenzt fiskaly. Frist: ein Monat nach Anschaffung oder
Ausserbetriebnahme; die Ausserbetriebnahme ist eine eigene Meldung. Status `nicht_meldepflichtig` (Mock, Sandbox),
`unvollstaendig`, `zu_melden`, `ueberfaellig`, `gemeldet`. VALEO uebermittelt nicht selbst.

## Fehlerbehandlung und Wiederanlauf (GoBD)

| Lage | Verhalten | Nachweis |
|---|---|---|
| TSE oder Netz antwortet nicht (`FiscalProviderError`) | Verkauf und Ruecknahme laufen weiter; der Vorgang wird ohne Signatur als `AUSFALL` festgehalten, der Bon traegt „TSE ausgefallen“ | Zeile in `domain_docflow.pos_fiscal_transactions` mit Grund |
| Beginn eines Ausfalls | ein Ausfallzeitraum je Kasse beginnt mit dem ersten Fehler und zaehlt seine Vorgaenge | `domain_pos.pos_tse_ausfaelle` |
| Wiederanlauf | die naechste gelungene Signatur beendet den Ausfallzeitraum; ein im Ausfall begonnener Vorgang bleibt ohne Signatur (sonst falsche Beginnzeit) | Ende im Ausfallzeitraum |
| Wiederholung nach Netzfehler | gleiche `tx_revision` mit gleichem Inhalt ist bei fiskaly idempotent; VALEO liefert einen gespeicherten Vorgang ohne neuen Aufruf | `transaction_id` je Vorgang |
| Zertifikat abgelaufen (`E_CERTIFICATE_EXPIRED`) | wie Ausfall; die Zertifikatspruefung warnt vorher | Fehlercode am Vorgang |
| fehlende oder falsche Einrichtung (`FiscalKonfigurationsfehler`: Zugang, Umgebung, Freigabe, Produktion ohne LIVE) | **kein** Ausfall: der Vorgang wird abgewiesen (HTTP 503) | Meldung an der Kasse |
| Bargeldbewegungen (Einlage, Entnahme) | warten auf ihre Signatur; kein Ausfallbetrieb | – |
| Tagesabschluss | nennt die Vorgaenge ohne TSE; gebucht wird erst nach angenommenem Kassenabschluss | Z-Bon |

Grundlage: AEAO zu Paragraf 146a AO, Abschnitt 1.14 (Fassung 26.10.2026, Vorgabe des Nutzers). Festgehaltene
Vorgaenge werden nicht geaendert oder geloescht.

## Sandbox-Abnahme

`tests/test_fiskaly_sandbox.py` richtet je Lauf eine TSS ein (CREATED, UNINITIALIZED, Admin-PIN, INITIALIZED,
Client), signiert Verkauf und Abbruch, prueft Zertifikat und TSE-Export und setzt die TSS auf DISABLED (TEST erlaubt
hoechstens fuenf aktive TSS). Workflow `fiskaly-sandbox` (woechentlich, manuell, bei Aenderungen an der
Fiskalisierung); ohne Secrets entfaellt der Lauf mit Hinweis. Ohne Netz laufen die Vertragstests
`tests/test_fiskaly_sign_de_v2.py` in jeder Pipeline. Eine bestandene Sandbox-Abnahme ist die technische
Entwicklungsabnahme, **nicht** die steuerrechtliche Produktionsfreigabe.

Die Swissbit-Detailvertraege und SDK-Pakete sind partner-/loginpflichtig.
Darum bleibt Livebetrieb blockiert, solange
`SWISSBIT_API_CONTRACT_VERSION` und Credentials fehlen.

## Sicherheitsgrenze

Provider-Secrets liegen ausschliesslich im Backend. Der Browser spricht nur:

- `GET/PUT /api/v1/pos/fiscalization/config`
- `GET /api/v1/pos/fiscalization/readiness`
- `POST /api/v1/pos/fiscalization/transactions/start`
- `POST /api/v1/pos/fiscalization/transactions/finish`
- `GET /api/v1/pos/fiscalization/daily-summary`
- `POST /api/v1/pos/fiscalization/cash-point-closings`
- `POST /api/v1/pos/fiscalization/exports`

`VITE_FISKALY_API_KEY` und `VITE_FISKALY_API_SECRET` sind nicht zulaessig.
Tenantbezogene `settings` weisen Schluessel wie `secret`, `token`, `password`,
`credential` oder `api_key` ab. Die Admin-Seite unter
`/admin-suite/pos-fiscalization` verwaltet nur Providerwahl, Kassen-/TSS-ID,
Client-ID, Terminal-ID und die explizite Simulationsfreigabe.

## Fachliche Trennung

- TSE-Export: signierte technische Transaktionsdaten des TSE-Providers.
- DSFinV-K-Export: strukturierte Kassendaten und Cash Point Closings nach
  amtlicher DSFinV-K 2.4.

Swissbit wird als TSE-Provider angeboten. Da oeffentlich kein belastbarer
Swissbit-DSFinV-K-API-Vertrag dokumentiert ist, wird DSFinV-K bei Swissbit-TSE
separat ueber fiskaly DSFINVK DE angebunden. Die Providerwahl ist deshalb in
`provider` und `dsfinvk_provider` getrennt.

## Tagesabschluss

Vor einer Fibu-Buchung gelten folgende Gates:

1. Provider und Kasse sind tenantbezogen konfiguriert.
2. Es gibt keine unvollstaendige Fiskaltransaktion.
3. Der Cash Point Closing wurde vom DSFinV-K-Provider angenommen.
4. Ein simulierter Closing darf nicht produktiv gebucht werden.
5. Erst danach werden Abschluss und Fibu-Eintraege persistiert.

Die POS-Fibu-Uebergabe verwendet eine zentrale, ausgeglichene Buchungsmatrix:

| Vorgang | Soll | Haben | Umsatzwirkung |
|---|---|---|---|
| Barverkauf | 1000 Kasse | 8400 POS-Umsatz | ja |
| EC-/Kartenzahlung | 1361 Verrechnungskonto Kartenzahlungen (SKR04 1461, ADR-FIN-CASH-001 FIBU-03) | 8400 POS-Umsatz | ja |
| B2B-Verkauf | 1400 Forderungen | 8400 POS-Umsatz | ja |
| Gutscheinannahme | 1600 Gutscheinverbindlichkeit | 8400 POS-Umsatz | ja |
| Gutscheinausgabe gegen Bar | 1000 Kasse | 1600 Gutscheinverbindlichkeit | nein |
| Barentnahme | 1800 Privatentnahme/Barauszahlung | 1000 Kasse | nein |

Gutscheinausgaben duerfen nicht vor Einloesung als Umsatz erfasst werden. Jede
generierte Abschlussbuchung wird vor Persistenz auf Soll-Haben-Gleichheit
geprueft.

## Virtueller Belegdruck

Der interne PDF-Druckvertrag erzeugt fuer automatisierte Pruefer-Simulationen:

- einen Kassenbon mit Beleg- und Transaktionsnummer, Zeitstempeln,
  Signaturzaehler, Signatur, QR-Daten, Zahlungsarten und TSE-Zertifikatsdaten;
- einen Tagesabschlussbeleg mit Zahlungsarten, Barentnahmen,
  Gutscheinausgaben/-annahmen, FiBu-Belegnummer und allen Buchungszeilen.

Das verwendete Mock-Zertifikat ist im Beleg deutlich als
`MOCK - NICHT PRODUKTIV` gekennzeichnet. Diese Evidenz prueft Layout,
Vollstaendigkeit und Datenfluss. Sie ersetzt keine echte TSE-Signatur, keine
fiskaly-/Swissbit-Sandboxabnahme und keinen Test auf dem physischen
Produktionsdrucker.

## Optionale fiskaly-Produkte

`SUBMIT DE`, `RECEIPT` und `SAFE` besitzen getrennte Readiness-Eintraege.
Die Vertragsversion wird serverseitig ueber
`FISKALY_SUBMIT_DE_CONTRACT_VERSION`, `FISKALY_RECEIPT_CONTRACT_VERSION` und
`FISKALY_SAFE_CONTRACT_VERSION` nachgewiesen.

- SUBMIT DE: Mitteilungsverfahren fuer elektronische Aufzeichnungssysteme.
- RECEIPT: digitaler Beleg- und Auslieferungsvertrag.
- SAFE: revisionsorientierte Datei-/Exportablage mit eigener API.

Ein gesetzter Vertrag macht das Produkt sichtbar freigegeben, aktiviert aber
noch keinen geratenen Live-Call. Live-Ausfuehrung folgt erst aus dem
lizenzierten OpenAPI-Vertrag im fiskaly Workspace, Produktabnahme, DPA/AVV und
Credentials.

Offizielle Referenzen:

- https://developer.fiskaly.com/api/sign-de/submission/v1
- https://developer.fiskaly.com/api/receipt/v1
- https://developer.fiskaly.com/api/safe/v1
- https://www.swissbit.com/en/products/security-products/cloud-tse/
- https://www.swissbit.com/en/products/security-products/tse/

## Externe Abnahme

- fiskaly Sandbox- und Live-Credentials
- Swissbit Partnerpaket/API- oder SDK-Vertrag
- echter DSFinV-K-Export aus TEST gegen die amtliche Strukturreferenz (TSE-04)
- KassenSichV-/GoBD-Fachabnahme
- reale Drucker-, Offline- und Ausfallszenarien
