"""Main gets a version after every merge, and each merge waits for a runner once.

The versioning job's two scripts run here as they stand in push.yaml: the first
against a stub `gh` that applies the script's own query to an answer of GitHub's
compare API, the second against a small git repository. A job may do nothing
only when main's newest commit is a version or a newer merge will make one, so
neither a stale answer nor a failed lookup can leave main without a version.
"""

import json
import os
import shutil
import stat
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

import pytest
import yaml

WORKFLOW = Path(__file__).resolve().parents[3] / ".github" / "workflows" / "push.yaml"
JOBS = yaml.safe_load(WORKFLOW.read_text())["jobs"]
STEPS = JOBS["versioning"]["steps"]
RELEASE = "(github.event.head_commit.message == 'Update PolicyEngine US')"
VERSION = "Update PolicyEngine US"
OWN, NEWER = "a" * 40, "b" * 40
QUIET = 180


def _step(name):
    (step,) = [step for step in STEPS if step.get("name") == name]
    return step


def _answer(status, age=QUIET + 60, message="Another merge (#2)"):
    def commit(sha, message):
        date = datetime.fromtimestamp(time.time() - age, timezone.utc)
        return {
            "sha": sha,
            "commit": {
                "message": message,
                "committer": {"date": date.strftime("%Y-%m-%dT%H:%M:%SZ")},
            },
        }

    return {
        "status": status,
        "base_commit": commit(OWN, "This merge (#1)"),
        "commits": [commit("c" * 40, "Between (#3)"), commit(NEWER, message)]
        if status == "ahead"
        else [],
    }


def _find(tmp_path, *answers):
    """Run the first step; None stands for a failed lookup. The last one repeats."""
    assert shutil.which("jq"), "These tests need jq."
    stubs = tmp_path / "bin"
    stubs.mkdir()
    for i, answer in enumerate(answers):
        if answer is not None:
            (tmp_path / f"{i}.json").write_text(json.dumps(answer))
    (stubs / "gh").write_text(
        f"""#!/bin/bash
        [ "$1 $2 $3" = "api repos/PolicyEngine/policyengine-us/compare/{OWN}...main --jq" ] || exit 9
        n=$(cat "{tmp_path}/calls" 2>/dev/null || echo 0)
        echo $((n + 1)) > "{tmp_path}/calls"
        [ "$n" -lt {len(answers)} ] || n={len(answers) - 1}
        [ -f "{tmp_path}/$n.json" ] || exit 1
        jq -r "$4" "{tmp_path}/$n.json"
        """
    )
    (stubs / "sleep").write_text(f'#!/bin/bash\necho "$1" >> "{tmp_path}/sleeps"\n')
    for stub in stubs.iterdir():
        stub.chmod(stub.stat().st_mode | stat.S_IEXEC)
    step = _step("Find the commit to version")
    assert step["env"]["QUIET_SECONDS"] == QUIET
    output = tmp_path / "output"
    result = subprocess.run(
        ["bash", "-e", "-c", step["run"]],
        env={
            **os.environ,
            "PATH": f"{stubs}{os.pathsep}{os.environ['PATH']}",
            "GITHUB_REPOSITORY": "PolicyEngine/policyengine-us",
            "GITHUB_SHA": OWN,
            "GITHUB_OUTPUT": str(output),
            "QUIET_SECONDS": str(QUIET),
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
        # This merge is main's newest commit.
        (_answer("identical"), OWN),
        # Main has newer merges, and the newest is old enough: version it now.
        (_answer("ahead"), NEWER),
        # Another merge came just now: its own job versions both.
        (_answer("ahead", age=QUIET - 60), None),
        # Main's newest commit is a version, however new: it includes this merge.
        (_answer("ahead", message=VERSION), None),
        (_answer("ahead", age=0, message=VERSION), None),
        # A merge that only mentions the version commit's message is no version.
        (_answer("ahead", message=f'Revert "{VERSION}" (#4)'), NEWER),
        (_answer("ahead", message=f"{VERSION}\n\nby hand"), NEWER),
        # Answers that don't show this commit on main, and a failed lookup.
        (_answer("behind"), OWN),
        (_answer("diverged", age=0), OWN),
        (_answer(None), OWN),
        (None, OWN),
    ],
)
def test_a_job_does_nothing_only_when_main_gets_its_version_anyway(
    tmp_path, answer, tip
):
    found, waits, stdout = _find(tmp_path, answer)
    assert found == tip
    assert not waits
    assert ("::warning::" in stdout) == (answer is None)
    assert ("::notice " in stdout) == (tip is None)


def test_the_newest_merge_waits_until_it_is_old_enough(tmp_path):
    fresh = _answer("identical", age=10)
    found, waits, _ = _find(tmp_path, fresh, fresh, _answer("identical"))
    assert found == OWN
    assert waits == [15, 15]


@pytest.mark.parametrize(
    "then, tip",
    [
        (_answer("ahead", age=5), None),
        (_answer("ahead", message=VERSION), None),
        (None, OWN),
    ],
)
def test_a_waiting_job_follows_main(tmp_path, then, tip):
    found, waits, _ = _find(tmp_path, _answer("identical", age=10), then)
    assert found == tip
    assert waits == [15]


def test_waiting_ends_even_if_the_commit_never_ages(tmp_path):
    found, waits, _ = _find(tmp_path, _answer("identical", age=-9999))
    assert found == OWN
    assert sum(waits) == 600 < JOBS["versioning"]["timeout-minutes"] * 60


def _git(cwd, *arguments):
    return subprocess.run(
        ["git", *arguments], cwd=cwd, check=True, capture_output=True, text=True
    ).stdout.strip()


@pytest.fixture
def main(tmp_path, monkeypatch):
    """A bare origin, and a colleague's clone that merges into its main."""
    for name in ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM"):
        monkeypatch.setenv(name, os.devnull)
    for role in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{role}_DATE", "2026-12-31T12:00:00Z")
    origin, colleague = tmp_path / "origin.git", tmp_path / "colleague"
    _git(tmp_path, "init", "-q", "--bare", "-b", "main", str(origin))
    _git(tmp_path, "clone", "-q", str(origin), str(colleague))
    _git(colleague, "checkout", "-q", "-B", "main")
    _git(colleague, "config", "user.name", "A colleague")
    _git(colleague, "config", "user.email", "colleague@example.com")
    (colleague / "changelog.d").mkdir()
    for name in ("pyproject.toml", "uv.lock", "CHANGELOG.md", "changelog.d/.gitkeep"):
        (colleague / name).write_text("version 1\n")
    _merge(colleague, "first")
    return origin, colleague


def _merge(colleague, name):
    (colleague / f"changelog.d/{name}.fixed.md").write_text(f"{name}\n")
    _git(colleague, "add", "-A")
    _git(colleague, "commit", "-q", "-m", f"Merge {name}")
    _git(colleague, "push", "-q", "origin", "main")
    return _git(colleague, "rev-parse", "HEAD")


def _job(tmp_path, origin, tip, name="job"):
    """A job's checkout of one commit, after the version and changelog are built."""
    job = tmp_path / name
    _git(tmp_path, "init", "-q", str(job))
    _git(job, "remote", "add", "origin", f"file://{origin}")
    _git(job, "fetch", "-q", "--depth=1", "origin", tip)
    _git(job, "checkout", "-q", "--detach", tip)
    for file in ("pyproject.toml", "uv.lock", "CHANGELOG.md"):
        (job / file).write_text("version 2\n")
    _git(job, "rm", "-q", *_git(job, "ls-files", "changelog.d/*.md").split())
    return job


def _push(job, tip):
    return subprocess.run(
        ["bash", "-e", "-c", _step("Update changelog")["run"]],
        cwd=job,
        env={**os.environ, "TIP": tip, "GITHUB_ACTOR": "someone"},
        capture_output=True,
        text=True,
    )


def test_the_version_lands_on_the_commit_it_was_made_from(tmp_path, main):
    origin, colleague = main
    tip = _git(colleague, "rev-parse", "HEAD")
    result = _push(_job(tmp_path, origin, tip), tip)
    assert result.returncode == 0, result.stderr
    assert "::notice" not in result.stdout
    assert _git(origin, "log", "-1", "--format=%P %an <%ae> %cn <%ce>", "main") == (
        f"{tip} Github Actions[bot] <someone@users.noreply.github.com> "
        "Github Actions[bot] <someone@users.noreply.github.com>"
    )
    # The message decides which jobs run on main, so it must match exactly.
    assert _git(origin, "log", "-1", "--format=%B", "main") == VERSION
    assert _git(origin, "ls-tree", "-r", "--name-only", "main").split() == [
        "CHANGELOG.md",
        "changelog.d/.gitkeep",
        "pyproject.toml",
        "uv.lock",
    ]
    assert _git(origin, "show", "main:uv.lock") == "version 2"


def test_a_merge_during_the_job_is_never_overwritten(tmp_path, main):
    origin, colleague = main
    tip = _git(colleague, "rev-parse", "HEAD")
    job = _job(tmp_path, origin, tip)
    newer = _merge(colleague, "second")
    result = _push(job, tip)
    assert result.returncode == 0, result.stderr
    assert "::notice title=Versioning superseded::" in result.stdout
    assert _git(origin, "rev-parse", "main") == newer


def test_two_jobs_at_once_make_one_version(tmp_path, main):
    origin, colleague = main
    tip = _git(colleague, "rev-parse", "HEAD")
    jobs = [_job(tmp_path, origin, tip, name) for name in ("one", "two")]
    (jobs[1] / "CHANGELOG.md").write_text("version 2, a second later\n")
    assert [_push(job, tip).returncode for job in jobs] == [0, 0]
    assert _git(origin, "rev-list", "--count", f"{tip}..main") == "1"
    assert _git(origin, "show", "main:CHANGELOG.md") == "version 2"


def test_a_push_refused_for_another_reason_fails_the_job(tmp_path, main):
    origin, colleague = main
    tip = _git(colleague, "rev-parse", "HEAD")
    job = _job(tmp_path, origin, tip)
    hook = origin / "hooks/pre-receive"
    hook.write_text("#!/bin/sh\nexit 1\n")
    hook.chmod(hook.stat().st_mode | stat.S_IEXEC)
    assert _push(job, tip).returncode != 0
    # Nor does an unreachable remote count as a moved main.
    _git(job, "remote", "set-url", "origin", f"file://{tmp_path}/gone.git")
    _git(job, "reset", "-q", "--soft", tip)
    assert _push(job, tip).returncode != 0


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
    assert checkout["with"]["ref"] == "${{ steps.head.outputs.tip }}"
    assert _step("Update changelog")["env"] == {"TIP": "${{ steps.head.outputs.tip }}"}


def test_the_lock_guard_is_tested_before_anything_changes():
    # After a merge in the versioning job, on a version commit in its own job.
    (alone,) = [step for step in JOBS["ReleaseLockTests"]["steps"] if "run" in step]
    within = _step("Test guard without importing the country model")
    assert (within["run"], within["env"]) == (alone["run"], alone["env"])
    assert RELEASE in JOBS["ReleaseLockTests"]["if"]
    assert "!" not in JOBS["ReleaseLockTests"]["if"]
    assert [step["name"] for step in STEPS if "run" in step] == [
        "Find the commit to version",
        "Test guard without importing the country model",
        "Check committed registry lock before bump",
        "Bump version once",
        "Build changelog with isolated registry tooling",
        "Refresh and check release version in registry lock",
        "Update changelog",
    ]
