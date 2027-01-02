"""Consolidating short checks must preserve coverage and failure isolation."""

import importlib.util
import math
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]
SPEC = importlib.util.spec_from_file_location(
    "rest_python_shards", ROOT / "policyengine_us/tests/rest_python_shards.py"
)
shards = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(shards)
JOBS = yaml.safe_load((ROOT / ".github/workflows/pr.yaml").read_text())["jobs"]
GROUP_WORKFLOWS = {
    name: yaml.safe_load((ROOT / job["uses"]).read_text())
    for name, job in JOBS.items()
    if "uses" in job
}
PYTHON_JOBS = GROUP_WORKFLOWS["PythonTests"]["jobs"]
PUSH_JOBS = yaml.safe_load((ROOT / ".github/workflows/push.yaml").read_text())["jobs"]
DRAFT_JOBS = yaml.safe_load((ROOT / ".github/workflows/draft-checks.yaml").read_text())[
    "jobs"
]
KEEP_RUNNING = "${{ !cancelled() }}"
KEEP_RUNNING_WITH_SYSTEM_CA = (
    "${{ !cancelled() && steps.system-ca.outcome == 'success' }}"
)
PLANNED_MATRIX = "${{ fromJSON(needs.RestPlan.outputs.matrix) }}"
# The whole condition of a release job, to the character: another space in the
# message would skip the job on every release. It names no status function, so GitHub
# starts the job only after everything it needs succeeded.
RELEASE_ONLY = (
    "(github.repository == 'PolicyEngine/policyengine-us')\n"
    "&& (github.event.head_commit.message == 'Update PolicyEngine US')\n"
)


def action(name):
    return yaml.safe_load((ROOT / f".github/actions/{name}/action.yaml").read_text())[
        "runs"
    ]["steps"]


def calls(job, name):
    return [
        step
        for step in JOBS[job]["steps"]
        if step.get("uses") == f"./.github/actions/{name}"
    ]


def planned(job):
    return job.get("strategy", {}).get("matrix") == PLANNED_MATRIX


def runners(job):
    """A job's runners; a planned matrix counts its largest possible plan."""
    if planned(job):
        return shards.MAX_SHARDS
    matrix = job.get("strategy", {}).get("matrix", {})
    if "include" in matrix:
        return len(matrix["include"])
    return math.prod(len(values) for values in matrix.values())


def test_pr_runner_budget_keeps_the_heavy_suites_separate():
    counts = {}
    runner_jobs = {name: job for name, job in JOBS.items() if "uses" not in job}
    for workflow in GROUP_WORKFLOWS.values():
        for name, job in workflow["jobs"].items():
            assert name not in runner_jobs
            runner_jobs[name] = job
    assert {name for name, job in runner_jobs.items() if planned(job)} == {"RestPython"}
    for name, job in runner_jobs.items():
        if not planned(job):
            counts[name] = runners(job)
    # Six Contrib runners cover the same routes. The population probe
    # shares SPM's runner, with a separate pytest process.
    assert sum(counts.values()) == 25
    assert {
        name: counts[name]
        for name in (
            "Baseline",
            "Contrib",
            "RestPlan",
            "Rest",
            "Microsimulation",
            "SPM",
        )
    } == {
        "Baseline": 11,
        "Contrib": 6,
        "RestPlan": 1,
        "Rest": 1,
        "Microsimulation": 1,
        "SPM": 1,
    }
    assert (shards.MIN_SHARDS, shards.MAX_SHARDS) == (4, 14)


def test_baseline_runs_five_state_shards_and_one_rest_pair():
    for job in (GROUP_WORKFLOWS["Baseline"]["jobs"]["Baseline"], PUSH_JOBS["Baseline"]):
        entries = job["strategy"]["matrix"]["include"]
        commands = {entry["group"]: entry["cmd"] for entry in entries}
        assert len(commands) == len(entries) == 11
        assert commands["rest"] == "make test-yaml-no-structural-other-rest"
        assert "rest-a" not in commands and "rest-b" not in commands
        for i in range(1, 6):
            assert commands[f"states-shard-{i}"] == (
                "python policyengine_us/tests/test_batched.py "
                "policyengine_us/tests/policy/baseline/gov/states "
                f"--mode per-subdir --workers 1 --shard {i}/5"
            )


def test_a_draft_holds_two_runners():
    # Drafts were 31 of 42 pull request runs on 23 December 2026, when a full
    # run took about 40 jobs and 950 machine-minutes and the organization was
    # at its limit of 500 jobs at once. No called workflow, whose jobs would
    # not count here.
    assert not [name for name, job in DRAFT_JOBS.items() if "uses" in job]
    assert sum(runners(job) for job in DRAFT_JOBS.values()) == 2


def needs(job):
    value = job.get("needs", [])
    return [value] if isinstance(value, str) else value


def concurrent(job):
    return min(job.get("strategy", {}).get("max-parallel", math.inf), runners(job))


def test_uncapped_matrices_keep_a_pr_at_36_runners_at_once():
    # Both YAML matrices start after validation. RestPlan gives way
    # to the shards, which in turn give way to their single collector.
    for name in ("Baseline", "Contrib"):
        for job in (GROUP_WORKFLOWS[name]["jobs"][name], PUSH_JOBS[name]):
            assert "max-parallel" not in job["strategy"]
    first_wave = {}
    for name, job in JOBS.items():
        if needs(job) != ["ReleaseLock"]:
            continue
        if "uses" not in job:
            first_wave[name] = concurrent(job)
            continue
        for inner_name, inner in GROUP_WORKFLOWS[name]["jobs"].items():
            if not needs(inner):
                first_wave[inner_name] = concurrent(inner)
    assert not {"Rest", "RestPython"} & set(first_wave)
    assert sum(first_wave.values()) == 23
    assert needs(PYTHON_JOBS["SPM"]) == []
    python = concurrent(PYTHON_JOBS["RestPython"])
    assert python == shards.MAX_SHARDS
    assert sum(first_wave.values()) - first_wave["RestPlan"] + python == 36
    single = {
        name: n
        for name, n in first_wave.items()
        if name not in ("Baseline", "Contrib", "RestPlan")
    }
    baseline = concurrent(GROUP_WORKFLOWS["Baseline"]["jobs"]["Baseline"])
    contrib = concurrent(GROUP_WORKFLOWS["Contrib"]["jobs"]["Contrib"])
    assert baseline + contrib + python + sum(single.values()) == 36


def test_contrib_starts_beside_baseline():
    # On releases it used to wait for Baseline and then ran for 40 to 50 minutes
    # more. Publish needs both, so neither can fail unnoticed.
    for jobs in (JOBS, PUSH_JOBS):
        assert needs(jobs["Contrib"]) == needs(jobs["Baseline"]) == ["ReleaseLock"]
    assert "if" not in JOBS["Contrib"]
    for name in ("Baseline", "Contrib"):
        assert PUSH_JOBS[name]["if"] == RELEASE_ONLY


def test_publish_waits_for_every_release_suite():
    assert set(needs(PUSH_JOBS["Publish"])) == {
        "ReleaseLock",
        "ReleaseLockTests",
        "Lint",
        "SystemCA",
        "Baseline",
        "HouseholdAPIPartners",
        "Contrib",
        "RestPlan",
        "RestPython",
        "Rest",
        "Microsimulation",
        "SPM",
    }
    assert PUSH_JOBS["Publish"]["if"] == RELEASE_ONLY
    for name in [*needs(PUSH_JOBS["Publish"]), "Publish"]:
        job = PUSH_JOBS[name]
        assert not [
            part for part in (job, *job["steps"]) if "continue-on-error" in part
        ]
        # Only the collector runs after a failure, to report it.
        if name not in ("ReleaseLockTests", "Rest"):
            assert job["if"] == RELEASE_ONLY, name


def test_formatting_and_the_certificate_guard_fail_releases_separately():
    # Each job shows its own name and ends with the one check it is named for,
    # on the release commit, beside the other, with pull requests' uv and command.
    pr = {step["name"]: step for step in action("pr-validation")}
    for job, shown, check, command in (
        ("Lint", "Lint", "Check formatting", "ruff format --check ."),
        (
            "SystemCA",
            "System certificate guard",
            "Test system certificate trust guard",
            "python -m unittest discover -s .github/tests -p test_system_ca.py -v",
        ),
    ):
        assert PUSH_JOBS[job].get("name", job) == shown
        assert needs(PUSH_JOBS[job]) == ["ReleaseLock"]
        checkout, uv, install, last = PUSH_JOBS[job]["steps"]
        assert checkout == {"uses": "actions/checkout@v6"}
        assert set(uv) == {"name", "uses", "with"}
        assert uv == pr["Install uv"]
        assert install == {
            "name": "Install dependencies",
            "run": "uv sync --locked --extra dev",
        }
        assert last == {"name": check, "run": f"uv run --no-sync {command}"}
        assert pr[check]["run"] == last["run"]


def test_yaml_suites_run_two_memory_aware_workers_per_runner():
    for name in ("Baseline", "Contrib"):
        for job in (GROUP_WORKFLOWS[name]["jobs"][name], PUSH_JOBS[name]):
            assert job["env"]["POLICYENGINE_BATCH_WORKERS"] == 2


def test_release_ci_runs_the_same_baseline_and_contrib_matrices():
    for name in ("Baseline", "Contrib"):
        pr_job = GROUP_WORKFLOWS[name]["jobs"][name]
        assert PUSH_JOBS[name]["strategy"] == pr_job["strategy"]
        assert PUSH_JOBS[name]["steps"] == pr_job["steps"]
        assert PUSH_JOBS[name]["env"] == pr_job["env"]


def test_no_test_job_keeps_running_after_cancellation():
    # A job-level always() also holds after a manual or cancel-in-progress
    # cancellation, so the job keeps running or even starts after it. A job
    # that waits for another uses !cancelled() to run after its failure.
    workflows = {"pr.yaml": JOBS, "push.yaml": PUSH_JOBS} | {
        Path(job["uses"]).name: GROUP_WORKFLOWS[name]["jobs"]
        for name, job in JOBS.items()
        if "uses" in job
    }
    for file, jobs in workflows.items():
        for name, job in jobs.items():
            assert "always()" not in str(job.get("if", "")), (file, name)


def test_suite_groups_have_no_extra_runners_or_triggers():
    groups = {
        "Baseline": ("Baseline tests", "baseline-tests.yaml"),
        "Contrib": ("Contrib tests", "contrib-tests.yaml"),
        "PythonTests": ("Python tests", "python-tests.yaml"),
    }
    assert set(GROUP_WORKFLOWS) == set(groups)
    for name, (label, file) in groups.items():
        assert JOBS[name] == {
            "name": label,
            "needs": "ReleaseLock",
            "uses": f"./.github/workflows/{file}",
        }
        # PyYAML parses the bare `on` key as True. No push/PR trigger here:
        # the PR workflow, whose draft condition skips the call, must be the
        # only route to these runners.
        assert GROUP_WORKFLOWS[name][True] == {"workflow_call": None}
    assert set(PYTHON_JOBS) == {
        "RestPlan",
        "RestPython",
        "Rest",
        "Microsimulation",
        "SPM",
    }
    assert {name: job["timeout-minutes"] for name, job in PYTHON_JOBS.items()} == {
        "RestPlan": 10,
        "RestPython": 90,
        "Rest": 5,
        "Microsimulation": 90,
        "SPM": 90,
    }
    expected_needs = {
        "RestPlan": [],
        "RestPython": ["RestPlan"],
        "Rest": ["RestPlan", "RestPython"],
        "Microsimulation": [],
        "SPM": [],
    }
    for name, job in PYTHON_JOBS.items():
        assert job["runs-on"] == "ubuntu-latest"
        assert job.get("needs", []) == expected_needs[name]
        assert bool(job.get("strategy")) == (name == "RestPython")
        assert not job.get("continue-on-error")
    # Only the planned shards form a matrix. The summary runner checks the
    # plan's and every shard's result; there is no variables-only runner.
    # !cancelled(), not always(): always() kept it running after cancellation.
    assert PYTHON_JOBS["Rest"]["if"] == KEEP_RUNNING
    assert PYTHON_JOBS["Rest"]["name"] == "Check Rest Python shards"


def test_sequential_variants_preserve_failures_and_allow_later_results():
    for job, name, key, expected in (
        (
            "PackageCompatibility",
            "python-compat",
            "python-version",
            ["3.11", "3.12", "3.13", "3.14"],
        ),
        ("PackageCompatibility", "candidate-wheel", "kind", ["rc1", "final"]),
    ):
        variants = calls(job, name)
        assert [step["with"][key] for step in variants] == expected
        assert all(step["if"] == KEEP_RUNNING_WITH_SYSTEM_CA for step in variants[1:])
        # A failure must remain a job failure even if a later variant passes.
        assert not JOBS[job].get("continue-on-error")
        assert all(
            not step.get("continue-on-error")
            for step in JOBS[job]["steps"] + action(name)
        )
    # A wheel failure must not suppress metadata or any Python version once
    # system trust setup succeeds. A failed trust check must stop every variant.
    checks = [
        step
        for step in JOBS["PackageCompatibility"]["steps"]
        if step.get("uses", "").startswith("./.github/actions/")
        and step["uses"] != "./.github/actions/setup-system-ca"
    ]
    assert len(checks) == 7
    # The first wheel keeps the implicit success() gate after trust setup.
    assert "if" not in checks[0]
    assert all(step["if"] == KEEP_RUNNING_WITH_SYSTEM_CA for step in checks[1:])


def test_package_variants_verify_system_trust_before_setting_up_environments():
    steps = JOBS["PackageCompatibility"]["steps"]
    (setup,) = calls("PackageCompatibility", "setup-system-ca")
    assert setup["id"] == "system-ca"
    assert "if" not in setup
    assert not setup.get("continue-on-error")
    assert steps[0]["uses"].startswith("actions/checkout@")
    assert steps[1] == setup


def test_variants_use_distinct_clean_checkouts_for_locks_environments_and_outputs():
    for job, name, key in (
        ("PackageCompatibility", "python-compat", "python-version"),
        ("PackageCompatibility", "candidate-wheel", "kind"),
    ):
        steps = action(name)
        checkout = steps[0]
        assert checkout["uses"].startswith("actions/checkout@")
        assert checkout.get("with", {}).get("clean", True)
        template = checkout["with"]["path"]
        directories = [
            template.replace("${{ inputs." + key + " }}", step["with"][key])
            for step in calls(job, name)
        ]
        assert len(set(directories)) == len(directories)
        assert all(path not in ("", ".") for path in directories)
        # uv's default .venv and modified lock/build outputs stay in each checkout.
        assert all(
            step.get("working-directory") == template for step in steps if "run" in step
        )
        if name == "candidate-wheel":
            assert (
                checkout["with"]["ref"] == "${{ github.event.pull_request.head.sha }}"
            )
            upload = next(
                step
                for step in steps
                if step.get("uses", "").startswith("actions/upload-artifact@")
            )
            assert "${{ inputs.kind }}" in upload["with"]["name"]
            assert all(
                path.startswith(template + "/")
                for path in upload["with"]["path"].splitlines()
            )


def test_bundle_contract_keeps_its_dependency_and_separate_environment():
    (call,) = calls("PackageCompatibility", "bundle-metadata")
    assert call["if"] == KEEP_RUNNING_WITH_SYSTEM_CA
    steps = action("bundle-metadata")
    assert steps[0]["with"] == {"path": "bundle-metadata"}
    assert steps[1]["with"]["python-version"] == "3.14"
    runs = [step for step in steps if "run" in step]
    assert all(step["working-directory"] == "bundle-metadata" for step in runs)
    assert [step["run"] for step in runs] == [
        "uv lock --upgrade-package policyengine-core",
        "uv sync --locked --extra dev",
        'uv pip install --python .venv/bin/python "policyengine-bundles @ '
        "git+https://github.com/PolicyEngine/policyengine-bundles@"
        '8ae9f56fefcf89f69b8a7e3bc49928509c6207be"',
        "uv run --no-sync python -m pytest policyengine_us/tests/test_build_metadata.py",
    ]
    assert all(not step.get("continue-on-error") for step in steps)


def test_every_python_version_keeps_import_and_dataset_semantics_checks():
    steps = action("python-compat")
    commands = [step["run"] for step in steps if "run" in step]
    assert "uv lock --upgrade-package policyengine-core" in commands
    assert any(
        'uv sync --locked --python "${{ inputs.python-version }}" --extra dev'
        == command
        for command in commands
    )
    assert any(
        "CountryTaxBenefitSystem, Simulation, Microsimulation" in command
        for command in commands
    )
    assert any(
        "python -m pytest policyengine_us/tests/microsimulation/data/ -q" in command
        for command in commands
    )


def test_validation_collects_independent_results_after_failure():
    # Drafts and the full set run these steps from one shared action.
    (call,) = calls("ReleaseLock", "pr-validation")
    assert "if" not in call and not call.get("continue-on-error")
    steps = action("pr-validation")
    runs = [step for step in steps if "run" in step]
    assert runs[0]["run"] == "python .github/release_lock.py --committed"
    for step in runs[1:]:
        assert "!cancelled()" in step["if"]
    assert all(not step.get("continue-on-error") for step in runs)
    assert any("--rehearse" in step["run"] for step in runs)
    assert any("unittest discover" in step["run"] for step in runs)
    assert any("ruff format --check" in step["run"] for step in runs)
    assert any("No valid changelog fragment found" in step["run"] for step in runs)
    assert any("git ls-files -- changelog.d" in step["run"] for step in runs)
