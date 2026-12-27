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

    def test_detail_route_not_overwritten(self):
        self.assertIsNone(render_abgleich("einkauf/rechnung-abgleich/:invoiceId", "", ""))


if __name__ == "__main__":
    unittest.main()
