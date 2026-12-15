---
title: Artikelmodell Agrarhandel - Rahmen statt Sortiment
status: accepted
owner: Claude Code
type: adr
last_reviewed: 2026-12-10
---

# Artikelmodell Agrarhandel - Rahmen statt Sortiment

**Status:** Accepted (Nutzervorgabe 10.12.2026; wirksam mit dem Merge von PR #333)
**Datum:** 2026-12-10
**Analyse:** `docs/specs/stammdaten/artikelmodell-wettbewerbsanalyse-gap-20261210.md`

## Kontext

Der erste Wurf der Ersteinrichtung (#331) legte konkrete Artikel an, darunter Pfand, Lohnarbeiten und freie
Positionen. Die Wettbewerbsanalyse (AMIC A.eins, Business Central, POINT AGRAR21) zeigt: Etablierte Agrar-ERP
trennen Warengruppe, funktionale Gruppe, Artikelstamm/Vorlage und bebuchbaren Artikel. Ein mitgeliefertes Sortiment
passt zu keinem Landhandel. VALEO hat die AMIC-Warengruppenhierarchie, Mengeneinheitsgruppen, Bestandteile und
Rohwarengruppen bereits, aber nicht mit dem Artikel verbunden.

## Entscheidungen

1. **Die Ersteinrichtung legt keine Warenartikel an.** Sie bietet ein versioniertes, optionales Branchenprofil
   (Warengruppen) und die Standardrollen an. Waren entstehen aus Import, Katalog, Vorlage oder Kopie.
2. **Standardrollen lösen nur Systemfunktionen auf** (`articles.standardrolle`): Vorschlag übernehmen oder
   vorhandenen Artikel zuordnen, keine festen Nummern, keine Kunstartikel für Abzug, Steuer, Skonto oder Korrektur.
   Umgesetzt in #331/#332.
3. **Ein Artikel gehört genau einer Warengruppe** der vorhandenen dreistufigen Hierarchie an, per Fremdschlüssel
   statt Freitext. Funktionale Gruppen (Rabatt, Statistik, Kalkulation, Qualität, Kontenfindung, Disposition) sind
   eine eigene, generische Zuordnung je Gruppenart. Umgesetzt am 15.12.2026 (Plan Paket 2.2):
   `domain_shared.funktionale_gruppen` und `domain_inventory.artikel_funktionale_gruppen`; als erste Gruppenart
   kontiert die **Kontenfindungsgruppe** (Kontierungsregeln Agrar, Lagerkontenzuordnung, WE/RE-Strecke) statt des
   Freitexts `articles.warengruppe`.
4. **Kein Nummernduplikat je Lager.** Der Handelsartikel ist die Identität; lagerabhängige Werte hängen an der
   Artikel-Lager-Ausprägung (`artikel_lager_parameter`, SKU-Prinzip aus Business Central). Die AMIC-Regel „Alles,
   was je Lager abweichen könnte, gehört zur Ausprägung“ gilt, nur ohne zweite Artikelnummer.
5. **Einheiten über die Mengeneinheitsgruppe am Artikel** mit getrennten Einheiten für Bestand, Einkauf, Verkauf,
   EK-Preis, VK-Preis, Verpackung und Transport. Umrechnungen nur über den Mengeneinheitenstamm.
6. **Vorlagen mit Merkmalsprofil je Warengruppe** unterscheiden Identität, garantierte Spezifikation, Information,
   Chargen-Istwert, Vertrags-Sollwert und Abrechnungsparameter. Istwerte gehören zu Partie oder Charge, Sollwerte
   zum Kontrakt, Abrechnungsparameter zur Rohwarengruppe. Ein Laborwert erzeugt nie einen Artikel.
7. **Katalogprodukte sind eine eigene, nicht bebuchbare Ebene.** Die Übernahme erzeugt einen Handelsartikel mit
   Referenz auf den Katalog. Externe Produktdaten speisen nur den Katalog, und erst nach Prüfung der Nutzungsrechte.
8. **Branchenprofile sind versioniert, optional, mandantenspezifisch und idempotent;** sie überschreiben nie
   gepflegte Stammdaten. Belege behalten ihre Abbilder; Stammdatenänderungen wirken nur auf neue Belege.

## Konsequenzen

- Reihenfolge der PRs: Gap-Liste Abschnitt 5 der Analyse; zuerst die Warengruppe als Fremdschlüssel, dann das
  Branchenprofil.
- **Konsolidieren vor Neuentwicklung:** Einheiten, Verpackungen, Lieferantenreferenzen, Sperren, EAN, Chargen- und
  Bio-Kennzeichen werden zusammengeführt (Altlasten laut Abdeckungsmatrix vom 24.11.2026,
  `docs/design/artikelmodell-zuordnung-aeins-l3.md`), bevor neue Strukturen entstehen.
- `articles.warengruppe` (Freitext) und die Istwert-Spalten `articles.analyse_*` sind Altlast und werden in der
  Entwicklungsphase ersetzt statt kompatibel gehalten.
- Die Steuer von Zuschlägen als Nebenleistung entscheidet die Steuerfindung am Beleg, nicht der Artikel.
