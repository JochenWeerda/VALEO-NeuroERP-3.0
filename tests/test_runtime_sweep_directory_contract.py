import subprocess
import unittest
from pathlib import Path

import yaml


class SweepDirectory(unittest.TestCase):
    def test_backend_setup(self):
        root = Path(__file__).resolve().parents[1]
        job = yaml.safe_load((root / ".github/workflows/runtime-sweep.yml").read_text(encoding="utf-8"))["jobs"]["sweep"]
        steps = [step.get("run", "") for step in job["steps"]]
        start = next(step for step in steps if "uvicorn main:app" in step)
        subprocess.run(["bash", "-n"], input=start, text=True, check=True)
        self.assertLess(steps.index("python scripts/init_db.py"), steps.index(start))
        self.assertNotIn("provision_db_roles.py", start)
        self.assertNotIn("GITHUB_ENV", start)
        pos = 0
        for marker in ('test "$DATABASE_URL"', "::add-mask::", "CREATE ROLE valeo_system LOGIN NOSUPERUSER",
                       "python scripts/provision_portal_directory_reads.py --apply\n",
                       "export SYSTEM_DATABASE_URL=", "uvicorn main:app"):
            pos = start.index(marker, pos) + len(marker)
