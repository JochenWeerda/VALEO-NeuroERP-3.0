import json
import subprocess
import tempfile
from unittest.mock import patch

from scripts import api_runtime_sweep as sweep
import unittest
from pathlib import Path

import yaml


class SweepDirectory(unittest.TestCase):
    def test_backend_setup(self):
        root = Path(__file__).resolve().parents[1]
        job = yaml.safe_load((root / ".github/workflows/runtime-sweep.yml").read_text(encoding="utf-8"))["jobs"]["sweep"]
        steps = [step.get("run", "") for step in job["steps"]]
        start = next(step for step in steps if "uvicorn main:app" in step)
        subprocess.run(["bash", "-n"], input=start.encode("utf-8"), check=True)  # Bytes: unter Windows machte text=True CRLF daraus
        self.assertLess(steps.index("python scripts/init_db.py"), steps.index(start))
        self.assertNotIn("provision_db_roles.py", start)
        self.assertNotIn("GITHUB_ENV", start)
        pos = 0
        for marker in ('test "$DATABASE_URL"', "::add-mask::", "CREATE ROLE valeo_system LOGIN NOSUPERUSER",
                       "python scripts/provision_portal_directory_reads.py --apply\n",
                       "export SYSTEM_DATABASE_URL=", "uvicorn main:app"):
            pos = start.index(marker, pos) + len(marker)

        self.assertTrue(any("--require-portal-directory" in step for step in steps))

    def test_directory_evidence(self):
        path = "/api/v1/portal/handelspartner"
        for code in (200, 204, 404, 503, None):
            with self.subTest(code=code), tempfile.TemporaryDirectory() as tmp:
                report = Path(tmp) / "report.json"
                argv = ["sweep", "--token", "synthetic", "--require-portal-directory", "--output", str(report)]
                with patch("sys.argv", argv), patch.object(sweep, "verify_session"), \
                        patch.object(sweep, "load_allowlist", return_value=({}, set())), \
                        patch.object(sweep, "load_targets", return_value=[path] if code else []), \
                        patch.object(sweep.httpx, "Client") as client:
                    client.return_value.__enter__.return_value.get.return_value.status_code = code
                    self.assertEqual(sweep.main(), 0 if code == 200 else 1)
                self.assertEqual(json.loads(report.read_text(encoding="utf-8"))["portal_directory_status"], code)
