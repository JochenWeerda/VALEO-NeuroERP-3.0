import unittest
from generate_benutzerhandbuch_full import HANDBUCH, RouteEntry, render_mask_section
from handbuch_abgleich import render_abgleich


class AbgleichTest(unittest.TestCase):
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
