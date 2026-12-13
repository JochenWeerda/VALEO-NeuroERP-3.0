# M4-VK05-API-20261213

Codex, CRM / Verkauf, Significant. [Entscheidungsvorschlag](../../adr/adr-vk05-kontrolle-20261213.md)
und [API-Vertrag](../../architecture/domains/crm/api.md).

Zwei lesende POST-Abfragen im bestehenden O2C-Router des FastAPI-Monolithen.
Keine neuen Präfixe, Container, Speicher, Tabellen oder Systemgrenzen.
C4 und Architekturindex behalten die vorhandene Zuordnung. Der HTTP-Test
tests/test_vk05_api.py verwendet simulierte Claims und eine simulierte DB-Sitzung
mit echtem Rollencheck, Mandantenabgleich, O2C-Dienst und PDF-Erzeugung.

Die Maske muss Mengen als Dezimaltext erhalten und den Probedruck als
unverbindlichen erneuten Abruf kennzeichnen. Browserabnahme mit echter Anmeldung
und idempotente Übernahme unter Sperre bleiben offen. Nachweise im Workboard.
