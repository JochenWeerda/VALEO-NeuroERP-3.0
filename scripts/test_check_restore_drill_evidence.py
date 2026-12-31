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
        return json.dumps({"executed_at": timestamp.isoformat(), "status": "passed", "rto_met": True,
                           "duration_seconds": 900, "duration_minutes": 15, "rto_target_minutes": 15}).encode()

    def test_timezone_aware_recent_evidence_passes(self):
        raw = self.protocol(dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=1))
        self.assertEqual(self.run_check(raw)[0], 0)

    def test_measurements_must_support_pass(self):
        valid = json.loads(self.protocol(dt.datetime.now(dt.timezone.utc)))
        for changes in (dict(duration_seconds=901, duration_minutes=16),
                        dict(duration_minutes=14), dict(duration_seconds=-1),
                        dict(duration_seconds=True, duration_minutes=1),
                        dict(rto_target_minutes=16), dict(rto_target_minutes=14),
                        dict(duration_seconds=899.5)):
            with self.subTest(changes=changes):
                self.assertEqual(self.run_check(json.dumps(valid | changes).encode())[0], 1)
        for key in ("duration_seconds", "duration_minutes", "rto_target_minutes"):
            partial = valid.copy()
            del partial[key]
            self.assertEqual(self.run_check(json.dumps(partial).encode())[0], 1)
        valid.update(duration_seconds=841)
        self.assertEqual(self.run_check(json.dumps(valid).encode())[0], 0)

    def test_exact_expiry(self):
        now = dt.datetime.now(dt.timezone.utc)
        cutoff = now - dt.timedelta(days=90)
        with patch.object(checker.dt, "datetime", wraps=dt.datetime) as clock:
            clock.now.return_value = now
            self.assertEqual(self.run_check(self.protocol(cutoff))[0], 0)
            self.assertEqual(self.run_check(self.protocol(cutoff - dt.timedelta(seconds=1)))[0], 1)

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
