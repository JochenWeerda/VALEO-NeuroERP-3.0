---
title: CRM — API
type: reference
audience: [entwickler, integrator]
owner: domain/crm
status: aktiv
last_reviewed: 2026-06-27
version: 1.0.0
---

# CRM — API

## OpenAPI

- Gesamt: [openapi.json](../../../schnittstellen/openapi.json)
- Endpoint-Inventar: [endpoint-inventory.md](../../../schnittstellen/endpoint-inventory.md) — Filter `crm`, `business_partner`, `verkauf`

## Wichtige Endpoint-Module (Monolith)

| Modul | Fokus |
|---|---|
| `business_partners` | Geschäftspartner CRUD, Suche |
| `crm_*` | CRM-spezifische Routen (compat + Kern) |
| `verkauf` | Aufträge, Angebote (O2C-Vorstufe) |

## CRM-Microservice-Cluster

| Service | Port (Dev) | Basis-URL-Env |
|---|---|---|
| crm-core | 5600 | `CRM_CORE_BASE_URL` |
| crm-sales | 5700 | `CRM_SALES_BASE_URL` |
| crm-service | 5800 | `CRM_SERVICE_BASE_URL` |

Siehe [C4 Container](../../views/c4-02-containers.md) — CRM-Cluster-Tabelle.

## Authentifizierung

### WhatsApp-Benachrichtigungsvorbereitung (2026-10-11)

Die zwei POST-Wege unter /api/v1/whatsapp/dev/notify verlangen crm:write,
verifizierten OIDC-Mandanten/Urheber und idempotency_key (1 bis 120 Zeichen,
mindestens ein Nicht-Leerzeichen). Gleicher Auftrag liefert dieselbe Kennung;
anderer Inhalt oder Urheber zum selben Schluessel liefert 409. Request-Mandant
ist nur Konsistenzpruefung. GET /api/v1/whatsapp/dev/outbox verlangt crm:read,
listet ausschliesslich den Token-Mandanten und begrenzt limit auf 1 bis 200
(Default 50). pending_browser ist kein Versandnachweis.

Persistenz/Audit verwenden bestehende Kanal-Tabellen; generische
Prozess-/Freigabeansichten schliessen diesen reservierten Namensraum aus.
Entscheidung: [ADR-081](../../../adr/adr-081-whatsapp-browser-notification-persistence.md).

## WhatsApp-Bestell-Inbox: Zugriffsschutz (2026-10-12)

Alle fuenf Wege unter /api/v1/crm/bestell-inbox verwenden verifizierten OIDC-
Mandantenkontext. GET benoetigt crm:read, POST crm:write; admin:all erlaubt
keinen fremden Kontext. Rumpf-Mandanten und Rumpf-Urheber sind nicht erlaubt.
Aktive Kundenreferenz ueber public.kunden.business_partner_id zum eigenen
domain_crm.business_partners; Artikel im eigenen domain_inventory.articles.
Mehrere Matches bleiben unaufgeloest. Bestaetigung prueft Referenzen erneut
und nutzt Token-sub als Kontakt-Bediener. Replay-/Korrektur-Audit bleibt offen.
[Abnahme](../../../quality-assurance/whatsapp-inbox-access-20261012.md),
[Lernvertrag](../../../workflows/whatsapp-order-learning.md).

### Ausfuehrbarer MCP-Kontaktadapter (2026-09-21)

`POST /api/v1/mcp/tools/call` verbindet `crm.contact.log` mit demselben
`CrmKontaktService` wie die Oberflaeche. Verifizierter OIDC-Token mit `sub`,
`tenant_id` und Scope `crm:write` erforderlich. Ein abweichender Tenant-Header
wird abgewiesen. Kunden ohne passende Business-Partner-Mandantenzuordnung
werden nicht freigegeben. Standardmodus ist `dryRun`; `execute` verlangt
`idempotency_key`. Kontakt, Audit und Replay-Journal werden atomar gespeichert.
Weitere Tools sind dadurch nicht automatisch ausfuehrbar.

Vertrag und Nachweise: [MCP-Ausfuehrung](../../../quality-assurance/mcp-execution-crm-20260921.md).

Bearer Token + `X-Tenant-ID` — [ADR-032](../../../adr/adr-032-auth-enforcement-router-global-dependency.md)

## Aktivitaeten: Vertragsabgleich 2026-10-29

Sammlungsrouten mit und ohne abschliessenden Slash liefern unterschiedliche
Modelle. Vor der Studio-Listenfreigabe muessen Collection, Detail und Anlage
auf denselben vorhandenen Fachvertrag ausgerichtet werden; die zentrale
Listenpreset-Erweiterung allein entscheidet diese Quellfrage nicht.
[Nachweis und Integrationsgrenzen](../../../quality-assurance/studio-list-presets-20261029.md).


## Interne Kundenkopf-Pflege (17.11.2026)

`GET /api/v1/crm/customers/{id}/master-profile` erweitert die bestehende
Kundenprojektion um typisierte partner_*-Attribute des eigenen Partners und
seine erwartete Version. Interne Fachrollen erforderlich; kein Portal-Leseweg.
`POST .../master-profile/actions/bearbeiten` nutzt SCHREIBEN[CRM], die bestehende
MaskActionRuntime, serverseitigen Urheber, Versionsvergleich, Idempotenz und
atomaren Audit-/Outbox-Commit. Keine neue Tabelle, kein Servicecontainer.
[Grenzen und SQL-Nachweise](../../../quality-assurance/customer-master-field-parity-20261117.md).


## Gemeinschaftsmitglieder: Eigentumsgrenzen (17.11.2026)

`/catalog/communities/{community_id}/members` liest und schreibt ausschliesslich
Mitglieder eigener Partner im aktiven Token-Mandanten. PATCH/DELETE binden
zusaetzlich member_id an community_id aus der URL, Neuzuordnung verlangt einen
eigenen Zielpartner. Bestehende interne Leser-/CRM-Schreibrollen gelten weiter;
die globale Katalogpflege ist PLATTFORM/admin vorbehalten.
[SQL- und Rollennachweise](../../../quality-assurance/community-member-isolation-20261117.md).

## VK-05 – Sammelfakturierung

Beide Abfragen verwenden den angemeldeten Mandanten, verlangen Leserecht auf
Lieferscheine und Bearbeitungsrecht auf Verkaufsrechnungen. Beispielrumpf für
die Niederlassung 0 und einen Belegtag in Betriebszeit, beide Grenzen inklusive

```json
{"customer_id":"K1","branch_number":0,"start":"2026-03-29","end":"2026-03-29"}
```

| POST unter /api/v1/sales/o2c | Ergebnis |
|---|---|
| `/invoice-preview` | Liste je Währung, Positionen mit Quellversion und Restmengen je Einheit als Dezimaltext. Ohne Treffer leere Liste. |
| `/invoice-control.pdf` | Separater Abruf als PDF mit Mengen je Artikel und Einheit, ohne Preise. |

Fehlende Anmeldung ergibt 401, fehlende Rechte oder fremder Mandantenkontext 403,
unplausible Filter oder Mengen 422. Jede Abfrage liest neu und reserviert nichts.
[Entscheidungsvorschlag](../../../adr/adr-vk05-kontrolle-20261213.md)
