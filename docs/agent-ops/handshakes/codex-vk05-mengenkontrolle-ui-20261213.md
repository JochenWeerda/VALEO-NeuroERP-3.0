# VK-05 – Mengenkontrolle in der Rechnungsliste

Codex, 13.12.2026. Abhängig von der API aus PR #349. Erst nach dieser API integrieren.

## Bedienung

In der Rechnungsliste unter `/sales/rechnungen` oder `/sales/rechnungen-liste`
öffnet „Sammelfakturierung prüfen“ die Kontrolle. Die vorhandene Belegliste
bleibt erhalten. Die Sichtbarkeit folgt der generierten Rollenprojektion für
Lieferschein-Lesen und Rechnungs-Bearbeitung. Die API prüft die Rechte erneut.

Die interne Kunden-ID eingeben, Niederlassung und beide Belegtage wählen.
Voreinstellung ist die Hauptgeschäftsstelle am aktuellen Geschäftstag.
„Mengen prüfen“ zeigt die Positionen nach Währung und die Summen je Einheit.
„Probedruck als PDF“ liest dieselbe Auswahl erneut. Zwischenzeitliche
Teilrechnungen oder Stornos können daher den Probedruck ändern. Die Abfragen
reservieren nichts und lösen keine Rechnung aus.

## Nachweise und Grenzen

- [Komponententests](../../../packages/frontend-web/src/__tests__/pages/belege/invoice-control.test.tsx)
  prüfen Berechtigungen, Filterwechsel, verspätete Antworten, Mandantenwechsel,
  Dezimaldarstellung, leere und fremde Ergebnisse sowie PDF-Transport.
- Fokussierter TypeScript-Lauf und sechs Vitest-Fälle mit isolierten Abhängigkeiten bestanden.
  Die sieben datenbankfreien Maskenprüfungen liefen grün. Komponenten- und Testpfad
  sind von der automatischen Klassifikation nicht direkt erfasst.
- Isolierter Chromium-Funktionstest mit synthetischer Identität und simuliertem
  HTTP-Transport bei 1280 und 390 Pixeln. Für beide Breiten stimmten Filter
  und heruntergeladene PDF-Bytes mit dem synthetischen Kontrolldruck überein.
  Kein Nachweis für das Layout der vollständigen Anwendung oder eine echte Anmeldung.

## Nächster Schritt

Nach Integration von #349 beide Listen im angemeldeten System mit echten
Berechtigungsgrenzen und autorisierten Testdaten gegen die API prüfen.
Kundensuche mit verifizierter DocFlow-Kunden-ID ergänzen. VK-05 bleibt P1.
Für die spätere Sammelbuchung bleiben die idempotente Übernahme, Versionsprüfung
und erneute Restmengenprüfung unter Sperre offen.
