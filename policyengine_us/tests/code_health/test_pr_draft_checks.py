"""A draft runs two short jobs, and a ready pull request runs the full set.

Main requires only PR validation, and GitHub counts a skipped required job as
passed. The merge scripts accept a pull request only when the latest "Pull
request" run at its head commit succeeded, so that workflow's run on a draft
must end "skipped". Drafts ran nothing from #9993 and everything from #11160.
"Draft checks" gives their authors early feedback on two runners.
"""

import os
import re
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[3]
WORKFLOWS = ROOT / ".github" / "workflows"
READY = "github.event.pull_request.draft == false"
DRAFT = "github.event.pull_request.draft == true"


def load(file):
    data = yaml.safe_load((WORKFLOWS / file).read_text())
    # PyYAML reads the bare `on` key as True.
    data["on"] = data.pop(True)
    return data


FULL_SET = load("pr.yaml")
DRAFT_CHECKS = load("draft-checks.yaml")
# The Baseline, Contrib and Python tests workflows, which only pr.yaml calls.
CALLED = [
    load(Path(job["uses"]).name) for job in FULL_SET["jobs"].values() if "uses" in job
]
BOTH = pytest.mark.parametrize(
    "workflow", (FULL_SET, DRAFT_CHECKS), ids=("full-set", "draft-checks")
)


def action_steps(action):
    path = ROOT / ".github" / "actions" / action / "action.yaml"
    return yaml.safe_load(path.read_text())["runs"]["steps"]


@BOTH
def test_the_same_four_events_start_each_workflow(workflow):
    # `labeled` would cancel a ready pull request's full run, or put a skipped
    # run on top of a green one, whenever anyone added a label.
    # `converted_to_draft` would stop the full run of an author who marks a
    # draft ready and turns it back to run the full set on it.
    assert workflow["on"] == {
        "pull_request": {
            "branches": ["main"],
            "types": ["opened", "synchronize", "reopened", "ready_for_review"],
        }
    }


@BOTH
def test_a_new_run_cancels_the_older_one_on_the_same_pull_request(workflow):
    # A run that skips every job still cancels. That is how a push to a draft
    # stops a full run, and how marking a draft ready stops its draft run.
    # github.ref is refs/pull/<number>/merge, for a fork as well.
    assert workflow["concurrency"] == {
        "group": "${{ github.workflow }}-${{ github.ref }}",
        "cancel-in-progress": True,
    }


def test_no_other_workflow_starts_tests_on_a_pull_request():
    # A pull_request trigger starts on drafts too, and a push trigger that isn't
    # limited to main starts on a pull request's branch. Decide what a new
    # workflow does on a draft before you add it here. docs.yaml builds
    # documentation when it changes, and the notice messages Slack; neither
    # runs tests. A workflow_call starts only through its caller.
    triggers = {path.name: load(path.name)["on"] for path in WORKFLOWS.glob("*.y*ml")}
    assert {file: set(on) for file, on in triggers.items()} == {
        "pr.yaml": {"pull_request"},
        "draft-checks.yaml": {"pull_request"},
        "docs.yaml": {"pull_request", "push", "workflow_dispatch"},
        "partner-api-impact-notice.yaml": {"pull_request_target"},
        "baseline-tests.yaml": {"workflow_call"},
        "contrib-tests.yaml": {"workflow_call"},
        "python-tests.yaml": {"workflow_call"},
        "push.yaml": {"push"},
        "publish-latest.yaml": {"schedule", "workflow_dispatch"},
        "rebuild-model-site.yml": {"release"},
        "weekly-uv-lock.yaml": {"schedule", "workflow_dispatch"},
    }
    for file, on in triggers.items():
        if "push" in on:
            assert on["push"]["branches"] == ["main"], file


def test_the_two_workflows_never_share_a_name():
    # The name keeps their concurrency groups apart, and the merge scripts
    # look for "Pull request".
    names = [load(path.name)["name"] for path in sorted(WORKFLOWS.glob("*.y*ml"))]
    assert FULL_SET["name"] == "Pull request"
    assert DRAFT_CHECKS["name"] == "Draft checks"
    assert len(set(names)) == len(names), names


def test_every_root_job_of_the_full_set_skips_a_draft():
    roots = {
        name: job for name, job in FULL_SET["jobs"].items() if not job.get("needs")
    }
    assert roots
    for name, job in roots.items():
        assert job.get("if") == READY, name


def test_no_other_job_of_the_full_set_has_a_condition_of_its_own():
    # GitHub skips a job when a job it needs was skipped, so guarded roots skip
    # the whole workflow, unless a job's own condition says otherwise: always()
    # or !cancelled() would run it on a draft, and the run could then end
    # "success". Any other condition could skip tests on a ready pull request,
    # and continue-on-error could hide their failure, with the same result.
    # Rest and SPM run after a failed job, and skip with the job that calls
    # their workflow.
    jobs = [item for part in (FULL_SET, *CALLED) for item in part["jobs"].items()]
    conditions = [(name, job["if"]) for name, job in jobs if "if" in job]
    assert [item for item in conditions if item[1] != READY] == [
        ("Rest", "${{ !cancelled() }}"),
        ("SPM", "${{ !cancelled() }}"),
    ]
    assert not [name for name, job in jobs if "continue-on-error" in job]


def test_draft_checks_are_the_two_short_jobs_and_skip_a_ready_pull_request():
    # Exact, so that a third job, a matrix or steps of a draft's own fail here.
    # Without `needs`, a missing changelog entry doesn't hide the test results.
    full = FULL_SET["jobs"]
    assert DRAFT_CHECKS["jobs"] == {
        "DraftValidation": {
            "name": "Draft validation (lock, guard tests, lint, changelog)",
            "if": DRAFT,
            "runs-on": "ubuntu-latest",
            "timeout-minutes": 20,
            "steps": full["ReleaseLock"]["steps"],
        },
        "DraftQuickFeedback": {
            "name": "Draft Quick Feedback (Selective Tests + Coverage)",
            "if": DRAFT,
            "runs-on": "ubuntu-latest",
            "timeout-minutes": 180,
            "steps": full["Quick-Feedback"]["steps"],
        },
    }


@pytest.mark.parametrize(
    "job, action, depth",
    [("ReleaseLock", "pr-validation", 2), ("Quick-Feedback", "selective-tests", 10)],
)
def test_the_short_jobs_take_their_steps_from_a_shared_action(job, action, depth):
    checkout, call = FULL_SET["jobs"][job]["steps"]
    assert checkout["uses"].startswith("actions/checkout@")
    # The changelog check reads the merge commit's first parent, and the
    # selective tests compare with the base branch.
    assert checkout["with"] == {"fetch-depth": depth}
    assert call["uses"] == f"./.github/actions/{action}"
    # Step conditions and hidden failures have their own test below.
    assert "if" not in call


# Every step condition in the full set, the workflows it calls and the shared
# actions. They keep going after a failed step, pick the matrix group a step
# belongs to, or follow what an earlier step found. Before you add one, check
# that it can't leave tests out of a ready pull request's run.
AFTER_FAILURE = "${{ !cancelled() }}"
WITH_CA = "${{ !cancelled() && steps.system-ca.outcome == 'success' }}"
WITH_LINT = "${{ !cancelled() && steps.lint-install.outcome == 'success' }}"
STEP_CONDITIONS = {
    "Build and retain final wheel": WITH_CA,
    "Validate bundle metadata contract": WITH_CA,
    "Python 3.11": WITH_CA,
    "Python 3.12": WITH_CA,
    "Python 3.13": WITH_CA,
    "Python 3.14": WITH_CA,
    "Run Contrib Python tests": "${{ matrix.group == 'other-shard-1' }}",
    "Run remaining Python tests": WITH_CA,
    "Run tests/variables YAML tests": (
        "${{ !cancelled() && steps.system-ca.outcome == 'success' && matrix.variables }}"
    ),
    "Upload Rest Python timing and memory reports": "always()",
    "Upload Rest variables timing and memory reports": (
        "${{ always() && matrix.variables }}"
    ),
    "Upload simulation timing and memory reports": "always()",
    "Upload SPM timing and memory reports": "always()",
    "Rehearse the release version refresh": AFTER_FAILURE,
    "Test guard without importing the country model": AFTER_FAILURE,
    "Install lint dependencies": AFTER_FAILURE,
    "Test system certificate trust guard": WITH_LINT,
    "Check formatting": WITH_LINT,
    "Check the rules registry": WITH_LINT,
    "Check formulas against core's shared rules": WITH_LINT,
    "Check the use of policyengine-core": WITH_LINT,
    "Check changed changelog fragments": AFTER_FAILURE,
    "Validate changelog.d tree": AFTER_FAILURE,
    "Generate coverage report": "always()",
    "Upload coverage to Codecov": (
        "${{ always() && steps.coverage.outputs.has_coverage == 'true' }}"
    ),
    # An older head may predate the release tooling; see the action.
    **dict.fromkeys(
        (
            "Check committed registry lock",
            "Predict release version with the release helper",
            "Refresh only the release version in the registry lock",
            "Install package",
            "Build package from unchanged policy source",
            "Record and verify release build",
            "Retain unpublished wheel and build receipt",
        ),
        "steps.tooling.outputs.present == 'true'",
    ),
}
# The usual ways to ignore a command's failure. Of the commands these match, only
# the coverage report's two may. The timings download falls back in its own way.
IGNORED_FAILURE = re.compile(r"\|\|\s*(true|:|exit 0|echo)|;\s*(true|:)\s*$|\bset \+")


def test_steps_keep_their_conditions_and_fail_their_job():
    actions = sorted((ROOT / ".github" / "actions").glob("*/action.y*ml"))
    # GitHub runs action.yml when both exist, and the guards read action.yaml.
    assert {path.name for path in actions} == {"action.yaml"}
    parts = [job for part in (FULL_SET, *CALLED) for job in part["jobs"].values()]
    # `defaults` could set a shell that ignores failures.
    assert not [part for part in (FULL_SET, *CALLED, *parts) if "defaults" in part]
    steps = [step for job in parts for step in job.get("steps", [])]
    for path in actions:
        steps += action_steps(path.parent.name)
    conditions = {(step.get("name"), step["if"]) for step in steps if "if" in step}
    assert conditions == set(STEP_CONDITIONS.items())
    # A failed step fails its job. bash stops at a script's first failure.
    assert not [step for step in steps if "continue-on-error" in step]
    assert {step.get("shell", "bash") for step in steps} == {"bash"}
    commands = [step.get("run", "") for step in steps]
    for job in parts:
        matrix = job.get("strategy", {}).get("matrix", {})
        if isinstance(matrix, dict):
            commands += [entry.get("cmd", "") for entry in matrix.get("include", [])]
    ignored = [
        line
        for command in commands
        for line in command.splitlines()
        if IGNORED_FAILURE.search(line)
    ]
    assert len(ignored) == 2, ignored
    assert any("TOTAL_FILES=$(grep -c" in line for line in ignored), ignored
    assert any("--no-sync coverage xml" in line for line in ignored), ignored
    # MAKEFLAGS=-n would make every suite print its commands and run none.
    files = [*WORKFLOWS.glob("*.y*ml"), *actions]
    assert not [path for path in files if "MAKEFLAGS" in path.read_text()]


@pytest.mark.parametrize(
    "report, status, message",
    [
        ("No data to report.", 1, "No coverage to report."),
        ("TOTAL 90 0 100%", 0, "All files have 100% coverage!"),
        ("policyengine_us/a.py 9 1 89%\nTOTAL 9 1 89%", 0, "1 file(s) have less"),
    ],
    ids=("no-test-ran", "all-covered", "one-file-short"),
)
def test_the_coverage_step_reports_what_it_found(tmp_path, report, status, message):
    # "All files have 100% coverage!" also used to follow a report that failed.
    (step,) = [
        step for step in action_steps("selective-tests") if step.get("id") == "coverage"
    ]
    uv = tmp_path / "uv"
    uv.write_text(f"#!/bin/bash\ncat <<'END'\n{report}\nEND\nexit {status}\n")
    uv.chmod(0o755)
    result = subprocess.run(
        ["bash", "-eo", "pipefail", "-c", step["run"]],
        cwd=tmp_path,
        env={
            "PATH": f"{tmp_path}{os.pathsep}{os.environ['PATH']}",
            "GITHUB_OUTPUT": str(tmp_path / "output"),
        },
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    said = [
        phrase
        for phrase in (
            "No coverage to report.",
            "All files have 100% coverage!",
            "file(s) have less",
        )
        if phrase in result.stdout
    ]
    assert len(said) == 1 and message in result.stdout, result.stdout


def test_step_conditions_name_a_step_and_a_group_that_exist():
    # When either name is wrong, GitHub skips the step and the job still passes.
    jobs = [job for part in (FULL_SET, *CALLED) for job in part["jobs"].values()]
    scopes = [(job.get("steps", []), job) for job in jobs]
    scopes += [
        (action_steps(path.parent.name), {})
        for path in (ROOT / ".github" / "actions").glob("*/action.yaml")
    ]
    for steps, job in scopes:
        matrix = job.get("strategy", {}).get("matrix", {})
        entries = matrix.get("include", []) if isinstance(matrix, dict) else []
        groups = {entry["group"] for entry in entries}
        earlier = set()
        for step in steps:
            condition = step.get("if", "")
            assert set(re.findall(r"steps\.([\w-]+)", condition)) <= earlier, step
            named = re.findall(r"matrix\.group == '([^']+)'", condition)
            assert set(named) <= groups, step
            earlier.add(step.get("id"))


def test_the_full_set_keeps_its_check_names_and_drafts_use_their_own():
    names = {
        job["name"] for part in (FULL_SET, *CALLED) for job in part["jobs"].values()
    }
    # A called workflow's job shows as "Baseline tests / Full Suite - ...".
    assert names == {
        "PR validation (lock, guard tests, lint, changelog)",
        "Package and compatibility",
        "Quick Feedback (Selective Tests + Coverage)",
        "Baseline tests",
        "Full Suite - Baseline (${{ matrix.group }})",
        "Household API Partners",
        "Contrib tests",
        "Full Suite - Contrib (${{ matrix.group }})",
        "Python tests",
        "Plan Rest Python shards",
        "Full Suite - Rest (Python shard ${{ matrix.shard }})",
        "Check Rest Python shards",
        "Full Suite - Microsimulation",
        "Full Suite - SPM",
    }
    # A reader of check names must not take a draft's result for a full one.
    assert not names & {job["name"] for job in DRAFT_CHECKS["jobs"].values()}


def test_a_fork_needs_only_a_read_only_token():
    # GitHub gives a fork's pull request a read-only token and no secrets. The
    # same token everywhere shows a job that needs more on its author's own
    # pull request. The plan of the Rest shards reads earlier runs' reports.
    assert FULL_SET["permissions"] == {"actions": "read", "contents": "read"}
    assert DRAFT_CHECKS["permissions"] == {"contents": "read"}
    for workflow in (FULL_SET, DRAFT_CHECKS, *CALLED):
        for part in (workflow, *workflow["jobs"].values()):
            assert set(part.get("permissions", {}).values()) <= {"read"}, part
        secrets = re.findall(r"\bsecrets\b[^\s}]*", yaml.safe_dump(workflow))
        assert set(secrets) <= {"secrets.CODECOV_TOKEN"}, workflow["name"]
    # The one secret is optional: without it the upload may fail, not the job.
    (upload,) = [
        step for step in action_steps("selective-tests") if "codecov-token" in str(step)
    ]
    assert upload["with"]["token"] == "${{ inputs.codecov-token }}"
    assert upload["with"]["fail_ci_if_error"] is False


def test_shared_actions_and_called_workflows_ignore_the_draft_state():
    # They do the same work whichever workflow runs them.
    shared = [
        *(ROOT / ".github" / "actions").rglob("*.y*ml"),
        *(ROOT / job["uses"] for job in FULL_SET["jobs"].values() if "uses" in job),
    ]
    assert not [
        path.name
        for path in shared
        if re.search(r"\bdraft\b|github\.workflow\b", path.read_text(), re.I)
    ]
