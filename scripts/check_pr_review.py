"""Read-only review preflight. Does not merge or replace required CI checks."""
import argparse
import json
import subprocess

REPO = "JochenWeerda/VALEO-NeuroERP-3.0"


def approved(pr, expected_sha):
    return (
        isinstance(pr, dict)
        and pr.get("state") == "OPEN"
        and pr.get("isDraft") is False
        and pr.get("baseRefName") == "main"
        and pr.get("headRefOid") == expected_sha
        and pr.get("reviewDecision") == "APPROVED"
        and isinstance(pr.get("reviews"), list)
        and any(
            isinstance(review, dict)
            and review.get("state") == "APPROVED"
            and isinstance(review.get("commit"), dict)
            and review["commit"].get("oid") == expected_sha
            for review in pr["reviews"]
        )
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("number", type=int)
    parser.add_argument("sha")
    args = parser.parse_args()
    try:
        result = subprocess.run(
            ["gh", "pr", "view", str(args.number), "--repo", REPO, "--json",
             "state,isDraft,baseRefName,headRefOid,reviewDecision,reviews"],
            capture_output=True, check=True, timeout=30,
        )
        verified = approved(json.loads(result.stdout), args.sha)
    except (OSError, ValueError, subprocess.SubprocessError):
        print("Review nicht abrufbar. Merge gesperrt.")
        return 2
    print("Review belegt. CI separat prüfen." if verified else "Review nicht belegt. Merge gesperrt.")
    return 0 if verified else 1


if __name__ == "__main__":
    raise SystemExit(main())
