# F25 Kundenmandat · Übergabe

- Branch: codex/f25-customer-mandate-20261231
- Claim-Commit: 35413afbfa98c8405b29af39a6cfbe6d3fb79f04
- Issue: https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/issues/649
- Dateibesitz: Policy-Modul, DB-freie Vertragstests, Spezifikation und diese Übergabe.
- Abnahme: Fail-closed bei fehlendem Mandat, falschem Mandant/Kunde/Außendienst, Selbstfreigabe, fehlender Berechtigung, fehlender Zweckbindung, Widerruf und Zeitgrenzen. Gültige Rationsberechnung wird erlaubt.
- Risiko: API- und Persistenzverdrahtung ist noch nicht Teil dieses Pakets. Bis F26 bleibt der Vertrag ein sicherer Baustein ohne produktive Freischaltung.
- Nachweis: pytest tests/test_customer_mandate_policy.py und DB-freier Preflight.
- Nächster Schritt: F26 verdrahtet den Vertrag mit bestehendem Consent-/Freigabe-Engine-Endpunkt und speichert Mandatsversionen.

19 isolierte Tests bestanden. Vor jeder Berechnung Lesen und Berechnen prüfen, für KI und Entwurf jeweils Zusatzrecht verlangen. Vor Speicherung aktuelle Zuordnung und Mandat unter Sperre neu laden. API, Persistenz und ERP-Autonomieprüfung bleiben offen.

Abgleich mit main 1bedaaa am 31.12.2026. Nur der Zeitstempel im Architekturindex kollidierte. Index aus dem zusammengeführten Stand neu erzeugt. Nach CI weiter mit Prüfung des Widerrufs im Beratungsfall.

## F25-ACTOR · 01.01.2027

Acht neue Fälle reproduzierten die Freigabe mit übereinstimmenden Ersatzkennungen
oder unsichtbaren Zeichen auf Kunden- bzw. Beraterseite. Alle 27 Tests bestehen
nach der Angleichung an F24. Der Widerruf zwischen Berechnung und Speicherung
ist auf Ebene der Policy geprüft. Nächster Schritt bleibt die transaktionale
Prüfung mit serverseitig neu geladenem Mandat. Keine Portalaktivierung.

## F25-PURPOSE · 01.01.2027

Zwei negative Tests reproduzierten die Annahme eines gemischten Mandats für den jeweils passenden Teilzweck. Die Prüfung umfasst jetzt alle Rechte des Mandats. Zwei positive Kontrollen bestätigen getrennte Einzelmandate. 31 Tests bestanden.
Die Policy hat noch keinen produktiven Aufrufer. Bestehende Betriebsrechte allein belegen keine Kundenfreigabe. Vor dem Speichern ist das zweckgebundene Mandat zusammen mit der aktuellen Zuordnung unter Sperre zu prüfen.

## F25-DRAFT · 01.01.2027

create_advisor_draft verbindet die manuelle Bewertung mit der Entwurfsanlage.
Die zweite Abfrage fordert Sperren an und prüft Mandat, Zuordnung und Gruppenschreibrecht erneut.
37 Tests bestanden, davon sechs mit simulierten Dienstzugriffen.
Vor API-Freigabe fehlt ein persistenter Resolver für die Kunden- und Beraterzuordnung
sowie die Freigabe des Kunden. Er muss die aktuelle Gruppenzuordnung und Berechtigungen
bis zum Commit sperren. Widerruf in zwei PostgreSQL-Sitzungen prüfen.
Keine Aktivierung für Portal oder KI. Der bestehende interne Einstieg bleibt unverändert.

## F25-BIND · 01.01.2027

Für den delegierten Entwurf muss customer_id die Geschäftspartner-ID des aktiven Betriebs sein.
Gruppe, Betrieb und explizite Schreibfreigabe werden vor der Anlage mit FOR SHARE gesperrt.
Ein Betriebswechsel bricht ab. Die Mandatsgültigkeit wird nach der Sperranforderung geprüft.
39 isolierte Tests. SQL und konkurrierender Widerruf sind noch mit PostgreSQL nachzuweisen.
Die Sperre für das Kundenmandat und die Zuordnung zum Außendienst bleibt Aufgabe des
noch fehlenden serverseitigen Resolvers. Keine Portal- oder KI-Freigabe.

## F25-LOCK · 01.01.2027

tests/test_customer_mandate_lock.py verwendet require_db und eigene UUIDs.
before-recheck muss nach einem bestätigten Widerruf die Anlage verweigern.
during-save erwartet bei konkurrierendem UPDATE SQLSTATE 55P03 und nach
Freigabe der Sperre ein erfolgreiches UPDATE. Editor, Mandatsresolver und
Schreibziel sind isoliert. Geprüft wird die Betriebsfreigabe in PostgreSQL.
39 lokale Tests bestanden. Beide neuen Fälle sind ausgewählt, der Nachweis
im Strict-Job steht aus. Danach Widerruf des Kundenmandats selbst prüfen.

## F25-REVOKE · 01.01.2027

Vier synchronisierte Tests unterbrechen die Berechnung, während der Kunde die Freigabe widerruft, entfernt, auf Lesen reduziert oder neu erteilt. Trotz fortbestehender Betriebsfreigabe wird kein Entwurf gespeichert. Geprüft sind die erneute Mandatsabfrage mit Sperranforderung, der Fehlercode und Rollback.
43 lokale Tests bestanden. Resolver und Datenbank sind simuliert. Die echte Sperre der Kundenmandatszeile bleibt bis zur persistenten Anbindung in F26 offen. Nächster Schritt ist der Zwei-Sitzungs-Nachweis am persistenten Mandat nach Schemafreigabe.

## F26-VERSION · 01.01.2027

Die Mandatsversion ist vom Regelwerk getrennt und wird bei der erneuten Prüfung unter Sperre verglichen. Auch identische Rechte mit neuer Version lösen einen Konflikt aus. Der Entwurf erhält ID und Version im Snapshot.
50 isolierte Tests bestanden. Zwei PostgreSQL-Fälle nur gesammelt. Nächste Schritte sind die bestehende CI und die Prüfung der persistenten Versionsvergabe im Consent-Dienst. Keine Schemaänderung oder Freischaltung.


## 02.01.2027 · F25-CRM-BASIS

Korrektur aus #665 (a85388ff0) auf #653 vorgezogen. CRM-Kunde und Geschäftspartner
haben verschiedene IDs. Aktiven Kunden im Mandanten prüfen und beim Speichern mitsperren.
Acht isolierte Fälle mit Testdoubles bestanden. Vor Merge den PostgreSQL-Sperrtest
und alle Pflichtprüfungen am neuen Head belegen. Danach #665 gegen main abgleichen.
