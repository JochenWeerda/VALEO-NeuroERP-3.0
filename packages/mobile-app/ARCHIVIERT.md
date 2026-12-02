# mobile-app – archiviert (02.12.2026)

Dieser Ordner ist **nicht mehr Teil des pnpm-Workspace** (`!packages/mobile-app` in
`pnpm-workspace.yaml`). Er wird nicht installiert, nicht gebaut und nicht auditiert.

## Warum

Am 02.12.2026 erschienen 18 Advisories zu `tar` (17 high), behoben erst in `tar` 8 – einer
vollständig neuen API ohne Node-Streams und Callbacks. Einziger verbliebener Verbraucher im
Prod-Audit war Expo SDK 48 über `@expo/cli` (und dessen `cacache@15`). Ein Override auf `tar` 8
hätte die Expo-CLI gebrochen; eine Expo-Migration über mehrere Majors lohnt für diesen Stand nicht.

## Stand des Codes (Prüfung 02.12.2026)

Das Fachkonzept (Offline-Außendienst, Check-in, Kundenakte, Kamera, Sprachnotizen, Wiedervorlagen)
bleibt wertvoll, der Code ist es kaum:

- Dashboard mit fest einprogrammierten Beispielzahlen
- Access-/Refresh-Token über Redux-Persist im AsyncStorage; Biometrie sieht gespeicherte Kennwörter vor
- Offline-Warteschlange wird nicht persistiert, Synchronisation nicht nachgewiesen
- WebSocket nur Platzhalter, Kundenkarte nicht mit dem Öffnen-Handler verbunden
- `expo build:ios|android` existiert in aktuellen Expo-Versionen nicht mehr

## Wie es weitergeht

Eine neue mobile App wird **kein eigenständiges CRM**, sondern ein mobiler Client des gesamten
NeuroERP auf Basis der Studio-Runtime und der vorhandenen Fachaktionen (Auftragserfassung,
Kundenpreise, offene Posten, Lieferstatus, Besuchsberichte per Sprache, Dokumentenerfassung).
Token gehören dann in den sicheren Gerätespeicher, nie in AsyncStorage. Dieser Ordner dient bis
dahin nur als Konzeptvorlage; wer ihn reaktiviert, entfernt den Ausschluss und hebt Expo auf eine
Version, deren Abhängigkeiten den Audit bestehen.
