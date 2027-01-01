# F25 Kundenmandat für Fütterungsberatung

Ein Kunde kann dem zuständigen Außendienst ausdrücklich erlauben, seine
Fütterungsdaten einzusehen, Rationen zu berechnen, Rationsentwürfe zu speichern,
KI-Empfehlungen zu erzeugen und zweckgebundene Angebote zu erhalten. Die
Freigabe ist pro Mandant, Kunde, Außendienst und Zweck gebunden. Ohne aktive
Freigabe gilt **deny by default**.

| Fähigkeit | Berechtigung |
| --- | --- |
| Bestehende Ration lesen | rations.read |
| Ration berechnen | rations.calculate |
| Entwurf hinterlegen | rations.drafts.write |
| KI-Beratung ausführen | rations.ai.advice |
| Passende Angebote anzeigen | offers.personalized |

## Sicherheitsvertrag

- Jede Anfrage bindet tenant_id und customer_id aus dem authentifizierten Kontext.
- advisor_actor_id muss exakt dem freigeschalteten Außendienst entsprechen.
- Ein Außendienst darf sich nicht selbst freischalten.
- Zweck, Gültigkeitsbeginn, Ablauf und Widerruf werden versioniert protokolliert.
- Ein KI-Job prüft das Mandat beim Start und vor dem Speichern erneut.
- Ein Entwurf ist kein aktiver Plan und löst keine Bestellung, Buchung oder externe Nachricht aus.
- Die Persistenzverdrahtung verwendet bestehende Consent-, Freigabe- und RLS-Regeln.
- Dieses Paket führt bewusst keine Migration und keine neue Datenbank ein.

F26 ergänzt API und persistente Versionierung. F27 ergänzt Job-Start-/Save-Recheck
und eine unveränderliche Auditspur.

## Stand des Prüfmoduls

19 isolierte Tests bestanden. Vor jeder Berechnung Lesen und Berechnen prüfen, für KI und Entwurf jeweils Zusatzrecht verlangen. Vor Speicherung aktuelle Zuordnung und Mandat unter Sperre neu laden. API, Persistenz und ERP-Autonomieprüfung bleiben offen.

Der Server muss die berechtigte Kundenidentität und die aktuelle Außendienstzuordnung unabhängig vom Mandat ermitteln. `feeding_advice` und `personalized_offers` erfordern getrennte Mandate. Eine allgemeine Einwilligung genügt nicht.

## F26 · Versionsbindung des Entwurfs

Der serverseitige Resolver muss eine positive ganzzahlige `mandate_version` liefern. Die Version der Richtlinie (`policy_version`) ist davon unabhängig. Jede Änderung der Kundenfreigabe muss die Mandatsversion erhöhen, auch wenn zwischenzeitlich entfernte Rechte wieder erteilt werden. Eine fehlende Version hat keinen Standardwert.

Der Entwurfsdienst vergleicht den vollständigen Kontext vor der Berechnung und unter Sperre vor dem Schreiben. Eine andere gültige Version führt zu `MANDATE_CONTEXT_CHANGED` und Rollback. Bei Erfolg erhält der Schreibdienst Mandats-ID und Version im Snapshot. Persistente Vergabe, Sperre und API-Konfliktantwort bleiben gesondert nachzuweisen.
