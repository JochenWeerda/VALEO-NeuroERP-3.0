# M0 · Saatgutaufzeichnungen zum Jahreswechsel

Im [PostgreSQL-Lauf](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/actions/runs/53057638962/job/164294648040) fehlte der erwartete Beleg. Das Testdatum folgte dem Host, die REST-Vorgabe dem Geschäftstag. Zwischen 23 und 24 Uhr UTC am 31.12. lag der Beleg dadurch außerhalb des neuen Berliner Kalenderjahrs.

Die Fixture verwendet business_today. test_csv_rest_und_maske prüft 22 und 23 Uhr UTC am 31.12.2026 mit den erwarteten Geschäftstagen 31.12. und 01.01. sowie Liste und CSV ohne explizite Datumsfilter. Die produktive Abfrage bleibt unverändert.

14 lokale Tests für Geschäftstag und Maskenvertrag bestanden. Auf dem PostgreSQL-Prüfstand beide Varianten ohne Skip nachweisen. Danach den betroffenen PR #653 mit dem korrigierten Hauptzweig aktualisieren.

## M0-OPENAPI-JAHR

Der [Strict-Lauf](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/actions/runs/53059099484/job/164299385072) bestätigt alle fünf PostgreSQL-Fälle einschließlich beider Jahreswechselvarianten. Der [Backend-Job](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/actions/runs/53059099486/job/164301631555) stoppte vor pytest wegen sechs eingefrorener Jahreswerte.
Feldbuch, Agrar-Exporte und Anlagenabschreibung bestimmen das lokale Kalenderjahr jetzt je Anfrage. Explizite Jahre bleiben erhalten. Im generierten Schema entfielen ausschließlich sechs Vorgaben für 2026 bei unverändert 3511 Pfaden. Die Zeitbaseline wurde um eine direkte Datumsabfrage abgesenkt.
16 lokale Tests bestanden. Nächster Schritt ist der Abgleich der Generatoren und der vollständigen Backend-Suite im PR.

## M0-FELDBUCH-HTTP · 01.01.2027

Die ursprünglichen Direktaufrufe mit jahr=None bilden die FastAPI-Vorgabe nicht ab.
test_feldbuch_http_jahreswechsel.py prüft über den Feldbuchrouter die drei Berichte und beide Exporte vor und nach Berliner Mitternacht, das explizite Jahr 2024 und ungültige Eingaben (422). AGRAR_LESEN erhält beim Export 403, AGRAR_BEARBEITEN erhält 200.
20 lokale Tests einschließlich Geschäftsuhr und OpenAPI-Vertrag bestanden. Datenbank und Benutzeridentität sind simuliert. Nächster Schritt ist die Backend-CI auf dem PR-Kopf, danach die Abnahme mit echten Prüfstandsdaten.

## M0-JAHR-ABDECKUNG · 01.01.2027

Sonar meldete für a5ee686 66,7 % bei mindestens 80 % neuer Codeabdeckung (Check 164405338529).
Der HTTP-Test prüft die gebundenen Kalendergrenzen und die AfA für einen synthetischen Anlagenwert mit Mandantenparameter, Jahreswechsel, explizitem Jahr, 422 und 404.
22 isolierte Tests bestanden. Coverage.py bestätigt beide Datumskonvertierungen, die Jahresfunktion und die AfA-Jahresausgabe. Datenquellen simuliert. Nächster Schritt ist der neue Sonar-Nachweis und die Backend-CI.
