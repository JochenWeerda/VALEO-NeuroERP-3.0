# Abnahmeblatt Artikelstamm, Varianten und Katalogquellen

Erzeugt mit `python scripts/domaenen_abnahme.py` aus [`stammdaten-artikel.yaml`](stammdaten-artikel.yaml); nicht von Hand bearbeiten.

- Reifematrix: —; L3-Referenz: `l3-stammdaten-referenz`
- Prozesse: 11 — abgenommen 0, teilweise 7, fehlt 4; hoechste offene Luecke: P1
- Erhoben: 2026-12-15 von Claude

## Prozessliste (L3-Referenz)

| ID | Prozess | L3 | VALEO-Maske | Rolle | Nachweis | Status |
|---|---|---|---|---|---|---|
| ST-01 | Warengruppenhierarchie und Branchenprofil, Artikel genau einer Warengruppe | Stammdaten > Artikel > Warengruppen | `einkauf/warengruppen` (studio_versioniert) | Stammdatenpflege (Schreiben); Mandant aus dem Token | `tests/test_warengruppe_fremdschluessel.py`<br>`tests/test_branchenprofil_warengruppen.py` | teilweise |
| ST-02 | Funktionale Gruppen, Kontenfindungsgruppe kontiert | Stammdaten > Artikel > Artikelgruppen | `einkauf/funktionale-gruppen` (studio_versioniert) | Stammdatenpflege (Schreiben) | `tests/test_funktionale_gruppen.py` | teilweise |
| ST-03 | Artikelvorlage mit typisiertem Merkmalsprofil und Vererbungsregeln | Artikelstamm (ARS) mit Bestandteilen | — | Stammdatenpflege (Schreiben) | — | fehlt |
| ST-04 | Variante anlegen ohne Vollkombination, Hauptartikel ohne Varianten bebuchbar | Artikel (AR) aus Artikelstamm | `artikel` (studio_versioniert)<br>`artikel/:id` (studio_versioniert)<br>`artikel/neu` (studio_versioniert) | Stammdatenpflege (Schreiben) | — | fehlt |
| ST-05 | Kennungen - mehrere GTIN je Artikel und Verpackung, Hersteller-, BVL- und STV-Nummern | Artikel > EAN, Lieferanten-Artikel | `artikel/lieferanten-artikel` (studio_versioniert) | Stammdatenpflege (Schreiben) | — | fehlt |
| ST-06 | Einheiten je Zweck, Gebinde, Umrechnung mit Gueltigkeit, vergleichbarer Preisbezug | Mengeneinheiten, Mengeneinheitsgruppe am Artikel | `artikel/gebinde` (studio_versioniert)<br>`artikel/umrechnungen` (studio_versioniert) | Stammdatenpflege (Schreiben) | `tests/test_mengeneinheiten_aeins.py`<br>`tests/test_mengeneinheitengruppe_artikel.py`<br>`tests/test_gebinde_stamm_beleg.py`<br>`tests/test_preisbezug.py`<br>`tests/test_saatgut_eh_e2e.py` | teilweise |
| ST-07 | Datenquellen- und Lizenzregister, protokollierte Importlaeufe | — | `einkauf/katalogquellen` (studio_versioniert)<br>`einkauf/katalog-importlaeufe` (studio_versioniert)<br>`einkauf/katalog-eintraege` (studio_versioniert) | Administration (Freischaltung je Mandant) | `tests/test_katalog_register.py` | teilweise |
| ST-08 | Pflanzenschutz aus der BVL-PSM-API mit Fristen und Verkaufswirkung | Stammdaten > Artikel > Pflanzenschutz | `agrar/psm/stamm` (studio_versioniert)<br>`agrar/psm/stamm/:id` (studio_versioniert) | Stammdatenpflege; Verkauf (Hinweis/Sperre im Beleg) | `tests/test_psm_list_screen_binding.py`<br>`tests/test_katalog_register.py` | teilweise |
| ST-09 | Sorte als Referenz, STV-Vertragssortenliste, Lizenz- und Nachbaugebuehren je Wirtschaftsjahr | Stammdaten > Weitere > Ernte (Sorten) | `agrar/saatgut/sortenregister` (studio_versioniert)<br>`agrar/saatgut/royalties` (studio_versioniert) | Stammdatenpflege (Schreiben) | `tests/test_studio_sorte_detail.py` | teilweise |
| ST-10 | Lieferantenkatalog- und Preislistenimport mit Assistent (Dubletten, Feldzuordnung, Vorschau, Uebernahme) | Artikelimport | — | Stammdatenpflege; Einkauf (Preise) | — | fehlt |
| ST-11 | Saatgutvorgaenge - Vermehrung, Aufbereitung, Anerkennung, Aufzeichnung SaatAufzV, Lizenzabrechnung, Auskunft | Stammdaten > Weitere > Ernte | `agrar/sorten-vermehrung` (studio_versioniert)<br>`compliance/saatgut-nachbau` (studio_versioniert) | Saatgut/Agrar | — | teilweise |

## Befunde je Prozess

- **ST-01 Warengruppenhierarchie und Branchenprofil, Artikel genau einer Warengruppe:** Dreistufige Hierarchie mit Fremdschluessel am Artikel und versioniertem Branchenprofil vorhanden. Maskenabnahme der Hierarchiepflege im Browser steht aus.
- **ST-02 Funktionale Gruppen, Kontenfindungsgruppe kontiert:** Gruppenart Kontenfindung umgesetzt (#381); Rabatt-, Statistik-, Kalkulations-, Qualitaets- und Dispositionsgruppen fehlen.
- **ST-06 Einheiten je Zweck, Gebinde, Umrechnung mit Gueltigkeit, vergleichbarer Preisbezug:** Bestand-, EK-, VK- und Preiseinheit in der Gruppe, Gebindefaktoren je Artikel, EH fuer Saatgut, Preisbezug in Beleg und Margenkontrolle vorhanden.
- **ST-07 Datenquellen- und Lizenzregister, protokollierte Importlaeufe:** Register mit Rechtelage je Quelle (Stand 15.12.2026), Freischaltung nur durch die Plattformverwaltung und nur bei geklaerten Rechten (Dienst und Trigger), Importlaeufe mit SHA-256 und Zaehlern, Katalogeintraege als Referenzdaten (PR #386).
- **ST-08 Pflanzenschutz aus der BVL-PSM-API mit Fristen und Verkaufswirkung:** BVL-Provider legt Mittel mit Kennnummer und Zulassungsende im Katalog ab (protokollierter Lauf, PR #386); die Zulassungsliste liest noch den lokalen Parallelstamm agrar_psm.
- **ST-09 Sorte als Referenz, STV-Vertragssortenliste, Lizenz- und Nachbaugebuehren je Wirtschaftsjahr:** Sortenregister je Mandant vorhanden, ohne externe Kennungen und ohne historisierte Gebuehren.
- **ST-11 Saatgutvorgaenge - Vermehrung, Aufbereitung, Anerkennung, Aufzeichnung SaatAufzV, Lizenzabrechnung, Auskunft:** Vermehrungsvertraege, Partien und Nachbau als Einzelmasken vorhanden, nicht zu einer Kette verbunden.

## Luecken

| Prio | Prozess | Luecke | Eintrag |
|---|---|---|---|
| P1 | ST-03 | Merkmaldefinitionen, Vorlagen je Warengruppe, Regeln fest/vorbelegt/je Variante (ADR A2) | — |
| P1 | ST-04 | Variante aus Vorlage mit eindeutiger Identitaetskombination; Vorlagenaenderung nur mit Vorschau (ADR A2) | — |
| P1 | ST-04 | Belegposition referenziert die Artikel-ID und haelt die Identitaetsmerkmale im Abbild (ADR A2) | — |
| P1 | ST-05 | artikel_kennungen, Uebernahme ean_code/alt_ean_code, Suche ueber alle Kennungen (ADR A1) | — |
| P1 | ST-08 | Aufbrauch-/Abverkaufsfrist, Widerruf; Hinweis und Sperre im Verkauf (ADR K2, braucht die BVL-Kennnummer am Artikel aus A1) | — |
| P1 | ST-09 | STV-Zahlencode, BSA-/EU-Kennung, Schutzinhaber; Gebuehren je Wirtschaftsjahr; Lizenz ohne Doppelzaehlung in der Kalkulation (ADR K3) | — |
| P1 | ST-10 | CSV, Excel, XML, JSON, BMEcat, DATANORM; Feldherkunft schuetzt gepflegte kaufmaennische Daten (ADR K4) | — |
| P2 | ST-01 | Browserabnahme Warengruppenpflege und Zuordnung im Artikel | — |
| P2 | ST-02 | Weitere Gruppenarten (Rabatt an preis_rabattgruppen, Statistik, Kalkulation, Qualitaet, Disposition) | — |
| P2 | ST-06 | Abrechnungs-, Verpackungs- und Transporteinheit; Umrechnung mit gueltig_ab/gueltig_bis im Belegabbild (ADR A3) | — |
| P2 | ST-07 | Sichtabnahme der drei Listenmasken (Freischalten, Importieren, Protokoll) | — |
| P2 | ST-07 | Rechteklaerung STV, Bundessortenamt, LWK (Anfrage durch den Betreiber); EU-Sortenportal Drittrechte | — |
| P2 | ST-10 | KI-Extraktion aus Datenblaettern und Preislisten als Vorschlag (ADR K5) | — |
| P2 | ST-11 | Ein-/Ausgangsaufzeichnung mit Sortenbezeichnung, Lohnaufbereitung, Lizenzabrechnung je Sorte, Auskunft nach SortSchG (ADR S1) | — |

## Maskenabnahme (maschinell)

Bereiche im Inventar: artikel, stammdaten. Routen: 17 — studio_versioniert 17.

Generische Platzhaltermasken (nur Kennung/Name/Status/Datum, nur Export): 0.


Aktionen der Domaenenmasken: 0, davon serverwirksam 0; ohne CLI 0; nicht verfuegbar 0; nicht deklariert 0.

## Demo- und Festwerte (Stichwortsuche in den Seitenquellen)

Keine Treffer.

## Rollen

Schreibwege ohne erkennbare Rollenpruefung systemweit: 0 (`python scripts/check_write_routes_roles.py --check`). Die Rolle je Prozess steht in der Prozessliste; sie ist am Endpunkt gelesen, nicht nur an der Navigation.
