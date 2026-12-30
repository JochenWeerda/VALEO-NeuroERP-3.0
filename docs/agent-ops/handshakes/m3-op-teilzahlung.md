# M3 – Teilzahlung und Restzahlung

Der synthetische Debitorenposten über 1.000,00 Euro muss nach 600,23 Euro noch 399,77 Euro offen zeigen. Der Versuch, weitere 400 Euro zu buchen, darf weder Journal noch Auszifferung verändern. Nach Zahlung des exakten Restes müssen zwei getrennte Buchungen Bank an Forderungen und zwei Auszifferungen vorliegen. Eine wiederholte Restzahlung muss ohne weitere Buchung scheitern.

Basis 0dc3ae04. Fünf isolierte Clearing-Tests bestanden. Die Auswahl mit pytest -m needs_live_db in tests/test_zahlungen_fibu.py erfasst den neuen Fall. Lokal fehlt der Prüfstand. Nächster Schritt ist der Nachweis der tatsächlichen Ausführung von test_teilzahlung_und_restzahlung_buchen_genau_zweimal in der PostgreSQL-CI. Ein übersprungener Test genügt nicht. Keine Änderung der Buchungslogik oder Freigabe.

Am 29.12.2026 scheiterte die Restzahlung in CI 52515797989 am eindeutigen Index uq_journal_tenant_number. Jede Zahlung erhält jetzt eine separate ZE-Nummer mit 64 zufälligen Bits. Die Rechnungsnummer bleibt als Referenz erhalten. Der eindeutige Index bleibt aktiv. Sechs isolierte Tests bestanden. Als Nächstes denselben unveränderten PostgreSQL-Fall in PR #611 erneut prüfen.
