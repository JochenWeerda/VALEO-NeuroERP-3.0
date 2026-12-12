"""Publish a generated page with a regular, non-forced push to its bot branch."""

from __future__ import annotations

import subprocess
import sys

PAGES = {
    "chore/drift-dashboard": "docs/entwickler/drift-dashboard.md",
    "chore/engineering-metrics": "docs/entwickler/engineering-metrics.md",
}


def git(*args: str) -> str:
    return subprocess.check_output(["git", *args], text=True, encoding="utf-8").strip()


def snapshot_target(page: str, tip: str | None) -> str:
    main = git("rev-parse", "HEAD^")
    if git("diff", "--name-only", main, "HEAD") != page:
        raise ValueError("Snapshot must change only the generated page")
    target = git("rev-parse", "HEAD")
    if not tip:
        return target
    base = git("merge-base", main, tip)
    if base == tip:
        return target
    # Only the previous generated output may be superseded. Preserve its
    # ancestry so a regular push works even when main advanced separately.
    if git("diff", "--name-only", "--no-renames", base, tip, "--", ".", f":(exclude){page}"):
        raise ValueError("Unrelated changes on snapshot branch; review required")
    return git(
        "commit-tree",
        "HEAD^{tree}",
        "-p",
        target,
        "-p",
        tip,
        "-m",
        f"chore(docs): reconcile {page} with main",
    )


def publish(branch: str, page: str) -> None:
    if PAGES.get(branch) != page:
        raise ValueError("Unexpected snapshot branch or page")
    ref = f"refs/heads/{branch}"
    tip = None
    if git("ls-remote", "--heads", "origin", ref):
        options = ["--unshallow"] if git("rev-parse", "--is-shallow-repository") == "true" else []
        git("fetch", "--no-tags", *options, "origin", ref)
        tip = git("rev-parse", "FETCH_HEAD")
    target = snapshot_target(page, tip)
    # A concurrent divergent update is rejected by Git without rewriting history.
    git("push", "origin", f"{target}:{ref}")


if __name__ == "__main__":
    publish(*sys.argv[1:])
