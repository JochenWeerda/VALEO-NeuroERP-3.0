# M7 Nachweispfade · 30.12.2026

Der Regressionstest zeigte vor der Änderung, dass eine Datei im Elternordner als Nachweis zählte. Der Prüfer akzeptiert nur relative Projektpfade ohne übergeordnete Segmente und prüft das aufgelöste Ziel vor dem Lesen. Das gilt auch für Inhaltsprüfungen. Ungültige Pfade blockieren den betroffenen Eintrag, weitere Prüfungen laufen weiter.

Vier Tests zur Simulation und sieben zum Release-Bericht bestanden. Testdaten nur in temporären Ordnern. Keine Betreiberfreigabe. Nächster Schritt ist die CI- und Codeowner-Prüfung.

Unabhängiger CRM-Stand: Der [CRM-Smoke von #628](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/actions/runs/52639809534/job/162898509976) war erfolgreich. Externe Kacheln bleiben separat zu prüfen.
