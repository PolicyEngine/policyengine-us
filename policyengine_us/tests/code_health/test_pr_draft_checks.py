"""A draft runs two short jobs, and a ready pull request runs the full set.

Main has no required checks. The merge scripts accept a pull request only when
the latest "Pull request" run at its head commit succeeded, so that workflow's
run on a draft must end "skipped". Drafts ran nothing from #9993 and everything
from #11160. "Draft checks" gives their authors early feedback on two runners.
"""

import re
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
    # A pull_request trigger starts on drafts too. Decide what a new workflow
    # does on a draft before you add it here. docs.yaml builds documentation
    # when it changes, and the notice messages Slack; neither runs tests.
    assert {
        path.name
        for path in WORKFLOWS.glob("*.y*ml")
        if "pull_request" in str(load(path.name)["on"])
    } == {
        "pr.yaml",
        "draft-checks.yaml",
        "docs.yaml",
        "partner-api-impact-notice.yaml",
    }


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
    # A failed step fails the job, in the action as it did in the workflow.
    assert "if" not in call
    for step in (call, *action_steps(action)):
        assert not step.get("continue-on-error"), step["name"]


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
        path.name for path in shared if "pull_request.draft" in path.read_text()
    ]
