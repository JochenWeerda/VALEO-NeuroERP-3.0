"""Exercise the actual Full Scan gate with synthetic reports, without Docker."""
import json
import os
import shutil
from pathlib import Path
import subprocess
import tempfile
import unittest

import yaml


class FullScanReportTest(unittest.TestCase):
    @unittest.skipUnless(os.name == "posix" and shutil.which("bash") and shutil.which("jq"), "Linux CI gate")
    def test_gate(self):
        path = Path(__file__).resolve().parents[1] / ".github/workflows/security-scan.yml"
        steps = yaml.safe_load(path.read_text(encoding="utf-8"))["jobs"]["owasp-zap-full-scan"]["steps"]
        scanner = next(step for step in steps if step.get("id") == "zap_full")
        self.assertRegex(scanner["uses"], r"^zaproxy/action-full-scan@[0-9a-f]{40}$")
        self.assertEqual(scanner["with"]["artifact_name"], "zap-full-${{ github.run_id }}-${{ github.run_attempt }}")
        self.assertIs(scanner["with"]["allow_issue_writing"], False)
        gate = next(step for step in steps if step.get("name") == "Enforce ZAP medium/high gate")
        self.assertIn("steps.zap_full.outcome", gate["env"]["SCAN_OUTCOME"])
        clean = '{"site":[{"alerts":[]}]}'
        cases = [
            (None, False), ("", False), ("{", False), ("{}", False),
            ('{"site":[]}', False), ('{"site":[{}]}', False),
            ('{"site":[{"alerts":null}]}', False), (clean, True),
            (clean + clean, False),
        ]
        for risk in ("0", 1, "2", 3, None, True, "unknown", -1):
            report = {"site": [{"alerts": []}, {"alerts": [{"riskcode": risk}]}]}
            cases.append((json.dumps(report), str(risk) in ("0", "1")))
        for report, allowed in cases:
            for outcome in ("failure", "success"):
                with self.subTest(report=report, outcome=outcome), tempfile.TemporaryDirectory() as tmp:
                    if report is not None:
                        Path(tmp, "report_json.json").write_text(report, encoding="utf-8")
                    result = subprocess.run(
                        ["bash", "-eo", "pipefail", "-c", gate["run"]], cwd=tmp,
                        env={"PATH": os.environ["PATH"], "SCAN_OUTCOME": outcome}, capture_output=True, check=False,
                    )
                    self.assertEqual(result.returncode == 0, allowed and outcome == "success")
