---
title: Einheitlicher Kalkulationspreisbezug und Saatgut nach Einheiten
status: active
owner: Claude Code
type: spec
last_reviewed: 2026-12-12
---

# Einheitlicher Kalkulationspreisbezug und Saatgut nach Einheiten

**Auftrag:** Verbindliche fachliche Korrektur des Nutzers vom 10.12.2026. Sie ersetzt widersprechende Aussagen in
`artikelmodell-wettbewerbsanalyse-gap-20261210.md` (Gap 4 „Einheiten, Gebinde und Preisbezug konsolidieren“).
Ergänzung derselben Nachricht: **Mengeneinheiten sind anpassbare Vorschläge bei der Anlage der Stammdaten.**

## 1. Fachliche Regeln

1. **Einkaufs- und Verkaufspreisbezug sind standardmäßig identisch** (Kalkulationspreisbezug des Artikels). Nur so
   lassen sich EK, Einstandspreis, VK und Spanne direkt vergleichen. Die Bestellmenge ist unabhängig vom Preisbezug.

   | Warengruppe | Menge EK/VK | Kalkulationspreisbezug |
   |---|---|---|
   | Düngemittel lose, Futtermittel lose | t | EUR/dt |
   | Futtermittel Sackware | Sack | EUR/dt |
   | Mineralfutter | kg | EUR/dt |
   | Getreide | t | EUR/t |
   | Pflanzenschutz flüssig / fest | l / kg | EUR/l / EUR/kg |
   | Klassisches Z-Saatgetreide (Linienzüchtung) | kg, auch als Sack oder Big Bag | EUR/dt |
   | Saatmais, Hybridgetreide, Hybrid-/Linienraps | EH | EUR/EH |

2. **Preisebenen** werden getrennt geführt: Originalpreisbezug des Lieferanten, Preisbezug des Belegs,
   Kalkulationspreisbezug des Artikels, normierter EK, Einstandspreis (normierter EK plus Beschaffungsnebenkosten wie
   Fracht und Maut; **tatsächlich** aus Belegen und **kalkulatorisch** aus Vorgaben), normierter VK, Preisbezug des
   Verkaufsbelegs. Fakturiert ein Lieferant in EUR/t, wird nachvollziehbar auf den Kalkulationspreisbezug umgerechnet.
3. **Kennzahlen:** Rohertrag je Preiseinheit und je Position, Handelsspanne in % vom VK, Kalkulationsaufschlag in %
   vom Einstandspreis. Beispiel Dünger: EK 285 EUR/t ergibt 28,50 EUR/dt; mit 15 EUR/t Fracht ist der Einstand
   30,00 EUR/dt. Bei VK 33,50 EUR/dt beträgt der Rohertrag 3,50 EUR/dt (35 EUR/t), die Spanne 10,45 % und der
   Aufschlag 11,67 %.
4. **Die Margenkontrolle steht direkt in Artikelmaske, Angebot und Auftragserfassung**, nicht erst im Reporting, und
   nur für berechtigte Mitarbeiter.
5. **Saatgut nach Einheiten (EH)** gibt es nicht nur bei Mais, sondern auch bei Hybridgerste (z. B. HYVIDO),
   Hybridroggen, -weizen, -triticale, Hybrid- und Linienraps. Eine EH hat **keine globale Kornzahl**. Sie hängt von
   Artikel, Züchter und gegebenenfalls Verpackung ab (BVO: Definition je Züchter verschieden). Unterschieden werden
   physische Kornzahl je EH, garantierte keimfähige Körner je EH, tatsächliche Keimfähigkeit, Tausendkorngewicht
   (TKG), tatsächliches Nettogewicht je EH sowie EH je Sack, Big Bag und Palette.
6. **Bestand wird in EH geführt**, das Gewicht ergänzend für Logistik, Fracht und Disposition. EH → kg ist
   **chargen- bzw. partienabhängig** (TKG, Keimfähigkeit) und steht nie als fester Faktor im globalen
   Mengeneinheitenstamm. Rechenweg bei Bezug auf keimfähige Körner: Gewicht je EH = Körner je EH ÷ Keimfähigkeit ×
   TKG ÷ 10⁶ kg (900.000 ÷ 0,95 × 42 g ÷ 10⁶ = 39,79 kg).
7. **Unveränderbarkeit:** Gebuchte Belege behalten Mengen-, Umrechnungs- und Preisbezugs-Abbilder. Spätere
   Stammdatenänderungen wirken nur auf neue Belege.
8. **Vorschläge statt Vorgaben:** Mengeneinheitsgruppe und Kalkulationspreisbezug werden bei der Artikelanlage
   vorgeschlagen, etwa aus der Warengruppe, und sind am Artikel anpassbar.

### Ergänzung zu Phase B vom 12.12.2026

Bei **Hybridgetreide mit Keimzahlgarantie** ist die garantierte Anzahl keimfähiger Körner je EH die
vertragliche Bezugsgröße. Die physische Kornzahl und die gemessene Keimfähigkeit der Partie bleiben
getrennte Angaben. Maßgeblich ist die Deklaration des konkreten Artikels.

Bei **klassischem Z-Saatgetreide aus Linienzüchtung** wird die Menge nach Gewicht geführt. Ein Sack
mit 25 kg und ein Big Bag mit 500 kg sind Beispiele für artikelbezogene Gebinde. Einkauf und Verkauf
dürfen in Gebinden erfasst werden. Bestand in kg und Preisbezug in EUR/dt ergeben sich aus dem
Nettogewicht. Für diese Umrechnung sind weder Kornzahl je EH noch TKG oder Keimfähigkeit erforderlich.
Die Partiedaten bleiben für Qualitätsnachweis und Aussaatberatung erhalten.

## 2. Bestand (Konsolidieren vor Neuentwicklung)

| Baustein | Vorhanden | Verwendung im Plan |
|---|---|---|
| Mengeneinheitsgruppe | `domain_shared.artikel_mengeneinheitengruppen` (bestand_, ek_, vk_einheit, **eine** preis_einheit) | wird Träger des Kalkulationspreisbezugs; per FK an den Artikel; Vorschlag je Warengruppe |
| Mengeneinheitenstamm | `artikel_mengeneinheiten` (Umrechnung, `preisbezug_einheit`/`_menge`, Faktorherkunft a.eins) | bleibt global ohne EH→kg-Faktor |
| Gebindefaktoren | `artikel_gebindefaktoren` (Stufe je Artikel) | EH je Sack, Big Bag, Palette |
| Rechenkern | `app/core/agrar_units.py`: `ArtikelEinheiten`, **`ChargenEinheiten`** (chargenabhängige Faktoren) | Normierung der Preise; EH→kg je Partie |
| Saatgutpartie | `domain_agrar.saatgut_partien` (`tkg_gramm`, `keimfaehigkeit_prozent`) | Istwerte für EH→kg |
| Aussaatstärke | `domain_agrar.agrar_saatgut.aussaatstaerke` (kg/ha) | Saatgutberatung (EH/ha) wiederverwenden |
| Preisbezug am Beleg | `document_items.price_unit_quantity` (#193), Abbilder an Docflow-Positionen | Originalbezug und normierter Preis als Abbild |
| Rohertrag | `app/finance/rohertrag_vorgang.py` (erwartet, vorläufig, endgültig) | Quelle der Margenanzeige; keine zweite Rechnung |
| Nebenkosten | Standardrollen `fracht`, `maut`, `energiezuschlag` (#332) | Bestandteile des Einstandspreises |
| Redundanz | `articles.einheit_preiseinheit` (Text), `article_units` (nur `create_all`), `articles.gebinde_*`, `artikel_verpackungen` | ablösen bzw. zusammenführen |

## 3. PR-Folge

1. **Mengeneinheitsgruppe am Artikel, Vorschlag aus der Warengruppe:** `articles.mengeneinheitengruppe_id` (FK im
   Mandanten), Vorschlag `warengruppen.mengeneinheitengruppe_id`. Das Branchenprofil schlägt Gruppen vor (Tabelle in
   1.1, „Saatgut nach EH“). Der Preisbezug kommt aus der Gruppe, abweichend am Artikel möglich. Ablösung von
   `einheit_preiseinheit`.
2. **Preisnormierung und Einstandspreis:** Umrechnung über `agrar_units` (Lieferantenbezug → Kalkulationsbezug) mit
   Rechenweg am Beleg (Abbild). Einstandspreis = normierter EK + zugeordnete Nebenkosten (tatsächlich) bzw.
   Vorgaben (kalkulatorisch).

   *Stand 14.12.2026:* Rechenkern `app/core/preisbezug.py` (Normierung mit Rechenweg, Einstand, Rohertrag, Spanne,
   Aufschlag; Version `preisbezug-1`), Stammanbindung `app/services/preisbezug_position.py` (Kalkulationsbezug aus
   Gruppe oder Artikel, Gebinde über `gebinde_aufloesung`), Abbild `document_items.preisbezug` aus allen
   Docflow-Schreibwegen, ab Buchung per Trigger festgeschrieben. Der tatsächliche Einstand liest die D-Positionen
   mit Behandlung `anschaffungsnebenkosten` (wie `rohertrag_vorgang`). Offen: Ablage kalkulatorischer
   Nebenkostenvorgaben (der Kern rechnet sie bereits), Anzeige in den Masken (PR 3).
3. **Margenanzeige** in Artikelmaske, Angebot und Auftrag: EK, Einstand, VK im selben Preisbezug, Rohertrag, Spanne,
   Aufschlag; Recht für die Sicht auf EK und Marge.

   *Stand 14.12.2026 (Backend):* Nebenkostenvorgaben `domain_inventory.nebenkostenvorgaben` (je Artikel oder
   Warengruppe, Artikel ersetzt Gruppe je Art, je Ziel und Art eine aktive Vorgabe, deaktivieren statt löschen).
   `app/services/margenkontrolle.py`: Kalkulation des Artikels (Stamm-EK und -VK, normiert, plus Vorgaben) und Marge
   des Belegs je Warenposition und als Summe; kalkulatorischer Einstand aus dem Stamm-EK, nicht aus dem gleitenden
   Durchschnitt (der enthält tatsächliche Kosten, Vorgaben würden doppelt zählen). Wege unter
   `/api/v1/margenkontrolle/…`; lesen mit der neuen Fachrolle `MARGE_LESEN`, dem Einkauf, dem Controlling oder der
   Leitung, Vorgaben pflegen Einkauf und Controlling. Anzeige: Register Kalkulation in der Artikelmaske, Register
   Marge in Angebot und Auftrag (14.12.2026). Artikellesewege, Lieferanten-EK, Positionskontext, Scan und Listenexport
   leeren den Einkaufspreis ohne diese Sicht; wer ihn nicht sieht, kann ihn beim Speichern nicht überschreiben.
4. **Saatgut nach EH:** Artikelmerkmale Kornzahl je EH und Bezugsbasis (physisch oder keimfähig); EH je Gebinde über
   Gebindefaktoren; Partie liefert TKG und Keimfähigkeit an `ChargenEinheiten` (EH → kg); Bestand in EH, Gewicht
   ergänzend. Umgesetzt 14.12.2026: Deklaration am Artikel (nur bei Bestand in EH), Partiewerte an der Charge
   (`inventory_lots`, ergänzend aus der Saatgutpartie), Abbild `document_items.saatgut` ab Buchung festgeschrieben
   (`app/services/saatgut_position.py`); Abnahmetests 3–8, 10–13 in `tests/test_saatgut_eh_e2e.py`.
5. **Saatgutberatung:** EH/ha, Bedarf je Fläche, Kosten/ha, Gewicht/ha, auf Verkaufseinheiten gerundet, auf Basis
   der vorhandenen Aussaatstärke.
   Umgesetzt 14.12.2026: `app/services/saatgutberatung.py`, Weg `GET /api/v1/saatgutberatung/{artikel}`, Register
   „Saatgutberatung“ in der Artikelmaske; Abnahmetest 9 in `tests/test_saatgutberatung.py`.
6. **Ablösung der Redundanzen** (Abschnitt 2, letzte Zeile).
   Umgesetzt 14.12.2026: `articles.einheit_typ/einheit_faktor/gebinde_groesse/gebinde_einheit`,
   `domain_shared.artikel_verpackungen` (Weg, Masken) und `domain_inventory.article_units` entfernt
   (Migration `artikel_redundanzen_20261214`, hält bei vorhandenen Werten an).

## 4. Abnahmetests (E2E, Prüfstand)

| Nr. | Fall | PR |
|---|---|---|
| 1 | Düngemittel: Einkauf EUR/t, Verkauf EUR/dt, Normierung und Marge | 2, 3 |
| 2 | Futtermittel mit Fracht, Maut und weiteren Nebenkosten | 2 |
| 3 | Hybridgerste, 900.000 keimfähige Körner je EH | 4 |
| 4 | Hybridgerste anderer Lieferant, 500.000 physische Körner je EH | 4 |
| 5 | Zwei Partien desselben Artikels, verschiedene TKG und Keimfähigkeit | 4 |
| 6 | Einkauf und Verkauf in EH mit ergänzender Gewichtsführung | 4 |
| 7 | Hybridraps und Hybridroggen mit verschiedenen EH-Definitionen | 4 |
| 8 | Big Bag mit mehreren EH | 4 |
| 9 | Saatgutkosten je Hektar bei verschiedenen EH-Definitionen | 5 |
| 10 | Unveränderbarkeit gebuchter Mengen-, Umrechnungs- und Preisbezüge | 1–4 |
| 11 | Z-Liniengetreide, 4 Säcke à 25 kg ergeben 100 kg und 1 dt Abrechnungsmenge, ohne EH-Angabe | 4 |
| 12 | Z-Liniengetreide, 1 Big Bag à 500 kg und 20 Säcke à 25 kg ergeben jeweils 5 dt und bei gleichem EUR/dt denselben Warenwert | 4 |
| 13 | Hybridgetreide, 2 EH à 900.000 garantiert keimfähige Körner ergeben 1.800.000 garantiert keimfähige Körner, auch bei unterschiedlichem Partiegewicht | 4 |

## 5. Quellen (laut Nutzervorgabe; vor Übernahme von Werten nachlesen)

- AMIC a.eins Onlinehilfe, Mengeneinheitsgruppen: <https://www.amic.de/hilfe/_zuordnungzumartikelm.htm>
- Bundesverband der VO-Firmen, Positionen: <https://bvo-saaten.de/ueber-uns/positionen/>
- Saatgut 2000, Verpackung: <https://saatgut2000.de/verpackung/>
- Syngenta HYVIDO Aussaatrechner: <https://www.syngenta.ch/pflanzenbau/getreide-hyvido-aussaatrechner>

Die EH-Definitionen der Nutzervorgabe (z. B. Mais 80.000 Körner, Hybridgerste 900.000 keimfähige Körner) sind
Beispiele. Sie dienen als Testdaten und werden nicht als Stammdatenvorgabe hinterlegt.
