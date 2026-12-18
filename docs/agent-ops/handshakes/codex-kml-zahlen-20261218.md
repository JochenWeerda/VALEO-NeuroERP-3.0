# CRM – KML-Zahlen am 18.12.2026

JavaScript wandelte Hexadezimal-, Binär- und Oktalwerte in scheinbar
gültige Koordinaten um. Für Länge, Breite und Höhe werden diese Präfixe
jetzt vor der Konvertierung verworfen und als Koordinatenfehler gezählt.
Drei neue Fälle vor der Änderung rot, danach 36 Parser- und UI-Tests grün.
Nächster Schritt ist der Abgleich mit PR 420 und der vollständige CRM-Test.

Abgleich mit main 7c975a72d nach PR 420 und 422. Workboard-Konflikt
unter Erhalt beider Einträge gelöst. 50 Tests in fünf Dateien bestanden.
Erneute PR-CI und vollständiger CRM-Browsertest stehen aus.
