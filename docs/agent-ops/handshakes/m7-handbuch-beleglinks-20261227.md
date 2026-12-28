# M7-HANDBUCH-BELEGLINKS-20261227

Codex · PR #575 · Claim 6fef0036c3b0469e98d4734fd227bd7115c46527

Die acht Verkaufs- und 18 Einkaufsrouten mit technischen Parametern verwenden 16 fachliche Prüfanleitungen. Die Beispiele sind synthetisch. Listenaufrufe setzen keine automatische Vorauswahl voraus.

Statisch geprüft wurden die 26 Tabellenzeilen, Modulpfade, Anleitungen, berechneten Bildnamen und Freigaben im Manifest. Die Anzahl eingebundener Bilder blieb gleich. Der lokale Prüfstand war offline.

Offen bleiben python scripts/test_handbuch_abgleich.py sowie die fachliche Sichtprüfung der aktuellen Masken und Bilder. Zuerst beim Wareneingang die Bestellreferenz und zwei Teilmengen prüfen. Die bestehende Bildfreigabe belegt keine aktuelle Maskenabnahme.

## Korrektur der Zuordnung

Der erste Abgleich mit den erzeugten Daten erkannte die vertauschte Kapitelreihenfolge in 8b52f14e nicht. Der unabhängige Vergleich mit den Seitenmodulen erkannte dort 26 falsche Zuordnungen und nach der Korrektur keine. Jede Route verweist jetzt über einen fachlichen Schlüssel auf ihre Anleitung. Die Listenfelder des Wareneingangs wurden anhand von config/mask_families/beleg-liste.json geprüft. Die Vorauswahl per poId bleibt im Browser zu prüfen.

## CI-Erweiterung

Codex ergänzt die Ausführung des Beleglinktests in Docs Governance auf #575. Kein Eingriff in Prüfstand oder Fachdaten.

Beide Pfadfilter enthalten Generator, Abgleich, Beleglinks, Bildnamen, Regressionstest, Manifest und WebP. Der neue Schritt startet alle drei Tests mit python3 und ausführlicher Ausgabe. Statischer Rückvergleich des bisherigen Workflows ohne Abweichung. Nächster Schritt ist der Nachweis im Jobprotokoll.
