# F26 – Mandatsnachweis bei der Entwurfserstellung

Der Beraterdienst übergibt nach der zweiten Prüfung unter Sperre die Entscheidung für
`rations.drafts.write` an den Rationsdienst. Dieser gleicht Mandant, Akteur, Aktion,
Entscheidung, Mandats-ID und Version ab. Das bestehende Ereignis `version_created`
enthält den Nachweis unter `delta.delegation`. Die Speicherung erfolgt mit der Version
vor dem Commit. Freitext und Futterkomponenten gelangen nicht in den Mandatsnachweis.
Eine normale Version erhält keinen Mandatsnachweis aus dem Eingabe-Snapshot.

## Prüfstand am 01.01.2027

61 isolierte Tests bestanden, darunter Schreibfehler mit Rollback und widersprüchliche
Nachweise. Die Datenbanksitzung ist simuliert. Architekturprüfung ohne Datenbank grün.
Die beiden [PostgreSQL-Fälle zu Betriebsrechten](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/actions/runs/53105734346/job/164448371706)
sind auf dem Vorgänger #653 belegt.

Nach #653 den Zweig mit main abgleichen und die neue Audit-Zeile auf PostgreSQL
zusammen mit der Rationsversion prüfen. Ablehnungen werden nicht dauerhaft protokolliert.
Der persistente Mandatsresolver, die Kundenfreigabe und der API-Zugang bleiben offen.
