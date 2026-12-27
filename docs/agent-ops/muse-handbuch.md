# MUSE – Handbuchaufnahmen

GitHub Actions → Handbuch-Screenshots → Run workflow auf main. Erster Pilot mit limit 20 und skip_existing=false. Mit skip_existing=true werden nur fehlende oder ungeprüfte Bilder vor dem Limit ausgewählt. Für den gezielten Nachlauf slugs auf `planung__kalender,workspace__lager` setzen. Monatlich am Ersten um 03:17 UTC läuft die Auswahl fehlender und ungeprüfter Bilder. Bei wiederholten Fehlern über slugs gezielt nachziehen.

Die Jobdienste entsprechen E2E Smoke, einschließlich der bestehenden CI-Datenbankkonfiguration und Einmalzugang für Test-Keycloak. Keine externen Datenquellen anbinden. Der Browser verwendet 1920 × 1080 und nimmt den Maskeninhalt auf. Externe Browseranfragen werden blockiert. Das öffentliche Artefakt enthält nur das Teilmanifest, Review-HTML und WebP-Bilder, sieben Tage verfügbar. Wenn keine Masken fehlen, gibt es nur eine Zusammenfassung. Fehler oder abgelehnte Aufnahmen erfordern Nacharbeit.

Artefakt entpacken und screenshot-review.html öffnen. Daten, Sprache, Ladezustand und Zuschnitt prüfen. Nur einzeln freigegebene Bilder per geprüftem Arbeitszweig und PR übernehmen und die passenden Einträge nach slug zusammenführen. Nie das gesamte Handbuchmanifest durch das Teilmanifest ersetzen. Nur create_pr=true startet einen separaten Schreibjob für einen Entwurfs-PR. Er übernimmt ausschließlich automatisch genehmigte Änderungen, die vor dem Merge visuell geprüft werden müssen. Dafür muss GitHub Actions PRs erstellen dürfen. Statt roher Dienstlogs enthält das Artefakt einen gefilterten Laufbericht.

## Fehlende Abbildungen ergänzen

Für die beiden Lücken in POS und Finanzbuchhaltung zuerst mit `slugs=pos__klaerfaelle,finance__rechnungstapel`, `skip_existing=true`, `limit=2` und `create_pr=false` prüfen. Beide Routen sind im Inventar enthalten. Login und Callback bleiben ausgenommen.

Nach jeweils höchstens fünf Routen lädt der Job einen eigenen Stapel als `muse-handbuch-<Run>-<Versuch>-<Startwert>` hoch. Der Bericht zählt vorhandene WebP-Dateien mit bestandener Bildprüfung. Ein unvollständiger Stapel lässt den Lauf scheitern. Frühere Uploads bleiben erhalten. Bei einem Abbruch vor dem ersten Upload gibt es keine garantierte Bilddatei.

Für die Übernahme jeden geprüften Stapel in ein eigenes Unterverzeichnis von `batch/` entpacken. Im Arbeitszweig `python scripts/muse_handbook.py batch` ausführen und den Diff prüfen. Der optionale Entwurfs-PR verwendet denselben Schritt. Nur freigegebene Aufnahmen mit passender Route und erfolgreicher Bildprüfung ergänzen den Bestand. Die Abbildung steht im passenden Maskenabschnitt vor den Schritten. Bereits bebilderte Abschnitte und bestehende Bilddateien bleiben erhalten. Ausstehende Freigaben separat prüfen. Vor dem Merge die Ansicht im Handbuch kontrollieren.
