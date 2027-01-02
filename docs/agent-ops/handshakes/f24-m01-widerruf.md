# Widerruf bei mobiler Ist-Fütterung

F24-M01 zu #649 und #670. Der HTTP-Test test_actual_replay_after_business_revocation prüft mit synthetischer Identität und unveränderter Sitzung die Ablehnung vor der Freigabe, Anlage und idempotente Wiederholung mit Schreibrecht sowie den Entzug über die Betriebs-API. Danach müssen alter und neuer Schlüssel abgewiesen werden, die Liste leer und genau ein Datensatz für die Planversion vorhanden sein.

F24-M01 zu #649 und #670. Der HTTP-Test test_actual_replay_after_business_revocation verwendet require_db für die strikte PostgreSQL-Auswahl. Nach dem Entzug für A erhält derselbe Bearbeiter in derselben Sitzung Schreibrecht für B. Nur der Datensatz von B darf sichtbar sein. Wiederholung und Neuanlage für A müssen weiterhin 404 liefern. Beide Freigaben werden im finally entzogen.

Syntax und Teststruktur lokal geprüft. Den Lauf mit needs_live_db auf dem neuen Commit auswerten. Zwei Betriebe sind noch kein Beleg für zwei getrennte CRM-Kunden, Browserwechsel oder die F25-Mandatsprüfung.
