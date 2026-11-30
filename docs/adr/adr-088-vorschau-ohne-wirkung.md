# ADR-088: Vorschau ohne Wirkung - zentrale Schranke und nur lesende Transaktionen

**Status:** Accepted (Vorgabe des Produktverantwortlichen vom 30.11.2026: Preview/Execute systemweit, P0)
**Datum:** 2026-11-30

## Kontext

Maske, CLI und Agenten fragen eine Aktion vorab an: Das Feld `_mode` im Rumpf (`dryRun`, `validate`, `propose`)
verlangt eine Pruefung ohne Wirkung, `execute` oder kein Feld die Ausfuehrung. Die Objektmaske
(`UniversalNativeDetailPage`) schickt den Trockenlauf bei jeder Aktion ab Gefahrstufe `moderate`, das CLI
(`valeo_cli/support.py`, `--modus`) bei jeder Aktion, die es ausfuehren kann.

Beim Bau der Genossenschaftsmasken (ADR-087, Schnitt 8) fiel auf, dass der REST-Schritt des Laufs `_mode` nicht
kennt und den Trockenlauf ausgefuehrt haette. Eine Pruefung aller registrierten Maskenaktionen ergab:

| Maskenaktionen mit Fachweg | Anzahl |
| --- | --- |
| Weg wertet `_mode` aus (gemeinsame Maskenlaufzeit `run_delegated_mask_action` u. a.) | 180 |
| **Weg kennt `_mode` nicht** - eine Vorschau fuehrt aus | **128** |
| davon ab Gefahrstufe `moderate` (Objektmaske schickt Trockenlauf) | 89 |
| Adapter (DocFlow, Ernte) und Ressourcen-/Zeilenbefehle - Vorschau gar nicht angeboten | 32 |

Betroffen waren unter anderem das Loeschen von Vordrucken und Sammelabrechnungen (`DELETE` ohne Modus,
Gefahrstufe `critical`): `valeo-cli ... --modus dryRun` haette geloescht, auch durch einen Agenten. Die statische
Erkennung ist eine Schaetzung (ein erster Lauf hielt `response_model` fuer `_mode`); einzelne Wege nachzubessern
haette die Garantie wieder an jede neue Route gehaengt.

## Entscheidung

Fuer jede Anfrage mit `_mode` ungleich `execute` gilt zentral (`app/core/vorschau.py`):

1. **Schranke vor dem Fachweg.** Eine reine ASGI-Middleware (innerste Schicht, in `main.py` und `app/main.py`)
   liest den JSON-Rumpf schreibender Anfragen, ermittelt die Route und laesst die Vorschau nur zu Wegen mit
   **Vorschauvertrag** durch: Antwort `MaskActionResult` (gemeinsame Maskenlaufzeit) oder ausdruecklich
   `@vorschaufaehig`. Jeder andere Weg antwortet `409 vorschau_nicht_unterstuetzt`; sein Code laeuft nicht. Damit
   gibt es auch keine externen Aufrufe aus einer Vorschau - ein Datenbank-Rollback allein haette diese nicht
   zurueckgenommen.
2. **Nur lesende Transaktionen.** Waehrend einer Vorschau setzt die Engine in jeder Transaktion
   `transaction_read_only = on` (PostgreSQL erlaubt das Einschalten jederzeit, auch nach der Mandantenbindung; nach
   einem Savepoint-Rollback wird es erneut gesetzt). Auch ein Vertragsweg, der in der Vorschau doch schreibt -
   Fachdaten, Audit, Outbox -, scheitert an der Datenbank. Zeilensperren (`FOR UPDATE`, `FOR SHARE` ...) verbietet
   PostgreSQL dort; die Pruefung vieler Wege sperrt ihre Zeile (z. B. die Zahlungslauf-Freigabe). In der Vorschau
   entfallen diese Klauseln aus lesenden Abfragen - geschrieben wird nichts, und die Ausfuehrung sperrt und prueft
   erneut. Ein `SKIP LOCKED` liest in der Vorschau daher auch gesperrte Zeilen.
3. **Oberflaeche:** Eine `409 vorschau_nicht_unterstuetzt` heisst "keine Vorschau"; die Objektmaske fuehrt nach der
   schon gegebenen Bestaetigung aus wie eine Aktion ohne Vorschau. Das CLI zeigt die Ablehnung.
4. **Vertragstest** `tests/test_vorschau_vertrag.py`: jede Maskenaktion wird mit `_mode: dryRun` gegen den
   Pruefstand gerufen - abgelehnt oder ohne Schreibversuch und ohne 5xx; eine Anfrage, die schon an Mandant,
   Anmeldung oder Rechten endet, zaehlt als Fehler (sie bewiese nichts). Schreibversuche erkennt der Test am Engine
   (SQLSTATE 25006), nicht am Antworttext - die Maskenlaufzeit meldet einen Datenbankfehler nur als "nicht
   gespeichert" (so blieb die Zeilensperre der Zahlungslauf-Pruefung in der Erstfassung verborgen).

Ausgefuehrt wird nur mit `execute`; Rechte, Zustand und Wiederholschutz prueft der Fachweg dabei erneut (die
Maskenlaufzeit tut das: Pruefung im Ausfuehrungsmodus, Savepoint, Audit und Ereignis in einer Einheit,
Wiederholschluessel unter `pg_advisory_xact_lock`).

## Abgrenzung und offene Punkte

* `@vorschaufaehig` tragen nur Wege mit eigener Vorschau, deren Vorschauzweig geprueft nichts schreibt und nichts
  nach aussen ruft: die drei Aktionswege von `activities`, `crm_360.create_activity_action` und die drei
  Aktionswege von `feeding_feed_analyses`. Die Liste steht im Vertragstest (`GEPRUEFT_VORSCHAUFAEHIG`); eine neue
  Markierung ohne Eintrag macht ihn rot. `versandprofile` und `beleg_import` lehnen eine Vorschau selbst ab (422);
  dort ist die 409 der Schranke die genauere Antwort.
* **Datenstand zwischen Vorschau und Ausfuehrung:** heute nur ueber `requiresExpectedVersion` versionierter Objekte.
  Ein allgemeiner Vorschau-Fingerabdruck (Zustand + Angaben, geprueft bei `execute`) ist ein eigener Schnitt.
* **MCP-Werkzeuge** werten `mode` je Werkzeug in `mcp_execution_service.py` aus, nicht ueber HTTP-Masken-Wege; die
  Schranke greift dort nicht. Ihr Vertragstest folgt.
* **Unveraenderbarer Audit-Nachweis:** `domain_crm.crm_action_audit_log` hat in den Migrationen keine Sperre gegen
  `UPDATE`/`DELETE`; eine Append-only-Regel ist offen.
* Ausfuehrung mit externen Wirkungen soll ueber die Outbox laufen; direkte externe Aufrufe in Fachwegen sind nicht
  inventarisiert.

## Konsequenzen

* Neue schreibende Wege brauchen keinen eigenen Vorschauschutz; ohne Vorschauvertrag bieten sie schlicht keine.
* Eine Vorschau kann nichts mehr schreiben - auch kein Audit. Wer eine Vorschau protokollieren will, tut es ausserhalb
  der Datenbanktransaktion (Log) oder als ausgefuehrte Aktion.
