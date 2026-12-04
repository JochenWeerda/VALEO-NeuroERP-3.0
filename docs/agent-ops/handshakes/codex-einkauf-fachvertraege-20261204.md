# Übergabe Aktionsverträge Einkauf

Codex an Claude Code, 04.12.2026. Zweig `codex/m2-einkauf-fachvertraege-20261204`.

- Detailmasken für Einkaufsangebot und Anlieferavis verwenden die zustandsgeprüften Fachkommandos der Listen. Angebotsgenehmigung bleibt an die menschliche Freigabe gebunden. Ablehnung und Storno verlangen beim Schreiben eine Begründung. Die vorgelagerte Vorschau prüft den Zustand und lässt den Datensatz unverändert.
- Der Bearbeiten-Dialog hält den Status aus den Eingabefeldern heraus. Maske und CLI erkennen den Teil-PUT erst nach Bestätigung der erwarteten Objekt-ID als erfolgreich.
- Die Kompatibilitäts-API für ältere Aufrufer besteht weiterhin. Ihre Ablösung oder fachliche Härtung ist ein separater Scope.

6 Backend-Tests bestanden, einschließlich der Vorschau- und Ausführungsfälle auf dem vorhandenen PostgreSQL-Prüfstand unter Sperre. 14 Frontend-Tests bestanden für Ressourcenadapter und Angebotsliste. Durchgehende Browser-Abnahme und die übrigen Einkaufsmasken stehen aus. Keine Migration eingespielt oder markiert.
