import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import simulate_external_assessors as assessor


class AssessorReportTests(unittest.TestCase):
    def test_report_lists_repo_failures_and_external_gate_separately(self):
        profile = assessor.Profile(
            "test", "Testprofil", "Teststandard", "https://example.test",
            (
                assessor.Check(
                    "TEST-01", "Fehlende Repository-Evidenz",
                    ("missing.md", "present.md"),
                    "Freigabe im Zielbetrieb",
                    (("present.md", "expected marker"),),
                ),
                assessor.Check("TEST-02", "Externer Nachweis", ("present.md",), "Restore-Probe"),
                assessor.Check("TEST-03", "Vorhandener Nachweis", ("present.md",)),
            ),
        )
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / "present.md").write_text("different marker", encoding="utf-8")
            with patch.object(assessor, "ROOT", root):
                evaluated = assessor.evaluate(profile)

        self.assertEqual(evaluated["status"], "fail")
        markdown = assessor.markdown_report({"date": "2026-12-26", "profiles": [evaluated]})
        failed, remainder = markdown.split("`TEST-02`", 1)
        external, passed = remainder.split("`TEST-03`", 1)
        self.assertIn("`TEST-01` FAIL", failed)
        self.assertIn("Fehlender Nachweis: `missing.md`", failed)
        self.assertIn("Inhaltsprüfung fehlgeschlagen: present.md: fehlt Inhalt 'expected marker'", failed)
        self.assertIn("Externes Gate: Freigabe im Zielbetrieb", failed)
        self.assertIn("EXTERNAL_GATE", external)
        self.assertIn("Externes Gate: Restore-Probe", external)
        self.assertIn("PASS", passed)
        self.assertNotIn("Fehlender Nachweis", passed)


if __name__ == "__main__":
    unittest.main()
