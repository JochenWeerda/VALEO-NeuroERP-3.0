# Abnahmesimulation – Nachweisdateien

Die Simulation erwartet lesbare UTF-8-Textdateien. Ein Verzeichnis, eine leere Datei, reiner Leerraum oder fehlerhaftes UTF-8 liefern keinen Nachweis. Die Prüfung setzt mit den weiteren Kriterien fort und meldet das Profil als fehlgeschlagen. Die Prüfung bestätigt keine fachliche Richtigkeit des Inhalts.

Gegenprobe mit `python -m unittest discover -s scripts -p 'test_*assessor*.py'`. Vor der Korrektur brach die Prüfung beim Verzeichnis ab. Beide Tests bestehen nach der Korrektur.

Der Lauf am 29.12.2026 mit `python scripts/simulate_external_assessors.py --output-json assessment.json --output-markdown assessment.md` ergab 17 bestandene Prüfungen und elf offene externe Nachweise in sechs Profilen. Für GOBD-04 fehlt der dokumentierte Abgleich mit der konkreten Verfahrensdokumentation, für KASSE-04 die externe TSE-Validierung. Externe Freigaben separat prüfen und keine Betriebsdaten ins Repository aufnehmen.
