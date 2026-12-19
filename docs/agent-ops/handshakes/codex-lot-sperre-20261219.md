# M4 Chargenentnahme

Basis ist #442 auf main (611620262). Der PR-Lauf 50492354899 bestätigt elf Tests im Lieferscheinmodul.
FEFO überspringt Chargen mit Sperrgrund. Einzelentnahme prüft zusätzlich den aktiven Status.
Beide Wege lehnen Mengen außerhalb der positiven NUMERIC(14,3)-Werte vor der Zeilensperre ab.

22 lokale Tests aus SPEC-P1-08 und TestLotTraceService bestanden, DB-freier Preflight grün.
PostgreSQL über CI. Als Nächstes eine aktive Charge mit Sperrgrund vor einer freien
Charge im PostgreSQL-Fixture prüfen und unveränderten Sperrbestand belegen.
