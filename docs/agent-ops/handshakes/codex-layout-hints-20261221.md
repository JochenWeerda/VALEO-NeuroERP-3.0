# M2-LAYOUT-HINTS – Übergabe vom 21.12.2026

Branch `codex/m2-layout-hints`, Basis 7f032aae4, Claim c9ffe6f5e. Dateiliste im [Slice](../slices/M2-LAYOUT-HINTS.yaml), Funktion und Beispiel in [Semantische Feldgrößen](../../architecture/uix/semantic-field-sizes.md). Die Zusammenarbeit mit Claude aus dem Integrationshandshake bleibt bestehen. Kein Zugriff auf den Windows-Host oder die L3-Originale.

## Reproduktion in der Cloud

Git 2.56.1, gh 2.46.0, Node 24.24.0, npm 11.21.3, pnpm 11.25.0 am Host. Das Projekt pinnt pnpm 9.12.0. Frische Installation über Corepack mit `pnpm install --frozen-lockfile`. Hier wurden die installierten Abhängigkeiten eines gleichartigen Checkouts nach Lockfile-Abgleich isoliert kopiert. In packages/frontend-web mit den lokalen Binärdateien aus node_modules/.bin arbeiten.

- TypeScript 5.9.2 mit `tsc --noEmit -p tsconfig.json`, ESLint 8.57.1 mit `--no-ignore` auf geänderten JS/TS-Dateien, Vite 6.4.6 mit `vite build`. Prüfungen grün, Build mit Chunk-Warnungen.
- Vitest 4.1.12 mit `vitest run src/__tests__/render-plan src/__tests__/components/mask-builder --maxWorkers=4` ergibt 808 grüne Tests in 106 Dateien.
- Playwright 1.60.0 mit `node scripts/check-mask-field-sizes.mjs` und `node scripts/check-mask-layout.mjs`. Normalerweise `playwright install chromium`. Wegen gesperrtem CDN lokal `npm install --prefix ../tooling --save-exact @sparticuz/chromium@141.0.0 ts-morph@27.0.2` vom Repository aus. Im Toolverzeichnis liefert `node -e "require('@sparticuz/chromium').executablePath().then(console.log)"` den Pfad für CHROMIUM_PATH. Chromium 141.0.7390.0 und ts-morph zur AST-Inventur des Compilers, keine globale Installation.
- Neun Größen, 24 Kombinationen aus 390/768/1440 px, Lese-/Schreibzustand und 1/5/12/150 Zeilen. Tab-Fokus, Höhe, Fehlertext, Einheit, Kalender und Pixelvergleich bei wiederholtem Rendern. Sechs axe-Scans (@axe-core/playwright 4.11.3, axe-core 4.11.4) ohne Befund. Überlappung und abgeschnittenes Label als Gegenproben. Kein visueller Vergleich mit einer freigegebenen historischen Referenz.
- Python 3.12.16 mit `uv venv ../.venv`, aktivieren und `uv pip install -r requirements-docs.txt pydantic==2.11.7 email-validator==2.2.0 pytest==9.0.3`. Agent-Handbuch aktuell. Kein TEST_DATABASE_URL, kein neuer Prüfstand. DB-Nachweis über PR-CI. GitHub-MCP für Branch, Veröffentlichung und CI. PowerShell, WSL2, Docker/Compose, Sonar- und CodeRabbit-CLI lokal nicht genutzt. Externe Reviews am PR prüfen.

## Nächste Abnahme

Meridian erfasst Feldbefunde getrennt von Scrollbefunden. VALEO_FIELDS_CALIBRATED=1 macht Feldbefunde im vollständigen Audit blockierend. Die isolierte Browserprüfung ist immer blockierend. Vollständige Rechnung mit realen Rollen und Lookups kalibrieren, bevor eine Maskenfamilie den Schalter erhält. Die Vorschau verändert weder die Produktivmasken noch fachliche Abläufe.
