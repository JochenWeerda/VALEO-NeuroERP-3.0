import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import release_evidence_report as report


class ExternalAssessmentTests(unittest.TestCase):
    def evaluate(self, data):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "production-readiness-assessment.json").write_text(json.dumps(data), encoding="utf-8")
            with patch.object(report, "ARTIFACTS", root):
                return report.check_external()

    def test_nested_failure_overrides_green_summary(self):
        result = self.evaluate({"profiles": [{"status": "green", "checks": [
            {"status": "external_gate"}, {"status": "fail"}]}]})
        self.assertEqual(result["status"], "fail")
        self.assertEqual(result["exit_code"], 1)

    def test_external_gates_remain_visible(self):
        result = self.evaluate({"profiles": [{"status": "pass", "checks": [
            {"status": "external_gate"}, {"status": "external_gate"}]}]})
        self.assertEqual(result["status"], "warn")
        self.assertIn("Externe Nachweise offen: 2", result["detail"])

    def test_malformed_checks_cannot_pass(self):
        for checks in ([], None, [None], [{}], [{"status": "unknown"}]):
            with self.subTest(checks=checks):
                result = self.evaluate({"profiles": [{"status": "pass", "checks": checks}]})
                self.assertNotEqual(result["status"], "pass")

    def test_valid_results_and_explicit_legacy_failure(self):
        self.assertEqual(self.evaluate({"passed": True})["status"], "pass")
        self.assertEqual(self.evaluate({"passed": False})["status"], "fail")
        self.assertEqual(self.evaluate({"profiles": [
            {"status": "green", "checks": [{"status": "pass"}]}]})["status"], "pass")
