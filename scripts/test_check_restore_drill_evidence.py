import datetime as dt
import io
import json
from contextlib import redirect_stdout
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import check_restore_drill_evidence as checker


class RestoreEvidenceTests(unittest.TestCase):
    def run_check(self, raw):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            (directory / "restore-drill-test.json").write_bytes(raw)
            output = io.StringIO()
            with patch.object(checker, "PROTO_DIR", directory), patch("sys.argv", ["checker"]), redirect_stdout(output):
                return checker.main(), output.getvalue()

    def protocol(self, timestamp):
        return json.dumps({"executed_at": timestamp.isoformat(), "status": "passed", "rto_met": True}).encode()

    def test_timezone_aware_recent_evidence_passes(self):
        raw = self.protocol(dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=1))
        self.assertEqual(self.run_check(raw)[0], 0)

    def test_invalid_evidence_fails_with_specific_diagnostic(self):
        now = dt.datetime.now(dt.timezone.utc)
        cases = (
            (self.protocol(now + dt.timedelta(days=1)), "liegt in der Zukunft"),
            (self.protocol(now.replace(tzinfo=None)), "braucht eine Zeitzone"),
            (b"[]", "muss ein JSON-Objekt sein"),
            (b"\xff", "unlesbar"),
        )
        for raw, diagnostic in cases:
            with self.subTest(diagnostic=diagnostic):
                code, output = self.run_check(raw)
                self.assertEqual(code, 1)
                self.assertIn(diagnostic, output)


if __name__ == "__main__":
    unittest.main()
