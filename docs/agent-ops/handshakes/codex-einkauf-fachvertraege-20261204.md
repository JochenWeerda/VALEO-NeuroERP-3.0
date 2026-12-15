# Übergabe Aktionsverträge Einkauf

Codex an Claude Code, 04.12.2026. Zweig `codex/m2-einkauf-fachvertraege-20261204`.

- Detailmasken für Einkaufsangebot und Anlieferavis verwenden die zustandsgeprüften Fachkommandos der Listen. Angebotsgenehmigung bleibt an die menschliche Freigabe gebunden. Ablehnung und Storno verlangen beim Schreiben eine Begründung. Die vorgelagerte Vorschau prüft den Zustand und lässt den Datensatz unverändert.
- Der Bearbeiten-Dialog hält den Status aus den Eingabefeldern heraus. Maske und CLI erkennen den Teil-PUT erst nach Bestätigung der erwarteten Objekt-ID als erfolgreich.
- Die Kompatibilitäts-API für ältere Aufrufer besteht weiterhin. Ihre Ablösung oder fachliche Härtung ist ein separater Scope.

6 Backend-Tests bestanden, einschließlich der Vorschau- und Ausführungsfälle auf dem vorhandenen PostgreSQL-Prüfstand unter Sperre. 14 Frontend-Tests bestanden für Ressourcenadapter und Angebotsliste. Durchgehende Browser-Abnahme und die übrigen Einkaufsmasken stehen aus. Keine Migration eingespielt oder markiert.

## Nachlieferung zum gespeicherten Drei-Wege-Abgleich

`POST /api/v1/procurement/match/auto` übernimmt Bestellung, Wareneingang und Rechnung aus der tatsächlich geprüften Kette. Mitgesendete IDs sind Kompatibilitätsangaben und müssen mit den ermittelten IDs übereinstimmen. Der Urheber kommt aus dem geprüften Token. Die Rückgabe enthält die vom INSERT bestätigte Ergebnis-ID.

Das bestehende Register hat je Belegstufe eine Einzel-ID. Bei mehreren Wareneingängen oder mehreren Rechnungen bleibt die jeweilige Einzel-ID leer. Die vollständige Kette steht im unmittelbaren Ergebnis. Ein dauerhaftes Abbild aller Einzelbeleg-IDs ist offen.

Die Studio-Route `/einkauf/wareneingangsabgleich` liest echte Bestellungen und bindet beide Zeilenaktionen an deren ID. Die Prüfdetails zeigen Bestellpositionen, gelieferte und offene Mengen, Wareneingänge, Rechnungen und Abweichungen. Die Speicheraktion übernimmt die Eingaben für Mengen- und Werttoleranz und verwendet denselben geprüften Schreibweg. Die Browserabnahme bleibt offen.

Der Wertvergleich folgt den DocFlow-Positionsbezügen, direkt oder über den Wareneingang. Maßstab ist der Nettowert der Bestellung anteilig zur Rechnungsmenge. Gegenläufige Abweichungen bleiben auch bei gleicher Gesamtsumme sichtbar. Die Speicheraktion berücksichtigt die größte absolute Abweichung. Bei mehrdeutigem oder fehlendem Bezug und bei abweichender Mengeneinheit oder Währung bleibt der Abgleich offen, bis die Position fachlich geklärt ist.
