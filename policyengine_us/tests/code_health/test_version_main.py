"""Main gets a version after every merge: .github/version_main.py and its job.

The script runs here against small real git repositories, with the real version
bump and a clock that the tests move. Stand-ins take the place of the lock guard's
tests, the lock check and towncrier, which need the whole repository and PyPI.
"""

import importlib.util
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[3]
JOBS = yaml.safe_load((ROOT / ".github/workflows/push.yaml").read_text())["jobs"]
OURS = "(github.repository == 'PolicyEngine/policyengine-us')"
RELEASE = "(github.event.head_commit.message == 'Update PolicyEngine US')"
VERSION = "Update PolicyEngine US"
START = 1_800_000_000
MINUTE = 60

STAND_IN = """
import os, subprocess, sys
from pathlib import Path
state = Path(os.environ["STATE"])
name = {name}
with open(state / "log", "a") as log:
    log.write(name + "\\n")
turn = (state / "log").read_text().split("\\n").count(name)
if (state / f"fail {{name}}").exists():
    sys.exit(1)
during = state / f"during {{name}} {{turn}}"
if during.exists():
    script = during.read_text()
    during.unlink()
    subprocess.run(["bash", "-e", "-c", script], check=True)
"""
GUARD = (
    STAND_IN.format(name='"guard " + os.environ["RELEASE_LOCK_REAL_UV"]')
    + """
import unittest
class Guard(unittest.TestCase):
    def test(self):
        pass
"""
)
LOCK = STAND_IN.format(name='"lock " + " ".join(sys.argv[1:])')
TOWNCRIER = (
    f"#!{sys.executable}"
    + STAND_IN.format(name='"towncrier"')
    + """
assert not [name for name in os.environ if name.startswith(("UV_", "PIP_"))]
entries = [path for path in sorted(Path("changelog.d").iterdir()) if path.suffix == ".md"]
new = sys.argv[-1] + "\\n" + "".join(path.read_text() for path in entries)
changelog = Path("CHANGELOG.md")
changelog.write_text(new + changelog.read_text())
for path in entries:
    path.unlink()
"""
)
CHECKS = ["guard 1", "lock --committed", "towncrier", "lock --refresh"]


def load():
    spec = importlib.util.spec_from_file_location(
        "version_main", ROOT / ".github/version_main.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def git(cwd, *arguments):
    return subprocess.run(
        ["git", *arguments], cwd=cwd, check=True, capture_output=True, text=True
    ).stdout.strip()


class Main:
    """GitHub's main, a colleague who merges into it, and the jobs that run."""

    def __init__(self, folder, monkeypatch):
        self.folder, self.monkeypatch = folder, monkeypatch
        self.origin, self.colleague = folder / "origin.git", folder / "colleague"
        self.state, self.jobs, self.slept, self.plans = folder / "state", 0, [], []
        self.state.mkdir()
        for name in ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM"):
            monkeypatch.setenv(name, os.devnull)
        bin = folder / "bin"
        bin.mkdir()
        (bin / "uv").write_text(TOWNCRIER)
        (bin / "uv").chmod(0o755)
        monkeypatch.setenv("PATH", f"{bin}{os.pathsep}{os.environ['PATH']}")
        monkeypatch.setenv("STATE", str(self.state))
        monkeypatch.setenv("UV_INDEX", "https://example.com")
        monkeypatch.setenv("GITHUB_ACTOR", "someone")
        self.move_clock(START)
        git(folder, "init", "-q", "--bare", "-b", "main", str(self.origin))
        git(self.origin, "config", "uploadpack.allowFilter", "true")
        git(self.origin, "config", "uploadpack.allowAnySHA1InWant", "true")
        git(folder, "clone", "-q", str(self.origin), str(self.colleague))
        git(self.colleague, "checkout", "-q", "-B", "main")
        git(self.colleague, "config", "user.name", "A colleague")
        git(self.colleague, "config", "user.email", "colleague@example.com")
        for name, text in {
            ".github/tests/test_release_lock.py": GUARD,
            ".github/release_lock.py": LOCK,
            ".github/workflows/push.yaml": "these steps\n",
            ".github/version_main.py": "this script\n",
            "changelog.d/.gitkeep": "",
            "CHANGELOG.md": "",
            "uv.lock": "",
            "pyproject.toml": '[project]\nversion = "1.0.0"\n',
        }.items():
            path = self.colleague / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        shutil.copy(ROOT / ".github/bump_version.py", self.colleague / ".github")
        git(self.colleague, "add", "-A")
        git(self.colleague, "commit", "-q", "-m", VERSION)
        git(self.colleague, "push", "-q", "origin", "main")

    def move_clock(self, now):
        self.now = now
        self.monkeypatch.setenv("GIT_COMMITTER_DATE", f"@{int(now)} +0000")
        self.monkeypatch.setenv("GIT_AUTHOR_DATE", f"@{int(now)} +0000")

    def merging(self, name, change="true"):
        """A script that merges a pull request with one changelog entry."""
        return f"""
        cd {shlex.quote(str(self.colleague))}
        git pull -q --ff-only origin main
        echo {name} > changelog.d/{name}.fixed.md
        {change}
        git add -A
        git commit -q -m "Merge {name}"
        git push -q origin main
        """

    def merge(self, name, change="true"):
        subprocess.run(
            ["bash", "-e", "-c", self.merging(name, change)],
            check=True,
            capture_output=True,
        )
        return self.tip()

    def during(self, check, turn, script):
        (self.state / f"during {check} {turn}").write_text(script)

    def checkout(self, merge):
        self.jobs += 1
        job = self.folder / f"job-{self.jobs}"
        url = f"file://{self.origin}"
        git(
            self.folder,
            *("clone", "-q", "--no-checkout", "--filter=tree:0", url, str(job)),
        )
        git(job, "checkout", "-q", "--detach", merge)
        return job

    def sleep(self, seconds):
        """Time passes, and what was planned for that time happens."""
        self.slept.append(seconds)
        until = self.now + seconds
        while self.plans and self.plans[0][0] <= until:
            at, event = self.plans.pop(0)
            self.move_clock(at)
            event()
        self.move_clock(until)

    def job(self, merge, checkout=None, poll=None):
        """Run the versioning job of one merge. Returns what its checks logged."""
        script = load()
        script.POLL = poll or script.POLL
        script.time = SimpleNamespace(
            time=lambda: self.now, monotonic=lambda: self.now, sleep=self.sleep
        )
        (self.state / "log").unlink(missing_ok=True)
        with self.monkeypatch.context() as patch:
            patch.chdir(checkout or self.checkout(merge))
            patch.setenv("GITHUB_SHA", merge)
            script.main()
        return self.log()

    def log(self):
        log = self.state / "log"
        return log.read_text().splitlines() if log.exists() else []

    def tip(self):
        return git(self.origin, "rev-parse", "main")

    def show(self, file):
        return git(self.origin, "show", f"main:{file}")

    def subjects(self):
        log = git(self.origin, "log", "--reverse", "--format=%s", "main")
        return log.splitlines()[1:]


@pytest.fixture
def main(tmp_path, monkeypatch):
    return Main(tmp_path, monkeypatch)


def test_a_quiet_main_gets_its_version_at_once(main, capfd):
    merge = main.merge("one")
    main.move_clock(START + 3 * MINUTE)
    assert main.job(merge) == CHECKS
    assert "Main has its version" in capfd.readouterr().out
    assert not main.slept
    assert git(main.origin, "log", "-1", "--format=%P|%an|%ae|%cn|%ce", "main") == (
        f"{merge}|Github Actions[bot]|someone@users.noreply.github.com"
        "|Github Actions[bot]|someone@users.noreply.github.com"
    )
    # The message decides which jobs run on main, so it must match exactly.
    assert git(main.origin, "log", "-1", "--format=%B", "main") == VERSION
    changed = git(main.origin, "diff", "--name-status", "main^", "main")
    assert changed.split() == [
        *("M", "CHANGELOG.md"),
        *("D", "changelog.d/one.fixed.md"),
        *("M", "pyproject.toml"),
    ]
    assert main.show("pyproject.toml") == '[project]\nversion = "1.0.1"'
    assert main.show("CHANGELOG.md") == "1.0.1\none"


def test_the_newest_merge_waits_until_main_is_quiet(main):
    merge = main.merge("one")
    main.move_clock(START + 20)
    main.job(merge)
    assert sum(main.slept) == 160
    assert main.subjects() == ["Merge one", VERSION]


def test_an_older_merge_versions_a_quiet_main_and_everything_on_it(main):
    older = main.merge("one")
    main.merge("two")
    main.move_clock(START + 3 * MINUTE)
    assert main.job(older) == CHECKS
    assert main.subjects() == ["Merge one", "Merge two", VERSION]
    assert main.show("CHANGELOG.md") == "1.0.1\none\ntwo"


def test_an_older_merge_leaves_a_busy_main_to_the_newest_one(main, capfd):
    older = main.merge("one")
    main.move_clock(START + 10 * MINUTE)
    newest = main.merge("two")
    assert main.job(older) == []
    assert f"Main has a newer merge, {newest}" in capfd.readouterr().out
    assert main.tip() == newest and not main.slept


def test_a_merge_that_has_its_version_needs_no_other(main, capfd):
    merge = main.merge("one")
    main.move_clock(START + 3 * MINUTE)
    main.job(merge)
    version = main.tip()
    assert main.job(merge) == []
    assert "is a version" in capfd.readouterr().out
    assert main.tip() == version


def test_any_later_job_makes_a_version_that_a_cancelled_job_left_out(main):
    first = main.merge("one")
    main.move_clock(START + 3 * MINUTE)
    main.job(first)
    main.merge("two")
    main.move_clock(START + 9 * MINUTE)
    assert main.job(first) == CHECKS
    assert main.subjects() == ["Merge one", VERSION, "Merge two", VERSION]


def test_a_main_that_never_gets_quiet_gets_a_version_after_30_minutes(main):
    # A merge every minute for 40 minutes. Each merge's job gets a runner at once,
    # and only the newest one's waits.
    every, count = MINUTE, 41
    checkout = main.checkout("main")
    merges, versions = [], []

    def merge(number):
        merges.append(main.merge(f"n{number}"))

    main.plans = [
        (START + number * every, lambda number=number: merge(number))
        for number in range(count)
    ]
    main.sleep(0)
    for number in range(count):
        before = main.tip()
        main.job(merges[number], checkout, poll=every)
        if main.subjects()[-1] == VERSION and main.tip() != before:
            versions.append(main.now - START)
        if number + 1 < count and len(merges) == number + 1:
            main.sleep(main.plans[0][0] - main.now)
    assert len(merges) == count and not main.plans
    assert len(versions) == 2
    assert versions[0] == 30 * MINUTE
    assert main.subjects()[-1] == VERSION
    entries = main.show("CHANGELOG.md").splitlines()
    assert sorted(e for e in entries if e[0] == "n") == sorted(
        f"n{number}" for number in range(count)
    )


@pytest.mark.parametrize("github_is_ahead_by", [1, 3600])
def test_a_clock_that_differs_from_githubs_ends_no_wait_early_or_never(
    main, github_is_ahead_by
):
    main.move_clock(START + github_is_ahead_by)
    merge = main.merge("one")
    main.move_clock(START)
    main.job(merge)
    assert sum(main.slept) == 3 * MINUTE
    assert main.subjects() == ["Merge one", VERSION]


@pytest.mark.parametrize("message", [f'Revert "{VERSION}"', f"{VERSION}\n\nby hand"])
def test_only_the_exact_message_makes_a_version(main, message):
    change = f"git add -A; git commit -q -m {shlex.quote(message)}; echo > another"
    merge = main.merge("one", change)
    git(main.colleague, "reset", "-q", "--hard", "HEAD^")
    git(main.colleague, "push", "-q", "--force", "origin", "main")
    merge = main.tip()
    main.move_clock(START + 3 * MINUTE)
    assert main.job(merge) == CHECKS


def test_a_version_on_a_merged_branch_is_not_mains_version(main):
    first = main.merge("one")
    main.move_clock(START + 60)
    subprocess.run(
        [
            *("bash", "-e", "-c"),
            f"""
            cd {shlex.quote(str(main.colleague))}
            git checkout -q -b maintenance
            git commit -q --allow-empty -m "{VERSION}"
            git checkout -q main
            git merge -q --no-ff -m "Merge maintenance" maintenance
            git push -q origin main
            """,
        ],
        check=True,
    )
    # The limit counts from the first merge without a version.
    with main.monkeypatch.context() as patch:
        patch.chdir(main.colleague)
        waiting = load().unversioned("HEAD")
    assert waiting == [(main.tip(), START + 60), (first, START)]


@pytest.mark.parametrize("merges, check", [(1, "guard 1"), (9, "lock --refresh")])
def test_merges_during_the_job_go_into_its_version(main, merges, check):
    merge = main.merge("one")
    for turn in range(1, merges + 1):
        main.during(check, turn, main.merging(f"during{turn}"))
    main.move_clock(START + 3 * MINUTE)
    # Each attempt runs every check on the commit that it versions.
    assert main.job(merge) == CHECKS * (merges + 1)
    names = ["one", *(f"during{turn}" for turn in range(1, merges + 1))]
    assert main.subjects() == [*(f"Merge {name}" for name in names), VERSION]
    version, *entries = main.show("CHANGELOG.md").splitlines()
    assert version == "1.0.1" and sorted(entries) == sorted(names)


def test_a_new_attempt_starts_without_the_last_ones_files(main):
    merge = main.merge("one")
    left = "echo left >> .github/release_lock.py; echo left > stray\n"
    main.during("lock --refresh", 1, left + main.merging("two"))
    main.move_clock(START + 3 * MINUTE)
    checkout = main.checkout(merge)
    assert main.job(merge, checkout) == CHECKS * 2
    assert git(checkout, "status", "--porcelain") == ""
    assert main.subjects() == ["Merge one", "Merge two", VERSION]


def test_a_main_that_moves_every_time_fails_the_job(main):
    merge = main.merge("one")
    for turn in range(1, 12):
        main.during("lock --refresh", turn, main.merging(f"during{turn}"))
    main.move_clock(START + 3 * MINUTE)
    with pytest.raises(SystemExit, match="each of 10 attempts"):
        main.job(merge)
    assert VERSION not in main.subjects()


@pytest.mark.parametrize("merged_since", [False, True])
def test_two_jobs_at_once_make_one_version(main, merged_since, capfd):
    merge = main.merge("one")
    main.move_clock(START + 3 * MINUTE)
    late = main.checkout(merge)
    script = f"""
    cd {shlex.quote(str(main.colleague))}
    git pull -q --ff-only origin main
    echo 1.0.1 > CHANGELOG.md
    git commit -q -a -m "{VERSION}"
    git push -q origin main
    """
    if merged_since:
        script += main.merging("since")
    main.during("lock --refresh", 1, script)
    assert main.job(merge, late) == CHECKS
    assert f"Another job versioned {merge}" in capfd.readouterr().out
    assert main.subjects() == [
        *("Merge one", VERSION),
        *(["Merge since"] if merged_since else []),
    ]


@pytest.mark.parametrize(
    "file, turn",
    [
        ("workflows/push.yaml", None),
        ("version_main.py", None),
        ("workflows/push.yaml", 1),
        ("workflows/push.yaml", 10),
    ],
)
def test_only_a_job_with_mains_own_steps_makes_the_version(main, file, turn, capfd):
    merge = main.merge("one")
    change = f"echo new > .github/{file}"
    if turn is None:
        main.merge("new", change)
    for earlier in range(1, turn or 0):
        main.during("lock --refresh", earlier, main.merging(f"during{earlier}"))
    if turn:
        main.during("lock --refresh", turn, main.merging("new", change))
    main.move_clock(START + 3 * MINUTE)
    assert main.job(merge) == CHECKS * (turn or 0)
    assert "changed how versions are made" in capfd.readouterr().out
    assert main.subjects()[-1] == "Merge new"
    # The merge that changed them has a job of its own.
    main.move_clock(START + 6 * MINUTE)
    assert main.job(main.tip()) == CHECKS
    assert main.subjects()[-1] == VERSION


@pytest.mark.parametrize("check", CHECKS)
def test_a_failed_check_pushes_nothing(main, check):
    merge = main.merge("one")
    (main.state / f"fail {check}").touch()
    main.move_clock(START + 3 * MINUTE)
    with pytest.raises(subprocess.CalledProcessError):
        main.job(merge)
    assert main.log() == CHECKS[: CHECKS.index(check) + 1]
    assert main.tip() == merge


def test_a_bump_without_a_changelog_entry_pushes_nothing(main):
    merge = main.merge("one", "rm changelog.d/one.fixed.md; echo > another")
    main.move_clock(START + 3 * MINUTE)
    with pytest.raises(subprocess.CalledProcessError):
        main.job(merge)
    assert main.tip() == merge


def test_every_command_has_a_time_limit(main, monkeypatch):
    script, limits = load(), []
    monkeypatch.setattr(
        script.subprocess,
        "run",
        lambda command, **options: limits.append(options.get("timeout")),
    )
    script.run(["anything"])
    assert limits == [600]


@pytest.mark.parametrize("merged_too", [False, True])
def test_a_push_refused_for_another_reason_fails_the_job(main, merged_too):
    merge = main.merge("one")
    hook = main.origin / "hooks/pre-receive"
    hook.parent.mkdir(exist_ok=True)
    hook.write_text('#!/bin/sh\n[ -z "$GITHUB_SHA" ]\n')
    hook.chmod(0o755)
    if merged_too:
        merging = main.merging("two")
        main.during("lock --refresh", 1, f"unset GITHUB_SHA\n{merging}")
    main.move_clock(START + 3 * MINUTE)
    with pytest.raises(SystemExit, match="The push failed"):
        main.job(merge)
    assert VERSION not in main.subjects()


def test_a_push_that_worked_counts_even_if_the_answer_got_lost(main):
    merge = main.merge("one")
    main.move_clock(START + 3 * MINUTE)
    checkout = main.checkout(merge)
    git(checkout, "config", "alias.unused", "x")
    hook = checkout / ".git/hooks/pre-push"
    hook.parent.mkdir(exist_ok=True)
    hook.write_text('#!/bin/sh\ngit push -q --no-verify "$1" HEAD:main\nexit 1\n')
    hook.chmod(0o755)
    assert main.job(merge, checkout) == CHECKS
    assert main.subjects() == ["Merge one", VERSION]


def test_an_unreachable_github_fails_the_job(main):
    merge = main.merge("one")
    checkout = main.checkout(merge)
    main.origin.rename(main.folder / "gone.git")
    with pytest.raises(subprocess.CalledProcessError):
        main.job(merge, checkout)


def test_a_rewritten_main_fails_the_job(main):
    merge = main.merge("one")
    checkout = main.checkout(merge)
    git(main.colleague, "reset", "-q", "--hard", "HEAD^")
    git(main.colleague, "push", "-q", "--force", "origin", "main")
    with pytest.raises(SystemExit, match="doesn't contain"):
        main.job(merge, checkout)


@pytest.mark.parametrize("question", ["differs", "contains"])
def test_a_git_failure_is_no_answer(main, question):
    script, merge = load(), main.merge("one")
    with main.monkeypatch.context() as patch:
        patch.chdir(main.colleague)
        nowhere = "0" * 40
        with pytest.raises(subprocess.CalledProcessError):
            if question == "differs":
                script.differs(merge, nowhere, script.RECIPE)
            else:
                script.contains(merge, nowhere)


def test_the_job_waits_for_a_runner_only_once():
    job = JOBS["versioning"]
    assert "needs" not in job and "concurrency" not in job
    assert " ".join(job["if"].split()) == f"{OURS} && !{RELEASE}"
    assert job["timeout-minutes"] == 30
    for part in (job, *job["steps"]):
        assert "continue-on-error" not in part
    token, checkout, uv, python, version = job["steps"]
    assert not [step for step in job["steps"] if "if" in step]
    assert token["id"] == "app-token"
    # GitHub starts no release run for a push with the workflow's own token.
    assert checkout == {
        "uses": "actions/checkout@v6",
        "with": {
            "fetch-depth": 0,
            "filter": "tree:0",
            "token": "${{ steps.app-token.outputs.token }}",
        },
    }
    assert uv["with"]["version"] == "0.13.4"
    assert str(python["with"]["python-version"]) == "3.14"
    assert version == {"name": "Version main", "run": "python .github/version_main.py"}


def test_a_version_commit_tests_the_lock_guard_in_a_job_of_its_own():
    job, script = JOBS["ReleaseLockTests"], load()
    assert " ".join(job["if"].split()) == f"{OURS} && {RELEASE}"
    assert job["timeout-minutes"] == 10
    for part in (job, *job["steps"]):
        assert "continue-on-error" not in part
    alone = job["steps"][-1]
    assert alone["env"] == {"RELEASE_LOCK_REAL_UV": "1"}
    # After a merge, the versioning job runs the same command.
    assert shlex.split(alone["run"]) == ["python", *script.GUARD_TESTS[1:]]


def test_the_script_runs_the_real_checks():
    script = load()
    assert script.MESSAGE == VERSION and VERSION in RELEASE
    for command in (script.LOCK_CHECK, script.BUMP, script.LOCK_REFRESH):
        assert command[0] == sys.executable and (ROOT / command[1]).is_file()
    assert " ".join(script.changelog("1.2.3")) == (
        "uv --no-config tool run --isolated --no-env-file --no-sources "
        f"--default-index https://pypi.org/simple --python {sys.executable} "
        "towncrier build --yes --version 1.2.3"
    )
    for path in script.RECIPE:
        assert (ROOT / path).is_file()
