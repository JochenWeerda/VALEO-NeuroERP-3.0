import json
import subprocess
import unittest
from unittest.mock import patch

import check_main_protection as check


class ProtectionTests(unittest.TestCase):
    def setUp(self):
        self.policy = json.loads(check.POLICY.read_text())
        self.actual = {k: {"enabled": v} if isinstance(v, bool) else v
                       for k, v in json.loads(check.POLICY.read_text()).items()}

    def test_stricter_settings_are_acceptable(self):
        self.actual["enforce_admins"]["enabled"] = True
        self.actual["required_pull_request_reviews"]["required_approving_review_count"] = 2
        self.assertEqual(check.compare(self.actual, self.policy), [])

    def test_missing_fields_never_count_as_disabled(self):
        gaps = check.compare({}, self.policy)
        self.assertIn("allow_force_pushes", gaps)
        self.assertIn("allow_deletions", gaps)
        self.assertIn("required_approving_review_count", gaps)

    def test_missing_context_and_false_review_count(self):
        name = self.actual["required_status_checks"]["contexts"].pop()
        self.actual["required_pull_request_reviews"]["required_approving_review_count"] = False
        self.assertEqual(check.compare(self.actual, self.policy), ["required_approving_review_count", name])

    @patch("builtins.print")
    @patch("check_main_protection.subprocess.run")
    def test_get_only_and_no_error_payload(self, run, output):
        run.side_effect = subprocess.CalledProcessError(1, "gh", stderr=b"private")
        self.assertEqual(check.main(), 2)
        self.assertEqual(run.call_args.args[0][-3:], ["--method", "GET", check.ENDPOINT])
        self.assertNotIn("private", str(output.call_args))
