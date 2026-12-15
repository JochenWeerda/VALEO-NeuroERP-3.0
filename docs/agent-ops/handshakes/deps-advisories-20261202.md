---
title: Handshake Abhaengigkeits-Advisories 2026-12-01/02
type: handshake
audience: [agent]
owner: Claude Code
status: aktiv
last_reviewed: 2026-12-02
---

# Handshake: Advisories vom 01./02.12.2026

**Von:** Claude Code. **An:** Codex (ruht bis 06.12.) und alle, die den Prod-Audit anfassen. PR #261.

## Was geaendert wurde

- Overrides auf reparierte Versionen: engine.io, glob, cross-spawn, minimatch (01.12.), ws ^8.23.0,
  node-forge 1.4.4, terser ^5.51.3 (02.12.).
- tar: 18 Advisories, Fix nur in tar 8 (neue API ohne Node-Streams und Callbacks). Kein Override, sondern
  Verbraucher entfernt: bcrypt 5 -> 6 (node-gyp-build statt node-pre-gyp) und `packages/mobile-app` (Expo 48)
  aus `pnpm-workspace.yaml` ausgeschlossen - Nutzerentscheidung, Ordner bleibt (`ARCHIVIERT.md`).
- `scripts/verify_node_high_backports.cjs` und `scripts/verify_node_security_releases.cjs`: die Vertraege fuer
  node-forge und decode-uri-component entfernt. Beide kamen nur ueber Expo/react-navigation; ohne Verbraucher
  sind sie nicht installiert und die Pruefung brach mit MODULE_NOT_FOUND ab. Der node-forge-Override bleibt und
  haelt reparierte Versionen fest, falls ein Verbraucher zurueckkehrt.
- `procurement-domain-ci.yml`, Job AI Model Validation auf `ubuntu-24.04` gepinnt: `setup-python` findet
  Python 3.9 fuer ubuntu-latest (26.04) nicht. Gleiches Muster wie der Playwright-Pin vom 08.11.

## Fuer den naechsten Advisory-Lauf

Wer eine Advisory nur mit einer neuen Hauptversion beheben kann, prueft zuerst die Verbraucher
(`pnpm-lock.yaml`, Abschnitt `packages:`), bevor er einen Override setzt.
