# M7 Restore-Nachweis · 30.12.2026

Codex hat den Offline-Prüfer an die Messfelder von run_restore_drill.sh gebunden.
Ein positives Flag allein reicht nicht mehr. Sekunden, aufgerundete Minuten
und das Ziel (maximal 15 Minuten) müssen zusammenpassen. Die Altersgrenze
gilt sekundengenau. Unvollständige Altprotokolle benötigen einen neuen Nachweis.

Vier unittest-Tests bestanden, einschließlich 900/901 Sekunden und 90 Tagen
plus einer Sekunde. Lokal fehlt pytest für die separate SPEC-P0-08-Suite.
Strict-Prüfung liefert erwartungsgemäß 1 wegen fehlendem Betreiberprotokoll.
Kein Restore oder DB-Zugriff. Nächster Schritt ist die CI- und Codeowner-Prüfung.
M7 bleibt bis zum autorisierten, dokumentierten Betreiberdrill offen.
