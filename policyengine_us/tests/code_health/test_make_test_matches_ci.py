"""`make test` runs what CI runs, and only in bounded subprocesses.

CI splits the suites into batched subprocesses so none outgrows a 16 GB
runner. `make test` used to run the whole policy tree in one
`policyengine-core test` process instead, and a 1,500-file baseline run of
that shape reached 118 GB on a 128 GB Mac (2026-10-02). These checks keep the
local full run equal to CI's suites and free of single-process tree runs.
"""

import os
import re
import shlex
import shutil
import subprocess
from functools import lru_cache
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[3]
# The full set. A draft runs draft-checks.yaml, which has none of the suites.
WORKFLOW = REPO_ROOT / ".github" / "workflows" / "pr.yaml"
DRAFT_WORKFLOW = WORKFLOW.with_name("draft-checks.yaml")
SHARD = re.compile(r"\s+--shard\s+(\d+)/(\d+)")
MAKE_TARGET = re.compile(r"\bmake\s+([\w-]+)")
PAIR = re.compile(r"\S*make --no-print-directory -k( [\w-]+)+")
# A Make or pytest above this test must not change what the commands print.
PARENT_VARIABLES = {
    "MAKEFLAGS",
    "MFLAGS",
    "MAKELEVEL",
    "MAKEOVERRIDES",
    "PYTEST_ADDOPTS",
}
# CI's planned Rest Python shards run this target's groups; the planner reads
# them from its dry run (code_health/test_rest_python_groups.py).
PLANNED_TARGETS = {"rest_python_shards.py run": "test-other-python-rest"}

pytestmark = pytest.mark.skipif(
    shutil.which("make") is None or not WORKFLOW.exists(),
    reason="needs make and the repository's CI workflow",
)


@lru_cache(maxsize=None)
def make_lines(target: str) -> tuple:
    """The shell commands ``make <target>`` would run, in order.

    Comments are dropped, and so is a line that only calls Make again for a pair
    of targets: their own commands follow it.
    """
    output = subprocess.run(
        ["make", "-n", target],
        cwd=REPO_ROOT,
        env={k: v for k, v in os.environ.items() if k not in PARENT_VARIABLES},
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return tuple(
        line.strip()
        for line in output.splitlines()
        if line.strip()
        and not line.strip().startswith("#")
        and not PAIR.fullmatch(line.strip())
    )


def make_commands(target: str) -> frozenset:
    return frozenset(make_lines(target))


def workflow_jobs(path):
    """Include suites in local reusable workflows as well as direct jobs."""
    for job in yaml.safe_load(path.read_text())["jobs"].values():
        if "uses" in job:
            assert job["uses"].startswith("./.github/workflows/"), job["uses"]
            yield from workflow_jobs(REPO_ROOT / job["uses"])
        else:
            yield job


def job_steps(job):
    """A job's own steps and those of the local composite actions it uses."""
    for step in job.get("steps") or []:
        yield step
        if (step.get("uses") or "").startswith("./.github/actions/"):
            action = REPO_ROOT / step["uses"] / "action.yaml"
            yield from job_steps(yaml.safe_load(action.read_text())["runs"])


def ci_suites(workflow=WORKFLOW):
    """Every Make target the workflow runs, and its matrices' batch commands."""
    targets, commands = set(), set()
    for job in workflow_jobs(workflow):
        matrix = (job.get("strategy") or {}).get("matrix") or {}
        # A planned matrix is an expression; its steps name the target.
        entries = [] if isinstance(matrix, str) else matrix.get("include") or []
        for entry in entries:
            if "target" in entry:
                targets.add(entry["target"])
            if "cmd" in entry:
                cmd = entry["cmd"]
                targets.update(MAKE_TARGET.findall(cmd))
                if "test_batched.py" in cmd:
                    commands.add(cmd.strip())
        for step in job_steps(job):
            for target in MAKE_TARGET.findall(step.get("run") or ""):
                if not target.startswith("$"):
                    targets.add(target)
            for command, target in PLANNED_TARGETS.items():
                if command in (step.get("run") or ""):
                    targets.add(target)
    return {t for t in targets if t.startswith("test")}, commands


def test_make_test_runs_every_ci_suite():
    local = make_commands("test")
    targets, commands = ci_suites()
    assert targets, "found no Make targets in the CI workflow"
    missing = {
        target: sorted(make_commands(target) - local)
        for target in sorted(targets)
        if make_commands(target) - local
    }
    # A sharded CI command runs one shard; locally the unsharded command
    # runs every shard of the same batches.
    missing.update(
        {cmd: [] for cmd in sorted(commands) if SHARD.sub("", cmd) not in local}
    )
    assert not missing, f"make test skips CI suites: {missing}"


def test_ci_runs_every_suite_of_make_test():
    # A suite dropped from the full set would leave a green run without it.
    targets, commands = ci_suites()
    ci = {SHARD.sub("", command) for command in commands}
    ci = ci.union(*(make_commands(target) for target in targets))
    missing = sorted(make_commands("test") - ci)
    assert not missing, f"CI skips suites of make test: {missing}"
    # ci_suites reads the matrices, so check that a step runs each entry.
    for file, command in (
        ("baseline-tests.yaml", "uv run --no-sync ${{ matrix.cmd }}"),
        ("contrib-tests.yaml", "uv run --no-sync make ${{ matrix.target }}"),
    ):
        (job,) = workflow_jobs(WORKFLOW.with_name(file))
        assert command in [step.get("run") for step in job["steps"]], file


@pytest.mark.parametrize("failing", (None, "first", "last"))
@pytest.mark.parametrize(
    "target",
    (
        "test-yaml-no-structural-other-rest",
        "test-yaml-structural-pair-1",
        "test-yaml-structural-pair-2",
        "test-yaml-structural-pair-3",
        "test-yaml-structural-pair-4",
        "test-spm-and-dataset",
    ),
)
def test_both_suites_of_a_pair_run_and_either_failure_counts(tmp_path, target, failing):
    lines = make_lines(target)
    if target == "test-yaml-no-structural-other-rest":
        second = make_lines(f"{target}-b")
        assert lines == make_lines(f"{target}-a") + second
        if failing == "first":
            # Make skips the rest of a failed recipe. -k still runs all of rest-b.
            lines = lines[:1] + second
    commands = [shlex.split(line) for line in lines]
    assert len(commands) >= 2 and commands[0] != commands[-1]
    calls = tmp_path / "calls.txt"
    calls.touch()
    # Stand-ins that note their arguments and fail for one command.
    for program in ("python", "pytest"):
        stub = tmp_path / program
        stub.write_text(
            '#!/bin/sh\necho "$*" >> "$STUB_CALLS"\n[ "$*" != "$STUB_FAILS" ]\n'
        )
        stub.chmod(0o755)
    env = {k: v for k, v in os.environ.items() if k not in PARENT_VARIABLES}
    env["PATH"] = f"{tmp_path}{os.pathsep}{env['PATH']}"
    env["STUB_CALLS"] = str(calls)
    index = {None: None, "first": 0, "last": -1}[failing]
    env["STUB_FAILS"] = "" if index is None else " ".join(commands[index][1:])
    result = subprocess.run(["make", target], cwd=REPO_ROOT, env=env)
    ran = calls.read_text().splitlines()
    assert ran == [" ".join(command[1:]) for command in commands]
    assert (result.returncode != 0) == (failing is not None)


@pytest.mark.parametrize("name", ("pr.yaml", "push.yaml"))
def test_ci_runs_every_shard_of_a_suite_once(name):
    # The two tests above drop the shard numbers of the matrices' commands and
    # compare the Make targets with each other, so they can't see a shard that
    # runs twice in place of another.
    shards = {}
    for job in workflow_jobs(WORKFLOW.with_name(name)):
        matrix = (job.get("strategy") or {}).get("matrix") or {}
        entries = [] if isinstance(matrix, str) else matrix.get("include") or []
        for entry in entries:
            commands = [entry["cmd"]] if "cmd" in entry else []
            if "target" in entry:
                commands.extend(make_lines(entry["target"]))
            for command in commands:
                for shard, count in SHARD.findall(command):
                    shards.setdefault(SHARD.sub("", command), []).append(
                        (int(shard), int(count))
                    )
    for folder in ("policy/baseline", "policy/contrib/states"):
        assert any(folder in command for command in shards), f"no shards of {folder}"
    for command, found in shards.items():
        count = found[0][1]
        assert sorted(found) == [(n, count) for n in range(1, count + 1)], command


def test_a_draft_runs_none_of_the_suites():
    # They start when the pull request is marked ready. Whatever starts it
    # (Make, the batch runner or pytest), the only tests a draft runs under
    # policyengine_us/tests are those run_selective_tests.py picks.
    assert ci_suites(DRAFT_WORKFLOW) == (set(), set())
    commands = [
        line.strip()
        for job in workflow_jobs(DRAFT_WORKFLOW)
        for step in job_steps(job)
        for line in (step.get("run") or "").splitlines()
        if re.search(r"\bmake\b|pytest|policyengine-core test|policyengine_us", line)
    ]
    assert commands == [
        "uv run --no-sync python policyengine_us/tests/run_selective_tests.py "
        "--base-branch ${{ github.base_ref }} --coverage"
    ]


def test_make_test_never_runs_a_whole_tree_in_one_process():
    single_process = [
        command
        for command in make_commands("test")
        if re.search(
            r"policyengine(-core|_core\.scripts\.policyengine_command) test", command
        )
    ]
    assert not single_process, (
        "run YAML suites through policyengine_us/tests/test_batched.py, "
        f"not one policyengine-core process: {single_process}"
    )


def test_contrib_ssa_yaml_has_a_dedicated_single_file_serial_route():
    """Local/CI equality alone missed SSA when both routes excluded its YAML.

    Its large reform combinations need separate files and an effective
    one-worker limit even when CI exports POLICYENGINE_BATCH_WORKERS=2.
    The route runs in shard 3, not shard 1, which also runs the contrib Python
    tests: with 12 files SSA took 27 minutes there, and shard 1 hit CI's
    60-minute timeout (release run 41123038987).
    """
    root = "policyengine_us/tests/policy/contrib"
    ssa = f"{root}/ssa"
    shared, shard = "test-yaml-structural-other", "test-yaml-structural-other-shard-3"
    assert any((REPO_ROOT / ssa).rglob("*.yaml")), "SSA YAML coverage is absent"
    batcher = "policyengine_us/tests/test_batched.py"

    def batch_commands(target):
        return [
            shlex.split(command)
            for command in make_commands(target)
            if batcher in command
        ]

    assert not [
        arguments for arguments in batch_commands(shared) if ssa in arguments
    ], "SSA must not share shard 1 with the contrib Python tests"
    dedicated = [arguments for arguments in batch_commands(shard) if ssa in arguments]
    assert len(dedicated) == 1, "SSA must have one dedicated YAML invocation"
    (arguments,) = dedicated
    assert arguments[arguments.index("--mode") + 1] == "per-file"
    assert arguments[arguments.index("--workers") + 1] == "1"
    assert "POLICYENGINE_BATCH_WORKERS=1" in arguments

    generic = [arguments for arguments in batch_commands(shared) if root in arguments]
    assert len(generic) == 1
    (arguments,) = generic
    excluded = arguments[arguments.index("--exclude") + 1].split(",")
    assert "ssa" in excluded, "SSA YAML must not also enter a shared subdir batch"
    assert shard in ci_suites()[0], "CI must run SSA's route"
    assert make_commands(shard) <= make_commands("test"), (
        "The full suite must retain SSA's route"
    )


@pytest.mark.parametrize("workflow_name", ("python-tests.yaml", "push.yaml"))
def test_microsimulation_fetches_the_pinned_social_security_reference(workflow_name):
    """A shallow CI checkout otherwise skips every legacy differential case."""
    source = (
        REPO_ROOT
        / "policyengine_us/tests/microsimulation/test_social_security_current_law.py"
    ).read_text()
    reference = re.search(
        r"^REVIEWED_MAIN_SHA = [\"']([0-9a-f]{40})[\"']$", source, re.MULTILINE
    )
    assert reference, "the differential must declare its reviewed main commit"
    expected_fetch = [
        "git",
        "fetch",
        "--no-tags",
        "--depth=1",
        "origin",
        reference.group(1),
    ]
    workflow = yaml.safe_load(
        (REPO_ROOT / ".github/workflows" / workflow_name).read_text()
    )
    steps = workflow["jobs"]["Microsimulation"]["steps"]
    fetch_steps = [
        index
        for index, step in enumerate(steps)
        for line in (step.get("run") or "").splitlines()
        if shlex.split(line) == expected_fetch
    ]
    test_steps = [
        index
        for index, step in enumerate(steps)
        if "test-microsimulation-compatibility"
        in MAKE_TARGET.findall(step.get("run") or "")
    ]
    assert len(fetch_steps) == 1, "fetch the exact pre-feature reference once"
    assert len(test_steps) == 1, "the microsimulation suite must run once"
    assert fetch_steps[0] < test_steps[0], "fetch the reference before the suite runs"
