# Z2 – Offene Posten nur mit Buchung

Stand 08.12.2026 · Teil der Zahlungsverkehr-Konsolidierung (`zahlungsverkehr-bestand-gap.md`).

**Regel:** Ein offener Posten entsteht und ändert sich nur im selben Vorgang wie die Hauptbuchbuchung. Sonst
laufen Nebenbuch (OP-Liste) und Hauptbuch (Forderungen/Verbindlichkeiten) auseinander.
Die Ratsche `tests/test_op_schreiber_ratsche.py` lässt keinen neuen Schreiber außerhalb der Buchungswege zu.

| Weg | Vorher | Jetzt |
|---|---|---|
| OP-Auszifferung (Z2a) | OP gemindert ohne Buchung, Fehler verschluckt | Zahlungseingangsweg: Bank an Forderung + OP + Protokoll in einer Transaktion; Storno bucht gegen |
| Zahlungsmeldung verarbeiten (Z2a) | Status zuerst, OP danach ohne Buchung | Status und Buchung gemeinsam |
| Skonto (Z2a) | ohne Steuerkorrektur gemindert | Klärung bis zur Freigabe der Skontokonten (§ 17 UStG) |
| Dauerauftrag ausführen (Z2b) | Debitoren-OP ohne Rechnung und Buchung (scheiterte zudem stets still) | Rechnungsentwurf `sales_invoice` in Docflow; Steuer, Buchung, OP beim Buchen |
| Strecke abschließen (Z2b) | Kreditoren-OP ohne Buchung | kein OP – Eingangsrechnung im Einkauf erfassen |
| Workflow-Trigger (Z2b) | `create_ap_op`/`create_ar_op`/`reverse_ar_op` auf nicht vorhandene Spalten | entfernt – OP aus der Buchung |
| Gutschrift-/Belastungsverrechnung (Z2b) | OP gemindert ohne Buchung | OP nur über gebuchte `purchase_credit_memo` |
| ERS-Abrechnung, Rechnungsprüfung (Z2c, offen) | Kreditoren-OP ohne Buchung | folgt |
