---
title: M6 Spiegel-Belegabgleich Eingabevalidierung
type: reference
audience: [entwickler, agent, qa]
owner: Codex
status: aktiv
last_reviewed: 2026-12-27
version: 1.0.0
description: Nachweis für fehlerhafte Belegzeilen und eindeutige Summen im L3-Spiegelabgleich.
---

# Übergabe: M6-SPIEGEL-BELEG-EVIDENZ-20261227

Claim-Commit `3dcaf37eb3df059230d4c7847a17f7532395e6be`. Der eng begrenzte Slice betrifft nur den täglichen Belegabgleich und seine Tests. Die parallelen Arbeitspakete (Kasse, CRM, Einkauf) bleiben unberührt.

- Nicht endliche Dezimalwerte sowie nicht parsebare Datumsangaben werden vor Summen- und Zeitraumfortschreibung als Fehler erfasst.
- Leere Belegnummern und Wiederholungen derselben Kombination aus Belegart und Belegnummer werden abgewiesen. Eine bereits verarbeitete Referenz wird nicht nochmals berechnet. Die erste verarbeitete Zeile bleibt erhalten; ein Lauf mit Dubletten bleibt nicht abweichungsfrei.
- Gültige deutsche und ISO-Datumsangaben sowie ISO-Zeitanteile bleiben unterstützt. Optionale fehlende Beträge werden wie bisher behandelt; die vorherige Nullbetragskorrektur bleibt erhalten.
- Drei isolierte lokale Testgruppen mit Standardbibliothek und simuliertem Datenzugriff bestanden; Python-Syntax beider Dateien geprüft. Die echte pytest-/PostgreSQL-Prüfung wurde mangels autorisiertem Prüfstand nicht lokal ausgeführt. Sie ist über den PR nachzuziehen.

Nächster Schritt: PR-CI und erforderliche Reviews abwarten, danach main-CI prüfen. Der reale Spiegelmonat, die fachliche Abstimmung und der Monatsabschluss sind nicht durch synthetische Tests ersetzt. Keine neue Datenbank, kein Reset, keine Migration und keine Produktivschaltung.
