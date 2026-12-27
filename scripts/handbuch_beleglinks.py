"""Fachliche Anleitungen für Beleglinks und ihre Routenvarianten."""

_PRUEFUNGEN = {
    "verkaufsangebot": (
        "Verkaufsangebot prüfen",
        "Vergleichen Sie Kunde, Gültigkeit, Menge und Preisbasis mit der Anfrage.",
        "5 t zu 31 €/dt ergeben 1.550 € netto.",
        "Klären Sie vor der Zusage, ob die Fracht enthalten ist.",
    ),
    "lieferschein": (
        "Lieferschein im Verkauf prüfen",
        "Ordnen Sie den Lieferschein anhand von Auftrag, Lieferanschrift und Artikel zu.",
        "Von 5 t Mischfutter stehen 3 t auf dem Lieferschein.",
        "Prüfen Sie die verbleibenden 2 t gegen weitere Lieferbelege. Ein Entwurf belegt keinen Versand.",
    ),
    "ausgangsrechnung": (
        "Ausgangsrechnung prüfen",
        "Vergleichen Sie Kunde und Leistungsdatum mit dem Lieferschein. Prüfen Sie die abgerechnete Menge.",
        "3 t zu 310 €/t ergeben 930 € netto vor Zuschlägen.",
        "Klären Sie doppelt berechnete Lieferungen vor dem Versand der Rechnung.",
    ),
    "kunde": (
        "Kundenstamm prüfen",
        "Vergleichen Sie Kundennummer, Betriebsname und Ort mit dem Auftrag.",
        "TEST-K-17 und TEST-K-71 heißen beide Musterhof.",
        "Wählen Sie bei Namensgleichheit anhand der Kundennummer aus. Ändern Sie keine Stammdaten zur Korrektur eines einzelnen Auftrags.",
    ),
    "anfrage": (
        "Einkaufsanfrage prüfen",
        "Vergleichen Sie Artikel, Spezifikation, Menge und gewünschten Liefertermin mit dem Bedarf.",
        "Für 10 t Dünger werden 20 Big Bags zu 500 kg benötigt.",
        "Fordern Sie bei abweichender Gebindegröße ein vergleichbares Angebot an.",
    ),
    "lieferantenangebot": (
        "Lieferantenangebot prüfen",
        "Prüfen Sie Bezug zur Anfrage, Preisbasis, Gültigkeit und Lieferbedingungen.",
        "32 €/dt entsprechen 320 €/t.",
        "Vergleichen Sie Angebote erst nach Umrechnung auf dieselbe Einheit und Frachtbasis.",
    ),
    "avis": (
        "Anlieferavis prüfen",
        "Vergleichen Sie angekündigten Termin, Entladestelle und Menge mit der Bestellung.",
        "Angekündigt sind 8 t von 10 t.",
        "Klären Sie die übrigen 2 t mit dem Lieferanten. Das Avis ersetzt keinen Wareneingang.",
    ),
    "auftragsbestaetigung": (
        "Auftragsbestätigung im Einkauf prüfen",
        "Vergleichen Sie Bestellnummer, Menge, Preis und Termin mit der Bestellung.",
        "Bei 10 t zu bestätigten 323 statt bestellten 320 €/t beträgt die Differenz 30 € netto.",
        "Klären Sie die Abweichung vor der Annahme der Konditionen.",
    ),
    "bestellung": (
        "Einkaufsbestellung prüfen",
        "Vergleichen Sie Lieferant, Lieferort und Bestellpositionen mit dem angenommenen Angebot.",
        "10 t zu 320 €/t ergeben 3.200 € netto vor Zuschlägen.",
        "Prüfen Sie bei abweichendem Betrag zuerst die Preiseinheit. Lösen Sie keine zweite Bestellung aus.",
    ),
    "frachtauftrag": (
        "Frachtauftrag in der Liste finden",
        "Suchen Sie in der Liste nach dem Frachtauftrag. Vergleichen Sie Abholort, Ziel und Termin mit der Disposition.",
        "TEST-F-17 und TEST-F-18 haben dasselbe Ziel, aber unterschiedliche Ladetage.",
        "Ordnen Sie die Fahrt anhand der Auftragsnummer zu. Eine identische Zieladresse reicht nicht aus.",
    ),
    "gutschrift": (
        "Gutschrift oder Belastung zuordnen",
        "Prüfen Sie in der Liste Belegart und Bezug zur Eingangsrechnung.",
        "Eine Preisminderung von 2 €/t für 10 t entlastet den Einkauf um 20 € netto.",
        "Prüfen Sie die Richtung der Korrektur am Ursprungsbeleg. Der Link allein bestätigt die Belegart nicht.",
    ),
    "lieferant": (
        "Lieferantenstamm prüfen",
        "Vergleichen Sie Lieferantennummer, Firmierung und Ort mit der Bestellung.",
        "TEST-L-17 und TEST-L-71 sind zwei verschiedene Lieferanten.",
        "Klären Sie Abweichungen vor der Belegzuordnung. Übernehmen Sie keine geänderten Zahlungsdaten ungeprüft.",
    ),
    "eingangsrechnung": (
        "Eingangsrechnung prüfen",
        "Vergleichen Sie externe Rechnungsnummer, Lieferant und Positionen mit Bestellung und Wareneingang.",
        "Berechnet sind 10 t zu 320 €/t. Für 8 t liegen Wareneingänge vor.",
        "Prüfen Sie die fehlenden 2 t im Wert von 640 € netto vor der Zahlungsfreigabe.",
    ),
    "retoure": (
        "Retoure zum Wareneingang finden",
        "Prüfen Sie in der Retourenliste den Bezug zum Wareneingang und vergleichen Sie Artikel und Menge.",
        "Von 20 Säcken zu 25 kg gehen 2 Säcke zurück.",
        "Gleichen Sie 50 kg Rücksendung mit dem Rücksendebeleg ab. Prüfen Sie vor einer Neuerfassung auf vorhandene Retouren.",
    ),
    "angebotsvergleich": (
        "Angebote zu einer Anfrage vergleichen",
        "Ordnen Sie die Angebote in der Liste derselben Anfrage zu. Prüfen Sie Lieferort und Preisbasis.",
        "310 €/t ab Werk plus 15 €/t Fracht ergeben 325 €/t frei Ziel.",
        "Vergleichen Sie mit einem Frei-Haus-Angebot nur bei gleicher Ware, Menge und Lieferfrist.",
    ),
    "wareneingang": (
        "Wareneingang zur Bestellung finden",
        "Prüfen Sie **Lieferant**, **Beleg-Nr.**, **Status** und **Referenz**. Verlassen Sie sich nicht auf eine Vorauswahl. Öffnen Sie die passenden Wareneingänge und vergleichen Sie die Positionen mit Bestellung und Lieferscheinen.",
        "Zur Bestellung TEST-B-17 über 10 t liegen Eingänge über 6 t und 2 t vor.",
        "Prüfen Sie die offenen 2 t gegen weitere Belege. Erfassen Sie die erwartete Restmenge erst bei tatsächlichem Eingang.",
    ),
}

_ROUTEN = {
    "sales/angebot/:id": "verkaufsangebot",
    "sales/delivery-note/:id": "lieferschein",
    "sales/invoice/:id": "ausgangsrechnung",
    "verkauf/kunde/:id": "kunde",
    "verkauf/kunden-stamm-enhanced/:id": "kunde",
    "verkauf/kunden-stamm/:id": "kunde",
    "verkauf/lieferschein-erfassung/:id": "lieferschein",
    "verkauf/rechnungen/:id": "ausgangsrechnung",
    "einkauf/anfrage/:id": "anfrage",
    "einkauf/anfragen/:id": "anfrage",
    "einkauf/angebot/:id": "lieferantenangebot",
    "einkauf/angebote/:id": "lieferantenangebot",
    "einkauf/anlieferavis/:id": "avis",
    "einkauf/auftragsbestaetigung/:id": "auftragsbestaetigung",
    "einkauf/auftragsbestaetigungen/:id": "auftragsbestaetigung",
    "einkauf/bestellung/:id": "bestellung",
    "einkauf/bestellungen/:id": "bestellung",
    "einkauf/frachtauftrag/:id": "frachtauftrag",
    "einkauf/gutschriften-belastungen/:type": "gutschrift",
    "einkauf/lieferant/:id": "lieferant",
    "einkauf/lieferanten/:id": "lieferant",
    "einkauf/rechnungen/:id": "eingangsrechnung",
    "einkauf/rechnungseingaenge/:id": "eingangsrechnung",
    "einkauf/retouren/:grId": "retoure",
    "einkauf/rfq-bids/:rfqId": "angebotsvergleich",
    "einkauf/wareneingang/:poId": "wareneingang"
}

BELEGLINKS = {route: _PRUEFUNGEN[art] for route, art in _ROUTEN.items()}
