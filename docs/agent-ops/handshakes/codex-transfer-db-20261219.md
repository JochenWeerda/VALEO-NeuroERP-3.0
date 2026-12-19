# M4 – Umlagerung mit fehlendem Ziel

Ergänzung zu PR 435. Ein fehlender Zielplatz muss den Abgang zurückrollen.
Die Prüfung erwartet unverändert 5000 kg an Quelle und Artikel und ein
leeres Journal. Nach Anlegen des Zielplatzes innerhalb der Testtransaktion
sind 4975 kg an der Quelle, 25 kg am Ziel, 5000 kg am Artikel und genau
zwei passende Journalzeilen erforderlich. Der äußere Rollback bleibt aktiv.

51 isolierte WMS-Tests bestanden. Sechs PostgreSQL-Fälle lokal gesammelt.
Nächster Schritt ist der CI-Nachweis aller sechs Fälle im Backend-Protokoll.
