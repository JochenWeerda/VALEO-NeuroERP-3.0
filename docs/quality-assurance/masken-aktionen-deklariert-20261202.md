---
title: Maskenaktionen ohne Weg - tote Knoepfe entfernt, Bearbeiten ehrlich
type: reference
audience: [entwickler, qa]
owner: Claude Code
status: aktiv
last_reviewed: 2026-12-02
version: 1.0.0
description: Ratsche aktionen_nicht_deklariert von 264 auf 0 - Befund, Entscheidungsregeln, seitenweise Nachzuege.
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
| Bearbeiten mit echtem Schreibweg | 13 |
| Bearbeiten entfernt (Grund in `NUR_LESEN`) | 94 |
| seitenweise nachgezogen (Weg deklariert, Seite auf den deklarierten Weg) | 64 |
| Rollenpostfach (aus der Codex-Uebernahme M2-CRM-ROLLENPOSTFACH) | 4 |

## Seitenweise Nachzuege (64)

Je Seite: Weg in die ScreenDefinition, Body-Vertrag geprueft, Seite ruft denselben Weg (meist ueber
`useMaskRowCommands`: Sperre je Zeile, Begruendung, Wiederholungsschutz). Tests:
`packages/frontend-web/src/__tests__/pages/masken-kommandos-seiten.test.tsx`,
`tests/test_identitaet_klaerfall_nachweisraum.py`.

| Bereich | Weg |
|---|---|
| Rechnungsstapel, Fremdware (+Queue), Inventur-Nebenlaeufe, Produktionsleitstand, MDE, Tankstelle, Altsystem-Adapter, Dokumentenruecklauf | vorhandene Maskenkommandos `/actions/<key>` |
| Bestell-/Klaerfall-Inbox, Wiedervorlagen, GoBD-Export, Pruefkorb | vorhandene Fachwege; Klaerfall-Seite schickte `kunden_nr` statt `kundenNr` (422) |
| Artefakt-Freigabe | neuer Aktionsweg `/artifacts/{id}/actions/{freigeben,archivieren}` |
| Chargen, Bonus-Korrektur, Futtermittelkatalog, Strecke, Fracht-Storno, Letzte Dokumente | PATCH/POST/DELETE der Ressource mit deklarierten Eingaben |
| Auswertungen, Vorschauen, Studio-Historie, Leitstand | `view`/`download`/`refresh` (lokal); `refresh` jetzt generisch im Cockpit-Renderer |
| Fuetterungs-Spezialoberflaechen | Weg der Oberflaeche bzw. lokale Ansicht, `surfaceOnly` |

Nebenbefunde behoben: Bearbeiter kam in Klaerfall-Inbox (`resolvedBy`) und Nachweisraum (`bediener`, Rueckfall
"KIM") aus dem Rumpf statt aus dem Token; Aenderungshistorie las `valid` aus der Axios-Antwort; Letzte Dokumente
und Altsystem-Adapter verschluckten Fehler. Die MCP/CLI-Sperre "docflow ohne Adapter" meint den Belegspeicher;
`/docflow/evidence` (Nachweisraum) ist ausgenommen, Agenten bleiben ueber die Faehigkeitspruefung gesperrt.

## Rollenpostfach (Uebernahme von Codex, 02.12.2026)

Codex (M2-CRM-ROLLENPOSTFACH, lokal, ungepusht) hatte Zuordnen/Senden/DMS-Uebernahme als `inputFlow` und eine
feste Rollenregel in `screen-permissions.ts` vorgesehen. Uebernommen: Belegsprung ueber `resolveRowRoute`,
Rechtetest. Ersetzt: Senden und Uebernahme laufen ueber die vorhandenen Maskenkommandos, Zuordnen ueber den
Fachweg mit Eingaben; die Rechte kommen aus der generierten Projektion (gleiche Rollen wie die feste Regel),
die Seite hat eine Sperre je Nachricht. Nicht uebernommen: Inbox-`inputFlow` und Batch-12-"Oeffnen" als
Zeilendialog (hier bereits ueber deklarierte Wege bzw. entfernt).

Betriebsprofil (aus Codex' Entwurf, geklaert): `/crm/betriebsprofile/{id}` bedient `app/crm/router.py`
(PUT mit `exclude_unset`, mandantengebunden, Antwort mit `id`); `farm_profiles.py` ist ein anderer Pfad. Der
Maskenkopf zeigte `vvvo_nr`/`ort`/`status`, die das Betriebsprofil nicht fuehrt - jetzt die Felder der Ressource.
Bearbeiten ueber `BEARBEITEN_WEGE` (13 Wege).

VVVO-Nr. (Nutzervorgabe 02.12.2026): Die Registriernummer nach ViehVerkV gehoert zu jeder
Futtermittellieferung und wird bei Rueckrufen und in der QS gebraucht. Das Betriebsprofil fuehrt sie jetzt als
Spalte `vvvo_nr` (Migration `crm_betriebsprofil_vvvo_20261202`: 12 Ziffern, wahlweise mit 276; Index je Mandant).
Die API normalisiert Leerzeichen/Punkte und lehnt andere Formate ab; Kopf, Anlage und Bearbeiten fuehren das Feld.

## Folgeauftraege aus `NUR_LESEN`

- Platzhaltermasken (Kategorie `PLATZHALTER`): echte Ressource und Felder festlegen oder Maske entfernen.
- Kontakt, Lieferant, Kunde, Kontrakt: Feldvertrag mit dem Aenderungsweg abstimmen.
- Vertreter, Einzel-/Mischfutterstamm: Maske um alle Felder des Vollersatzes ergaenzen.
