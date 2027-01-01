"""Main gets a version after every merge, and each merge waits for a runner once.

The versioning job's two scripts run here as they stand in push.yaml: the first
against a stub `gh` that applies the script's own query to an answer of GitHub's
commits API, the second in a one-commit checkout of a small git repository, with
the real version bump. A job may do nothing only when main's newest commit is a
version or a newer merge's job will make one, so neither a stale answer nor a
failed lookup can leave main without a version.
"""

import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[3]
JOBS = yaml.safe_load((ROOT / ".github/workflows/push.yaml").read_text())["jobs"]
STEPS = JOBS["versioning"]["steps"]
RELEASE = "(github.event.head_commit.message == 'Update PolicyEngine US')"
VERSION = "Update PolicyEngine US"
OWN = "a" * 40
QUIET, LIMIT = 180, 1800


def _step(name):
    (step,) = [step for step in STEPS if step.get("name") == name]
    return step


def _stub(folder, name, text):
    folder.mkdir(exist_ok=True)
    (folder / name).write_text("#!/bin/bash\n" + text + "\n")
    (folder / name).chmod(0o755)


def _path(stubs):
    return f"{stubs}{os.pathsep}{os.environ['PATH']}"


def _main(*ages, own=None, version=None, message=VERSION):
    """Main's newest commits by age in seconds when it is asked, newest first.

    `own` is the place of this job's merge, `version` that of a version commit.
    """

    def commit(place, age):
        date = datetime.fromtimestamp(time.time() - age, timezone.utc)
        return {
            "sha": OWN if place == own else f"{place:040x}",
            "commit": {
                "message": message if place == version else f"A merge (#{place})",
                "committer": {"date": date.strftime("%Y-%m-%dT%H:%M:%SZ")},
            },
        }

    return lambda: [commit(place, age) for place, age in enumerate(ages)]


NEWEST = f"{0:040x}"


def _find(tmp_path, *answers):
    """Run the first step; None stands for a failed lookup. The last one repeats."""
    assert shutil.which("jq"), "These tests need jq."
    stubs = tmp_path / "bin"
    for i, answer in enumerate(answers):
        if answer is not None:
            (tmp_path / f"{i}.json").write_text(json.dumps(answer()))
    _stub(
        stubs,
        "gh",
        f"""
        [ "$1 $2 $3" = "api repos/PolicyEngine/policyengine-us/commits?sha=main&per_page=100 --jq" ] || exit 9
        n=$(cat "{tmp_path}/calls" 2>/dev/null || echo 0)
        echo $((n + 1)) > "{tmp_path}/calls"
        [ "$n" -lt {len(answers)} ] || n={len(answers) - 1}
        [ -f "{tmp_path}/$n.json" ] || exit 1
        jq -r "$4" "{tmp_path}/$n.json"
        """,
    )
    _stub(stubs, "sleep", f'echo "$1" >> "{tmp_path}/sleeps"')
    step = _step("Find the commit to version")
    assert step["env"]["QUIET_SECONDS"] == QUIET
    assert step["env"]["LIMIT_SECONDS"] == LIMIT
    output = tmp_path / "output"
    result = subprocess.run(
        ["bash", "-e", "-c", step["run"]],
        env={
            **os.environ,
            "PATH": _path(stubs),
            "GITHUB_REPOSITORY": "PolicyEngine/policyengine-us",
            "GITHUB_SHA": OWN,
            "GITHUB_OUTPUT": str(output),
            "QUIET_SECONDS": str(QUIET),
            "LIMIT_SECONDS": str(LIMIT),
        },
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    found = dict(line.split("=") for line in output.read_text().splitlines())
    slept = tmp_path / "sleeps"
    waits = [int(s) for s in slept.read_text().split()] if slept.exists() else []
    return (found["tip"] if found["current"] == "true" else None), waits, result.stdout


@pytest.mark.parametrize(
    "answer, tip",
    [
        # This merge is main's newest commit, and main is quiet.
        (_main(200, 300, 9000, own=0, version=2), OWN),
        # Main has newer merges and is quiet: version the newest now.
        (_main(200, 210, 300, 9000, own=2, version=3), NEWEST),
        # Another merge came just now: its own job versions both.
        (_main(120, 300, 9000, own=1, version=2), None),
        # Main's newest commit is a version, however new: it includes this merge.
        (_main(200, 300, own=1, version=0), None),
        (_main(0, 1, 9000, own=1, version=0), None),
        # This merge has its version, a newer one has none: that job's turn...
        (_main(10, 20, 30, own=2, version=1), None),
        # ...unless main is quiet already.
        (_main(200, 210, 220, own=2, version=1), NEWEST),
        # Main never gets quiet: version it 30 minutes after the first merge.
        (_main(5, 900, 1790, 9000, own=1, version=3), None),
        (_main(5, 900, 1810, 9000, own=1, version=3), NEWEST),
        (_main(5, 900, 1810, 9000, own=0, version=3), OWN),
        (_main(5, *range(60, 6000, 60), own=3), NEWEST),
        # A merge that only mentions the version commit's message is no version.
        (_main(200, 300, own=1, version=0, message=f'Revert "{VERSION}"'), NEWEST),
        (_main(200, 300, own=1, version=0, message=f"{VERSION}\n\nby hand"), NEWEST),
    ],
)
def test_a_job_does_nothing_only_when_main_gets_its_version_anyway(
    tmp_path, answer, tip
):
    found, waits, stdout = _find(tmp_path, answer)
    assert found == tip
    assert not waits
    assert "::warning::" not in stdout
    assert ("::notice " in stdout) == (tip is None)


def test_the_newest_merge_waits_until_main_is_quiet(tmp_path):
    fresh = _main(10, 9000, own=0, version=1)
    quiet = _main(200, 9000, own=0, version=1)
    found, waits, _ = _find(tmp_path, fresh, fresh, quiet)
    assert found == OWN
    assert waits == [15, 15]


@pytest.mark.parametrize(
    "then, tip",
    [
        (_main(5, 20, 9000, own=1, version=2), None),
        (_main(5, 20, 9000, own=1, version=0), None),
        (_main(20, 1801, 9000, own=0, version=2), OWN),
    ],
)
def test_a_waiting_job_follows_main(tmp_path, then, tip):
    found, waits, _ = _find(tmp_path, _main(5, 1786, 9000, own=0, version=2), then)
    assert found == tip
    assert waits == [15]


@pytest.mark.parametrize(
    "answer",
    [
        None,
        # Stale or strange answers: this commit isn't there, the newest has no hash,
        # or the commit never ages.
        _main(5, 300, version=0),
        _main(200, 300),
        lambda: [],
        lambda: [{**_main(200)()[0], "sha": None}, *_main(300, own=0)()],
        _main(-9999, own=0),
    ],
)
def test_without_a_usable_answer_the_merge_gets_a_version_after_the_quiet_time(
    tmp_path, answer
):
    found, waits, stdout = _find(tmp_path, answer)
    assert found == OWN
    assert QUIET <= sum(waits) < QUIET + 30
    if answer is None:
        assert "::warning::" in stdout


def test_one_failed_lookup_changes_nothing(tmp_path):
    fresh = _main(5, 9000, own=0, version=1)
    newer = _main(5, 30, 9000, own=1, version=2)
    found, waits, _ = _find(tmp_path, fresh, None, newer)
    assert found is None
    assert waits == [15, 15]


def _git(cwd, *arguments):
    return subprocess.run(
        ["git", *arguments], cwd=cwd, check=True, capture_output=True, text=True
    ).stdout.strip()


@pytest.fixture
def main(tmp_path, monkeypatch):
    """A bare origin, and a colleague's clone that merges into its main."""
    for name in ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM"):
        monkeypatch.setenv(name, os.devnull)
    origin, colleague = tmp_path / "origin.git", tmp_path / "colleague"
    _git(tmp_path, "init", "-q", "--bare", "-b", "main", str(origin))
    _git(tmp_path, "clone", "-q", str(origin), str(colleague))
    _git(colleague, "checkout", "-q", "-B", "main")
    _git(colleague, "config", "user.name", "A colleague")
    _git(colleague, "config", "user.email", "colleague@example.com")
    (colleague / "changelog.d").mkdir()
    (colleague / ".github/workflows").mkdir(parents=True)
    (colleague / ".github/workflows/push.yaml").write_text("these steps\n")
    shutil.copy(ROOT / ".github/bump_version.py", colleague / ".github")
    (colleague / "pyproject.toml").write_text('[project]\nversion = "1.0.0"\n')
    for name in ("uv.lock", "CHANGELOG.md", "changelog.d/.gitkeep"):
        (colleague / name).write_text("")
    _merge(colleague, "first")
    return origin, colleague


def _merge(colleague, name):
    if _git(colleague, "ls-remote", "origin", "main"):
        _git(colleague, "pull", "-q", "--ff-only", "origin", "main")
    (colleague / f"changelog.d/{name}.fixed.md").write_text(f"{name}\n")
    _git(colleague, "add", "-A")
    _git(colleague, "commit", "-q", "-m", f"Merge {name}")
    _git(colleague, "push", "-q", "origin", "main")
    return _git(colleague, "rev-parse", "HEAD")


def _job(tmp_path, origin, tip, name="job"):
    """A job's one-commit checkout."""
    job = tmp_path / name
    _git(tmp_path, "init", "-q", str(job))
    _git(job, "remote", "add", "origin", f"file://{origin}")
    _git(job, "fetch", "-q", "--depth=1", "origin", tip)
    _git(job, "checkout", "-q", "--detach", tip)
    return job


# Stands for the guard's tests, the lock check and towncrier, which need the whole
# repository and PyPI. Everything else, the version bump included, is real.
PYTHON = """
[ "$1" != .github/bump_version.py ] || exec {python} "$@"
echo "$*" >> {log}
case "$*" in
  *--committed*) n=$(grep -c -- --committed {log}); [ ! -f {during}$n ] || bash -e {during}$n ;;
  -) cat > /dev/null
     grep '^version' pyproject.toml >> CHANGELOG.md
     cat changelog.d/*.md >> CHANGELOG.md
     git rm -q changelog.d/*.md ;;
esac
"""


def _version(tmp_path, job, during=None, merge=None, second=0):
    """Run the last step. `during` maps an attempt to a script that runs in it.

    `merge` is the commit whose job this is, by default the one checked out.
    """
    log, scripts = tmp_path / f"{job.name}-log", tmp_path / f"{job.name}-during"
    for attempt, script in (during or {}).items():
        Path(f"{scripts}{attempt}").write_text(script)
    _stub(
        tmp_path / f"{job.name}-bin",
        "python",
        PYTHON.format(python=sys.executable, log=log, during=scripts),
    )
    result = subprocess.run(
        ["bash", "-e", "-c", _step("Version main")["run"]],
        cwd=job,
        env={
            **os.environ,
            "PATH": _path(tmp_path / f"{job.name}-bin"),
            "GITHUB_ACTOR": "someone",
            "GITHUB_SHA": merge or _git(job, "rev-parse", "HEAD"),
            # Two jobs in the same second would make the very same commit.
            "GIT_COMMITTER_DATE": f"2027-01-01T00:00:{second:02}Z",
        },
        capture_output=True,
        text=True,
    )
    return result, log.read_text().splitlines() if log.exists() else []


def _merging(colleague, name):
    return f"""
    cd {colleague}
    git pull -q --ff-only origin main
    echo {name} > changelog.d/{name}.fixed.md
    git add -A
    git commit -q -m "Merge {name}"
    git push -q origin main
    """


def _shown(origin, file):
    return _git(origin, "show", f"main:{file}")


CHECKS = [
    "-m unittest discover -s .github/tests -p test_release_*.py -v",
    ".github/release_lock.py --committed",
    "-",
    ".github/release_lock.py --refresh",
]


def test_the_version_lands_on_the_commit_it_was_made_from(tmp_path, main):
    origin, colleague = main
    tip = _git(colleague, "rev-parse", "HEAD")
    result, log = _version(tmp_path, _job(tmp_path, origin, tip))
    assert result.returncode == 0, result.stderr
    assert log == CHECKS
    assert _git(origin, "log", "-1", "--format=%P %an <%ae> %cn <%ce>", "main") == (
        f"{tip} Github Actions[bot] <someone@users.noreply.github.com> "
        "Github Actions[bot] <someone@users.noreply.github.com>"
    )
    # The message decides which jobs run on main, so it must match exactly.
    assert _git(origin, "log", "-1", "--format=%B", "main") == VERSION
    assert _git(origin, "ls-tree", "-r", "--name-only", "main").split() == [
        ".github/bump_version.py",
        ".github/workflows/push.yaml",
        "CHANGELOG.md",
        "changelog.d/.gitkeep",
        "pyproject.toml",
        "uv.lock",
    ]
    assert _shown(origin, "CHANGELOG.md") == 'version = "1.0.1"\nfirst'


@pytest.mark.parametrize("merges", [1, 3, 9])
def test_merges_during_the_job_go_into_the_version(tmp_path, main, merges):
    origin, colleague = main
    tip = _git(colleague, "rev-parse", "HEAD")
    during = {n: _merging(colleague, f"during-{n}") for n in range(1, merges + 1)}
    result, log = _version(tmp_path, _job(tmp_path, origin, tip), during)
    assert result.returncode == 0, result.stderr
    # Each attempt runs every check on the commit that it versions.
    assert log == CHECKS * (merges + 1)
    subjects = _git(origin, "log", "--reverse", "--format=%s", "main").splitlines()
    names = ["first", *(f"during-{n}" for n in range(1, merges + 1))]
    assert subjects == [*(f"Merge {name}" for name in names), VERSION]
    changelog = _shown(origin, "CHANGELOG.md").splitlines()
    assert changelog[0] == 'version = "1.0.1"'
    assert sorted(changelog[1:]) == sorted(names)


def test_a_job_gives_up_visibly_when_main_moves_every_time(tmp_path, main):
    origin, colleague = main
    tip = _git(colleague, "rev-parse", "HEAD")
    during = {n: _merging(colleague, f"during-{n}") for n in range(1, 20)}
    result, log = _version(tmp_path, _job(tmp_path, origin, tip), during)
    assert result.returncode == 1
    assert len(log) == 10 * len(CHECKS)
    assert VERSION not in _git(origin, "log", "--format=%s", "main").splitlines()


@pytest.mark.parametrize("merged_since", [False, True])
def test_two_jobs_at_once_make_one_version(tmp_path, main, merged_since):
    # The second job's push comes after the first one's version, and perhaps
    # after the next merge, which has a job of its own.
    origin, colleague = main
    tip = _git(colleague, "rev-parse", "HEAD")
    first, second = (_job(tmp_path, origin, tip, name) for name in ("one", "two"))
    result, _ = _version(tmp_path, first)
    assert result.returncode == 0, result.stderr
    if merged_since:
        _merge(colleague, "since")
    newest = _git(origin, "rev-parse", "main")
    result, log = _version(tmp_path, second, second=1)
    assert result.returncode == 0, result.stderr
    assert "::notice title=Already versioned::" in result.stdout
    assert log == CHECKS
    assert _git(origin, "rev-parse", "main") == newest


@pytest.mark.parametrize("changed", [False, True])
@pytest.mark.parametrize("when", ["before", "during"])
def test_only_a_job_with_mains_own_steps_makes_the_version(
    tmp_path, main, changed, when
):
    origin, colleague = main
    merge = _git(colleague, "rev-parse", "HEAD")
    script = _merging(colleague, "newer")
    if changed:
        script = script.replace(
            "git add", "echo new steps > .github/workflows/push.yaml; git add"
        )
    if when == "before":
        subprocess.run(["bash", "-e", "-c", script], check=True, capture_output=True)
    tip = _git(origin, "rev-parse", "main")
    during = {1: script} if when == "during" else {}
    job = _job(tmp_path, origin, tip)
    result, log = _version(tmp_path, job, during, merge=merge)
    assert result.returncode == 0, result.stderr
    assert ("changed this workflow" in result.stdout) == changed
    assert len(log) == len(CHECKS) * ((when == "during") + (not changed))
    subject = _git(origin, "log", "-1", "--format=%s", "main")
    assert subject == ("Merge newer" if changed else VERSION)


@pytest.mark.parametrize("broken", ["refused", "unreachable"])
def test_a_push_that_fails_for_another_reason_fails_the_job(tmp_path, main, broken):
    origin, colleague = main
    tip = _git(colleague, "rev-parse", "HEAD")
    job = _job(tmp_path, origin, tip)
    if broken == "refused":
        _stub(origin / "hooks", "pre-receive", "exit 1")
    else:
        _git(job, "remote", "set-url", "origin", f"file://{tmp_path}/gone.git")
    result, log = _version(tmp_path, job)
    assert result.returncode != 0
    assert log == CHECKS
    assert _git(origin, "rev-parse", "main") == tip


@pytest.mark.parametrize("check", CHECKS)
def test_a_failed_check_pushes_nothing(tmp_path, main, check):
    origin, colleague = main
    tip = _git(colleague, "rev-parse", "HEAD")
    job = _job(tmp_path, origin, tip)
    step = _step("Version main")["run"]
    _stub(
        tmp_path / "failing",
        "python",
        f"""[ "$*" != "{check}" ] || exit 1
        [ "$1" != .github/bump_version.py ] || exec {sys.executable} "$@"
        """,
    )
    result = subprocess.run(
        ["bash", "-e", "-c", step],
        cwd=job,
        env={
            **os.environ,
            "PATH": _path(tmp_path / "failing"),
            "GITHUB_ACTOR": "someone",
            "GITHUB_SHA": tip,
        },
        capture_output=True,
    )
    assert result.returncode != 0
    assert _git(origin, "rev-parse", "main") == tip


def test_versioning_waits_for_no_other_job():
    job = JOBS["versioning"]
    assert "needs" not in job and "concurrency" not in job
    assert " ".join(job["if"].split()) == (
        f"(github.repository == 'PolicyEngine/policyengine-us') && !{RELEASE}"
    )


def test_every_later_step_needs_a_commit_to_version_and_may_not_fail():
    assert STEPS[0]["id"] == "head" and "if" not in STEPS[0]
    for step in STEPS[1:]:
        assert step["if"] == "steps.head.outputs.current == 'true'", step
    assert not [
        part for part in (JOBS["versioning"], *STEPS) if "continue-on-error" in part
    ]
    (checkout,) = [
        step for step in STEPS if step.get("uses", "").startswith("actions/checkout@")
    ]
    assert checkout["with"] == {
        "ref": "${{ steps.head.outputs.tip }}",
        "token": "${{ steps.app-token.outputs.token }}",
    }
    assert STEPS[-1]["name"] == "Version main"
    assert [step for step in STEPS if "run" in step] == [STEPS[0], STEPS[-1]]


def test_a_version_commit_tests_the_lock_guard_in_a_job_of_its_own():
    # After a merge, the versioning job runs the same command.
    job = JOBS["ReleaseLockTests"]
    (step,) = [step for step in job["steps"] if "run" in step]
    assert step["env"] == {"RELEASE_LOCK_REAL_UV": "1"}
    assert f"RELEASE_LOCK_REAL_UV=1 {step['run']}\n" in _step("Version main")["run"]
    assert " ".join(job["if"].split()) == (
        f"(github.repository == 'PolicyEngine/policyengine-us') && {RELEASE}"
    )
