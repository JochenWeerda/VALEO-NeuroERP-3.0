"""Read-only comparison of main's classic branch protection with SPEC-P0-06."""
import json
import subprocess
from pathlib import Path

POLICY = Path(__file__).resolve().parents[1] / "docs/operations/governance/branch-protection-main.json"
ENDPOINT = "repos/JochenWeerda/VALEO-NeuroERP-3.0/branches/main/protection"


def compare(actual, policy):
    checks = actual.get("required_status_checks") or {}
    reviews = actual.get("required_pull_request_reviews") or {}
    expected = policy["required_pull_request_reviews"]
    gaps = []
    count = reviews.get("required_approving_review_count")
    if type(count) is not int or count < expected["required_approving_review_count"]:
        gaps.append("required_approving_review_count")
    for key in ("dismiss_stale_reviews", "require_code_owner_reviews"):
        if reviews.get(key) is not expected[key]:
            gaps.append(key)
    for key in ("allow_force_pushes", "allow_deletions", "required_conversation_resolution"):
        if (actual.get(key) or {}).get("enabled") is not policy[key]:
            gaps.append(key)
    if type((actual.get("enforce_admins") or {}).get("enabled")) is not bool:
        gaps.append("enforce_admins: unknown")
    if checks.get("strict") is not policy["required_status_checks"]["strict"]:
        gaps.append("strict")
    contexts = checks.get("contexts")
    for name in policy["required_status_checks"]["contexts"]:
        if not isinstance(contexts, list) or name not in contexts:
            gaps.append(name)
    return gaps


def main():
    try:
        response = subprocess.run(
            ["gh", "api", "--hostname", "github.com", "--method", "GET", ENDPOINT],
            capture_output=True, check=True, timeout=30,
        )
        actual = json.loads(response.stdout)
        gaps = compare(actual, json.loads(POLICY.read_text(encoding="utf-8")))
    except (OSError, subprocess.SubprocessError, ValueError, TypeError, KeyError, AttributeError):
        print("Branchschutz nicht verifizierbar. Zugriff, Vorlage und aktive Rulesets prüfen.")
        return 2
    print(json.dumps({"branch": "main", "classic_protection_gaps": gaps,
                      "admins_enforced": (actual.get("enforce_admins") or {}).get("enabled")}))
    return int(bool(gaps))


if __name__ == "__main__":
    raise SystemExit(main())
