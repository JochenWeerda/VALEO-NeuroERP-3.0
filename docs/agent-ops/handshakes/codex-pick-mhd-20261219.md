# M4 – MHD vor Pickbestätigung

PR 439 integriert. Backend-Job 155696675617 bestätigt acht PostgreSQL-Fälle.
Für zusätzliche Entnahmen werden vor der ersten Bewegung die Bestände
in stabiler Reihenfolge gesperrt. Abgelaufenes MHD am Bestand oder an der
Pickposition blockiert die Bestätigung. Heute bleibt zulässig, fehlende
Datumsangaben allein sperren nicht. Eine Wiederholung ohne Zuwachs
löst keine zusätzliche Bestandsprüfung aus.

Der Test mit abgelaufener zweiter Position war vorab rot. 53 isolierte
Tests und alle datenbankfreien Prüfungen grün. Zehn PostgreSQL-Fälle
gesammelt. Nächster Schritt ist der CI-Nachweis beider neuen Fälle und
der Abgleich mit dem getrennten Lot-Dienst.
