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


## F28 · Kundenwiderruf

Am 02.01.2027 ist der Zustandswechsel in revoke_customer_mandate implementiert. Mandant, Kunde, freigebender Akteur und Uhrzeit kommen vom Server. Die angezeigte Mandats-ID und Version dienen als Vorbedingung. Bei einem Konflikt muss das Portal neu laden. Auch nach Ablauf oder Beraterwechsel darf der ursprüngliche Kunde widerrufen. Der erste Widerruf erhöht die Version. Bei erneutem Aufruf mit der aktuellen widerrufenen Version bleibt das Objekt unverändert.

Nächster Schritt ist die transaktionale Anbindung. Unter Zeilensperre den aktuellen Stand laden und eine neue Revision mit genau einem Auditereignis atomar speichern. Bei unverändertem Objekt kein weiteres Ereignis schreiben. HTTP und Portal bleiben offen. Allgemeine Betriebsrechte ersetzen kein Mandat.

[PostgreSQL d27df29](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/actions/runs/53213433856/job/164787332297) bestätigt die vier F26-Fälle einschließlich Tiergruppentrennung. Für F28 sind fünf isolierte Modultests bestanden.


## F28 · Transaktionsgrenze am 02.01.2027

withdraw_mandate benötigt eine frische Session und einen WithdrawalStore. Der Adapter muss im Mandantenkontext die aktuelle Revision sperren, beim Anhängen die Vorgängerversion prüfen und für beide Schreibvorgänge die tatsächliche Zeilenzahl liefern. Nur genau eine Revision und ein Ereignis erlauben den Abschluss. Ein bereits widerrufener Stand mit aktueller Version erzeugt keine weiteren Einträge. Das erlaubte Ereignis mandate.revoke bestätigt ausschließlich die Berechtigung zum Widerruf.

Acht isolierte Tests mit simuliertem Speicher bestanden. Die Tabellen feeding_business_grants und crm_consents enthalten keine vollständige versionierte Zuordnung. Vor Anbindung müssen persistente Mandatsrevisionen und Auditablage abgestimmt werden. Danach Adapter mit konkurrierenden Sitzungen und echtem Rollback bei Auditfehler prüfen. Bis dahin keine HTTP-Freischaltung.


## F28 · Erteilung im Kundenportal

Die erste Revision entsteht mit issue_customer_mandate. Nur die Auswahl kommt aus der Maske. Sie enthält genau advisor_id, purpose, permissions, confirmed und valid_until. Alle Optionen starten unmarkiert. Bei geändertem Berater muss die Maske neu laden und erneut bestätigen lassen. Die Identität des Kunden und die aktuelle Zuordnung ermittelt der Server. Ein Ablauf ist entweder ausdrücklich unbefristet (null) oder ein zukünftiger Zeitpunkt mit Zeitzone.

Berechnen setzt Lesen voraus. Entwürfe und KI verlangen zusätzlich Berechnen. Fehlende Rechte werden nie ergänzt. Angebote erfordern ein getrenntes Mandat. Die Funktion erzeugt keine Bestellung und speichert noch keine Freigabe.

Sechs Erteilungs- und acht Widerrufstests isoliert bestanden. Vor API-Freigabe müssen Zuordnung und bestehende Mandate unter Sperre gelesen, doppelte Erstanlagen verhindert und Revision samt Ereignis atomar gespeichert werden. Der Speichervertrag ist noch abzustimmen.


## F28 · Rückgabe an #676

feeding_mandate_receipt formatiert eine vom Aufrufer nach Commit geladene Revision. Nur der freigebende Kunde darf die Bestätigung erhalten. Für aktive Erstanlagen wird die aktuelle Beraterzuordnung geprüft. Bei Widerruf bleibt der bisherige Berater in der Antwort, auch nach einem Wechsel. Ablaufzeiten entsprechen UTC mit drei Nachkommastellen. Höhere Genauigkeit vor dem Schreiben ablehnen. Keine Kunden- oder Mandantenkennung in der Rückgabe.

Vier Python-Tests sowie vier isolierte Vergleiche der Python-Antworten mit matchesReceipt aus 0b27c72 bestanden. [Acht Vitest-Fälle](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/actions/runs/53251513753/job/164909632674) auf dem Portalzweig bestanden. HTTP, persistenter Adapter und Prüfung der vollständigen Transaktion bleiben offen.

### Ablaufzeit bei Erteilung

Das Portal übermittelt optional ein Datum mit Uhrzeit bis Sekunden, T als Trenner
und Z oder einem numerischen Offset wie +01:00. Nachkommastellen dürfen über
Millisekunden hinaus nur Nullen enthalten. Andernfalls scheitert die Erteilung
vor dem Schreiben mit MANDATE_EXPIRY_INVALID. Die Bestätigung enthält den
Zeitpunkt in UTC mit drei Nachkommastellen. Es wird weder gekürzt noch gerundet.

### Erteilung und Bestätigung in einer Transaktion

grant_feeding_mandate erwartet eine frische Session. Der Adapter sperrt die
aktive Kundenbindung und Beraterzuordnung anhand der authentifizierten Identität.
Bei Vorversion 0 muss er konkurrierende aktive Freigaben desselben Zwecks für
dieselbe Kombination aus Mandant, Kunde und Berater atomar ausschließen.
Revision und Ereignis müssen jeweils genau eine Zeile schreiben. Das Rücklesen
muss den Datenbankstand nach Flush liefern. Abweichungen lösen einen Fehler aus.
Erst nach erfolgreichem Commit erhält der Aufrufer die Bestätigung.

Offen bleiben Speicheradapter und HTTP-Anbindung. Auf dem bestehenden Prüfstand
zwei gleichzeitige Erteilungen prüfen. Genau eine darf erfolgreich sein.
Bei Auditfehler darf keine Revision verbleiben. Nach Widerruf muss der nächste
Beraterzugriff scheitern. Die isolierten Vertragstests ersetzen diese Nachweise nicht.
