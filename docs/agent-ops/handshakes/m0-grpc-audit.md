# M0 · 30.12.2026 · grpc-js

[main](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/actions/runs/52650541039/job/162934476012) und [#630](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/actions/runs/52641608752/job/162908020172) blockierten wegen GHSA-f596-whhp-79r4 in 1.14.5. Override und fünf Auflösungen auf 1.14.7 aktualisiert. Keine Ausnahme. Die CI-Pipeline von #630 wartet auf einen erfolgreichen Quality Gate.

pnpm 9.12.0 mit frozen lockfile und deaktivierten Installationsskripten erfolgreich. Installierte Version 1.14.7 bestätigt. 52 Sicherheitstests bestanden. Produktionsaudit mit 1284 Abhängigkeiten ohne Befund. check_npm_backport_audit.cjs bestätigt die Laufzeittests.

Basis 20b8f263. Die 15 Änderungen bis 5f01108e betreffen keine Dateien des Pakets. Nach Review und Integration main-CI prüfen, dann #630 mit aktualisiertem main erneut testen. Kein unveränderter Wiederholungslauf.
