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

## Quellsperre am 13.12.2026

Nach [#352](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/pull/352)
auf main 3a05252. Beim Sammeln sperrt DocflowService zunächst das Ziel und
prüft die Wiederholung mit der ursprünglichen Eingabe. Die Quellabfrage
sperrt den aktiven Beleg des Mandanten anhand der ID oder Belegnummer.
Die ID hat Vorrang. Bei mehrdeutiger Nummer ist eine interne ID nötig.
Die Umwandlung liest Version und Kundenzuordnung erst nach der Sperre.

In tests/test_vk05_quellsperre.py ändert die erste Sitzung Version und
Währung eines synthetischen Lieferscheins. Erst wenn PostgreSQL die
Blockierung der zweiten Sitzung meldet, wird die Änderung bestätigt.
Erwartet werden ein Versionskonflikt bei der Umwandlung und ein
Währungskonflikt beim Sammeln über ID oder Nummer. Diese Tests prüfen
keine vollständige konkurrierende Buchung. Ausführung im PostgreSQL-Job
mit require_db prüfen.

## Nächster Schritt

Beide Rechnungslisten mit echter Anmeldung und autorisierten Daten des
gemeinsamen Prüfstands prüfen. VK-05 bleibt P1. Für die spätere Sammelbuchung
bleiben die idempotente Übernahme, Versionsprüfung und erneute Restmengenprüfung
unter Sperre offen.


## Zielversion der Sammelrechnung am 13.12.2026

Der HTTP-Vertrag enthielt bereits expected_version, reichte den Wert aber nicht an DocflowService weiter. Die Übernahme sperrt jetzt zuerst den Zielbeleg, prüft danach seine aktuelle Version und beginnt nur bei Übereinstimmung mit der Quellauflösung. Eine idempotente Wiederholung bleibt vorrangig und liefert ihre gespeicherte Antwort zurück.

Der HTTP-Vertragstest belegt die Weitergabe bis zum Dienst. Ein Diensttest belegt, dass eine veraltete Zielversion vor Quellabfrage, Positionslesung und Commit stoppt. Die bestehenden PostgreSQL-Parallelfälle über Kennung und Belegnummer übergeben die aktuelle Zielversion. Keine Sammelbuchung und kein Browsernachweis in diesem Paket.

Nächster Schritt bleibt der angemeldete Browserlauf beider Rechnungslisten. Danach folgt die bediente Auswahl mehrerer Lieferscheine und die Buchungsabnahme mit erneuter Restmengenprüfung innerhalb derselben Transaktion.


## Lieferscheinauswahl am 13.12.2026

Die lesende Mengenkontrolle bietet je Währungsgruppe genau eine Auswahl pro
Lieferschein. Mehrere Positionen desselben Lieferscheins werden gemeinsam
markiert und nur einmal gezählt. Der Auswahlstand nennt die Zahl der Belege
und summiert die offenen Mengen mit exakter Dezimalarithmetik je Einheit.

Ein Filterwechsel oder eine neue Vorschau verwirft die vorherige Auswahl.
Die Auswahl sendet keine Schreibanforderung und löst weiterhin weder Entwurf
noch Buchung aus. Der Komponententest belegt zwei Positionen eines Belegs,
eine zweite Einheit, die exakten Summen 3,001 kg und 3,000 EH sowie das
Zurücksetzen und ausschließlich lesende Vorschauaufrufe.

Nächster Schritt ist nach grüner CI der angemeldete Browserlauf auf dem
gemeinsamen Prüfstand. Erst danach wird die ausgewählte Belegmenge an eine
Entwurfs- oder Buchungsaktion angebunden; dabei bleiben Versions- und
Restmengenprüfung innerhalb derselben Transaktion Pflicht.
