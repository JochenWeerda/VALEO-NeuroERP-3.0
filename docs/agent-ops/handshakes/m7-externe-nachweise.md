# M7 – Externe Nachweise am 29.12.2026

Die Simulation auf 8433f9ed liefert im JSON-Feld external_requirements je Pflicht die Profilkennung, Prüfkennung, den Einzelstatus und die Anforderung. Die Liste enthält auch Prüfungen, bei denen bereits interne Belege fehlen. Die bisherige Fehlerpriorität bleibt bestehen. Drei lokale Tests bestanden. JSON-Datei und Konsolenausgabe stimmen überein.

| Prüfung | Noch vorzulegender Nachweis |
|---|---|
| GOBD-04 | Steuerberaterabnahme der konkreten Verfahrensdokumentation |
| KASSE-04 | Hersteller- oder Prüfwerkzeugabnahme mit produktiver TSE |
| SEC-04 | Betriebsübung mit Cluster und Alarmkanal |
| DSGVO-04 | Datenschutzfreigabe und unterzeichnete AVV/DSFA |
| OPS-04 | Beobachtete Wiederherstellungs- und Störungsübung |
| SOC2-CC6 | Betreiberprotokoll für Offboarding und Rechteprüfung |
| SOC2-CC7 | Beobachtete Störungs- und Wiederherstellungsübung im Zielbetrieb |
| SOC2-CC8 | Branchschutz für main mit Reviewpflicht und erforderlichen Prüfungen |
| SOC2-CC9 | Unterzeichnetes Verzeichnis der Auftragsverarbeiter und Unterauftragnehmer |
| SOC2-A1 | Nachweis des 15-Minuten-Wiederanlaufziels und Erntepeak-Lasttest auf Staging |
| SOC2-C1 | Nachweise für Historienbereinigung, Geheimnisrotation und Datenschutzentscheidung |

Nächster Schritt ist der lesende Abgleich von SOC2-CC8 mit den wirksamen GitHub-Regeln. Erfolgreiche CI-Läufe allein belegen keine Reviewpflicht. Keine Freigabe und keine Änderung der Betriebsumgebung.
