# VK-05 – exakter Auswahlvertrag

## Ziel

Vor einer spaeteren atomaren Entwurfserstellung prueft ein eigener lesender
Vertrag die ausgewaehlten Lieferscheine anhand interner Kennung und erwarteter
Version erneut. Kunde, Niederlassung und Zeitraum bleiben Teil desselben
Filters. Mehrere Waehrungen in einer Auswahl sind nicht zulaessig.

## Grenzen

Der Vertrag reserviert, erzeugt und bucht nichts. Er bestaetigt nur den zum
Abrufzeitpunkt sichtbaren Stand. Die spaetere Schreibaktion muss Zielbeleg,
Quellen, Versionen und Restmengen innerhalb derselben Transaktion unter Sperre
erneut pruefen. Der PDF-Probedruck bleibt eine Kontrolle des gesamten Filters.

## Abnahme

- leere und doppelte Auswahl stoppt vor der Fachabfrage;
- fehlende, nicht mehr offene oder veraltete Lieferungen ergeben einen Konflikt;
- gemischte Waehrungen ergeben einen Konflikt;
- die Antwort enthaelt nur die aktuelle Restmenge der ausgewaehlten Quellen;
- die Maske sendet ausschliesslich interne Kennung und angezeigte Version.

## Lokaler Nachweis am 14.12.2026

- 31 fokussierte Backend- und Routertests bestanden;
- 98 DB-freie VK-05-Regressionstests bestanden; die drei ausdruecklichen
  PostgreSQL-Sperrfaelle wurden lokal abgewählt und bleiben Pflicht in der PR-CI;
- 11 Komponententests der Mengenkontrolle bestanden;
- Ruff und die fokussierte TypeScript-Typpruefung bestanden;
- OpenAPI wurde mit der in `requirements.txt` festgeschriebenen FastAPI-Version
  nachgeneriert und anschliessend driftfrei geprueft;
- Tabellen-Lineage und die uebrigen bereits ausgefuehrten DB-freien
  Architekturchecks blieben gruen.
- Agent-Handbuch und der vollstaendige DB-freie Architektur-Preflight sind gruen.

Der Cloud-Arbeitsplatz hat keinen autorisierten PostgreSQL-Pruefstand. Es wurde
keine Datenbank oder Docker-Ressource angelegt. Der PostgreSQL- und vollstaendige
Quality-Gate-Nachweis erfolgt deshalb gemaess Cloud-SOP im Pull Request.
