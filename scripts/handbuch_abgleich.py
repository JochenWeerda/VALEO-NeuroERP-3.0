"""Geprüfte Hinweise zu den beiden Abgleichlisten."""


def render_abgleich(path: str, label: str, module: str) -> str | None:
    if path == "sales/auftrag-lieferschein-abgleich":
        body = """**Ziel:** Den Status eines Eintrags nachschlagen. Die Liste zeigt keine Gegenüberstellung von Auftrags- und Liefermengen.

**Schritte:**

1. Öffnen Sie **Auftrag Lieferschein Abgleich**. Filtern Sie nach **Id** oder **Name** und prüfen Sie **Status** und **Updated At**.
2. Öffnen Sie den zugehörigen Auftrag und die Lieferscheine separat. Vergleichen Sie Belegbezug, Artikel und Einheit. Berücksichtigen Sie alle gültigen Teillieferungen und Stornos.
3. Unverbindliches Rechenbeispiel mit synthetischen Daten: Von 5 t Mischfutter wurden 3 t und 1,5 t geliefert. Ohne weitere Bewegungen bleiben 0,5 t offen.

**Ergebnis:** Sie haben die Restmenge anhand der Belege ermittelt. Die Liste selbst ändert den Auftrag nicht.

**Bei Abweichungen:** Prüfen Sie zuerst, ob eine Lieferung in Kilogramm erfasst wurde. 500 kg entsprechen 0,5 t. Lässt sich ein Beleg nicht eindeutig zuordnen, klären Sie die Zuordnung vor einer Nachlieferung."""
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
