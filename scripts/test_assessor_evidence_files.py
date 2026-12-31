import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import simulate_external_assessors as assessor


class EvidenceFileTests(unittest.TestCase):
    def test_invalid_evidence_fails_without_losing_other_checks(self):
        names = ("empty", "blank", "folder", "invalid", "missing", "valid")
        checks = tuple(assessor.Check(name, name, (name,)) for name in names)
        checks += (
            assessor.Check("content", "content", ("valid",), "external",
                           (("folder", "marker"), ("invalid", "marker"))),
            assessor.Check("external", "external", ("valid",), "external"),
        )
        profile = assessor.Profile("test", "test", "test", "test", checks)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "empty").touch()
            (root / "blank").write_bytes(b" \n\t")
            (root / "folder").mkdir()
            (root / "invalid").write_bytes(b"\xff")
            (root / "valid").write_bytes(b"marker")
            with patch.object(assessor, "ROOT", root):
                result = assessor.evaluate(profile)

        self.assertEqual(result["status"], "fail")
        rows = {row["id"]: row for row in result["checks"]}
        for name in names[:-1]:
            self.assertEqual(rows[name]["status"], "fail")
        self.assertEqual(rows["valid"]["status"], "pass")
        self.assertEqual(rows["external"]["status"], "external_gate")
        self.assertEqual(rows["content"]["status"], "fail")
        self.assertEqual(len(rows["content"]["failed_assertions"]), 2)

    def test_external_paths_fail_for_evidence_and_marker_checks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            root.mkdir()
            outside = root.parent / "outside"
            outside.write_text("marker", encoding="utf-8")
            (root / "inside").write_text("marker", encoding="utf-8")
            paths = ["../outside", str(outside), "invalid\0name"]
            try:
                (root / "link").symlink_to(root.parent, target_is_directory=True)
            except OSError:
                pass  # Some Windows environments prohibit creating symlinks.
            else:
                paths.append("link/outside")
            checks = tuple(assessor.Check(str(i), "test", (path,), None, ((path, "marker"),))
                           for i, path in enumerate(paths))
            checks += (assessor.Check("local", "local", ("inside",)),)
            profile = assessor.Profile("test", "test", "test", "test", checks)
            with patch.object(assessor, "ROOT", root):
                rows = assessor.evaluate(profile)["checks"]
            for row, path in zip(rows, paths):
                self.assertEqual(row["missing_evidence"], [path])
                self.assertEqual(len(row["failed_assertions"]), 1)
                self.assertEqual(row["status"], "fail")
            self.assertEqual(rows[-1]["status"], "pass")
