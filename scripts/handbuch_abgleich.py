"""Geprüfte Hinweise zu den beiden Abgleichlisten."""


def render_abgleich(path: str, label: str, module: str) -> str | None:
    if path == "sales/auftrag-lieferschein-abgleich":
        body = """**Ziel:** Bestellmenge und Lieferscheinzuordnung je Position eines freigegebenen Auftrags vergleichen.

**Schritte:**

1. Öffnen Sie **Auftrag und Lieferschein abgleichen**. Suchen Sie nach **Auftrag** und prüfen Sie **Pos.**, **Artikel-Nr.** und **Einheit**.
2. Vergleichen Sie **Bestellt** mit **Zugeordnet**. Zugeordnet zählt auch Lieferscheinentwürfe. Stornierte, rückgängig gemachte und gelöschte Lieferscheine zählen nicht mit.
3. Unverbindliches Beispiel mit synthetischen Daten: Von 5 t Mischfutter sind 3 t und 1,5 t in Lieferscheinen erfasst. Es bleiben 0,5 t Restmenge. Ist der zweite Lieferschein nur ein Entwurf, belegt er noch keine Auslieferung.
4. Öffnen Sie bei Unklarheiten den zugehörigen Auftrag über die Position. Vergleichen Sie die Lieferscheine mit den tatsächlichen Versandnachweisen.

**Ergebnis:** Die Restmenge entspricht der bestellten abzüglich der zugeordneten Menge. Null bedeutet vollständig zugeordnet. Prüfen Sie den Lieferstatus separat.

**Bei Abweichungen:** Eine negative Restmenge weist auf eine Überzuordnung hin. Vor einer weiteren Lieferung Entwürfe, Stornos und Einheiten prüfen. 500 kg entsprechen 0,5 t."""
    elif path == "einkauf/rechnung-abgleich":
        body = """**Ziel:** Eine Eingangsrechnung finden und die Prüfung gegen Bestellung und Wareneingang vorbereiten.

**Schritte:**

1. Öffnen Sie **Rechnungsabgleich** und filtern Sie nach **Rechnung-Nr.** und **Lieferant**. Kontrollieren Sie den **Status** vor der Bearbeitung.
2. Prüfen Sie im Rechnungsbeleg die Positionen gegen die Bestellung und die zugehörigen Wareneingänge. Vergleichen Sie Artikel, Menge, Preiseinheit und vereinbarten Nettopreis.
3. Unverbindliches Rechenbeispiel mit synthetischen Daten: Für 10 t Dünger zum Preis von 320 €/t liegen Wareneingänge über 8 t vor. Bei einer Rechnung über 10 t fehlen Nachweise für 2 t. Das entspricht 640 € netto vor Zu- und Abschlägen.

**Ergebnis:** Die Mengendifferenz ist beziffert. Der Listenstatus allein belegt weder einen vollständigen Abgleich noch eine Zahlungsfreigabe.

**Bei Abweichungen:** Suchen Sie nach weiteren Wareneingängen und prüfen Sie die Preiseinheit. Bleibt die Differenz bestehen, klären Sie sie mit Einkauf und Lager vor der Freigabe."""
    else:
        return None
    return f"### {label}\n\n**Route:** `/{path}` · **Modul:** `{module}`\n\n{body}\n"
