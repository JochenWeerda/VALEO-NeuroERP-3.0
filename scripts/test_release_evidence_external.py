import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import release_evidence_report as report


class ExternalAssessmentTests(unittest.TestCase):
    def evaluate(self, data):
        return self.evaluate_raw(json.dumps(data))

    def evaluate_raw(self, raw):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "production-readiness-assessment.json").write_text(raw, encoding="utf-8")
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

    def test_conflicting_totals_cannot_hide_failure(self):
        for totals in ({"passed": True, "overall_status": " RED "},
                       {"passed": False, "overall_status": "pass"},
                       {"overall_status": "failed"}):
            for extra in ({}, {"profiles": [{"status": "green", "checks": [{"status": "pass"}]}]}):
                with self.subTest(totals=totals, extra=extra):
                    result = self.evaluate({**totals, **extra})
                    self.assertEqual((result["status"], result["exit_code"]), ("fail", 1))

    def test_unresolved_total_is_not_a_pass(self):
        for extra in ({}, {"profiles": [{"status": "pass", "checks": [{"status": "green"}]}]}):
            with self.subTest(extra=extra):
                result = self.evaluate({"passed": True, "overall_status": "pending", **extra})
                self.assertEqual(result["status"], "warn")

    def test_consistent_totals_and_details(self):
        result = self.evaluate({"passed": True, "overall_status": "GREEN", "profiles": [
            {"status": "green", "checks": [{"status": "pass"}]}]})
        self.assertEqual(result["status"], "pass")

    def test_invalid_or_ambiguous_documents_block_release_without_echoing_input(self):
        for raw in ('{"passed":false,"passed":true}',
                    '{"profiles":[{"status":"pass","checks":[{"status":"fail","status":"pass"}]}]}',
                    '{"passed":true,"private":1,"private":2}',
                    '{"passed":true,"score":NaN}', '{"private":', '[]', 'null'):
            with self.subTest(raw=raw):
                result = self.evaluate_raw(raw)
                self.assertEqual((result["status"], result["exit_code"]), ("fail", 1))
                self.assertNotIn("private", result["detail"])
