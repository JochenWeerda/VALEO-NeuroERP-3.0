---
title: Artikelmodell Agrarhandel - Wettbewerbsanalyse und Gap-Analyse
status: active
owner: Claude Code
type: spec
last_reviewed: 2026-12-10
---

# Artikelmodell Agrarhandel - Wettbewerbsanalyse und Gap-Analyse

**Auftrag:** Nutzervorgabe vom 10.12.2026 (überarbeiteter Entwicklungsauftrag „Ersteinrichtung Artikelstamm“).
Die Ersteinrichtung liefert **kein Warensortiment**, sondern einen Rahmen, in den der Landhandel sein tatsächliches
Sortiment aufnimmt. Entscheidungen: `docs/adr/adr-artikelmodell-20261210.md`.

## 1. Quellen

Am 10.12.2026 gelesen (Wortlaut geprüft, Zitate wörtlich):

| Nr. | Quelle | Inhalt |
|---|---|---|
| Q1 | [AMIC – Artikelstamm und Artikel](https://www.amic.de/hilfe/_artikelstamm_und_artikeluebersicht.htm) | ARS/AR-Trennung |
| Q2 | [AMIC – Warengruppenhierarchie](https://www.amic.de/hilfe/_hauptwarengruppenobe.htm) | drei Ebenen |
| Q3 | [AMIC – Artikelgruppen](https://www.amic.de/hilfe/_artikelgruppe.htm) | unabhängige Gruppierung |
| Q4 | [AMIC – Artikel](https://www.amic.de/hilfe/_artikelar.htm) | bebuchbare Ausprägung je Lager |
| Q5 | [AMIC – Parameter des Artikelstamms](https://www.amic.de/hilfe/_parameterdesartikels.htm) | Stammfelder |
| Q6 | [AMIC – Mengeneinheitsgruppen](https://www.amic.de/hilfe/_zuordnungzumartikelm.htm) | Einheiten je Zweck |
| Q7 | [AMIC – Bestandteile](https://www.amic.de/hilfe/_bestandteile.htm) | Inhaltsstoffe/Qualitätsmerkmale |
| Q8 | [AMIC – Rohwarenabrechnung](https://www.amic.de/hilfe/vorgehensweisebeidereinrichtun.htm) | Rohwarengruppe, Abrechnungsschema |
| Q9 | [AMIC – Zentrale Stammdaten](https://www.amic.de/hilfe/mehrmandantensystemmitzentrale.htm) | Zentral-/Untermandant |
| Q10 | [Business Central – Artikel registrieren](https://learn.microsoft.com/en-us/dynamics365/business-central/inventory-how-register-new-items) | Item Card, Vorlagen, Kategorien, Attribute |
| Q11 | [Business Central – Varianten](https://learn.microsoft.com/de-de/dynamics365/business-central/inventory-item-variants) | Varianten, SKU |
| Q12 | [Business Central – Katalogartikel](https://learn.microsoft.com/en-ca/dynamics365/business-central/inventory-how-work-nonstock-items) | Katalog → Artikel bei Bedarf |

GWS gevis, BISON Agrar, CBT agris, POINT AGRAR21, etcom und AGRICORE veröffentlichen nur Produktbeschreibungen,
keine Datenmodelle. Die Einordnung dieser Systeme in der Nutzerrecherche wird übernommen, aber nicht als belegt
geführt. Fehlt ein öffentlicher Nachweis, heißt das nicht, dass die Funktion fehlt. Open-Source-Vergleich
(Odoo, ERPNext, Tryton): siehe Abschnitt 6.

## 2. Was die Referenzen festlegen

- **Warengruppe, dreistufig, eindeutig (Q2):** „ein Artikel ist eindeutig einer Warengruppe zugeordnet, diese
  einer Oberwarengruppe und diese einer Hauptwarengruppe“.
- **Artikelgruppe unabhängig (Q3):** zusätzliche Gruppierung je Artikelstamm, unabhängig von der Warengruppe.
- **Stamm und Ausprägung (Q1, Q4, Q5):** Im Stamm liegt nur, was lagerunabhängig ist, nämlich Warengruppe,
  Mengeneinheitsgruppe, Steuerschlüssel und Gewicht. Q4: „Alles, was in verschiedenen Lagern unterschiedlich sein
  KÖNNTE, muss im Artikel hinterlegt werden!“ Gemeinsame Bestandsführung verlangt gleiche Mengeneinheit und
  Warengruppe (Q1).
- **Mengeneinheitsgruppe (Q6):** getrennte Einheiten für Lager, Verkauf, Einkauf, VK-Preis, EK-Preis und LVS.
- **Bestandteile (Q7):** definierte Merkmale (Inhalts-, Schad- oder Nährstoff, Grenzwert, Einheit). Werte hängen
  über die Zusammensetzung am Artikel.
- **Rohwarengruppe (Q8):** „Ein einzelner Artikel wird … keiner oder genau einer Rohwarengruppe zugeordnet.“ Die
  Gruppe trägt das Abrechnungsschema. Qualitätsstufen werden so zu Abrechnungsparametern statt zu eigenen Artikeln.
- **Zentrale Stammdaten (Q9):** Ein Zentralmandant verteilt Artikelstämme an Untermandanten; Überschreibungsschutz
  je Relation.
- **Business Central (Q10–Q12):** ein Artikeldatensatz je Artikel; Varianten unter dem Artikel; SKU = Artikel +
  Standort (+ Variante); Vorlagen für die Anlage; Katalogartikel werden erst bei Bedarf zu Artikeln: „Catalog items
  are items that you don't manage in Business Central until you sell them.“

## 3. Bestand VALEO (Stand main, 10.12.2026)

| Ebene (Auftrag) | VALEO heute | Stand |
|---|---|---|
| A Warengruppenhierarchie | `domain_shared.hauptwarengruppen` → `oberwarengruppen` → `warengruppen` (FK-Kette, Q2-gleich), REST `/stammdaten/warengruppen` mit `/haupt`, `/ober`, `/{nr}/hierarchie` | **vorhanden** |
| A Artikel → Warengruppe | `articles.warengruppe` = Freitext `varchar(80)`; nur die Spiegelübernahme prüft gegen `warengruppen.gruppe_nr` | **Lücke:** kein Fremdschlüssel, keine Eindeutigkeit |
| B funktionale Gruppen | `domain_shared.preis_rabattgruppen` (Richtung EK/VK) ohne Artikelbezug; `partiegruppen`; keine Statistik-, Kalkulations-, Qualitäts-, Kontenfindungs- oder Dispositionsgruppen | **Lücke** — 15.12.2026: generische Zuordnung je Gruppenart (`funktionale_gruppen`, `artikel_funktionale_gruppen`, Pflegemaske `einkauf/funktionale-gruppen`); die Kontenfindungsgruppe kontiert. Rabatt-, Statistik-, Kalkulations-, Qualitäts- und Dispositionsgruppe sind angelegt, aber noch ohne Leser |
| C Produktfamilie / Vorlage | nicht vorhanden; Artikel sind flach | **Lücke** |
| D Katalogprodukt | nicht vorhanden | **Lücke** |
| E Handelsartikel | `domain_inventory.articles` (144 Spalten inkl. Gefahrgut, Saatgut, Analysen, Kennzeichnung) | **vorhanden**, überladen |
| F Varianten / Verpackung | `artikel_gebindefaktoren` (Gebindestufen je Artikel), `document_item_gebinde_abbilder`; keine Varianten | **teilweise** |
| G Lagerort-Einstellungen | `domain_einkauf.artikel_lager_parameter` (Artikel × Lager × Niederlassung: Melde-, Mindest-, Höchstbestand, Standardlieferant) | **teilweise** (nur Disposition; Preis/Kostenstelle je Lager fehlen) |
| H Lieferanten-/Kundenreferenzen | `domain_inventory.article_suppliers`; `articles.kunden_artikelnummer` als Einzelspalte | **teilweise** |
| I Chargen / Partien / Istwerte | `inventory_lots`, `article_batches`, `agrar_partien`, `saatgut_partien`, `partiestamm`, `quality_protocols`, `silo_quality_snapshots`; `articles.analyse_*` als Einzelspalten | **vorhanden**; Altlast: Istwerte am Artikel |
| J Vertrags-/Abrechnungsspezifikation | `rohwarengruppen` (mit Artikelnummer, Q8-ähnlich), `rohware_qualitaeten`, Abrechnungskategorien A–D (`app/core/abrechnungskategorien.py`), Ernteabrechnung | **vorhanden** |
| K Standardrollen | `articles.standardrolle` + `app/services/standardartikel.py` (#331/#332) | **vorhanden** |
| Einheiten | `artikel_mengeneinheiten` (Stamm mit Umrechnung), `artikel_mengeneinheitengruppen` (Bestand, EK, VK, Preis); am Artikel `unit`, `einheit_preiseinheit`, `gebinde_einheit` | **Lücke:** Gruppe nicht am Artikel; EK- und VK-Preiseinheit nicht getrennt; Verpackungs- und Transporteinheit fehlen |
| Zusammensetzung | `artikel_bestandteile_def` + `_zuordnung` (Q7-gleich, über Artikelnummer); `nutrient_compositions` (Dünger, FK am Artikel) | **vorhanden**, zwei Wege, nicht versioniert |
| Saatgut / Sorten | `agrar_sorten`, `saatgut_partien` | **vorhanden** |
| Pflanzenschutz / Dünger | `agrar_psm`, `agrar_duenger`, Kennzeichen am Artikel | **vorhanden** |
| Gefahrgut | Spalten am Artikel (Klasse, UN-Nummer, Verpackungsgruppe) | **vorhanden** |
| Nachhaltigkeit / Massebilanz | `nachhaltige_biomasse` (Artikel), `esg_charge_footprint`, NaWaRo-Raps-Bilanzen | **teilweise** |
| Rezepturen | `feed_rezepturen`, `futtermittel_rezepte` | **vorhanden** |
| Mandantenersteinrichtung | Ersteinrichtungs-Assistent (`admin-suite/setup`, 13 Schritte), Kontenrahmen SKR03, Standardrollen | **teilweise**: kein Branchenprofil für Warengruppen |

## 4. Vorarbeit 24.11.2026 und Altlasten

Die Abdeckungsmatrix der L3-Artikelmaske (`docs/design/artikelmodell-zuordnung-aeins-l3.md`, Abschnitt 6) hat
mehrere Orte für dieselbe Sache festgestellt. Diese Gap-Analyse übernimmt sie, statt sie neu zu erheben:

| Bereich | Mehrfach geführt in | Folge |
|---|---|---|
| Preisbezug | `articles.einheit_preiseinheit` (Text), `artikel_mengeneinheiten.preisbezug_*`, `document_items.price_unit_quantity` | eine Quelle festlegen, Vorbelegung Stamm → Position |
| Alternativ-Einheiten | `domain_inventory.article_units` (nur `create_all`, leer), `artikel_mengeneinheitengruppen`, Gebindefaktoren Stufe 3 | konsolidieren, `article_units` entfernen |
| Verpackung | `articles.gebinde_groesse`/`gebinde_einheit`, `domain_shared.artikel_verpackungen` (ohne Artikelbezug) | eine Struktur, an den Artikel gebunden |
| Lieferant am Artikel | `article_suppliers` (erledigt 15.12.2026) | nur `article_suppliers` |
| Sperre | `articles.is_active` (inaktiv/Auslauf), `domain_shared.artikel_sperren` + Audit (Sperre mit Grund, ein Dienst) | erledigt 15.12.2026 |
| EAN | `ean_code`, `alt_ean_code` (erledigt 15.12.2026; `barcode` noch offen) | eine Struktur |
| Chargenpflicht, Bio | `chargenpflicht`, `bio_kennzeichnung` (erledigt 15.12.2026) | je ein Kennzeichen |
| Folgeartikel | `artikel_folgeartikel` mit Artikelnummer als Text | Fremdschlüssel |
| Steuersatz | `articles.mehrwertsteuer_prozent` neben dem Schlüssel | Satz nur als Abbild aus `tax_keys` |
| Artikelart | `lagerartikel` (bool) und `category` (Freitext, z. B. „futtermittel“ und „Futtermittel“) | Artikelart-Schlüssel fehlt; bis dahin ist die Lagerführung das einzige belastbare Kriterium (Standardrollen nutzen es) |
| Bewertung | gleitender Durchschnitt systemweit | Wahl je Artikel fehlt (Entscheidung 24.11.: bewusst systemweit) |

Grundsatz: **Konsolidieren vor Neuentwicklung.** Für Einheiten, Verpackungen und Varianten entstehen keine weiteren
Tabellen oder Felder, bevor die vorhandenen zusammengeführt oder klar abgegrenzt sind.

## 5. Gaps und Reihenfolge

Nach Abhängigkeit geordnet (Review vom 10.12.2026); jeder Punkt ist ein eigener PR.

1. **Standardrollen absichern** (K): nur aktive, nicht lagergeführte Leistungsartikel; Steuerschlüssel zum
   Regelsatz aus dem Mandanten statt eines festen Codes; keine Doppelrollen; parallele Anlage abgefangen;
   gespeicherte Rollen aus #331 per Datenmigration übernommen. Umgesetzt in #332.
2. **Artikel → Warengruppe als Fremdschlüssel** (A): mandantengebunden `articles.warengruppe_id`. Bestand per
   Migration über `gruppe_nr` zuordnen; nicht zuordenbare Werte werden ein Klärfall, kein stilles Leeren. Danach
   entfällt der Freitext (Entwicklungsphase). Standardrollen legen ihre Artikel dann in einer Warengruppe an.
3. **Warengruppen-Branchenprofil Agrarhandel** (A): versioniertes Profil mit 11 Hauptgruppen samt Ober- und
   Warengruppen, optional, mandantenspezifisch, idempotent; Gepflegtes wird nie überschrieben. Schritt im
   Ersteinrichtungs-Assistenten. Kommt nach Punkt 2, damit die Gruppen sofort referenziert werden.
4. **Einheiten, Gebinde und Preisbezug konsolidieren**: Mengeneinheitsgruppe per Fremdschlüssel an den Artikel,
   getrennte Einheiten für Bestand, EK, VK, EK-Preis, VK-Preis, Verpackung und Transport in der vorhandenen Gruppe.
   Preisbezug aus einer Quelle; `article_units` entfällt; Verpackung eine Struktur. Umrechnung nur über
   `app/core/agrar_units.py` und den Mengeneinheitenstamm.
5. **Redundante Artikelmerkmale bereinigen**: Sperre, EAN, Lieferant am Artikel, Chargen- und Bio-Kennzeichen,
   Folgeartikel als Fremdschlüssel, Steuersatz nur als Abbild.
6. **Funktionale Artikelgruppen** (B): generische Zuordnung „Gruppenart × Gruppe × Artikel“ (Rabatt an die
   vorhandenen `preis_rabattgruppen`, Statistik, Kalkulation, Qualität, Kontenfindung, Disposition); je Artikel
   höchstens eine Gruppe je Art.
7. **Artikelvorlagen, Merkmalsprofile, Varianten** (C, F): Vorlage je Warengruppe mit typisierten Merkmalen
   (Identität, garantierte Spezifikation, Info); Istwerte an Partie und Charge, Sollwerte am Kontrakt. Ein Laborwert
   erzeugt nie einen Artikel. Haupt-Artikel und Varianten erst mit Fachnachweis aus L3/a.eins (Vorarbeit 24.11.,
   offene Punkte 1–2).
   **Entschieden 15.12.2026:** `docs/adr/adr-artikelvarianten-katalogquellen-20261215.md` (Schritte A1–A4).
8. **Produktkatalog und Import** (D): nicht bebuchbarer Katalog; Übernahme Katalog + Vorlage → Handelsartikel mit
   Referenz. Externe Daten (BVL, Bundessortenamt, GS1/GDSN, FiBL, Herstellerkataloge, L3) erst nach Prüfung der
   Nutzungsrechte; sie speisen nur den Katalog. Der vorhandene Artikelimport wird angebunden, nicht ersetzt.
   **Entschieden 15.12.2026:** dieselbe ADR (Register, Provider, Assistent; Schritte K1–K6, S1).
9. **Lagerort-Ausprägung** (G): `artikel_lager_parameter` um Preis und Kostenstelle je Lager (SKU-Prinzip), keine
   Nummernduplikate.
10. **Altlast Istwerte am Artikel** (I): `articles.analyse_*` zu Partie und Qualitätsprotokoll.

Steuer: Zuschläge mit `nebenleistung` (Standardrollen) teilen den Satz der Hauptleistung. Das Kennzeichen steht
bewusst nur im Vorschlagskatalog und nicht am Artikel. Die Steuerfindung entscheidet am Beleg (Waves A–F); der
Artikel trägt den Regelsatz-Schlüssel als Vorbelegung.

## 6. Schutz bestehender Belege

Belege tragen schon heute Abbilder ihrer Stammdaten (Docflow-Positionen: Artikelnummer, Einheit, Preisbezug,
Steuerschlüssel und Satz; `document_item_gebinde_abbilder`). Änderungen an Warengruppe, Einheit oder Vorlage wirken
nur auf neue Belege. Jede der Stufen 2–10 prüft, dass gebuchte Belege und deren Abbilder unverändert bleiben.

## 7. Open-Source-Vergleich (Kurzfassung)

Aus Produktkenntnis; die Datenmodelle wurden für diese Analyse nicht erneut nachgelesen. Vor einer Übernahme
einzelner Muster ist die jeweilige Dokumentation zu prüfen.


- **ERPNext:** `Item Group` als Baum mit beliebiger Tiefe, `Item Variant` aus `Item Attribute`, `UOM Conversion`
  je Artikel, `Item Default` je Firma oder Lager.
- **Odoo:** `product.template` (Produktfamilie) und `product.product` (Variante), `product.category` als Baum,
  `uom.category`.
- **Tryton:** Produkt-Template und Produkt getrennt, Kategorien mehrfach zuordenbar.

Alle drei trennen Vorlage und bebuchbaren Artikel. Keines führt eine Rohwarengruppe mit Abrechnungsschema; diese
Ebene ist AMIC-spezifisch und in VALEO bereits vorhanden (J).
