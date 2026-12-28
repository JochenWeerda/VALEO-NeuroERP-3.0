import unittest
from generate_benutzerhandbuch_full import HANDBUCH, RouteEntry, render_mask_section
from handbuch_abgleich import render_abgleich


class AbgleichTest(unittest.TestCase):
    def test_beleglinks(self):
        import re
        from handbuch_beleglinks import BELEGLINKS

        expected_by_module = {
            "anfrage-native": "Einkaufsanfrage",
            "anfrage-erfassung": "Einkaufsanfrage",
            "angebot-native": "Lieferantenangebot",
            "angebot-stamm": "Lieferantenangebot",
            "anlieferavis-native": "Anlieferavis",
            "auftragsbestaetigung-native": "Auftragsbestätigung",
            "auftragsbestaetigung": "Auftragsbestätigung",
            "bestellung-native": "Einkaufsbestellung",
            "bestellung-stamm": "Einkaufsbestellung",
            "frachtauftraege-eingang": "Frachtauftrag",
            "gutschriften-belastungen": "Gutschrift",
            "lieferanten-stamm": "Lieferantenstamm",
            "rechnung-eingang-erfassung": "Eingangsrechnung",
            "rechnungseingang": "Eingangsrechnung",
            "retouren": "Retoure",
            "rfq-bids": "Angebote zu einer Anfrage",
            "wareneingang": "Wareneingang",
            "angebot-erstellen": "Verkaufsangebot",
            "lieferschein-native": "Lieferschein",
            "invoice-editor": "Ausgangsrechnung",
            "kunden-stamm": "Kundenstamm",
            "kunden-stamm-enhanced": "Kundenstamm",
            "lieferschein-erfassung": "Lieferschein"
        }
        found = set()
        for chapter in ("verkauf", "einkauf"):
            book = (HANDBUCH / (chapter + ".md")).read_text(encoding="utf-8")
            self.assertNotRegex(book, r"(?m)^### :")
            for title, path, module in re.findall(r"(?m)^\| ([^|]+) \| `/([^`]+)` \| `([^`]+)` \|", book):
                if path not in BELEGLINKS:
                    continue
                found.add(path)
                self.assertTrue(title.startswith(expected_by_module[module.rsplit("/", 1)[-1]]), path)
                self.assertEqual(title, BELEGLINKS[path][0])
                section = render_mask_section(RouteEntry(path, module, "", title))
                self.assertIn("Synthetisches Beispiel", section)
                self.assertIn(section, book)
        self.assertEqual(found, set(BELEGLINKS))
        self.assertEqual(len(found), 26)

    def test_published_lists(self):
        for chapter, path, title, result in [
            ("verkauf", "sales/auftrag-lieferschein-abgleich", "Auftrag Lieferschein Abgleich", "0,5 t"),
            ("einkauf", "einkauf/rechnung-abgleich", "Rechnung Abgleich", "640 €"),
        ]:
            section = render_mask_section(RouteEntry(path, "@/pages/" + path, "", title))
            self.assertIn(result, section)
            self.assertIn(section, (HANDBUCH / (chapter + ".md")).read_text(encoding="utf-8"))
            self.assertNotIn("Datensatz gespeichert", section)

    def test_link_targets(self):
        for chapter, path, example in [
            ("einkauf", "einkauf/rechnung-abgleich/:invoiceId", "TEST-EK-017"),
            ("verkauf", "sales/order-editor/:id", "500 kg"),
        ]:
            section = render_mask_section(RouteEntry(path, "@/pages/" + path.split(":")[0].rstrip("/"), "", ":Id"))
            self.assertIn(example, section)
            self.assertNotIn("### :", section)
            self.assertNotIn("Datensatz gespeichert", section)
            self.assertIn(section, (HANDBUCH / (chapter + ".md")).read_text(encoding="utf-8"))
        self.assertIsNone(render_abgleich("sales/unbekannt", "", ""))


if __name__ == "__main__":
    unittest.main()
