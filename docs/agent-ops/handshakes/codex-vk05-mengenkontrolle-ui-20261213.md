# VK-05 – Mengenkontrolle in der Rechnungsliste

Codex, 13.12.2026. API aus #349 und Listen aus #350 sind in main integriert.

## Bedienung

In der Rechnungsliste unter `/sales/rechnungen` oder `/sales/rechnungen-liste`
öffnet „Sammelfakturierung prüfen“ die Kontrolle. Die vorhandene Belegliste
bleibt erhalten. Die Sichtbarkeit folgt der generierten Rollenprojektion für
Lieferschein-Lesen und Rechnungs-Bearbeitung. Die API prüft die Rechte erneut.

Kunden per Suchbegriff, Nummer oder Name suchen und einen Treffer auswählen.
Die Suche beginnt bei zwei Zeichen, die Namensteilsuche bei drei. Pfeiltasten
und Eingabe übernehmen den markierten Treffer. Freitext allein reicht nicht.
Danach Niederlassung und beide Belegtage wählen.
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

## Kundensuche am 13.12.2026

Die Partnerauswahl nutzt wie die Rechnungsanlage
`GET /api/v1/belege/sales_invoice/partner-auswahl`. Das Feld `value` liefert
die interne ID aus `domain_crm.customers`. Die Kundennummer ist nur Anzeige.
Die Suche hat einen eigenen, auf den geöffneten Dialog beschränkten Cache.
Bei neuer Eingabe werden vorherige Treffer ausgeblendet und die bisherige
Kundenauswahl samt Mengenvorschau wird verworfen.

Neun Tests der Mengenkontrolle und sechs des gemeinsamen Suchfelds bestanden.
Der isolierte Chromium-Test bei 1280 und 390 Pixeln nutzte den API-Client und
die FastAPI-Router für Partnerauswahl, Vorschau und PDF. Anmeldung und Datenbank
waren simuliert. Die angezeigte Nummer 1001 wurde als ID K1 übergeben.
Die heruntergeladene Datei stimmte bytegenau mit dem erzeugten PDF überein.

## Routenprüfung am 13.12.2026

Die Kundensuche aus [#351](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/pull/351)
ist in main (501dbef). Die automatisch erkannte Seite `sales/rechnungen-liste`
steht zusätzlich im Aliasregister für das Maskeninventar. Die Generierung
ändert weder Routenbaum noch Weiterleitung von `verkauf/rechnungen` nach
`sales/rechnungen`. Der Test tests/test_vk05_routen.py vergleicht die drei
Einstiege im Abnahmeblatt mit Aliasregister und generiertem Routerinventar.
Alle drei Fälle und acht Domänenblätter bestanden. Die 49 Studio-Routen im
Verkaufsinventar belegen die strukturelle Zuordnung.

## Nächster Schritt

Vor der Sammelbuchung zwei konkurrierende Zugriffe auf denselben Lieferschein
prüfen. In DocFlowService.quelle_uebernehmen erfolgt die Sperre vor der
Auflösung einer Belegnummer in die interne ID. In convert wird der Kopf
vor der Sperre geladen. Die Tests sollen sicherstellen, dass die tatsächlich
verwendete Quelle gesperrt und die Version nach dem Warten aktuell ist.

Beide Rechnungslisten mit echter Anmeldung und autorisierten Daten des
gemeinsamen Prüfstands prüfen. VK-05 bleibt P1. Für die spätere Sammelbuchung
bleiben die idempotente Übernahme, Versionsprüfung und erneute Restmengenprüfung
unter Sperre offen.
