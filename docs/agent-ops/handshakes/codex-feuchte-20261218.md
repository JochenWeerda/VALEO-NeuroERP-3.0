# M0 – Feuchtewert im RLS-Test

Job 155100025612 in PR 424 scheiterte am eindeutigen Paar Regel und
Feuchte. Der Test verwendet dieselbe Regel, aber einen explizit anderen
Feuchtewert als die vorbereitete Zeile. Mandant bleibt beim Insert leer,
die Prüfung der Vererbung bleibt erhalten. Keine Änderung an Schema oder
Produktivcode. Python kompiliert. Für 100.000 nichtnegative Ausgangswerte
von numeric(5,1) bleibt der zweite Wert nach Rundung verschieden.
PostgreSQL-Nachweis über CI ausstehend. Danach PR 424 abgleichen.
