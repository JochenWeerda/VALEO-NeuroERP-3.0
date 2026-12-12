"""Real local Git history, transport isolated from the network."""

from pathlib import Path

import pytest

from scripts.docs_snapshot_push import PAGES, git, publish, snapshot_target

pytestmark = pytest.mark.unit
BRANCH = "chore/drift-dashboard"
PAGE = PAGES[BRANCH]


def commit(path, value):
    file = Path(path)
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(value, encoding="utf-8")
    git("add", "--", path)
    git("commit", "-m", "snapshot test")
    return git("rev-parse", "HEAD")


@pytest.fixture
def checkout(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(tmp_path / "empty"))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    git("init", "-b", "main", "work")
    monkeypatch.chdir(tmp_path / "work")
    git("config", "user.name", "Snapshot Test")
    git("config", "user.email", "test@example.invalid")
    commit(PAGE, "initial")


def test_first_push_and_divergent_history(checkout):
    old = commit(PAGE, "old")
    assert snapshot_target(PAGE, None) == old
    assert snapshot_target(PAGE, git("rev-parse", "HEAD^")) == old
    git("switch", "-c", "next", "HEAD^")
    commit("other.txt", "keep main")
    latest = commit(PAGE, "new")
    tip = snapshot_target(PAGE, old)
    assert git("merge-base", tip, old) == old
    assert git("merge-base", tip, latest) == latest
    assert git("rev-parse", tip + "^{tree}") == git("rev-parse", "HEAD^{tree}")
    # A change made after the fetch is not an ancestor of the proposed push.
    git("switch", "main")
    concurrent = commit(PAGE, "concurrent")
    assert git("merge-base", tip, concurrent) != concurrent


def test_refuse_unrelated_bot_change(checkout):
    other = commit("manual.txt", "do not lose")
    git("switch", "-c", "next", "HEAD^")
    commit(PAGE, "new")
    with pytest.raises(ValueError, match="Unrelated"):
        snapshot_target(PAGE, other)


def test_refuse_unrelated_local_change(checkout):
    commit("manual.txt", "unexpected")
    with pytest.raises(ValueError, match="only"):
        snapshot_target(PAGE, None)


@pytest.mark.parametrize("existing", [True, False])
def test_transport_uses_plain_push(checkout, monkeypatch, existing):
    old = git("rev-parse", "HEAD")
    latest = commit(PAGE, "new")
    ref = "refs/heads/" + BRANCH
    calls = []

    def transport(*args):
        calls.append(args)
        if args[0] == "ls-remote":
            return old if existing else ""
        if args == ("rev-parse", "--is-shallow-repository"):
            return "true"
        if args == ("rev-parse", "FETCH_HEAD"):
            return old
        if args[0] not in ("push", "fetch"):
            return git(*args)
        return ""

    monkeypatch.setattr("scripts.docs_snapshot_push.git", transport)
    publish(BRANCH, PAGE)
    assert (("fetch", "--no-tags", "--unshallow", "origin", ref) in calls) == existing
    assert calls[-1] == ("push", "origin", latest + ":" + ref)


def test_reject_other_targets():
    with pytest.raises(ValueError):
        publish("main", PAGE)
