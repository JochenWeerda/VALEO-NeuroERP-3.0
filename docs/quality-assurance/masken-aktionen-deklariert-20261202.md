---
title: Maskenaktionen ohne Weg - tote Knoepfe entfernt, Bearbeiten ehrlich
type: reference
audience: [entwickler, qa]
owner: Claude Code
status: aktiv
last_reviewed: 2026-12-02
version: 1.0.0
description: Ratsche aktionen_nicht_deklariert von 264 auf 68 - Befund, Entscheidungsregeln und offener Rest.
---

# Maskenaktionen ohne Weg (02.12.2026)

Die Ratsche `aktionen_nicht_deklariert` in `config/mask_studio_ratchet.json` fuehrte 264 Maskenaktionen
ohne jeden deklarierten Weg (kein `commandEndpoint`, keine Navigation, kein `localEffect`, keine
Begruendung). Ohne Vertrag gibt es fuer sie weder MCP noch CLI.

## Befund

- `NativeListPage` kehrt bei einer solchen Aktion still zurueck; `UniversalNativeDetailPage` schickt sie
  an `useActionRuntime`, das ohne Endpunkt nichts ausfuehrt. Der Knopf ist sichtbar und tut nichts.
- 89 davon waren Ersatz-Zeilenaktionen "Oeffnen" (`open`/`open_source`) der Kontroll-Worklists. Oeffnen
  laeuft dort bereits ueber `rowRouteTemplate` (`{source_route}`) - Zeilenklick und Detailband, nur wenn
  die Zeile ein Ziel hat. Keine der 77 Batch-12-Listen hat eine Detailmaske.
- 108 waren "Bearbeiten" auf Stamm-ObjectPages. Viele dieser Masken haengen an fachfremden Ressourcen
  (Systemeinstellungen auf `/articles`, Backup/Restore auf `/admin/benutzer`, Hauptversammlung,
  Stimmrechte und Zeichnungen auf dem Mitgliederstamm) und zeigen Platzhalterfelder.

## Entscheidungsregeln

Ein Knopf bekommt nur dann einen Weg, wenn er ehrlich ist; sonst entfaellt er mit Grund.
`stub_reason` kam nicht in Frage: Die Liste `aktionen_nicht_verfuegbar` darf ebenfalls nur schrumpfen.

Bearbeiten wird verdrahtet (`app/core/stamm_bearbeiten_vertraege.py`, `BEARBEITEN_WEGE`), wenn

1. der Entity-Endpunkt die fachlich richtige Ressource der Maske ist,
2. das Request-Schema (OpenAPI) jedes Feld annimmt und kein Pflichtfeld fehlt,
3. der Handler teilweise aktualisiert (`exclude_unset` bzw. nur gesetzte Werte) oder die Maske beim
   Vollersatz alle Felder liefert,
4. die Antwort die `id` auf oberster Ebene traegt (Erfolgspruefung `resource.v1`),
5. die Aenderung keine Buchung umgeht (Menge einer Charge, Nettogewicht eines Wiegescheins).

Die Freigabe steht gleichlautend in `valeo_cli/resource.py` und
`packages/frontend-web/src/components/mask-builder/runtime/resource-response-adapter.ts`;
`tests/test_stamm_bearbeiten_vertraege.py` haelt die drei Stellen gleich.

| Ergebnis | Anzahl |
|---|---|
| Oeffnen-Ersatzaktion entfernt | 89 |
| Bearbeiten mit echtem Schreibweg | 12 |
| Bearbeiten entfernt (Grund in `NUR_LESEN`) | 95 |
| offen | 68 |

## Offener Rest (68)

Echte Fachaktionen, deren Seite einen eigenen Endpunkt ruft, ohne dass die ScreenDefinition ihn kennt
(Rechnungsstapel, Produktionsleitstand, Fremdware, Inventur-Nebenlaeufe, Tankstellen- und Legacy-Adapter,
Dokumentenruecklauf, CRM-Postfach und -Inboxen, Rationseditor, Futtermittelkatalog-Bearbeiten u. a.).
Vor dem Entfernen eines Knopfs wurde je Maske geprueft, ob die Seite den Schluessel selbst behandelt;
nur `FeedingFeedDetail` tut das (gefuehrte Revision) - dort bleibt der Knopf. Je Seite: Endpunkt in die
ScreenDefinition, Body-Vertrag pruefen (Seiten schicken teils `{reason}`, der generische Weg
`_auditReason`), Seite auf den generischen Renderer mit Doppelausfuehrungsschutz, MCP-Klassifikation und
CLI. Eigener Auftrag, seitenweise.

## Folgeauftraege aus `NUR_LESEN`

- Platzhaltermasken (Kategorie `PLATZHALTER`): echte Ressource und Felder festlegen oder Maske entfernen.
- Kontakt, Lieferant, Kunde, Kontrakt, Betriebsprofil: Feldvertrag mit dem Aenderungsweg abstimmen.
- Vertreter, Einzel-/Mischfutterstamm: Maske um alle Felder des Vollersatzes ergaenzen.
