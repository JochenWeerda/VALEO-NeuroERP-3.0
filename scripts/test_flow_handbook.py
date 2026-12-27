import re
import unittest

import generate_benutzerhandbuch_full as manual


class FlowGuideTest(unittest.TestCase):
    def test_published_sections_match_generator(self):
        chapter = (manual.HANDBUCH / "dashboard-workflows.md").read_text(encoding="utf-8")
        sections = re.findall(r"^### (Flow Spine [^\n]+)\n(.*?)(?=^#{1,3} |\Z)", chapter, re.M | re.S)
        self.assertEqual(len(sections), 10)
        for label, body in sections:
            path, module = re.search(r"\x60/(workflow/flow-spine-[^\x60]+)\x60 · \*\*Modul:\*\* \x60([^\x60]+)", body).groups()
            entry = manual.RouteEntry(path, module, "", label)
            rendered = manual.render_mask_section(entry)
            self.assertEqual(rendered.strip(), ("### " + label + "\n" + body).strip())
            self.assertNotIn("Datensatz gespeichert", rendered)
            self.assertIn("Beispielinhalt", rendered)

    def test_sales_distinguishes_identifiers(self):
        guide = " ".join(manual.flow_guide("workflow/flow-spine-order-to-cash"))
        for term in ("Kundenanfrage", "Angebot", "Direktauftrag", "Vorgangsnummer", "Auftragsnummer"):
            self.assertIn(term, guide)

    def test_unknown_workspace_requires_review(self):
        with self.assertRaises(KeyError):
            manual.flow_guide("workflow/flow-spine-unbekannt")


if __name__ == "__main__":
    unittest.main()
