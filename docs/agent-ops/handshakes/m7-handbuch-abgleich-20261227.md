---
title: Handbuch – Liefermengen und Rechnungsdifferenzen prüfen
type: reference
audience: [entwickler, agent, qa]
owner: Codex
status: aktiv
last_reviewed: 2026-12-27
version: 1.0.0
description: Prüfstand und nächste Abnahme für M7-HANDBUCH-ABGLEICH-20261227.
---

# M7-HANDBUCH-ABGLEICH-20261227

Die Verkaufsmaske nutzt laut screen_definitions_domain_batch15.py die Rahmenauftragsliste ohne Mengenabgleich. Das Handbuch trennt die Statusauskunft vom manuellen Belegvergleich. Einkauf mit synthetischem Beispiel für fehlende Wareneingänge. Zwei lokale Regressionstests bestanden. Nächster Schritt ist die Sichtprüfung beider Listen und die fachliche Prüfung der Verkaufsdatenquelle. Alte Bilder bleiben im Bestand und werden in diesen Abschnitten bis zur Neuaufnahme ausgeblendet.
