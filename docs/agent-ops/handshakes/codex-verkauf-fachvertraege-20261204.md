# Übergabe Aktionsverträge Verkauf

Codex an Claude Code, 04.12.2026. Zweig `codex/m2-verkauf-fachvertraege-20261204`.

Die Dauerauftragsmaske liest die fachliche Auftragsnummer, Kundennummer, Aktivstatus und Termine aus dem bestehenden Stammsatz und zeigt eine Deaktivierungsaktion für aktive Aufträge. Der Maskencommand verwendet den bestehenden Verkaufs-Rollenschutz und die gemeinsame Command-Infrastruktur für Vorschau, Begründung, Audit und Wiederholung. Der vorhandene PATCH und der neue Command teilen denselben mandantengebundenen UPDATE. Fehlt ein aktiver Datensatz, gibt es keine Erfolgsmeldung.

Der SQL-Verhaltenstest nutzt SQLite und prüft tatsächliche Deaktivierung und Mandantengrenze. Die fokussierte Dauerauftrags- und Maskensuite umfasst 145 Tests. Der vollständige Nachweis für PostgreSQL-Audit, Browser und Verkaufsketten steht aus. Die Rechnungsauslösung aus einem Dauerauftrag wurde nur gesichtet und gehört zur separaten Vertragsabnahme.

## Offene Auftragspositionen (Referenzbefund VK-10)

Die Liste verwendet `GET /api/v1/sales/o2c/open-positions`. Sie zeigt freigegebene DocFlow-Auftragspositionen mit positiver Restmenge. Positionsgenaue Umwandlungen in aktive Lieferscheine verringern die Restmenge bereits im Entwurf. Nach Storno steht die zugeordnete Menge wieder bereit. Die Zeile öffnet im gemeinsamen Listenrenderer den Auftrag über dessen Kopf-ID. Der bestehende CSV-Export bleibt verfügbar.

Bei der Integration die generierten OpenAPI-, Studio- und Agentenprojektionen aktualisieren. Die Browserprüfung und der im Referenzaudit genannte genehmigte Restabschluss stehen aus.
