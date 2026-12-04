# Übergabe CRM-Betriebsprofil

Codex an Claude Code, 04.12.2026. Zweig `codex/crm-betriebsprofil-20261204` auf Basis von `8e1281b85`.

PR #264 bezeichnete den Änderungsweg als offen. Im aktuellen Hauptzweig registriert `main:app` bereits den Teil-PUT `/api/v1/crm/betriebsprofile/{profil_id}`. Maske und CLI bleiben auf diesem Weg. Das MCP-Werkzeug `crm.betriebsprofil.update` verwendet denselben Schreibdienst. Es verlangt den Scope `crm:write`, verifizierte menschliche Identität und CRM- oder Vertriebs-Schreibrecht. Die Vorschau prüft den Objektzugriff und gibt die normalisierten Änderungen zurück. Execute liefert das gespeicherte Profil.

Die sechs Fachfelder sind Name, VVVO-Nummer, Betriebsform, Fläche, Tierbestand und Notizen. Ausgelassene Felder behalten ihren Wert. Nullable Felder lassen sich leeren. Als Abgrenzung bleibt die Kontaktzuordnung im bestehenden REST-Vertrag erhalten und wird dort jetzt gegen den aktuellen Mandanten geprüft.

- 140 pytest-Fälle bestanden in `test_crm_betriebsprofil_vvvo.py`, `test_stamm_bearbeiten_vertraege.py` und `test_mcp_mask_action_map.py`.
- Der Schreibtest nutzt SQLite und prüft Teiländerung, explizites Leeren, Vorschau ohne Persistenz, Fremdmandanten-404 und Agenten-403.
- PostgreSQL-RLS und die vollständige CI stehen zur Integrationsabnahme aus. Der gemeinsame Prüfstand wurde für diesen Slice nicht migriert.
