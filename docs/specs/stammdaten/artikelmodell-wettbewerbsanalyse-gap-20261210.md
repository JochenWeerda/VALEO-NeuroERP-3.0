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
| B funktionale Gruppen | `domain_shared.preis_rabattgruppen` (Richtung EK/VK) ohne Artikelbezug; `partiegruppen`; keine Statistik-, Kalkulations-, Qualitäts-, Kontenfindungs- oder Dispositionsgruppen | **Lücke** |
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

## 4. Gaps und Reihenfolge

Nach Nutzen für den Landhandel und Abhängigkeit geordnet; jeder Punkt ist ein eigener PR.

1. **Warengruppen-Branchenprofil Agrarhandel** (A): versioniertes Profil mit 11 Hauptgruppen samt Ober- und
   Warengruppen, optional, mandantenspezifisch, idempotent; Gepflegtes wird nie überschrieben. Schritt im
   Ersteinrichtungs-Assistenten. Baut auf den vorhandenen Tabellen auf.
2. **Artikel → Warengruppe als Fremdschlüssel** (A): `articles.warengruppe_id`. Bestand per Migration über
   `gruppe_nr` zuordnen; nicht zuordenbare Werte werden ein Klärfall, kein stilles Leeren. Die Freitextspalte fällt
   danach weg (Entwicklungsphase).
3. **Mengeneinheitsgruppe am Artikel** (Einheiten): FK auf `artikel_mengeneinheitengruppen`, die Gruppe getrennt
   um EK-/VK-Preiseinheit, Verpackungs- und Transporteinheit erweitern. Beispiel: Einkauf t zu EUR/t, Bestand kg,
   Verkauf zu EUR/100 kg. Umrechnung nur über `app/core/agrar_units.py` bzw. den Mengeneinheitenstamm.
4. **Funktionale Artikelgruppen** (B): eine generische Zuordnung „Gruppenart × Gruppe × Artikel“ statt je Zweck
   einer Spalte. Gruppenarten Rabatt (vorhandene `preis_rabattgruppen` anbinden), Statistik, Kalkulation, Qualität,
   Kontenfindung, Disposition. Je Artikel höchstens eine Gruppe je Art.
5. **Artikelvorlagen mit Merkmalsprofil** (C): Vorlage je Warengruppe mit typisierten Merkmalen (Identität,
   garantierte Spezifikation, Info) samt Pflichtfeldern, Einheit, Wertebereich und Validierung. Chargen-Istwerte
   und Vertrags-Sollwerte bleiben an Partie und Kontrakt. Ein Laborwert erzeugt nie einen neuen Artikel.
   Zusammensetzung versioniert, vorhandene Bestandteile weiterverwenden.
6. **Katalogprodukte und Übernahme** (D): mandantenübergreifender Katalog, ohne Lagerbestand und nicht
   bebuchbar; die Übernahme erzeugt aus Katalogprodukt und Vorlage einen Handelsartikel, mit Referenz auf den
   Katalog (Business-Central-Muster). Keine Erzeugung aller theoretischen Variantenkombinationen.
7. **Lagerort-Ausprägung** (G): `artikel_lager_parameter` um Preis und Kostenstelle je Lager erweitern
   (SKU-Prinzip Artikel × Lager), keine Artikelnummernduplikate je Lager (anders als AMIC AR).
8. **Externe Produktdaten** (BVL, Bundessortenamt, GS1/GDSN, FiBL, Herstellerkataloge, L3): erst Prüfung der
   Nutzungsrechte und Schnittstellen. Sie speisen den Katalog (D), nie direkt den Handelsartikel.
9. **Altlast Istwerte am Artikel** (I): `articles.analyse_*` zu Partie und Qualitätsprotokoll verlagern.

Steuer: Zuschläge mit `nebenleistung` (Standardrollen) teilen den Satz der Hauptleistung. Das gehört in die
Steuerfindung (Waves A–F), nicht in den Artikel.

## 5. Schutz bestehender Belege

Belege tragen schon heute Abbilder ihrer Stammdaten (Docflow-Positionen: Artikelnummer, Einheit, Preisbezug,
Steuerschlüssel und Satz; `document_item_gebinde_abbilder`). Änderungen an Warengruppe, Einheit oder Vorlage wirken
nur auf neue Belege. Jede der Stufen 2–7 prüft, dass gebuchte Belege und deren Abbilder unverändert bleiben.

## 6. Open-Source-Vergleich (Kurzfassung)

Aus Produktkenntnis; die Datenmodelle wurden für diese Analyse nicht erneut nachgelesen. Vor einer Übernahme
einzelner Muster ist die jeweilige Dokumentation zu prüfen.


- **ERPNext:** `Item Group` als Baum mit beliebiger Tiefe, `Item Variant` aus `Item Attribute`, `UOM Conversion`
  je Artikel, `Item Default` je Firma oder Lager.
- **Odoo:** `product.template` (Produktfamilie) und `product.product` (Variante), `product.category` als Baum,
  `uom.category`.
- **Tryton:** Produkt-Template und Produkt getrennt, Kategorien mehrfach zuordenbar.

Alle drei trennen Vorlage und bebuchbaren Artikel. Keines führt eine Rohwarengruppe mit Abrechnungsschema; diese
Ebene ist AMIC-spezifisch und in VALEO bereits vorhanden (J).
