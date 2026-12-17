# Abnahmeblatt Artikelstamm, Varianten und Katalogquellen

Erzeugt mit `python scripts/domaenen_abnahme.py` aus [`stammdaten-artikel.yaml`](stammdaten-artikel.yaml); nicht von Hand bearbeiten.

- Reifematrix: —; L3-Referenz: `l3-stammdaten-referenz`
- Prozesse: 12 — abgenommen 0, teilweise 12, fehlt 0; hoechste offene Luecke: P1
- Erhoben: 2026-12-15 von Claude

## Prozessliste (L3-Referenz)

| ID | Prozess | L3 | VALEO-Maske | Rolle | Nachweis | Status |
|---|---|---|---|---|---|---|
| ST-01 | Warengruppenhierarchie und Branchenprofil, Artikel genau einer Warengruppe | Stammdaten > Artikel > Warengruppen | `einkauf/warengruppen` (studio_versioniert) | Stammdatenpflege (Schreiben); Mandant aus dem Token | `tests/test_warengruppe_fremdschluessel.py`<br>`tests/test_branchenprofil_warengruppen.py` | teilweise |
| ST-02 | Funktionale Gruppen, Kontenfindungsgruppe kontiert | Stammdaten > Artikel > Artikelgruppen | `einkauf/funktionale-gruppen` (studio_versioniert) | Stammdatenpflege (Schreiben) | `tests/test_funktionale_gruppen.py` | teilweise |
| ST-03 | Artikelvorlage mit typisiertem Merkmalsprofil und Vererbungsregeln | Artikelstamm (ARS) mit Bestandteilen | `lager/merkmale` (studio_versioniert)<br>`lager/artikelvorlagen` (studio_versioniert)<br>`lager/artikelvorlagen-vorschau` (studio_versioniert) | Stammdatenpflege (Schreiben) | `tests/test_artikel_vorlagen.py` | teilweise |
| ST-04 | Variante anlegen ohne Vollkombination, Hauptartikel ohne Varianten bebuchbar | Artikel (AR) aus Artikelstamm | `artikel` (studio_versioniert)<br>`artikel/:id` (studio_versioniert)<br>`artikel/neu` (studio_versioniert)<br>`lager/artikelvorlagen` (studio_versioniert) | Stammdatenpflege (Schreiben) | `tests/test_artikel_vorlagen.py`<br>`tests/test_beleg_artikel_id.py` | teilweise |
| ST-05 | Kennungen - mehrere GTIN je Artikel und Verpackung, Hersteller-, BVL- und STV-Nummern | Artikel > EAN, Lieferanten-Artikel | `artikel/lieferanten-artikel` (studio_versioniert)<br>`artikel/:id` (studio_versioniert) | Stammdatenpflege (Schreiben) | `tests/test_artikel_kennungen.py`<br>`tests/test_api_gap_lager_pricing_scan.py` | teilweise |
| ST-06 | Einheiten je Zweck, Gebinde, Umrechnung mit Gueltigkeit, vergleichbarer Preisbezug | Mengeneinheiten, Mengeneinheitsgruppe am Artikel | `artikel/gebinde` (studio_versioniert)<br>`artikel/umrechnungen` (studio_versioniert) | Stammdatenpflege (Schreiben) | `tests/test_mengeneinheiten_aeins.py`<br>`tests/test_mengeneinheitengruppe_artikel.py`<br>`tests/test_gebinde_stamm_beleg.py`<br>`tests/test_preisbezug.py`<br>`tests/test_saatgut_eh_e2e.py`<br>`tests/test_artikel_einheiten_rollen.py`<br>`tests/test_chargen_in_lots.py` | teilweise |
| ST-07 | Datenquellen- und Rechteklaerungs-Register, Katalogdateien, protokollierte Importlaeufe | — | `einkauf/katalogquellen` (studio_versioniert)<br>`einkauf/katalog-rechteanfragen` (studio_versioniert)<br>`einkauf/katalog-dateiquellen` (studio_versioniert)<br>`einkauf/katalog-importlaeufe` (studio_versioniert)<br>`einkauf/katalog-eintraege` (studio_versioniert)<br>`einkauf/katalog-abgleich` (studio_versioniert)<br>`einkauf/katalog-aenderungsvorschlaege` (studio_versioniert)<br>`einkauf/katalog-lieferantenpreise` (studio_versioniert) | Administration (Rechtelage, Freischaltung je Mandant); Stammdatenpflege (Katalogdateien, Import) | `tests/test_katalog_register.py`<br>`tests/test_katalog_rechteklaerung.py`<br>`tests/test_katalog_dateiquellen.py`<br>`tests/test_katalog_abgleich.py`<br>`tests/test_katalog_lieferantenpreise.py`<br>`tests/test_katalog_bsa_upov.py`<br>`tests/test_sorte_referenz.py`<br>`tests/test_sorteneigenschaften.py` | teilweise |
| ST-08 | Pflanzenschutz aus der BVL-PSM-API mit Fristen und Verkaufswirkung | Stammdaten > Artikel > Pflanzenschutz | `agrar/psm/stamm` (studio_versioniert)<br>`agrar/psm/stamm/:id` (studio_versioniert)<br>`einkauf/psm-fristen` (studio_versioniert)<br>`einkauf/psm-faellig` (studio_versioniert) | Stammdatenpflege; Verkauf (Hinweis/Sperre im Beleg) | `tests/test_psm_list_screen_binding.py`<br>`tests/test_katalog_register.py`<br>`tests/test_psm_fristen.py`<br>`tests/test_psm_stamm.py` | teilweise |
| ST-09 | Sorte als Referenz, STV-Vertragssortenliste, Lizenz- und Nachbaugebuehren je Wirtschaftsjahr | Stammdaten > Weitere > Ernte (Sorten) | `agrar/saatgut/sortenregister` (studio_versioniert)<br>`agrar/saatgut/royalties` (studio_versioniert) | Stammdatenpflege (Schreiben) | `tests/test_studio_sorte_detail.py` | teilweise |
| ST-10 | Lieferantenkatalog- und Preislistenimport mit Assistent (Dubletten, Feldzuordnung, Vorschau, Uebernahme) | Artikelimport | — | Stammdatenpflege; Einkauf (Preise) | — | teilweise |
| ST-11 | Saatgutvorgaenge - Vermehrung, Aufbereitung, Anerkennung, Aufzeichnung SaatAufzV, Lizenzabrechnung, Auskunft | Stammdaten > Weitere > Ernte | `agrar/sorten-vermehrung` (studio_versioniert)<br>`compliance/saatgut-nachbau` (studio_versioniert) | Saatgut/Agrar | — | teilweise |
| ST-12 | Pflichtdokumente je Artikel (SDB, Gebrauchsanleitung, Kennzeichnung) und Beilage zu Belegen | Artikel > Dokumente | `artikel/:id` (studio_versioniert) | Stammdatenpflege (Schreiben); Verkauf (Versand) | `tests/test_artikel_pflichtdokumente.py`<br>`tests/test_beleg_liste.py` | teilweise |

## Befunde je Prozess

- **ST-01 Warengruppenhierarchie und Branchenprofil, Artikel genau einer Warengruppe:** Dreistufige Hierarchie mit Fremdschluessel am Artikel und versioniertem Branchenprofil vorhanden. Maskenabnahme der Hierarchiepflege im Browser steht aus.
- **ST-02 Funktionale Gruppen, Kontenfindungsgruppe kontiert:** Gruppenart Kontenfindung umgesetzt (#381); Rabatt-, Statistik-, Kalkulations-, Qualitaets- und Dispositionsgruppen fehlen.
- **ST-03 Artikelvorlage mit typisiertem Merkmalsprofil und Vererbungsregeln:** Typisierte Merkmale mit Merkmalsart; Vorlage je Warengruppe mit Regel fest/vorbelegt/je Variante und Feldvorbelegungen; Vorlagenaenderung wirkt erst nach bestaetigter Vorschau; Aenderungsprotokoll nur anfuegen (A2a).
- **ST-04 Variante anlegen ohne Vollkombination, Hauptartikel ohne Varianten bebuchbar:** Variante = Handelsartikel mit vorlage_id; Identitaetskombination je Vorlage eindeutig, Varianten nur einzeln; Hauptartikel ohne Vorlage unveraendert bebuchbar; Artikelmaske mit Registern Merkmale und Aenderungen (A2a). Belegposition traegt article_id und Merkmal-Abbild, nach Buchung festgeschrieben (A2b).
- **ST-05 Kennungen - mehrere GTIN je Artikel und Verpackung, Hersteller-, BVL- und STV-Nummern:** artikel_kennungen mit GTIN-Pruefziffer in Dienst und Datenbank, GTIN je Verpackung, Haupt-GTIN, Beenden statt Loeschen; ean_code/alt_ean_code/barcode uebernommen und entfernt; Scanner, Artikelsuche, Portal-Shop suchen ueber alle aktiven Kennungen; Artikelmaske Register Kennungen (A1).
- **ST-06 Einheiten je Zweck, Gebinde, Umrechnung mit Gueltigkeit, vergleichbarer Preisbezug:** Bestand-, EK-, VK-, Preis-, Abrechnungs-, Verpackungs- und Transporteinheit in der Gruppe (A3). Gebindefaktoren je Artikel mit gueltig_ab/gueltig_bis, Ueberlappung per Ausschlussbedingung verhindert; Preisbezug und Gebinderechnung des Belegs nutzen den am Belegdatum gueltigen Faktor, das Abbild haelt ihn fest. Jede Faktoraenderung und jede Rollenaenderung steht im Artikelprotokoll. Artikelrollen mehrfach (Register Rollen). Chargen nur noch in inventory_lots (A3b): article_batches uebernommen und entfernt; MHD-Abschreibung und /articles/batches arbeiten auf inventory_lots; Altwege POST /lager/einlagerung und /lager/auslagerung entfernt.
- **ST-07 Datenquellen- und Rechteklaerungs-Register, Katalogdateien, protokollierte Importlaeufe:** Rechteklaerungs-Register mit Status und Einzelrechten je Datensatz, Anfragen mit Wiedervorlage und Nachweis im DMS, Widerruf beendet Freischaltungen (R1, #396). Freischaltung nur durch die Plattformverwaltung und nur bei geklaerten Rechten (Dienst und Trigger). Katalogdateien je Mandant mit Feldzuordnung (CSV, Excel, JSON, XML), Wirtschaftsjahr, Saison und Intervall; generischer Datei-Provider mit typisierten Zielfeldern und Meldung fehlerhafter Zeilen; Versionserkennung: gleiche Datei bzw. gleicher Stand mit gleichen Rohdaten wird als unveraendert protokolliert und schreibt nichts (K3a). Quellenangabe an jedem Katalogeintrag. Katalogabgleich (K3b): Dublettenpruefung ueber GTIN, BVL-Kennnummer, STV-Code, Herstellernummer und normalisierte Bezeichnung; Aenderungsvorschau je Feld (setzen, Vorschlag, Vorrang, gleich, Hinweis); Uebernahme nur mit bestaetigter Zahl der Aenderungen; Feldherkunft je Artikelfeld mit Quelle, Eintrag und Stand; feldbezogener Quellenvorrang; kaufmaennische und von Hand gepflegte Felder nur als Vorschlag im Pruefkorb, Abgelehntes kommt nicht wieder. Lieferantenpreislisten (K3c): Preisdatei traegt den Lieferanten; Preisvorschau gegen die Einkaufskonditionen (Lieferanten-Artikelnummer, sonst GTIN; alt, neu, Prozent; Hinweise Fremdwaehrung, Staffel, kuenftiger Preis); Uebernahme nur mit bestaetigter Zahl und Margensicht, alter Preis im Aenderungsprotokoll, Herkunft an der Kondition. BSA-Provider (K4a): Sortenzulassung und Sortenschutz im UPOV-Format (Latin-1) als Abrufquellen; Zuechter <731> und Vertreter <740> werden beim Lesen verworfen (Punkt 32); Status aus Eintragung, geplantem Ende und Endegrund. Sorte als Referenz (K4b): Katalogeintrag "Als Sorte uebernehmen" legt die Sorte mit BSA-Kennung, UPOV-Code und Status an oder verknuepft eine gleichnamige; gepflegte Felder bleiben; Sortenschutz ergaenzt Schutzart und Schutzinhaber; Liste Sortengebuehren je Wirtschaftsjahr (ab 1. Juli). Sorteneigenschaften (K4c): Beschreibende Sortenliste (Quelle bsa_sorten, PDF je Fruchtartgruppe) per Spaltenleser als Noten 1-9 je Sorte und Art; Register "Sorteneigenschaften" in der Sortenmaske, Zuordnung ueber Bezeichnung und botanische Art; dazu LWK- Landessortenversuche Niedersachsen (Quelle lwk_sortenempfehlung) mit Empfehlung je Standortgruppe. Dateien (K5a/K5b): Excel und PDF ueber das Base64-Dateifeld der Maske; PDF-Tabellen ohne KI, Freitext-PDF mit Lesart ki als Vorschlag (ki_vorschlag), der erst im Abgleich uebernommen wird.
- **ST-08 Pflanzenschutz aus der BVL-PSM-API mit Fristen und Verkaufswirkung:** BVL-Provider legt Mittel mit Kennnummer, Zulassungsende und Aufbrauchfrist (auch abgelaufene) im Katalog ab (#386). Abverkaufsfrist und Widerruf aus Bescheid je Kennnummer; Stufe ok/hinweis (60 Tage)/klaerfall/sperre; die Freigabe von Auftrag, Lieferschein, Rechnung und Bon sperrt, das Angebot zeigt nur den Hinweis (K2). Fristen getrennt (16.12.): Aufbrauchfrist sperrt nie; Rechnung aus Lieferung prueft zum Lieferdatum, Umwandlung Auftrag -> Lieferschein prueft ebenfalls. Regulatorischer PSM-Stamm (A4a): alle BVL-Tabellen ohne Personenbezug (MITTEL, AWG_*, WIRKSTOFF*, AUFLAGEN, GHS_*, KODE ...) je Datenstand historisiert; Aenderungen schliessen die alte Fassung, nichts wird ueberschrieben (Trigger); Zulassung zum Stichtag mit Anwendungen, Kulturen, Aufwand, Wartezeit und Auflagen, wirkstoffgleiche Mittel ohne Austauschbarkeit, Quellenangabe BVL je Antwort. Masken (A4b-1): Liste "Pflanzenschutzmittel" und Maske "agrar/psm" lesen den Stamm (neuester Datenstand, Suche ueber Mittel, Zulassungsnummer und Wirkstoff) statt des Live-Abrufs; Register Anwendungen, Wirkstoffe, Kennzeichnung und Auflagen; nur lesend, Aenderung nur ueber "Daten vom BVL uebernehmen". Parallelstamm (A4b-2): agrar_saatgut und agrar_psm fuehren keine Preise, Waehrung, Mindestabnahme und Bestaende mehr; Preis und Bestand kommen aus Artikel, Preisstamm und Lagerbuchungen. Saatgutliste ohne VK-Preis/Verfuegbar, Kennzahlen ohne Parallelbestand.
- **ST-09 Sorte als Referenz, STV-Vertragssortenliste, Lizenz- und Nachbaugebuehren je Wirtschaftsjahr:** Sorte als Referenz mit BSA-Kennung, UPOV-Code, Status, Schutzart und Schutzinhaber; Gebuehren je Wirtschaftsjahr (ab 1. Juli); Sorteneigenschaften aus Beschreibender Sortenliste und Landessortenversuchen (K4b, K4c; Nachweise unter ST-07).
- **ST-10 Lieferantenkatalog- und Preislistenimport mit Assistent (Dubletten, Feldzuordnung, Vorschau, Uebernahme):** Herstellerkatalog-Framework (K3a-c) mit CSV, Excel, XML, JSON und PDF (K5), Feldzuordnung, Dubletten, Vorschau, Feldherkunft und Preisuebernahme; Nachweise und Einzelheiten unter ST-07.
- **ST-11 Saatgutvorgaenge - Vermehrung, Aufbereitung, Anerkennung, Aufzeichnung SaatAufzV, Lizenzabrechnung, Auskunft:** Vermehrungsvertraege, Partien und Nachbau als Einzelmasken vorhanden, nicht zu einer Kette verbunden.
- **ST-12 Pflichtdokumente je Artikel (SDB, Gebrauchsanleitung, Kennzeichnung) und Beilage zu Belegen:** artikel_pflichtdokumente (D1): PDF unveraendert in der Datenbank, Pruefsumme, Groesse und Unveraenderlichkeit per Datenbankregel und Trigger; neue Fassung beendet die laufende; Register und Aktionen in der Artikelmaske; Belegversand legt die am Belegdatum geltenden Dokumente der Positionsartikel je Datei einmal bei, wenn die Belegart genannt ist; ueber 20 MB Beilagen kein Versand.

## Luecken

| Prio | Prozess | Luecke | Eintrag |
|---|---|---|---|
| P1 | ST-08 | Abgabe von Mitteln nur fuer berufliche Anwendung prueft den Sachkundenachweis des Erwerbers nicht (Paragraf 23 Abs. 1 PflSchG; guard_psm_expertise_required unverdrahtet, Register ohne Kundenbezug). Schritt P1: Nachweis je Kunde mit Wiedervorlage 3 Jahre, Sperre bei Freigabe von Lieferschein, Auftrag und Kasse, Pruefentscheidung im Beleg; Versand nur mit Kopie von Nachweis und Ausweis (Leitlinie der Laender 11/2015). | — |
| P2 | ST-01 | Browserabnahme Warengruppenpflege und Zuordnung im Artikel | — |
| P2 | ST-02 | Weitere Gruppenarten (Rabatt an preis_rabattgruppen, Statistik, Kalkulation, Qualitaet, Disposition) | — |
| P2 | ST-03 | Sichtabnahme Merkmale, Vorlagen, Vorschau | — |
| P2 | ST-03 | Vorlage als Objektmaske mit Registern Merkmalprofil, Vorbelegungen, Varianten (statt Zeilenaktionen) | — |
| P2 | ST-04 | Lagerbewegungen referenzieren die Artikel-ID; Artikel-ID Pflicht fuer Artikelzeilen | — |
| P2 | ST-04 | Sichtabnahme Variante anlegen und Register Merkmale/Aenderungen | — |
| P2 | ST-05 | Sichtabnahme Register Kennungen in der Artikelmaske | — |
| P2 | ST-06 | Sichtabnahme Register Rollen und Faktorzeitraeume in der Umrechnungsmaske | — |
| P2 | ST-07 | Sichtabnahme der Listenmasken (Freischalten, Rechteanfragen, Katalogdateien, Importieren, Protokoll) | — |
| P2 | ST-07 | Rechteklaerung STV, Bundessortenamt (Beschreibende Sortenliste), LWK, Hersteller (Anfrage durch den Betreiber); EU-Sortenportal Drittrechte | — |
| P2 | ST-07 | Benachrichtigung bei Katalog- und Preisaenderungen, HTML-Extraktion, BMEcat/DATANORM, Staffelpreise, Neuanlage eines Artikels als Variante aus dem Katalogeintrag | — |
| P2 | ST-08 | Sichtabnahme Fristenliste, Arbeitsliste und Sperrmeldung in der Belegfreigabe | — |
| P2 | ST-08 | Hinweis im Belegkopf vor der Freigabe (ProcessBand-Blocker) | — |
| P2 | ST-08 | Beratung, Tankmischung, Wasserschutz und Anwendungsprotokoll lesen noch agrar_psm statt des PSM-Stamms | — |
| P2 | ST-09 | STV-Zahlencode und EU-Kennung aus echten Quellen (Rechteklaerung); Lizenz ohne Doppelzaehlung in der Kalkulation pruefen | — |
| P2 | ST-10 | BMEcat und DATANORM | — |
| P2 | ST-11 | Ein-/Ausgangsaufzeichnung mit Sortenbezeichnung, Lohnaufbereitung, Lizenzabrechnung je Sorte, Auskunft nach SortSchG (ADR S1) | — |
| P2 | ST-12 | Sichtabnahme Register Pflichtdokumente und Hinterlegen per Dateifeld | — |
| P3 | ST-05 | Lieferanten-Artikelnummer als Kennung mit Aussteller statt eigener Tabelle article_suppliers pruefen (K4) | — |
| P3 | ST-08 | Saatgutmaske zeigt das Register Lagerbestaende als leeren Platzhalter; Bestand gehoert zum Artikel | — |
| P3 | ST-08 | Stichtag in der Maske waehlbar; monatlicher Import nach Freischaltung | — |
| P3 | ST-12 | Beilage auch beim Belegdruck (Sammel-PDF) und im Kundenportal | — |

## Maskenabnahme (maschinell)

Bereiche im Inventar: artikel, stammdaten. Routen: 17 — studio_versioniert 17.

Generische Platzhaltermasken (nur Kennung/Name/Status/Datum, nur Export): 0.


Aktionen der Domaenenmasken: 0, davon serverwirksam 0; ohne CLI 0; nicht verfuegbar 0; nicht deklariert 0.

## Demo- und Festwerte (Stichwortsuche in den Seitenquellen)

Keine Treffer.

## Rollen

Schreibwege ohne erkennbare Rollenpruefung systemweit: 0 (`python scripts/check_write_routes_roles.py --check`). Die Rolle je Prozess steht in der Prozessliste; sie ist am Endpunkt gelesen, nicht nur an der Navigation.
