# Widerruf bei mobiler Ist-Fütterung

F24-M01 zu #649 und #670. Der HTTP-Test test_actual_replay_after_business_revocation prüft mit synthetischer Identität und unveränderter Sitzung die Ablehnung vor der Freigabe, Anlage und idempotente Wiederholung mit Schreibrecht sowie den Entzug über die Betriebs-API. Danach müssen alter und neuer Schlüssel abgewiesen werden, die Liste leer und genau ein Datensatz für die Planversion vorhanden sein.

Python-Syntax geprüft. Lokaler PostgreSQL-Prüfstand fehlt. Ausführung des konkreten Tests im bestehenden Prüfstand und Wechsel auf Betrieb B bleiben offen. Dieser Test umfasst betriebliche Grants, keine vollständige F25-Mandatsabnahme.
