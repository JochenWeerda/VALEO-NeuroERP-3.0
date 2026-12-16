---
title: Artikelvorlagen, Varianten und externe Katalogquellen
status: accepted
owner: Claude Code
type: adr
last_reviewed: 2026-12-15
---

# Artikelvorlagen, Varianten und externe Katalogquellen

**Status:** Accepted (Nutzerentscheidung 15.12.2026 zu Plan-Paket 2.3 und 2.4, ergänzt um STV und
LWK-Sortenempfehlungen)
**Datum:** 2026-12-15
**Baut auf:** `docs/adr/adr-artikelmodell-20261210.md` (Entscheidungen 6 und 7),
`docs/specs/stammdaten/artikelmodell-wettbewerbsanalyse-gap-20261210.md` (Gap-Punkte 4, 5, 7, 8, 10)

## Kontext

Der Artikelrahmen vom 10.12. legt Warengruppe, funktionale Gruppe, Katalog- und Handelsartikel fest. Offen blieben
Vorlage, Variante und die externen Datenquellen. Der Agrarhandel braucht mehr als Verpackungsvarianten: Saatgut nach
Sorte, Beizung und Einheit; Dünger nach Nährstoffgehalt und Lieferform; Pflanzenschutz nach Zulassung und Gebinde;
Futter nach Zusammensetzung und Lieferform; Getreide nach Handelsqualität und Zertifizierung. Nicht jedes dieser
Merkmale darf eine neue Artikelnummer erzeugen.

### Bestand (main, 15.12.2026)

| Ebene | Vorhanden | Lücke |
|---|---|---|
| Artikelgruppe | `hauptwarengruppen` › `oberwarengruppen` › `warengruppen`, `articles.warengruppe_id`; `funktionale_gruppen` | — |
| Vorlage, Merkmale | — | fehlt ganz |
| Handelsartikel | `domain_inventory.articles` (UUID `id`, `article_number`, 139 Spalten) | keine Vorlage, keine Rollen, Istwerte `analyse_*` am Artikel |
| Parallelmodelle | `domain_agrar.agrar_psm`, `agrar_saatgut` mit eigenem Preis und Bestand | widersprechen „kein paralleles Artikelmodell“ |
| Einheiten | `artikel_mengeneinheiten`, `artikel_mengeneinheitengruppen` (Bestand/EK/VK/Preis), `artikel_gebindefaktoren`, `saatgut_koerner_je_eh` | keine Abrechnungs-, Verpackungs-, Transporteinheit in der Gruppe; Umrechnung ohne Gültigkeit |
| Kennungen | `ean_code`, `alt_ean_code` am Artikel; `article_suppliers.supplier_article_number`; `individuelle_artikelnummern` | GTIN nicht mehrfach, nicht je Verpackung; Herstellernummer fehlt |
| Charge, Istwert | `inventory_lots` (mit TKG, Keimfähigkeit, `saatgut_partie_id`), `article_batches`, `article_analyses`, `quality_lot_profiles` | `article_batches` doppelt zu `inventory_lots` |
| Sorte | `domain_shared.agrar_sorten` (je Mandant), `saatgut_partien`, `saatzucht_vermehrungsvertraege`, `agrar_saatgut_lizenzen`, `ops_saatgut_nachbau` | keine externe Sortenkennung, keine historisierten Gebühren |
| Beleg | `domain_docflow.document_items.article_number` + Abbilder (Einheit, Preisbezug, Steuer, Gebinde, Saatgut) | **keine Artikel-ID**; Merkmale der Variante nicht im Abbild |
| Externe Daten | `app/integrations/bvl_psm_client.py` (Live-Abruf, Speicher-Cache) | kein Register, keine Ablage, keine Lizenzprüfung |

### Vergleich (am 15.12.2026 in der Dokumentation nachgelesen)

- **Odoo 18** (`product.template`/`product.product`): Varianten aus Attributen mit Erzeugungsmodus *Instantly*
  (alle Kombinationen), *Dynamically* (erst bei Verkauf) oder *Never* (nur Information); Barcode je Variante;
  Preisaufschlag je Attributwert; Einheiten nur innerhalb einer Kategorie umrechenbar.
  [Varianten](https://www.odoo.com/documentation/18.0/applications/sales/sales/products_prices/products/variants.html),
  [Einheiten](https://www.odoo.com/documentation/18.0/applications/inventory_and_mrp/inventory/product_management/configure/uom.html)
- **ERPNext** (`Has Variants`/`Variant Of`): Die Vorlage „cannot be used directly in any transaction“; Varianten aus
  Attributen oder Hersteller; „Copy Fields to Variant“ steuert, welche Felder die Vorlage vererbt, wahlweise nur bei
  Anlage; Umrechnung je Artikel; Barcodes als Tabelle mit Typ und Einheit.
  [Item Variants](https://docs.frappe.io/erpnext/user/manual/en/item-variants), [Item](https://docs.frappe.io/erpnext/user/manual/en/item)
- **Tryton** (Template/Product): gemeinsame Werte am Template, Code = Präfix + Suffix, Kennungen (EAN, ISBN …) als
  Typ + Code an der Variante.
  [Design](https://docs.tryton.org/projects/modules-product/en/latest/design.html)
- **AMIC a.eins**: Artikelstamm (ARS) und bebuchbarer Artikel (AR) je Lager; Merkmale über Bestandteile; Rohwaren
  über Rohwarengruppe mit Abrechnungsschema (Quellen Q1–Q9 der Gap-Analyse vom 10.12.).

Übernommen: Vorlage/Variante getrennt (alle drei), Erzeugungsmodus ohne Vollkombination (Odoo *Dynamically*),
explizite Vererbungsliste (ERPNext), typisierte Kennungen (Tryton), Barcode je Einheit (ERPNext). Abweichend von
ERPNext bleibt ein Artikel ohne Vorlage oder ohne Varianten direkt bebuchbar (Nutzervorgabe).

## Entscheidungen — Paket 2.3

1. **Vier Ebenen, eine Artikeltabelle.** Artikelgruppe (vorhandene Hierarchie) › **Artikelvorlage** (neu, nicht
   bebuchbar) › **Handelsartikel** (`articles`, bebuchbar) › **Charge** (`inventory_lots`). Eine Variante ist ein
   Handelsartikel mit `vorlage_id`; ein Hauptartikel ohne Varianten ist ein Handelsartikel ohne `vorlage_id`. Es
   entsteht keine zweite Artikeltabelle; `agrar_psm` und `agrar_saatgut` werden Referenzdaten (Entscheidung 14).
2. **Identität.** Jeder Handelsartikel hat eine unveränderliche technische ID (`articles.id`, UUID) und eine
   Artikelnummer. Belege, Lagerbewegungen und Chargen referenzieren die ID; die Nummer ist Anzeige und Abbild.
3. **Merkmale sind typisiert und haben eine Art.** Merkmaldefinition: Schlüssel, Bezeichnung, Typ (Text, Zahl, Zahl
   mit Einheit, Auswahl, Ja/Nein, Datum, Referenz auf Sorte/Zulassung) und **Merkmalsart**:
   - *Identität* — unterscheidet Varianten (Sorte, Beizung, Nährstoffgehalt, Handelsprodukt, Lieferform);
   - *Spezifikation* — garantierte Eigenschaft, gleich für alle Varianten oder je Variante;
   - *Information* — beschreibend;
   - *Regulatorik* — Zulassung, Gefahrstoff, Steuer- und Kontierungsvorbelegung.
   Istwerte (Analyse, Feuchte, Keimfähigkeit, TKG) sind **keine** Merkmale des Artikels, sondern der Charge oder
   des Qualitätsprotokolls. Ein Laborwert erzeugt nie einen Artikel.
4. **Vorlage je Warengruppe, optional.** Eine Vorlage gehört genau einer Warengruppe, trägt ihr Merkmalsprofil und
   Vorbelegungen (Mengeneinheitsgruppe, Steuerschlüssel, Kontenfindungsgruppe, Rollen, Chargenpflicht).
5. **Vererbung je Feld explizit.** Jede Vorbelegung hat eine Regel:
   - *fest* — die Variante übernimmt den Wert und darf ihn nicht ändern;
   - *vorbelegt* — Übernahme bei Anlage, danach frei änderbar;
   - *je Variante* — die Variante muss den Wert selbst setzen.
   Eine Änderung an der Vorlage wirkt nie still: „Vorlage auf Varianten anwenden“ zeigt eine Vorschau der betroffenen
   Artikel und Felder, wird bestätigt und protokolliert. Belege behalten ihre Abbilder.
6. **Keine kartesische Erzeugung.** Varianten entstehen einzeln oder aus einer ausgewählten Liste von
   Merkmalskombinationen, aus einem Katalogeintrag oder einer Preisliste. Je Vorlage ist eine Kombination der
   Identitätsmerkmale höchstens einmal vergeben (eindeutiger Schlüssel über die Identitätswerte).
7. **Variante, Verpackung, Charge und Analysewert sind getrennt.** Verpackung bleibt `artikel_gebindefaktoren`
   (Sack, Big Bag, Kanister je Artikel); eine andere Packungsgröße ist nur dann eine eigene Variante, wenn sie eigene
   Identität hat (eigene Zulassung, eigene GTIN als Handelseinheit mit eigenem Preis). Charge und Istwerte bleiben bei
   `inventory_lots` und `quality_lot_profiles`; `article_batches` geht in `inventory_lots` auf.
8. **Kennungen als eigene Tabelle.** `artikel_kennungen`: Artikel, optional Verpackungseinheit, Typ (GTIN/EAN,
   Herstellernummer, BVL-Kennnummer, STV-Zahlencode, Sonstige), Code, optional Partner, Gültigkeit. Mehrere GTIN je
   Artikel und je Verpackung. `ean_code`/`alt_ean_code` werden übernommen und entfallen. Lieferantenartikelnummern
   bleiben in `article_suppliers` (dort hängen Preis und Bezug), Kundenartikelnummern in
   `individuelle_artikelnummern`; die Suche läuft über alle drei.
9. **Einheiten unabhängig je Zweck.** Die Mengeneinheitsgruppe bekommt zusätzlich Abrechnungs-, Verpackungs- und
   Transporteinheit; Bestand, Einkauf, Verkauf und Preisbezug bleiben. Unterstützt: kg, dt, t, l, m³, Stück, Sack,
   Big Bag, EH. Artikelspezifische Umrechnungen (`artikel_gebindefaktoren`) erhalten `gueltig_ab`/`gueltig_bis`; ein
   Beleg rechnet mit der am Belegdatum gültigen Umrechnung und hält sie im Abbild. Umrechnung nur über
   `app/core/agrar_units.py` und den Mengeneinheitenstamm.
10. **Vergleichbare Preisbezüge.** EK und VK werden über den Preisbezug der Gruppe auf dieselbe Bezugsmenge
    gerechnet (vorhanden seit #338/#363/#364); die Margenkontrolle vergleicht nie Preise unterschiedlicher Bezüge.
11. **Mandant und Standort.** Stammdaten sind mandantengebunden; lagerabhängige Werte bleiben in
    `artikel_lager_parameter` (ADR 10.12., Entscheidung 4).
12. **Artikelrollen, mehrfach.** `artikel_rollen` mit festem Wertebereich: Handelsware, Rohstoff, Produktionsartikel,
    Dienstleistung, Leergut/Pfand. Die vorhandene `standardrolle` bleibt für Systemfunktionen (Fracht, Trocknung …).
13. **Belegbezug über die ID, Abbild im Beleg.** `document_items` erhält `article_id` (Fremdschlüssel). Artikelzeilen
    müssen sie tragen; freie Textzeilen nicht. Das Positionsabbild enthält zusätzlich die Identitätsmerkmale der
    Variante. Gebuchte Belege bleiben durch die vorhandenen Unveränderbarkeitstrigger geschützt.
14. **Parallelmodelle auflösen.** `agrar_psm` und `agrar_saatgut` verlieren Preise und Bestände; ihre fachlichen
    Felder werden Referenzdaten (Zulassung, Sorte) und Merkmale der Vorlage. Leser zuerst im ganzen Repo suchen.
15. **Änderungsprotokoll.** Jede Änderung an Vorlage, Handelsartikel, Kennung, Umrechnung und Katalogübernahme wird
    mit Feld, altem und neuem Wert, Akteur, Zeitpunkt, Grund und Quelle (Hand, Import, Katalog, Vorlage) protokolliert.
    Versioniert werden Vorlagen und Umrechnungen über Gültigkeitszeiträume; der Artikel selbst über das Protokoll.

## Entscheidungen — Paket 2.4

16. **Katalogdaten sind Referenzdaten.** Sie stehen getrennt vom Handelsartikel, sind nicht bebuchbar und erzeugen
    nie selbst einen Artikel. Eine Übernahme verbindet Katalogeintrag und Handelsartikel über eine Referenz.
17. **Datenquellen- und Lizenzregister.** Je Quelle: Anbieter, Zugriffsart (API, Datei, Webseite), Lizenz und
    Fundstelle, kommerzielle Nutzung, lokale Speicherung, Weitergabe (je *ja/nein/ungeklärt*), Pflicht-Quellenangabe,
    Rechtsklärung (Dokument, Datum, Person), Gültigkeit. **Produktiv freigeschaltet** werden kann eine Quelle nur, wenn
    kommerzielle Nutzung und Speicherung *ja* sind; die Freischaltung gilt je Mandant und wird protokolliert.
18. **Importläufe sind nachvollziehbar.** Je Lauf: Quelle, Stand der Quelle, Prüfsumme (SHA-256) der Rohdaten,
    Zähler neu/geändert/unverändert/abgelaufen, Kennzeichen *synthetisch*. Rohdaten aus nicht freigeschalteten
    Quellen werden nicht gespeichert.
19. **Provider-Schnittstelle.** Ein Provider liefert Rohsätze, normalisiert sie zu Katalogeinträgen (Typ, externe ID,
    Felder, Gültigkeit) und meldet den Stand der Quelle. Jeder Provider hat synthetische Testdaten im Repo; echte
    Fremddaten kommen nie ins öffentliche Repository.
20. **Reihenfolge der Provider:** BVL PSM-API › STV-Vertragssortenliste › Bundessortenamt › EU-Sortenkatalog ›
    LWK-Sortenempfehlungen › Hersteller- und Lieferantenkataloge (CSV, Excel, XML, JSON, BMEcat, DATANORM) ›
    KI-Extraktion aus Datenblättern und Preislisten › GS1/GDSN (optional, lizenzabhängig).
20a. **Herstellerlisten sind Mandantenquellen.** Fast alle Saatgut- und Pflanzenschutzhersteller veröffentlichen
    Downloadlisten (Beispiel Bayer: Sortimentsliste, Zulassungsinformationen, Abstands- und sonstige Auflagen,
    Lückenindikationen, Sicherheitsdatenblätter, Gebrauchsanleitungen, Transport- und Lagerungsdaten, meist PDF). Ihre
    Website-Bedingungen erlauben in der Regel nur persönliche, nicht kommerzielle Nutzung. VALEO sammelt solche Listen
    daher nicht zentral: Der Mandant lädt sie aus seiner Lieferbeziehung selbst hoch und bestätigt das Nutzungsrecht
    im Register; die KI-Extraktion (K5) liest sie als Vorschlag. Sicherheitsdatenblätter und Gebrauchsanleitungen werden
    am Artikel **verlinkt** (Quelle, Stand), nicht kopiert.
21. **Importassistent mit kontrollierter Übernahme.** Schritte: Quelle/Datei → Feldzuordnung → Dublettenprüfung (GTIN,
    Herstellernummer, BVL-Kennnummer, STV-Code, normalisierte Bezeichnung + Sorte) → Vorschlag (neu, Variante zu
    Vorlage, Zuordnung zu vorhandenem Artikel; KI-gestützt) → Änderungsvorschau → Übernahme durch einen Menschen.
22. **Feldherkunft schützt Gepflegtes.** Jedes übernommene Feld trägt seine Herkunft. Externe Aktualisierungen
    schreiben nur Felder fort, die aus dem Katalog stammen; kaufmännisch gepflegte Felder (Preise, Konditionen,
    Kontierung, Texte) ändern sie nie, sondern legen einen Änderungsvorschlag in den Prüfkorb.
23. **Pflanzenschutz-Fristen.** Aus der BVL-API: Kennnummer, Zulassungsende, Aufbrauchfrist, Status abgelaufener
    Mittel, Wirkstoffe, Anwendungen, Abpackungen. Widerrufe kommen zusätzlich aus der BVL-Widerrufsliste (eigener
    Rhythmus). Die Abverkaufsfrist liefert die API nicht; sie wird aus Widerrufs- oder Ablaufbescheid erfasst, sonst
    ist sie ein Klärfall. Wirkung im Verkauf: Hinweis ab 60 Tagen vor Fristende, **Sperre** nach Ablauf der
    Abverkaufsfrist bzw. bei Widerruf ohne Abverkaufsfrist (Verkauf eines nicht mehr verkehrsfähigen Mittels ist
    unzulässig).
    *Präzisiert 16.12.2026:* Die drei Fristen sind getrennt. Zulassungsende und Abverkaufsfrist betreffen den Handel,
    die **Aufbrauchfrist** nur die Anwendung beim Landwirt: sie sperrt nie einen Verkauf und erscheint als
    Anwenderhinweis. Maßgeblich ist der **Tag der Abgabe**: Eine Rechnungsposition aus einer freigegebenen
    Lieferscheinposition wird zum Lieferdatum geprüft – eine nachträgliche Rechnung über eine rechtmäßige Lieferung
    sperrt nicht. Direktrechnung und Kassenbon prüfen zum Belegdatum. Auch ein durch Umwandlung entstehender Folgebeleg
    (Auftrag → Lieferschein) wird geprüft, weil er ohne eigene Freigabe offen entsteht.
    Aus den PSM-API-Erläuterungen des BVL (Stand März 2024): Zeitangaben sind UTC und werden als Kalendertag in
    deutscher Zeit gelesen (`2012-03-20T23:00:00Z` = 21.03.2012). Eine erneute Zulassung erscheint als neue
    Generation der Kenn-Nummer; ist sie im Katalog, ist die abgelaufene alte Generation kein Klärfall, sondern ein
    Hinweis zum Aktualisieren der Kennnummer am Artikel. Offen für A4: Zulassungsende je Anwendung
    (`AWG_ZULASSUNG`), Parallelimporte, Pflanzenstärkungsmittel und Zusatzstoffe als eigene Eintragstypen.
24. **Sorte getrennt vom Saatgutartikel.** Die botanische Sorte (`agrar_sorten`) ist Referenz: Fruchtart,
    Bezeichnung, BSA-Kennung, EU-Katalogkennung, STV-Zahlencode, Sortenschutzinhaber/Nutzungsberechtigter,
    Sortenschutzart (EU/D). Der Saatgutartikel ist eine Variante mit dem Merkmal *Sorte* (Referenz) und weiteren
    Identitätsmerkmalen (Beizung, Kategorie Z/Z1/Z2, Einheit). Gebühren je Sorte und Wirtschaftsjahr werden
    historisiert: Lizenzgebühr €/dt, Nachbaugebühr €/dt, MwSt-Satz, Quelle.
25. **Lizenzkosten ohne Doppelzählung.** Ein Lieferantenpreis trägt das Kennzeichen „Lizenz enthalten“. Ist es
    gesetzt, rechnet die Saatgutkalkulation die Z-Lizenz nicht zusätzlich; sonst aus der am Lieferdatum gültigen
    Gebühr.
26. **Saatgutvorgänge bauen auf dem Vorhandenen.** Vermehrung (`saatzucht_vermehrungsvertraege`), Partie und
    Anerkennung (`saatgut_partien`, `inventory_lots.saatgut_partie_id`), Lohnaufbereitung, Nachbau
    (`ops_saatgut_nachbau`), Lizenzabrechnung (`agrar_saatgut_lizenzen`) und die Aufzeichnungen nach SaatAufzV
    (Ein- und Ausgänge mit Sortenbezeichnung) sowie die Auskunft nach § 10a Abs. 6 SortSchG werden auf diese
    Tabellen geführt, nicht neu angelegt. Konsumware und Vermehrungssaatgut werden über Rolle und Merkmal getrennt.
    Personenbezogene Meldungen (Landwirt, Nachbau) erst mit dokumentierter Rechtsgrundlage und Freigabe.

## Rechtelage der Quellen (am 15.12.2026 gelesen)

| Quelle | Zugriff | Nutzung | Stand im Register |
|---|---|---|---|
| BVL PSM-API | REST/JSON, ohne Anmeldung, monatlich | Nutzungsbedingungen v1.0 (21.03.2024): „für jeden kommerziellen oder nichtkommerziellen Zweck möglich und entsprechend § 10 Datennutzungsgesetz (DNG) unentgeltlich“; Quellenangabe „BVL [Jahr]: https://psm-api.bvl.bund.de/, [Stand]“ Pflicht; Datenvorhaltung empfohlen | freischaltbar |
| EU Plant Variety Portal | Suchmaske mit Export, keine API | CC BY 4.0 (Kommissionsbeschluss 2011/833/EU), Drittrechte ausgenommen; Portal rechtlich nicht verbindlich | Speicherung ja; Drittrechte je Datensatz ungeklärt |
| STV-Vertragssortenliste | HTML-Tabelle und PDF je Wirtschaftsjahr, keine API | keine Lizenzangabe | ungeklärt, Anfrage bei der STV |
| Bundessortenamt | PDF (Beschreibende Sortenliste), Webabfrage | Impressum: Weiterverwendung „der vorherigen Zustimmung des Urhebers“ | ungeklärt, Zustimmung einholen |
| LWK NRW Sortenberatung | Webanwendung, nur aktuelle Aussaat | Impressum: ohne ausdrückliche Zustimmung nicht gestattet | ungeklärt, Zustimmung einholen |
| LWK Niedersachsen | Fundstelle nicht ermittelt | — | ungeklärt |
| Hersteller-Downloadlisten (z. B. agrar.bayer.de/Pflanzenschutz/Listen) | öffentliche PDF/ZIP, keine Tabellenformate | Nutzungsbedingungen Bayer: nur persönlich, nicht kommerziell, Copyrightvermerk | nur Upload durch den Mandanten mit bestätigtem Recht; SDB/Gebrauchsanleitung als Link |
| Hersteller/Lieferanten | Preislisten, Datenblätter | je Lieferbeziehung | mandantenbezogen, Freigabe durch den Mandanten |
| GS1/GDSN | Mitgliedszugang | lizenzpflichtig | optional |

Fehlende Rechte blockieren nicht die Entwicklung, sondern nur die produktive Freischaltung der jeweiligen Quelle.

## Umsetzung (je Punkt ein PR, in dieser Reihenfolge)

| Nr. | Inhalt | Entscheidungen |
|---|---|---|
| K1 | Datenquellen-/Lizenzregister, Importlauf, Katalogeintrag, Provider-Schnittstelle; BVL-Provider mit synthetischen Testdaten; BVL im Register mit Nutzungsbedingungen | 16–20 |
| K2 | PSM-Zulassungen aus dem Katalog, Fristen und Verkaufswirkung (Hinweis/Sperre) im Beleg | 23 |
| A1 | `artikel_kennungen` (mehrere GTIN, je Verpackung, Hersteller, BVL, STV), Übernahme `ean_code`/`alt_ean_code` | 8 |
| A2 | Merkmaldefinitionen, Artikelvorlagen, Merkmalwerte, Varianten mit Vererbungsregeln und Eindeutigkeit; `document_items.article_id` und Merkmal-Abbild; Änderungsprotokoll | 1–6, 13, 15 |
| A3 | Einheiten je Zweck vervollständigen, Umrechnung mit Gültigkeit, Artikelrollen; `article_batches` in `inventory_lots` | 7, 9, 12 |
| K3 | Sorte als Referenz (externe Kennungen, Schutzinhaber), STV-/BSA-/EU-/LWK-Provider (synthetisch), Gebühren je Wirtschaftsjahr, Lizenz ohne Doppelzählung | 24, 25 |
| K4 | Lieferantenkatalog-Import (CSV, Excel, XML, JSON, BMEcat, DATANORM) und Importassistent mit Dubletten, Feldzuordnung, Vorschau, Übernahme, Feldherkunft | 21, 22 |
| K5 | KI-Extraktion aus Datenblättern und Preislisten als Vorschlag im Assistenten | 21 |
| A4 | `agrar_psm`/`agrar_saatgut` zu Referenzdaten und Vorlagenmerkmalen; Istwerte `analyse_*` vom Artikel zur Charge | 14, 3 |
| S1 | Saatgutvorgänge: Aufbereitung, Anerkennung, Aufzeichnungen SaatAufzV, Lizenzabrechnung, Auskunft | 26 |
| K6 | GS1/GDSN-Konnektor (optional) | 20 |

**Reihenfolge angepasst (15.12.2026):** A1 kommt vor K2, weil die Verkaufswirkung der PSM-Fristen die
BVL-Kennnummer am Artikel braucht (Kennungstyp `bvl_kennnummer`). A2 ist geteilt: A2a (Merkmale, Vorlagen,
Varianten, Änderungsprotokoll) und A2b (`document_items.article_id` und Merkmal-Abbild). Tatsächliche Folge:
K1, A1, K2, A2a, A2b, A3 …

Jeder PR: Schema auf dem frischen Prüfstand, Belegabbilder unverändert (Gap-Analyse Abschnitt 6), Abnahmeblatt
`docs/abnahme/domaenen/stammdaten-artikel.yaml` fortgeschrieben.

## Konsequenzen

- Keine zweite Artikel- oder Sortentabelle; Erweiterungen an `articles`, `agrar_sorten`, `artikel_gebindefaktoren`,
  `artikel_mengeneinheitengruppen` und `document_items`.
- Die BVL-Anbindung wechselt vom reinen Live-Abruf zur protokollierten Ablage im Katalog; der Live-Abruf bleibt als
  Recherche ohne Speicherung.
- Ohne dokumentierte Rechte bleibt eine Quelle im Testbetrieb: Konnektor und Assistent laufen mit synthetischen
  Daten, produktive Importe sind gesperrt.
- Lieferantennamen und echte Preislisten der Mandanten gehören nie ins öffentliche Repository.
