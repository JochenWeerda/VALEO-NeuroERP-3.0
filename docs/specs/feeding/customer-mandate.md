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
