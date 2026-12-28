---
title: Verkauf – Lieferscheinmengen je Auftragsposition abgleichen
type: reference
audience: [entwickler, agent, qa]
owner: Codex
status: aktiv
last_reviewed: 2026-12-27
version: 1.0.0
description: Prüfstand und nächste Abnahme für M4-VK-LIEFERABGLEICH-20261227.
---

# M4-VK-LIEFERABGLEICH-20261227

M4-VK-LIEFERABGLEICH-20261227 ergänzt M7-HANDBUCH-ABGLEICH-20261227 im selben Zweig. Die Abgleichliste verwendet jetzt DocFlow für freigegebene Aufträge einschließlich vollständig zugeordneter Positionen. Entwürfe zählen als zugeordnet. Dies ist kein Nachweis der physischen Auslieferung. Die bisherige Restmengenliste bleibt auf offene Positionen begrenzt. Zwei Leserechte am neuen Endpunkt, keine Migration. Verkaufsanleitung aktualisiert, Einkaufsbeispiel unverändert.

Lokal Python-Kompilierung, isolierte Spalten- und Parameterprüfung sowie zwei Dokumentationstests erfolgreich. SQLAlchemy und Prüfstand fehlen lokal. Nächster Schritt: PostgreSQL-Verhaltenstest und Maskenvertrag in CI prüfen, danach Sichtprüfung mit Teilzuordnung und Storno.


## Generierte Verträge am Stand c0a212a1

OpenAPI ergänzt genau den Leseendpunkt für den Lieferscheinabgleich. Der Maskenkatalog und das Agent-Manifest verwenden Titel und Datenquelle der Abgleichmaske. Die drei Handbuchtests und der Agent-Handbuch-Check waren lokal grün. Die fachliche Browserabnahme und die PostgreSQL-Prüfung bleiben beim bestehenden Prüfstand.

28.12.2026: Die beiden Fehler im PostgreSQL-Quality-Gate 52200354359 betrafen veraltete Generatorausgaben. Studio-Katalog zuerst und danach Verkaufs-Abnahmeblatt samt Übersicht erzeugt. Beide Generatorchecks bestanden. Der Abgleich fällt aus der Liste generischer Platzhalter. Die fachliche Sichtprüfung bleibt offen.
