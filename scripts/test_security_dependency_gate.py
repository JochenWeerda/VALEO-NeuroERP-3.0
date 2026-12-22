import copy
from datetime import date
import json
from pathlib import Path
import tempfile
import unittest
import subprocess
from unittest.mock import patch

import audit_service_dependencies

import security_dependency_gate
from security_dependency_gate import evaluate, fingerprint


class GateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="valeo-policy-")
        self.root = Path(self.tmp.name)
        self.source = self.root / "services/ai/app/services/vector_store.py"
        self.source.parent.mkdir(parents=True)
        self.source.write_text("client = chromadb.PersistentClient(path='data')\n")
        self.manifest = "services/ai/requirements.txt"
        self.report = {"dependencies": [{"name": "chromadb", "version": "0.5.23", "vulns": [
            {"id": "PYSEC-test", "aliases": ["CVE-2026-45833"], "fix_versions": []}]}]}
        self.policy = {"schema_version": 1, "decisions": [{"manifest": self.manifest,
            "package": "chromadb", "version": "0.5.23", "advisory": "CVE-2026-45833",
            "decision": "not_affected", "exploitability": "unreachable", "owner": "reviewer",
            "reason": "Server not deployed", "sources": ["https://example.test/advisory"],
            "reviewed_on": "2026-09-15", "review_by": "2026-10-15",
            "control": "chroma_embedded_only", "evidence_sha256": fingerprint(self.root)}]}

    def tearDown(self):
        self.tmp.cleanup()

    def evaluate(self):
        return evaluate(self.report, self.manifest, self.policy, self.root, date(2026, 9, 15))

    def test_reviewed_unreachable_finding_passes_and_remains_visible(self):
        before = copy.deepcopy(self.report)
        result = self.evaluate()
        self.assertTrue(result["release_allowed"])
        self.assertEqual(result["not_affected"], 1)
        self.assertEqual(len(result["findings"]), 1)
        self.assertEqual(before, self.report)

    def test_unknown_finding_blocks(self):
        self.report["dependencies"][0]["vulns"].append({"id": "NEW-CRITICAL"})
        self.assertFalse(self.evaluate()["release_allowed"])

    def test_expiry_and_reachable_cannot_be_accepted(self):
        for key, value in (("review_by", "2026-09-15"), ("exploitability", "reachable"),
                           ("decision", "accepted_risk"), ("owner", ""), ("sources", []),
                           ("reviewed_on", "2026-09-16")):
            with self.subTest(key=key):
                old = self.policy["decisions"][0][key]
                self.policy["decisions"][0][key] = value
                self.assertFalse(self.evaluate()["release_allowed"])
                self.policy["decisions"][0][key] = old

    def test_changed_and_added_source_invalidates_review(self):
        self.source.write_text(self.source.read_text() + "# changed\n")
        self.assertFalse(self.evaluate()["release_allowed"])
        self.policy["decisions"][0]["evidence_sha256"] = fingerprint(self.root)
        (self.source.parent / "new_module.py").write_text("pass\n")
        self.assertFalse(self.evaluate()["release_allowed"])

    def test_server_control_blocks_even_with_refreshed_hash(self):
        self.source.write_text("client = chromadb.PersistentClient(); chromadb.HttpClient()\n")
        self.policy["decisions"][0]["evidence_sha256"] = fingerprint(self.root)
        self.assertFalse(self.evaluate()["release_allowed"])

    def test_exact_version_and_service_binding(self):
        self.report["dependencies"][0]["version"] = "0.5.24"
        self.assertFalse(self.evaluate()["release_allowed"])
        self.report["dependencies"][0]["version"] = "0.5.23"
        self.manifest = "services/another/requirements.txt"
        self.assertFalse(self.evaluate()["release_allowed"])

    def test_missing_inventory_and_skipped_packages_fail(self):
        for data in ({}, {"dependencies": []}, {"dependencies": [{"name": "x", "skip_reason": "unknown"}]}):
            with self.subTest(data=data), self.assertRaises(ValueError):
                evaluate(data, self.manifest, self.policy, self.root)

    def test_runner_preserves_raw_failure_and_applies_review(self):
        manifest = self.root / self.manifest
        manifest.write_text("chromadb==0.5.23\n")
        self.policy["decisions"][0]["evidence_sha256"] = fingerprint(self.root)
        policy_path = self.root / "config/security/dependency-decisions.json"
        policy_path.parent.mkdir(parents=True)
        policy_path.write_text(json.dumps(self.policy))
        def scanner(command, **kwargs):
            Path(command[-1]).write_text(json.dumps(self.report))
            return subprocess.CompletedProcess(command, 1)
        output = self.root / "output"
        with patch("audit_service_dependencies.ROOT", self.root), patch("audit_service_dependencies.subprocess.run", side_effect=scanner), patch("security_dependency_gate.date") as clock:
            clock.today.return_value = date(2026, 9, 15)
            clock.fromisoformat.side_effect = date.fromisoformat
            self.assertEqual(audit_service_dependencies.audit(manifest, output), 0)
        self.assertEqual(json.loads((output / "status.json").read_text())["scanner_exit_code"], 1)
        self.assertEqual(json.loads((output / "pip-audit.json").read_text()), self.report)

    def test_duplicate_decisions_fail(self):
        self.policy["decisions"].append(copy.deepcopy(self.policy["decisions"][0]))
        self.assertFalse(self.evaluate()["release_allowed"])


    def test_published_fix_blocks_even_a_reviewed_finding(self):
        self.report["dependencies"][0]["vulns"][0]["fix_versions"] = ["0.5.24"]
        result = self.evaluate()
        self.assertFalse(result["release_allowed"])
        self.assertIn("upgrade", result["findings"][0]["reason"])


class PillowImageMathTests(unittest.TestCase):
    """GHSA-rr9w-vmjp-9cg9: only passes while no own code names ImageMath and no fixed Pillow exists."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="valeo-pillow-")
        self.root = Path(self.tmp.name)
        (self.root / "app").mkdir()
        (self.root / "app/druck.py").write_text("from PIL import Image\n")
        (self.root / "scripts").mkdir()
        (self.root / "scripts/security_dependency_gate.py").write_text("# reviewed control\n")
        (self.root / "requirements.txt").write_text("Pillow==13.0.0\n")
        for manifest in ("services/crm-ai/requirements.txt", "services/crm-analytics/requirements.txt"):
            path = self.root / manifest
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("Pillow==13.0.0\n")
        self.report = {"dependencies": [{"name": "pillow", "version": "13.0.0", "vulns": [
            {"id": "CVE-2026-137940", "aliases": ["GHSA-rr9w-vmjp-9cg9"], "fix_versions": []}]}]}
        self.decision = {"manifest": "requirements.txt", "package": "pillow", "version": "13.0.0",
            "advisory": "GHSA-rr9w-vmjp-9cg9", "decision": "not_affected", "exploitability": "unreachable",
            "owner": "reviewer", "reason": "ImageMath unused", "sources": ["https://example.test/advisory"],
            "reviewed_on": "2026-12-22", "review_by": "2027-01-21", "control": "pillow_imagemath_unused",
            "evidence_sha256": fingerprint(self.root, security_dependency_gate.PILLOW_EVIDENCE_GLOBS)}
        self.policy = {"schema_version": 1, "decisions": [self.decision]}

    def tearDown(self):
        self.tmp.cleanup()

    def evaluate(self, manifest="requirements.txt"):
        return evaluate(self.report, manifest, self.policy, self.root, date(2026, 12, 22))

    def test_passes_while_imagemath_is_unused(self):
        result = self.evaluate()
        self.assertTrue(result["release_allowed"])
        self.assertEqual(result["findings"][0]["decision"], "not_affected")

    def test_any_imagemath_reference_blocks(self):
        for text in ("from PIL import ImageMath\n", "import PIL.ImageMath as m\n", "importlib.import_module('PIL.ImageMath')\n"):
            with self.subTest(text=text):
                (self.root / "app/neu.py").write_text(text)
                self.assertFalse(self.evaluate()["release_allowed"])
        (self.root / "app/neu.py").unlink()
        (self.root / "services/x").mkdir(parents=True)
        (self.root / "services/x/bild.py").write_text("ImageMath.lambda_eval(f, a=b)\n")
        self.assertFalse(self.evaluate()["release_allowed"])

    def test_fix_other_advisory_other_manifest_or_version_block(self):
        self.report["dependencies"][0]["vulns"][0]["fix_versions"] = ["13.0.1"]
        self.assertFalse(self.evaluate()["release_allowed"])
        self.report["dependencies"][0]["vulns"][0]["fix_versions"] = []
        self.assertFalse(self.evaluate("services/ai/requirements.txt")["release_allowed"])
        self.report["dependencies"][0]["vulns"].append({"id": "CVE-2026-99999", "fix_versions": []})
        self.assertFalse(self.evaluate()["release_allowed"])
        self.report["dependencies"][0]["vulns"].pop()
        self.report["dependencies"][0]["version"] = "13.0.1"
        self.assertFalse(self.evaluate()["release_allowed"])

    def test_reviewed_service_manifest_passes_with_same_evidence(self):
        self.decision["manifest"] = "services/crm-ai/requirements.txt"
        self.assertTrue(self.evaluate("services/crm-ai/requirements.txt")["release_allowed"])

    def test_manifest_or_control_change_invalidates_review(self):
        (self.root / "requirements.txt").write_text("Pillow==13.0.1\n")
        self.assertFalse(self.evaluate()["release_allowed"])
        self.decision["evidence_sha256"] = fingerprint(
            self.root, security_dependency_gate.PILLOW_EVIDENCE_GLOBS
        )
        (self.root / "scripts/security_dependency_gate.py").write_text("# changed control\n")
        self.assertFalse(self.evaluate()["release_allowed"])

    def test_control_cannot_cover_another_package(self):
        self.report["dependencies"][0]["name"] = "chromadb"
        self.decision["package"] = "chromadb"
        self.assertFalse(self.evaluate()["release_allowed"])

    def test_repository_names_no_imagemath(self):
        self.assertTrue(security_dependency_gate.imagemath_unused())

    def test_cli_exit_codes(self):
        report = self.root / "report.json"
        out = self.root / "decision.json"
        args = ["--report", str(report), "--manifest", "requirements.txt", "--output", str(out)]
        report.write_text(json.dumps({"dependencies": [{"name": "fastapi", "version": "1.0", "vulns": []}]}))
        self.assertEqual(security_dependency_gate.main(args), 0)
        report.write_text(json.dumps({"dependencies": [{"name": "fastapi", "version": "1.0",
                                                        "vulns": [{"id": "CVE-2026-0001", "fix_versions": []}]}]}))
        self.assertEqual(security_dependency_gate.main(args), 1)
        self.assertEqual(json.loads(out.read_text())["blocked"], 1)
        report.write_text("{}")
        self.assertEqual(security_dependency_gate.main(args), 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
