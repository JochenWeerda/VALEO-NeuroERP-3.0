# SOC2-CC8 – Branchschutz von main

Mit python scripts/check_main_protection.py die klassische GitHub-Branch-Protection lesend gegen die SPEC-P0-06-Vorlage prüfen. Der Aufruf verwendet gh api GET und gibt weder Konten noch die API-Antwort aus. Rückgabewert 0 bedeutet, dass die geprüften Mindestbedingungen erfüllt sind. 1 meldet Abweichungen, 2 einen fehlenden Nachweis. Stärkere Reviewpflichten und erzwungene Adminregeln sind zulässig.

Am 29.12.2026 waren vier Tests und der CODEOWNERS-Abgleich für vier Pfade erfolgreich. Die drei geforderten Jobnamen sind in den Workflows vorhanden. Der Live-Abruf ergab 2 wegen fehlender CLI-Anmeldung. Der Status von SOC2-CC8 bleibt offen.

Als Nächstes den Abruf mit leseberechtigtem Zugang wiederholen und ergänzend die aktiven Repository- und Organisationsregeln sowie Ausnahmen prüfen. Ein positives Ergebnis für klassische Regeln allein ist keine Betriebsfreigabe. Keine Änderung der Schutzregeln.
