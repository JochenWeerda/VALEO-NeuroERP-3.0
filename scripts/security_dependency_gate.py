"""Deterministic dependency decision gate; never changes dependencies or merges PRs.

Scanner findings remain intact. Unknown, expired or changed evidence blocks.
Only explicitly reviewed, unreachable findings may pass. A known reachable
vulnerability cannot be accepted by this policy format, regardless of severity.
A finding with a published fix is never accepted: the package is upgraded instead.
Each accepted finding needs a reachability control from CONTROLS, checked live on every run.
"""
import argparse
from datetime import date
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
POLICY = ROOT / "config/security/dependency-decisions.json"
EVIDENCE_GLOBS = ("services/ai/**/*.py", "services/ai/Dockerfile", "services/ai/requirements.txt", "app/infrastructure/rag/vector_store.py", "docker-compose*.yml", "k8s/**/*.yaml", "k8s/**/*.yml")
PILLOW_EVIDENCE_GLOBS = ("requirements.txt", "services/crm-ai/requirements.txt", "services/crm-analytics/requirements.txt", "scripts/security_dependency_gate.py")


def fingerprint(root=ROOT, globs=EVIDENCE_GLOBS):
    files = sorted({p for pattern in globs for p in root.glob(pattern) if p.is_file()})
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_text(encoding="utf-8").replace("\r\n", "\n").encode()).hexdigest() for p in files}


def embedded_chroma(root=ROOT):
    path = root / "services/ai/app/services/vector_store.py"
    if not path.is_file():
        return False
    source = path.read_text(encoding="utf-8")
    if "chromadb.PersistentClient(" not in source:
        return False
    forbidden = r"HttpClient|AsyncHttpClient|chroma_server_|SimpleRBACAuthorizationProvider|trust_remote_code"
    for pattern in EVIDENCE_GLOBS:
        for file in root.glob(pattern):
            if not file.is_file() or file.suffix == ".txt":
                continue
            text = file.read_text(encoding="utf-8")
            if re.search(forbidden, text) or "chromadb/chroma" in text or "ghcr.io/chroma-core" in text:
                return False
    return True


#: Own code that could reach Pillow's ImageMath. Third-party packages were checked at review time (exact versions).
IMAGEMATH_ROOTS = ("app", "modules", "services", "packages", "scripts", "tests", "main.py")
IMAGEMATH_SKIP = {"scripts/security_dependency_gate.py", "scripts/test_security_dependency_gate.py"}
IMAGEMATH = re.compile(r"\bImageMath\b")


def imagemath_unused(root=ROOT):
    """GHSA-rr9w-vmjp-9cg9 only triggers through PIL.ImageMath expressions; no own code may name ImageMath."""
    for top in IMAGEMATH_ROOTS:
        base = root / top
        files = [base] if base.is_file() else base.rglob("*.py") if base.is_dir() else []
        for file in files:
            relative = file.relative_to(root).as_posix()
            if relative in IMAGEMATH_SKIP or "node_modules" in file.parts or ".venv" in file.parts:
                continue
            if IMAGEMATH.search(file.read_text(encoding="utf-8", errors="replace")):
                return False
    return True


#: Reachability controls: which finding they may cover, which evidence must be unchanged, and the live check.
CONTROLS = {
    "chroma_embedded_only": {
        "packages": {"chromadb"}, "manifests": {"services/ai/requirements.txt"},
        "advisories": {"CVE-2026-45833", "CVE-2026-45830", "CVE-2026-45831"},
        "evidence": EVIDENCE_GLOBS, "check": embedded_chroma,
    },
    "pillow_imagemath_unused": {
        "packages": {"pillow"},
        "manifests": {"requirements.txt", "services/crm-ai/requirements.txt", "services/crm-analytics/requirements.txt"},
        "advisories": {"GHSA-rr9w-vmjp-9cg9", "CVE-2026-137940"},
        "evidence": PILLOW_EVIDENCE_GLOBS, "check": imagemath_unused,
    },
}


def _control_satisfied(decision, package, manifest, ids, root):
    control = CONTROLS.get(decision.get("control"))
    if (control is None or package["name"] not in control["packages"] or manifest not in control["manifests"]
            or decision["advisory"] not in control["advisories"] or not ids & control["advisories"]):
        return False
    if control["evidence"]:
        current = fingerprint(root, control["evidence"])
        if not current or current != decision.get("evidence_sha256"):
            raise ValueError("Reviewed source, manifest or deployment evidence changed")
    return control["check"](root)


def evaluate(report, manifest, policy, root=ROOT, today=None):
    today = today or date.today()
    dependencies = report.get("dependencies")
    if not isinstance(dependencies, list) or not dependencies:
        raise ValueError("Missing or empty dependency inventory")
    if policy.get("schema_version") != 1 or not isinstance(policy.get("decisions"), list):
        raise ValueError("Invalid dependency decision policy")
    findings = []
    for package in dependencies:
        if not isinstance(package, dict) or not package.get("name") or not package.get("version") or "skip_reason" in package:
            raise ValueError("Incomplete dependency inventory")
        vulns = package.get("vulns")
        if not isinstance(vulns, list):
            raise ValueError("Missing vulnerability collection")
        for vuln in vulns:
            if not isinstance(vuln, dict) or not vuln.get("id"):
                raise ValueError("Malformed finding")
            ids = {vuln["id"], *vuln.get("aliases", [])}
            candidates = [d for d in policy["decisions"] if d.get("manifest") == manifest
                          and d.get("package") == package["name"] and d.get("version") == package["version"]
                          and d.get("advisory") in ids]
            status, reason = "blocked", "No exact reviewed decision"
            decision_id = None
            if len(candidates) == 1:
                decision = candidates[0]
                decision_id = decision.get("advisory")
                try:
                    if vuln.get("fix_versions"):
                        raise ValueError("Fix available: upgrade instead of review")
                    if decision.get("decision") != "not_affected" or decision.get("exploitability") != "unreachable":
                        raise ValueError("Reachable or unresolved finding blocks release")
                    if not decision.get("owner") or not decision.get("reason") or not decision.get("sources"):
                        raise ValueError("Review lacks owner, rationale or sources")
                    reviewed = date.fromisoformat(decision["reviewed_on"])
                    expires = date.fromisoformat(decision["review_by"])
                    if not reviewed <= today < expires or (expires - reviewed).days > 90:
                        raise ValueError("Review expired, future-dated or longer than 90 days")
                    if not _control_satisfied(decision, package, manifest, ids, root):
                        raise ValueError("Reachability control not satisfied")
                    status, reason = "not_affected", decision["reason"]
                except (ValueError, KeyError, TypeError) as exc:
                    reason = str(exc)
            elif len(candidates) > 1:
                reason = "Conflicting decisions"
            findings.append({"package": package["name"], "version": package["version"],
                             "advisory": vuln["id"], "aliases": sorted(ids - {vuln["id"]}),
                             "fix_versions": vuln.get("fix_versions", []),
                             "decision": status, "reason": reason, "review": decision_id})
    # Deduplicate only display/decision rows, never mutate the original report.
    unique = {}
    for finding in findings:
        key = (finding["package"], finding["version"], finding["advisory"])
        if key not in unique or finding["decision"] == "blocked":
            unique[key] = finding
    rows = list(unique.values())
    blocked = sum(f["decision"] == "blocked" for f in rows)
    return {"manifest": manifest, "findings": rows, "blocked": blocked,
            "not_affected": len(rows) - blocked, "release_allowed": blocked == 0}


def assess_file(report, manifest, output, root=ROOT):
    data = json.loads(report.read_text(encoding="utf-8"))
    policy = json.loads((root / "config/security/dependency-decisions.json").read_text(encoding="utf-8"))
    result = evaluate(data, manifest, policy, root)
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


def main(argv=None):
    """CI entry: judge a raw pip-audit JSON report; 0 = release allowed, 1 = blocked, 2 = report unusable."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--manifest", required=True, help="repo-relative manifest, e.g. requirements.txt")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        result = assess_file(args.report, args.manifest, args.output)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"Dependency decision failed: {exc}")
        return 2
    for finding in result["findings"]:
        print(f"{finding['decision']:12} {finding['package']} {finding['version']} {finding['advisory']}: {finding['reason']}")
    print(f"{result['blocked']} blocked, {result['not_affected']} reviewed unreachable")
    return 0 if result["release_allowed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
