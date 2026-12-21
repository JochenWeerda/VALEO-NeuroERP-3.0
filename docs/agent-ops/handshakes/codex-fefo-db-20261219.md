# M4 – FEFO am Lagerplatz

Der neue PostgreSQL-Fall prüft die Entnahme von 1500 kg aus 5000 kg.
Die früher ablaufende Charge Z liefert 1000 kg, A weitere 500 kg.
2000 kg ohne MHD müssen unberührt bleiben. Erwarteter Artikelbestand
nach der Pickbestätigung ist 3500 kg. 51 isolierte Tests grün, sieben
Integrationstests gesammelt. Nächster Schritt ist der Ausführungsnachweis
im Backend-Job und die getrennte Prüfung abgelaufener Chargen.
Der WMS-Test deckt den separaten Lot-Dienst nicht ab.

PR 437 ist integriert. Die Studio-Liste lager/umlagerung erfasst
Lagerentwürfe und ruft den Platztransfer bin-transfers nicht direkt auf.
Der UI-Nachweis für die MHD-Fehlermeldung bleibt daher offen.
