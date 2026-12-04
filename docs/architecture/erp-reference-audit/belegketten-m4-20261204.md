---
title: Referenz-Audit der Belegketten für M4
type: reference
audience: [qa, entwickler, betrieb]
owner: Codex
status: aktiv
last_reviewed: 2026-12-04
description: Vergleich von Verkauf, Einkauf und Lager mit ERPNext und metasfresh sowie nachprüfbare Abnahmelücken.
---

# Referenz-Audit der Belegketten für M4

Prüfstand des Audits ist VALEO `main` auf `8e1281b85`. Die Feststellungen stützen sich auf Quelltext und vorhandene Prüfverträge. Die Referenzsysteme wurden anhand ihrer Herstellerdokumentation verglichen. Für dieses Audit wurden weder Referenzsysteme betrieben noch vollständige VALEO-Browserketten ausgeführt. Vorhandene Tests sind Nachweisstellen für die Integration, keine neuen Laufprotokolle.

## Abdeckung der Maskenaktionsprüfung

Auf dem geprüften Hauptzweig wurden alle 260 Einträge der vier Domänengruppen im generierten Aktionskatalog auf deklarierte Kommando-Endpunkte geprüft. Von 102 Endpunkten stimmen HTTP-Methode und Pfadform bei 89 direkt mit OpenAPI überein. Zehn Lageraktionen lösen über die dort dokumentierten Werte von `{action_key}` auf. Die drei Avisaktionen im Einkauf lösen über den freien `{action}`-Parameter auf und sind Gegenstand der Übergabe auf `codex/m2-einkauf-fachvertraege-20261204`.

| Domänengruppe | Masken im Katalog | Aktionen | Kommando-Endpunkte | Ohne Kommando-Endpunkt |
|---|---:|---:|---:|---:|
| Logistik, Fuhrpark und Transporte | 21 | 48 | 24 | 24 |
| Lager und Inventory | 46 | 61 | 36 | 25 |
| Einkauf | 30 | 103 | 37 | 66 |
| Verkauf, Sales und Vertrieb | 16 | 48 | 5 | 43 |

Der Katalog enthält auch Navigation, Formulareinstiege und Exporte. Die Endpunktprüfung belegt die strukturelle Erreichbarkeit. Die vollständige Zuordnung von Eingaben, Validierung und nachweisbarer Schreibwirkung je Aktion ist weiterhin offen. [Aktionskatalog](../../../services/ki-usability/app/data/screen_mask_actions.json), [OpenAPI](../../schnittstellen/openapi.json).

## Verkauf von Angebot bis Zahlung

ERPNext verbindet Angebot, Auftrag, Lieferschein, Rechnung und Zahlung. Teillieferung und Teilfakturierung werden getrennt nachgehalten. Bei Rechnung aus einem Lieferschein bleibt dessen Lagerbewegung die einzige Bewegung für die Lieferung. metasfresh lässt versandfähige Auftragszeilen in der Versanddisposition und fakturierbare Zeilen unter den Rechnungskandidaten auswählen und bietet einen dokumentierten Gegenlauf für falsche Rechnungen. [ERPNext-Auftrag](https://docs.frappe.io/erpnext/sales-order), [ERPNext-Lieferschein und Faktura](https://docs.frappe.io/erpnext/invoice-from-sales-order-or-delivery-note), [metasfresh-Versand](https://docs.metasfresh.org/webui_collection/EN/Ship_SalesOrder.html), [metasfresh-Faktura](https://docs.metasfresh.org/webui_collection/EN/Invoice_SalesOrder.html), [metasfresh-Rechnungsstorno](https://docs.metasfresh.org/webui_collection/EN/Invoice_reverse_correct).

VALEO hat in DocFlow Quellbeziehungen bis zur Position. Die vorhandenen Szenarien prüfen Teilmengen, Überlieferung, parallele Umwandlung und erneute Freigabe fakturierbarer Mengen nach Rechnungsstorno. Die Kommissionierung prüft den einmaligen Abgang separat. Das Abnahmeblatt führt die fehlende zusammenhängende Bedienung bis zur gebuchten Rechnung sowie die Sammelfakturierung. Die Belegkette soll zusätzlich den zugehörigen offenen Posten, die Zahlungszuordnung und einen Stornobeleg mit Gegenwirkung nachweisen. [Auftragskette](../../../tests/test_o2c_kette_docflow.py#L120), [Teilmengen und Wiederholung](../../../tests/test_docflow_teilmengen_statushistorie.py#L126), [Kommissionierung](../../../tests/test_lieferschein_pickliste_docflow.py#L87), [M4-Abnahme Verkauf](../../abnahme/domaenen/verkauf.md).

## Einkauf von Bedarf bis Lieferantenzahlung

ERPNext dokumentiert Bedarf, Anfrage, Angebot und Bestellung als Beschaffungsvorstufen. Wareneingang und Rechnung wirken getrennt auf Menge und Verbindlichkeit. Teil- und Minderlieferungen, QS, Retouren und eine konfigurierte Direktrechnung sind eigene Pfade. metasfresh führt Bestellpositionen über Wareneingangskandidaten und Handling Units zu Rechnungskandidaten. Das ist der Vergleichsmaßstab für die sichtbare Auswahl des nächsten Schrittes. [ERPNext-Beschaffungszyklus](https://docs.frappe.io/erpnext/procurement-cycle-overview), [ERPNext-Wareneingang](https://docs.frappe.io/erpnext/purchase-receipt), [ERPNext-Eingangsrechnung](https://docs.frappe.io/erpnext/purchase-invoice), [metasfresh-Wareneingang](https://docs.metasfresh.org/webui_collection/EN/CreateGoodsReceipt.html), [metasfresh-Eingangsrechnung](https://docs.metasfresh.org/webui_collection/EN/CreatePurchaseInvoice.html).

VALEO hat eine Bestellung–Avis–Wareneingang-Kette und prüft Teilmengen, Wiederholung und ein fremdes Lager. Ein separater PostgreSQL-Prüfvertrag deckt Teilanlieferung, Rechnung, Preisabweichung sowie Ausblendung stornierter Wareneingänge ab. Die sichtbare Abgleichsmaske lädt jedoch Einkaufsanfragen. Der automatische Match bewertet Mengenabweichungen je Bestellposition und den fakturierten Gesamtwert. Er persistiert die vom Client gelieferten Beleg-IDs und den Bearbeiter, ohne sie im Handler mit den ermittelten Belegen und dem angemeldeten Akteur abzugleichen. Die Zahlungszuordnung und die Abstimmung des Zwischenkontos gehören zur Integration mit M3. [Avis und Lagerzugang](../../../tests/test_docflow_wareneingang_lagerzugang.py#L168), [Drei-Wege-Prüfvertrag](../../../tests/test_drei_wege_abgleich_docflow.py#L72), [Matchberechnung](../../../app/services/procurement_match_service.py#L368), [Matchpersistenz](../../../app/api/v1/endpoints/procurement_match.py#L160), [Abgleichsmaske](../../../app/core/screen_definitions_domain_batch15.py#L77), [M4-Abnahme Einkauf](../../abnahme/domaenen/einkauf.md).

## Lager vom Zugang über Umlagerung bis Inventur und Storno

ERPNext ordnet Bewegungen einem Quellbeleg zu und zeigt Mengen und Werte im Bestandsbuch. Ein Transfer kann ein Transitlager verwenden. Inventur erfasst den tatsächlichen Bestand zu einem Stichtag, und Gegenbuchungen erhalten die ursprünglichen Einträge. metasfresh führt räumlich bewegliche Handling Units, Lagerorte und physische Zählung über das Material Cockpit. Daran lässt sich in VALEO prüfen, ob eine Charge oder Transporteinheit über Lagergrenzen durchgängig identifizierbar bleibt. [ERPNext-Bewegung](https://docs.frappe.io/erpnext/stock-entry), [ERPNext-Bestandsbuch](https://docs.frappe.io/erpnext/stock-ledger), [ERPNext-Inventur](https://docs.frappe.io/erpnext/stock-reconciliation), [ERPNext-Gegenbuchung](https://docs.frappe.io/erpnext/immutable-ledger-in-erpnext), [metasfresh-Umlagerung](https://docs.metasfresh.org/webui_collection/EN/Inventory_movement.html), [metasfresh-Inventur](https://docs.metasfresh.org/webui_collection/EN/Physical_inventory_create_HUs.html).

VALEO prüft den Lagerzugang erst beim Einlagern, die Gegenbewegung beim Storno und den gleitenden Durchschnitt am Stichtag. Bewertete Korrekturen können einen Hauptbuchentwurf erzeugen. Das Lager-Abnahmeblatt ist an dieser Stelle zu präzisieren, weil seine Aussage zu ausschließlich mengenmäßiger Korrektur den neueren Testvertrag zum Bewertungsentwurf nicht abbildet. Der Transfer schreibt dagegen direkt zwei Bewegungen pro Zeile mit Einheit `t` und Bediener `system`. Der Handler hat vor den Inserts weder eine Zustands- noch eine Quellbestandsprüfung. [Einlagern und Storno](../../../tests/test_docflow_wareneingang_lagerzugang.py#L78), [Stichtagsbewertung](../../../tests/test_bestandsbewertung.py#L61), [Bewerteter Korrekturentwurf](../../../tests/test_bestandsbewertung_buchung.py#L83), [Transfer-Schreibweg](../../../app/api/v1/endpoints/warehouse_transfers.py#L238), [M4-Abnahme Lager](../../abnahme/domaenen/lager.md).

## Priorisierte Befunde und Abnahmekriterien

| Prio | Befund | Abnahmekriterium |
|---|---|---|
| P0 | **Lagertransfer kann wiederholt neue Bewegungen anstoßen.** Zustands- und verfügbare Mengenprüfung fehlen im Schreibhandler. [Transfer](../../../app/api/v1/endpoints/warehouse_transfers.py#L238) | Zwei parallele Buchungen desselben Transfers liefern genau ein Paar je Position. Bei Unterbestand bleiben beide Lager unverändert. Artikel, Charge, Einheit und Urheber entsprechen dem Auftrag. |
| P0 | **Gespeicherter Einkaufsabgleich kann falsche Belege oder einen vorgegebenen Bearbeiter ausweisen.** [Eingabe und Persistenz](../../../app/api/v1/endpoints/procurement_match.py#L134) | IDs werden aus der gefundenen Kette abgeleitet und gegen Mandant und Belegzuordnung geprüft. Der Urheber kommt aus dem Token. Jede Erfolgsmeldung referenziert einen tatsächlich gespeicherten Abgleich. |
| P0 | **Dauerauftrag-Auslösung kann Belegnummer und OP ohne kanonische Rechnung erzeugen.** Der Handler legt eine Ausführung an, schreibt danach separat einen OP und verschluckt dort Fehler. [Startpfad](../../../app/api/v1/endpoints/dauerauftraege.py#L228) | Ein Fälligkeitstermin erzeugt genau eine nachvollziehbare DocFlow-Rechnung. Der OP wird am kanonischen Buchungsschritt erzeugt. Fehler lassen Termin, Beleg und OP in einem definierten, wiederholbaren Zustand. Übergabe an Verkauf und Fibu. |
| P1 | **EK-07 zeigt keinen Drei-Wege-Abgleich.** [ScreenDefinition](../../../app/core/screen_definitions_domain_batch15.py#L77) | Die Maske zeigt Bestell-, Wareneingangs- und Rechnungszeilen, Restmengen, Wertabweichung, Toleranz und Quelle. Zwei gegenläufige Positionspreisabweichungen werden auch bei gleicher Gesamtsumme angezeigt. |
| P1 | **EK-05 und VK-05 haben keine belegte Mehrquellenfakturierung.** [Einkauf](../../abnahme/domaenen/einkauf.md#luecken), [Verkauf](../../abnahme/domaenen/verkauf.md#luecken) | Zwei kompatible Teilbelege werden zu einer Rechnung mit getrennten Positionsquellen. Ein zweiter Lauf erzeugt kein Duplikat. Fremde Partner und stornierte Quellen bleiben ausgeschlossen. |
| P1 | **VK-10 zeigt Kunden statt unerledigter Positionen.** [Rückstandsmaske](../../../app/core/screen_definitions_domain_batch15.py#L2721) | Eine Auftragsposition mit 100 bestellt und 60 geliefert zeigt 40 offen. Der Sprung öffnet den Auftrag. Storno und genehmigter Restabschluss aktualisieren die Liste nachvollziehbar. |
| P1 | **LG-09/LG-10 brauchen einen durchgehenden FEFO- und Herkunftsnachweis.** Der gelesene FEFO-Test prüft die Auswahl mit Testattrappen. [FEFO-Prüfvertrag](../../../tests/test_spec_p1_08_lot_fefo_pick.py#L51), [Lager-Abnahme](../../abnahme/domaenen/lager.md) | Zwei reale Chargen mit unterschiedlichen MHD werden in der richtigen Reihenfolge entnommen. Gesperrte Charge bleibt unberührt. Vom Lieferanten bis zur Kundenlieferung sind Ursprungscharge und Bewegungsbelege erreichbar. |
| P1 | **LG-04/LG-07 müssen Menge und Wert gemeinsam nachweisen.** [Korrekturentwurf](../../../tests/test_bestandsbewertung_buchung.py#L83), [Lager-Abnahme](../../abnahme/domaenen/lager.md) | Eine Differenz wird mit Einheit, Charge und Bewertungsstichtag gebucht. Der Wert stimmt mit dem Hauptbuchentwurf überein. Fehlende Bewertung bekommt einen erklärten Status und eine nachverfolgbare Wiedervorlage. |
| P1 | **VK-01 bis VK-08 fehlen als gemeinsame Browserkette bis Zahlung und Rückabwicklung.** [Verkaufs-Abnahme](../../abnahme/domaenen/verkauf.md) | Eine Bedienperson erstellt Auftrag, zwei Teillieferungen und Rechnung, ordnet eine Teilzahlung zu und storniert einen gebuchten Teil. Beleggraph, Lagerjournal, Forderung und Gegenbuchung sind über dieselben IDs prüfbar. |
| P1 | **EK-01 bis EK-07 fehlen als gemeinsamer Browsernachweis bis Verbindlichkeit und Zahlung.** [Einkaufs-Abnahme](../../abnahme/domaenen/einkauf.md) | Bestellung und zwei Teillieferungen laufen mit QS, Rechnungsabweichung, dokumentierter Freigabe, Zahlung und Retoure. Lagerbestand, Wareneingangs-Zwischenkonto und Verbindlichkeit lassen sich über dieselben Beleg- und Positions-IDs abstimmen. |

Für eine M4-Abnahme werden je Kette Browserprotokoll, Commit-SHA, synthetische Beleg- und Positions-IDs, Rollen und Vorher-/Nachher-Salden aufbewahrt. Wiederholung, Fremdmandant und verweigerte Rolle gehören zum selben Laufvertrag. Die drei P0-Befunde betreffen Integrität und sind vor einem Produktivnachweis aufzulösen oder durch eine belegte Sperre zu isolieren.
