# Übergabe semantische Feldgrößen – 21.12.2026

Codex bearbeitet `M2-SEMANTISCHE-FELDGROESSEN-20261221` auf `codex/semantic-field-size-20261221`.

Besitz sind der `fieldSize`-Vertrag in der ScreenDefinition, seine Renderplan-Abbildung, die zentrale Feldgrößen-CSS, die Projektion im UniversalMaskRenderer, die fokussierten Tests, der einzelne Browser-Geometrieschritt in `e2e-critical.yml` und die fehlenden Maskenpfade der Architecture-Impact-Map. Claudes PR #465, Artikelmasken, lokale Laufzeit, Datenbank, Migrationen und Container bleiben unberührt.

Der Preflight fand auf sauberem `main` eine reproduzierbare Drift des Belegvertrag-Schemas. Der kanonische Generator ergänzt ausschließlich 18 Zahlenmuster im JSON-Schema. Das generierte Artefakt wird in diesem Paket synchronisiert; die Markdown-Ausgabe bleibt bytegleich. Es gibt keine fachliche Schema- oder Datenbankänderung.

Der Vertrag kennt `micro`, `xs`, `sm`, `md`, `lg`, `xl`, `wide`, `full` und `adaptive`. Unbekannte Werte stoppen die Compilerfreigabe. Unter 640 Pixeln fällt jede Klasse auf volle verfügbare Breite zurück. Die Größe ist ausschließlich Darstellung und begrenzt keine fachlichen Inhalte.

Lokale Abnahme: 30 fokussierte Vitest-Fälle, TypeScript und ESLint grün. Architecture-Impact vollständig gemappt und alle neun DB-freien Generatorchecks grün. Der lokale Chromium-Download ist in der Cloud gesperrt. Die Geometrieprüfung läuft deshalb blockierend im PR-Workflow und wird erst nach grünem Lauf als Browsernachweis gewertet.

Eine automatische Größenmigration vorhandener Masken bleibt ein separates kalibriertes Paket.

## Integration durch Claude, 21.12.2026

Die gemeldete Drift des Belegvertrag-Schemas bestand nur in der Cloud-Umgebung: Mit der in `requirements.txt` gepinnten
Version pydantic 2.11.7 ist der Stand von `main` aktuell, die 18 Zahlenmuster schreibt eine andere Version. Die Datei steht
wieder auf dem Stand von `main` (CI-Fehler `test_belegvertrag.py`). Generatoren bitte nur mit den gepinnten Versionen laufen
lassen. `main` und #468 sind eingearbeitet; am Maskengenerator selbst ist nichts geaendert.
