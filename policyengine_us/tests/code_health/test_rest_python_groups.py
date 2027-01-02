"""Each remaining Python test file runs in exactly one Rest group and shard.

The Rest CI job used to run every Python test outside contrib, microsimulation
and the SPM files in one pytest process. That process peaked at 15.7 GB RSS on
the 16 GB runner (CI run 37198184683), and later runs lost the runner partway
through the step. `make test-other-python-rest` now runs the same files as one
pytest process per group in REST_PYTHON_GROUPS, two for social-security-inputs
(its compatibility and PIA-ratio files). In CI, rest_python_shards.py
plans those groups' files over parallel shards from a recent run's times,
splitting a long group into chunks. A process runs files of one group only,
and Rest, which runs no tests, fails unless every shard succeeded.

Paths and --ignore flags can drop a file, or run it twice, while every test
still passes. So this guard expands the groups through `make -n`, asks pytest
which files each group collects, and checks that each file of the old single
command runs exactly once. A new test file lands in core or policy when it
sits under those folders and in remaining otherwise; the check fails if a
change to the groups leaves one out. Plans made with no, measured, skewed and
tiny times must then run each group's files once, in the group's order, and
the workflows must run and upload each shard of the plan. Running the target
and a shard with a stub pytest checks that every process runs and that any
failure fails them. The Rest check aggregates the plan and shards, and must
fail on failed, cancelled or skipped jobs.

pytest lists the files here through its own discovery (paths, --ignore,
python_files), but nothing is imported: rest_python_shards.py's list-files
mode swaps each test module for a placeholder. It also skips conftest.py
files, because importing policyengine_us/conftest.py imports the whole model.
test_conftest_files_cannot_change_which_files_are_collected keeps that safe.
"""

import ast
import importlib.util
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import zlib
from collections import defaultdict
from fnmatch import fnmatch
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
TESTS = REPO / "policyengine_us" / "tests"
PLANNER = TESTS / "rest_python_shards.py"
SPEC = importlib.util.spec_from_file_location("rest_python_shards", PLANNER)
shards = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(shards)
WORKFLOWS = [
    REPO / ".github" / "workflows" / name for name in ("python-tests.yaml", "push.yaml")
]
KEEP_RUNNING_WITH_SYSTEM_CA = (
    "${{ !cancelled() && steps.system-ca.outcome == 'success' }}"
)
RELEASE_ONLY = (
    "(github.repository == 'PolicyEngine/policyengine-us') "
    "&& (github.event.head_commit.message == 'Update PolicyEngine US')"
)
# CI runs this file in a Rest shard, and a local `make test` exports these.
# Passed on, they would add report options to the guard's reference commands,
# or carry a report directory into the stub run and overwrite real reports.
PARENT_MAKE_VARIABLES = ("MAKEFLAGS", "MFLAGS", "MAKELEVEL", "REST_REPORT_DIR")
REPORT_DIR = "reports"
PLANNER_COMMAND = "python policyengine_us/tests/rest_python_shards.py"


def dry_run(target, *overrides, prefixes=("pytest ", "/usr/bin/time ")):
    """The commands `make <target>` runs, each split into its arguments."""
    if shutil.which("make") is None:
        pytest.skip("make is not installed")
    env = {k: v for k, v in os.environ.items() if k not in PARENT_MAKE_VARIABLES}
    result = subprocess.run(
        ["make", "-n", "--no-print-directory", target, *overrides],
        cwd=REPO,
        env=env,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    return [
        shlex.split(line)
        for line in result.stdout.splitlines()
        if line.startswith(prefixes)
    ]


def collected_files(args, cwd=REPO):
    """The test files pytest collects for these arguments, relative to cwd.

    A command that collects nothing (pytest's exit 5) lists no files, which
    partition_problems reports by group.
    """
    return shards.collected_files(args, cwd)


def partition_problems(reference, groups):
    """How the groups' files fail to cover each reference file exactly once."""
    owners = defaultdict(list)
    for group, files in groups.items():
        for file in files:
            owners[file].append(group)
    problems = [
        f"{group} collects no files" for group, files in groups.items() if not files
    ]
    problems += [
        f"{file} is collected by no group"
        for file in sorted(set(reference) - set(owners))
    ]
    for file, file_groups in sorted(owners.items()):
        if len(file_groups) > 1:
            problems.append(f"{file} is collected by {', '.join(file_groups)}")
        if file not in reference:
            problems.append(
                f"{file} is collected by {', '.join(file_groups)} but was not "
                "in the old single process"
            )
    return problems


def workflow_jobs(workflow):
    return yaml.safe_load(workflow.read_text())["jobs"]


def single(steps, predicate):
    (step,) = [step for step in steps if predicate(step)]
    return step


def assert_system_ca_precedes(steps, runtime_step):
    """Continuations require a successful, unconditional CA setup first."""
    setup = single(
        steps, lambda step: step.get("uses") == "./.github/actions/setup-system-ca"
    )
    assert setup["id"] == "system-ca"
    assert "if" not in setup
    assert not setup.get("continue-on-error", False)
    assert steps.index(setup) == 1
    assert steps[0]["uses"].startswith("actions/checkout@")
    assert steps.index(setup) < steps.index(runtime_step)


def reported_groups(report_dir, *overrides):
    """Each group's pytest arguments and report files, in run order.

    The group name comes from the JUnit file, rest-python-<group>.xml.
    """
    groups = {}
    for argv in dry_run(
        "test-other-python-rest", f"REST_REPORT_DIR={report_dir}", *overrides
    ):
        assert argv[:3] == ["/usr/bin/time", "-v", "-o"], argv
        assert argv[4] == "pytest", argv
        junit = [arg for arg in argv[5:] if arg.startswith("--junitxml=")]
        assert len(junit) == 1, argv
        xml = junit[0].removeprefix("--junitxml=")
        match = re.fullmatch(rf"{re.escape(report_dir)}/rest-python-(.+)\.xml", xml)
        assert match, xml
        group = match.group(1)
        assert group not in groups, f"{group} runs twice"
        assert argv[3] == f"{report_dir}/rest-python-{group}-resources.txt", argv
        groups[group] = {
            "args": [arg for arg in argv[5:] if arg != junit[0]],
            "reports": [xml, argv[3]],
        }
    return groups


@pytest.fixture(scope="module")
def groups():
    return reported_groups(REPORT_DIR)


@pytest.fixture(scope="module")
def old_command():
    """The pytest arguments of the single process the groups replace.

    It was test-other-python, the Python tests outside contrib and
    microsimulation, with the SPM files left to their own step.
    """
    (other,) = dry_run("test-other-python")
    (spm,) = dry_run("test-other-python-spm")
    assert other[0] == spm[0] == "pytest", (other, spm)
    spm_files = [arg for arg in spm[1:] if not arg.startswith("-")]
    return other[1:] + [f"--ignore={file}" for file in spm_files]


@pytest.fixture(scope="module")
def reference(old_command):
    return collected_files(old_command)


@pytest.fixture(scope="module")
def group_files(groups):
    return {group: collected_files(spec["args"]) for group, spec in groups.items()}


def test_groups_collect_each_file_of_the_old_single_process_once(
    group_files, reference
):
    # The reference is a real collection: it holds this file.
    assert Path(__file__).relative_to(REPO).as_posix() in reference
    problems = partition_problems(reference, group_files)
    assert not problems, "\n".join(problems)


def test_planner_reads_the_groups_the_makefile_runs(groups):
    assert shards.make_groups() == {
        group: spec["args"] for group, spec in groups.items()
    }


def stable_seconds(file, low, high):
    """A per-file time in [low, high) that depends only on the file name."""
    return low + (zlib.crc32(file.encode()) % 1000) / 1000 * (high - low)


def timing_scenarios(group_files):
    files = [f for group in group_files.values() for f in group]
    copies = "policyengine_us/tests/core/test_behavioral_response_measurement_copies.py"
    measured = {f: stable_seconds(f, 0.5, 60) for f in files}
    skewed = dict(measured)
    skewed[files[0]] = 40 * 60
    if copies in skewed:
        skewed[copies] = 27 * 60
    return {
        "no reports": {},
        "measured": measured,
        "partly measured": {
            f: s for f, s in measured.items() if zlib.crc32(f.encode()) % 3
        },
        "one file past the target": skewed,
        "tiny": {f: 0.1 for f in files},
        "huge": {f: 600 for f in files},
    }


@pytest.mark.parametrize(
    "scenario",
    [
        "no reports",
        "measured",
        "partly measured",
        "one file past the target",
        "tiny",
        "huge",
    ],
)
def test_every_plan_runs_each_group_file_once_in_group_order(
    group_files, reference, scenario
):
    seconds = timing_scenarios(group_files)[scenario]
    plan = shards.make_plan(group_files, seconds)
    assert shards.MIN_SHARDS <= len(plan) <= shards.MAX_SHARDS
    assert [shard["shard"] for shard in plan] == list(range(1, len(plan) + 1))
    assert sum(shard["variables"] for shard in plan) == 1
    selected = {}
    names = []
    for shard in plan:
        assert shard["processes"], f"shard {shard['shard']} runs nothing"
        for process in shard["processes"]:
            names.append(process["name"])
            group = group_files[process["group"]]
            assert process["name"] == process["group"] or re.fullmatch(
                rf"{re.escape(process['group'])}-\d+", process["name"]
            )
            # One group per process, in the order its group's process ran.
            positions = [group.index(file) for file in process["files"]]
            assert positions == sorted(positions), process["name"]
            selected[f"shard {shard['shard']}/{process['name']}"] = process["files"]
    # Process names become report names, which must not collide.
    assert len(names) == len(set(names)), names
    problems = partition_problems(reference, selected)
    assert not problems, f"{scenario}:\n" + "\n".join(problems)


def test_a_long_group_splits_and_its_longest_file_runs_alone():
    groups = {
        "core": [f"core/test_{i:03d}.py" for i in range(115)],
        "remaining": [f"test_{i:03d}.py" for i in range(87)],
        "heavy": ["test_heavy.py"],
    }
    seconds = {f: 12 for f in groups["core"]} | {f: 15 for f in groups["remaining"]}
    seconds["core/test_050.py"] = 27 * 60
    seconds["test_heavy.py"] = 6 * 60
    plan = shards.make_plan(groups, seconds, overhead=60, variables=70)
    processes = {p["name"]: p for shard in plan for p in shard["processes"]}
    # 50 core minutes split at 25; the 27-minute file fills a chunk alone.
    assert sorted(processes) == ["core-1", "core-2", "heavy", "remaining"]
    assert ["core/test_050.py"] in [p["files"] for p in processes.values()]
    # Groups shorter than the target keep one process.
    assert processes["remaining"]["files"] == groups["remaining"]


def process_seconds(plan, groups, seconds, overhead=None):
    """Each planned process's estimate, as make_plan counts it."""
    overhead = shards.DEFAULT_PROCESS_SECONDS if overhead is None else overhead
    cost = shards.estimates(groups, seconds)
    return {
        p["name"]: overhead + sum(cost[f] for f in p["files"])
        for shard in plan
        for p in shard["processes"]
    }


def names_of(shard):
    return [process["name"] for process in shard["processes"]]


def within_bounds(contents, weights, target_minutes=shards.TARGET_MINUTES):
    """Whether each shard's processes run within MAKESPAN_TOLERANCE times the
    target, or times the shard's own longest process when that is longer."""
    target = target_minutes * 60
    return all(
        sum(weights[name] for name in names)
        <= shards.MAKESPAN_TOLERANCE * max([target, *map(weights.get, names)])
        for names in contents
    )


def counts_out_of_bounds(groups, seconds, plan, **options):
    """Whether every count from MIN_SHARDS to one below the plan's own fails
    within_bounds, each laid out as make_plan lays out that fixed count. A
    count may meet the bounds and the next one fail, so the plan uses the
    fewest shards only if every smaller count fails."""
    weights = process_seconds(plan, groups, seconds, options.get("overhead"))
    target_minutes = options.get("target_minutes", shards.TARGET_MINUTES)
    for count in range(shards.MIN_SHARDS, len(plan)):
        fixed = shards.make_plan(
            groups, seconds, **options, min_shards=count, max_shards=count
        )
        contents = [names_of(shard) for shard in fixed]
        if within_bounds(contents, weights, target_minutes):
            return False
    return True


def old_rule_plan(
    groups,
    seconds,
    overhead=None,
    variables=None,
    target_minutes=shards.TARGET_MINUTES,
    min_shards=shards.MIN_SHARDS,
    max_shards=shards.MAX_SHARDS,
):
    """The plan of the rule before December 2026, which bounded every shard by
    the longest process anywhere. It tries counts from min_shards up to the
    cap, as make_plan does, and keeps the first whose longest shard is within
    MAKESPAN_TOLERANCE times the target, or times the longest process when
    that is longer. Only the shard count differs between the rules;
    make_plan lays out a given count the same way under both."""
    # Every count plans the same processes; one shard lists them.
    one = shards.make_plan(
        groups,
        seconds,
        overhead,
        variables,
        target_minutes,
        min_shards=1,
        max_shards=1,
    )
    weights = process_seconds(one, groups, seconds, overhead)
    bound = shards.MAKESPAN_TOLERANCE * max(target_minutes * 60, max(weights.values()))
    upper = max(1, min(max_shards, len(weights)))
    count = min(min_shards, upper)
    while count < upper:
        _, loads = shards.longest_first(list(weights), count, weights.get)
        if max(loads) <= bound:
            break
        count = count + 1
    return shards.make_plan(
        groups,
        seconds,
        overhead,
        variables,
        target_minutes,
        min_shards=count,
        max_shards=count,
    )


def rest_shaped_groups():
    """Groups and times shaped like the October 2026 Rest reports."""
    sizes = {
        "cached-arrays": (1, 390),
        "heavy-a": (4, 85),
        "heavy-b": (4, 150),
        "core-heavy": (3, 140),
        "core": (115, 12),
        "policy-parameters": (3, 70),
        "policy": (25, 33),
        "remaining-heavy": (6, 80),
        "remaining": (87, 15),
    }
    groups = {
        group: [f"{group}/test_{i:03d}.py" for i in range(count)]
        for group, (count, _) in sizes.items()
    }
    seconds = {
        file: sizes[group][1] for group, files in groups.items() for file in files
    }
    seconds["core/test_050.py"] = 27 * 60
    return groups, seconds


def test_the_plan_uses_the_fewest_shards_that_keep_each_shard_near_its_bound():
    groups, seconds = rest_shaped_groups()
    plan = shards.make_plan(groups, seconds, overhead=60, variables=70)
    weights = process_seconds(plan, groups, seconds, overhead=60)
    contents = [names_of(shard) for shard in plan]
    assert within_bounds(contents, weights)
    # No smaller count keeps every shard near its bound, so the plan uses no
    # extra runner.
    assert counts_out_of_bounds(groups, seconds, plan, overhead=60, variables=70)
    assert len(plan) == 6
    # The variables YAML goes to the least-loaded shard.
    loads = [sum(map(weights.get, names)) for names in contents]
    (marked,) = [i for i, shard in enumerate(plan) if shard["variables"]]
    assert loads[marked] == min(loads)
    assert plan[marked]["minutes"] == round((loads[marked] + 70) / 60, 1)


def one_long_file_groups():
    """A 63-minute file and 300 files of 30 seconds, which split into six
    chunks of 25 minutes."""
    groups = {
        "long": ["long/test_long.py"],
        "rest": [f"rest/test_{i:03d}.py" for i in range(300)],
    }
    seconds = {"long/test_long.py": 63 * 60} | {f: 30 for f in groups["rest"]}
    return groups, seconds


def test_a_process_past_the_target_runs_alone_and_the_rest_keep_the_target():
    # On 2026-12-09 one 63-minute file let every shard run 63 minutes. Here
    # that bound would put the six 26-minute chunks two to a shard, at 52
    # minutes each.
    groups, seconds = one_long_file_groups()
    old = old_rule_plan(groups, seconds, overhead=60, variables=70)
    assert sorted(shard["minutes"] for shard in old) == [52.0, 52.0, 53.2, 64.0]
    plan = shards.make_plan(groups, seconds, overhead=60, variables=70)
    (alone,) = [
        shard for shard in plan if any(p["group"] == "long" for p in shard["processes"])
    ]
    assert alone["processes"] == [
        {"name": "long", "group": "long", "files": ["long/test_long.py"]}
    ]
    assert alone["minutes"] == 64.0
    # The other shards each run one 25-minute chunk and its process start;
    # the least loaded also runs the variables YAML.
    others = [shard for shard in plan if shard is not alone]
    assert len(others) == 6
    assert sorted(shard["minutes"] for shard in others) == [26.0] * 5 + [27.2]
    # No smaller count keeps the other shards near the target.
    assert counts_out_of_bounds(groups, seconds, plan, overhead=60, variables=70)


def test_a_plan_capped_short_of_the_bound_stops_at_max_shards_and_stays_complete():
    groups, seconds = one_long_file_groups()
    plan = shards.make_plan(groups, seconds, overhead=60, variables=70, max_shards=6)
    assert len(plan) == 6
    shards.check_plan(groups, plan)
    files = sorted(f for shard in plan for p in shard["processes"] for f in p["files"])
    assert files == sorted(f for group in groups.values() for f in group)
    # Six shards cannot keep the seven processes near their bounds: the cap,
    # not the bound, ended the count.
    weights = process_seconds(plan, groups, seconds, overhead=60)
    assert not within_bounds([names_of(shard) for shard in plan], weights)


def test_a_short_process_can_share_the_shard_of_a_process_past_the_target():
    # Eight one-file groups. The 1,560-second process's shard may run 1.05
    # times as long, 1,638 seconds, so a 61-second process joins it there
    # and four shards meet every bound.
    groups = {f"g{i}": [f"g{i}/test_0.py"] for i in range(8)}
    times = [1500, 1440, 1440, 1440, 1, 1, 1, 1]
    seconds = {files[0]: time for files, time in zip(groups.values(), times)}
    plan = shards.make_plan(groups, seconds, overhead=60, variables=0)
    weights = process_seconds(plan, groups, seconds, overhead=60)
    contents = [names_of(shard) for shard in plan]
    loads = [sum(map(weights.get, names)) for names in contents]
    assert loads == [1621, 1561, 1561, 1561]
    assert contents[0] == ["g0", "g7"]
    assert within_bounds(contents, weights)


def one_file_groups(times):
    """One group of one file per time, in order, as g0, g1 and so on."""
    groups = {f"g{i}": [f"g{i}/test_0.py"] for i in range(len(times))}
    seconds = {files[0]: time for files, time in zip(groups.values(), times)}
    return groups, seconds


def test_a_plan_with_fewer_processes_than_min_shards_gives_each_its_own_shard():
    # Three processes, under MIN_SHARDS: the count starts at three, the cap,
    # not at four, which would leave a shard empty for check_plan to refuse.
    groups, seconds = one_file_groups([100, 100, 100])
    plan = shards.make_plan(groups, seconds, overhead=0, variables=0)
    assert [names_of(shard) for shard in plan] == [["g0"], ["g1"], ["g2"]]


def two_file_group_at_400_seconds():
    """g0 holds two 400-second files; g1 to g4 hold one each."""
    groups = {"g0": ["g0/test_0.py", "g0/test_1.py"]} | {
        f"g{i}": [f"g{i}/test_0.py"] for i in range(1, 5)
    }
    seconds = {file: 400 for files in groups.values() for file in files}
    return groups, seconds


def test_the_target_sets_both_the_chunks_and_the_shard_count():
    # At ten minutes g0's 800 seconds split into two chunks, so six
    # 400-second processes need six shards within 630 seconds each. At the
    # default target g0 stays whole, and its 800-second process and four
    # 400-second ones fit four shards within 1,575 seconds.
    groups, seconds = two_file_group_at_400_seconds()
    for target_minutes, processes, count in ((10, 6, 6), (25, 5, 4)):
        plan = shards.make_plan(
            groups, seconds, overhead=0, variables=0, target_minutes=target_minutes
        )
        assert sum(len(shard["processes"]) for shard in plan) == processes
        assert len(plan) == count


def test_zero_second_files_can_leave_a_chunk_bin_empty():
    # Three bins for 4,500 seconds against 1,500, but both zero-second files
    # tie onto the second bin, so the group runs as two chunks.
    files = ["g/a.py", "g/b.py", "g/c.py"]
    cost = {"g/a.py": 4500, "g/b.py": 0, "g/c.py": 0}
    chunks = shards.chunk_group("g", files, cost, 1500)
    assert chunks == [("g-1", ["g/a.py"]), ("g-2", ["g/b.py", "g/c.py"])]


def test_max_shards_of_zero_still_plans_one_shard():
    groups, seconds = one_file_groups([1500, 1500])
    plan = shards.make_plan(groups, seconds, overhead=0, variables=0, max_shards=0)
    assert len(plan) == 1
    assert names_of(plan[0]) == ["g0", "g1"]


def test_the_variables_yaml_can_take_its_shard_past_the_bound():
    # Four shards meet every bound: the 60-second process joins the first
    # 1,500-second one at 1,560 seconds, within 1,575. The variables YAML's 90
    # seconds then go to the least-loaded shard, the second, for 1,590.
    groups, seconds = one_file_groups([1500, 1500, 1500, 1500, 60])
    plan = shards.make_plan(groups, seconds, overhead=0, variables=90)
    weights = process_seconds(plan, groups, seconds, overhead=0)
    contents = [names_of(shard) for shard in plan]
    assert contents == [["g0", "g4"], ["g1"], ["g2"], ["g3"]]
    assert within_bounds(contents, weights)
    assert [shard["variables"] for shard in plan] == [False, True, False, False]
    assert [shard["minutes"] for shard in plan] == [26.0, 26.5, 25.0, 25.0]
    bound = shards.MAKESPAN_TOLERANCE * shards.TARGET_MINUTES * 60
    assert sum(map(weights.get, contents[1])) + 90 > bound


def same_rule_cases():
    """Inputs in which no process runs past the target, so the rule before
    December 2026 and the current one must plan alike. Each leaves the rule
    more than one count to try."""
    october, october_seconds = rest_shaped_groups()
    october_seconds["core/test_050.py"] = 20 * 60
    tiny = {file: 0.1 for file in october_seconds}
    even = {"a": [f"a/test_{i:03d}.py" for i in range(280)], "b": ["b/test_0.py"]}
    spread = {
        f"g{group}": [f"g{group}/test_{i:03d}.py" for i in range(40)]
        for group in range(6)
    }
    spread_seconds = {
        file: stable_seconds(file, 1, 45) for files in spread.values() for file in files
    }
    # With the default 60-second process start, processes of 960, 960, 960
    # and 160 seconds: two shards break the bound and three meet it.
    four, four_seconds = one_file_groups([900, 900, 900, 100])
    # Five 400-second processes: four shards meet the default target's bound,
    # 1,575 seconds, but break the ten-minute target's, 630.
    five, five_seconds = one_file_groups([400] * 5)
    two_file = two_file_group_at_400_seconds()
    october_options = {"overhead": 60, "variables": 70}
    return {
        "october, long file at 20 minutes": (october, october_seconds, october_options),
        "october, capped at 5 shards": (
            october,
            october_seconds,
            october_options | {"max_shards": 5},
        ),
        "october, tiny times": (october, tiny, {}),
        "no times": (even, {}, {}),
        "spread times": (spread, spread_seconds, {"overhead": 90}),
        "two-shard minimum": (four, four_seconds, {"min_shards": 2}),
        "ten-minute target": (
            five,
            five_seconds,
            {"overhead": 0, "variables": 0, "target_minutes": 10},
        ),
        # The two-file group splits only at the ten-minute target, so a plan
        # that dropped the target from chunking would differ here.
        "ten-minute target, two-file group": (
            *two_file,
            {"overhead": 0, "variables": 0, "target_minutes": 10},
        ),
    }


@pytest.mark.parametrize(
    "case",
    [
        "october, long file at 20 minutes",
        "october, capped at 5 shards",
        "october, tiny times",
        "no times",
        "spread times",
        "two-shard minimum",
        "ten-minute target",
        "ten-minute target, two-file group",
    ],
)
def test_without_a_process_past_the_target_the_plan_is_unchanged(case):
    groups, seconds, options = same_rule_cases()[case]
    plan = shards.make_plan(groups, seconds, **options)
    weights = process_seconds(plan, groups, seconds, options.get("overhead"))
    target_minutes = options.get("target_minutes", shards.TARGET_MINUTES)
    assert max(weights.values()) <= target_minutes * 60
    # The count starts below its cap, so the rule picks among several counts
    # and the comparison below tests where it stops.
    cap = min(options.get("max_shards", shards.MAX_SHARDS), len(weights))
    assert min(options.get("min_shards", shards.MIN_SHARDS), cap) < cap
    assert plan == old_rule_plan(groups, seconds, **options)


def test_plans_without_times_count_files_evenly_and_stay_complete():
    groups = {"a": [f"a/test_{i:03d}.py" for i in range(300)], "b": ["b/test_0.py"]}
    plan = shards.make_plan(groups)
    processes = [p for shard in plan for p in shard["processes"]]
    files = sorted(f for p in processes for f in p["files"])
    assert files == sorted(groups["a"] + groups["b"])
    # 300 files at DEFAULT_FILE_SECONDS make 150 minutes: six equal chunks,
    # 26 minutes each with process start. b cannot join one of them within
    # the tolerance, so it gets a seventh shard, which also runs variables.
    chunks = [len(p["files"]) for p in processes if p["group"] == "a"]
    assert chunks == [50] * 6
    assert len(plan) == 7
    assert max(shard["minutes"] for shard in plan) == 26.0
    (marked,) = [shard for shard in plan if shard["variables"]]
    assert [p["group"] for p in marked["processes"]] == ["b"]


def test_the_planner_refuses_group_options_a_shard_cannot_pass_on(tmp_path):
    command = (
        "\t/usr/bin/time -v -o $(REST_REPORT_DIR)/rest-python-a-resources.txt "
        "pytest a --maxfail=0 --ignore=a/b{extra} "
        "--junitxml=$(REST_REPORT_DIR)/rest-python-a.xml\n"
    )
    makefile = tmp_path / "Makefile"
    makefile.write_text("test-other-python-rest:\n" + command.format(extra=""))
    assert shards.make_groups(tmp_path) == {"a": ["a", "--maxfail=0", "--ignore=a/b"]}
    makefile.write_text(
        "test-other-python-rest:\n" + command.format(extra=" -p no:randomly")
    )
    with pytest.raises(RuntimeError, match=r"cannot pass on \['-p'\]"):
        shards.make_groups(tmp_path)


def test_the_plan_command_writes_a_complete_matrix_and_summary(tmp_path, group_files):
    files = [f for group in group_files.values() for f in group]
    write_report(
        tmp_path / "timings" / "rest-python-test-timings-shard-1",
        "rest-python-core",
        [(file.removesuffix(".py").replace("/", "."), 30) for file in files[:20]],
        wall="12:00",
    )
    output = tmp_path / "github-output"
    summary = tmp_path / "summary.md"
    result = subprocess.run(
        [
            sys.executable,
            str(PLANNER),
            "plan",
            "--timings",
            str(tmp_path / "timings"),
            "--source",
            "release run 1",
            "--github-output",
            str(output),
            "--summary",
            str(summary),
        ],
        cwd=REPO,
        env={k: v for k, v in os.environ.items() if k not in PARENT_MAKE_VARIABLES},
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    (line,) = output.read_text().splitlines()
    assert line.startswith("matrix=")
    entries = json.loads(line.removeprefix("matrix="))["include"]
    planned = [
        file
        for entry in entries
        for process in json.loads(entry["processes"])
        for file in process["files"]
    ]
    assert sorted(planned) == sorted(files)
    assert sum(entry["variables"] for entry in entries) == 1
    assert summary.read_text().startswith(
        f"Rest Python plan: {len(entries)} shards, times from release run 1 "
        f"(20 of {len(files)} files timed)."
    )


def test_unknown_files_count_as_their_groups_median():
    groups = {"a": ["a1.py", "a2.py", "a3.py", "new.py"], "b": ["b1.py", "b2.py"]}
    seconds = {"a1.py": 10, "a2.py": 20, "a3.py": 300, "b1.py": 1, "b2.py": 3}
    assert shards.estimates(groups, seconds)["new.py"] == 20
    assert shards.estimates({"c": ["c1.py"]} | groups, seconds)["c1.py"] == 10


@pytest.mark.parametrize(
    "change, message",
    [
        (lambda plan: plan[0]["processes"][0]["files"].pop(), "missing"),
        (
            lambda plan: plan[1]["processes"][0]["files"].append("a/test_0.py"),
            "outside its group",
        ),
        (
            lambda plan: plan[0]["processes"][0]["files"].reverse(),
            "outside its group",
        ),
        (
            lambda plan: plan[1]["processes"].append(
                dict(plan[0]["processes"][0], name="a-2")
            ),
            "repeated",
        ),
        (lambda plan: plan[1]["processes"].clear(), "runs nothing"),
        (lambda plan: plan[1].update(variables=True), "exactly one shard"),
        (
            lambda plan: plan[1]["processes"][0].update(name="a"),
            "runs twice",
        ),
    ],
)
def test_the_plan_check_rejects_dropped_repeated_or_mixed_files(change, message):
    groups = {"a": ["a/test_0.py", "a/test_1.py"], "b": ["b/test_0.py"]}
    plan = [
        {
            "shard": 1,
            "variables": True,
            "processes": [{"name": "a", "group": "a", "files": list(groups["a"])}],
        },
        {
            "shard": 2,
            "variables": False,
            "processes": [{"name": "b", "group": "b", "files": list(groups["b"])}],
        },
    ]
    shards.check_plan(groups, plan)
    change(plan)
    with pytest.raises(AssertionError, match=message):
        shards.check_plan(groups, plan)


def write_report(directory, name, cases, wall=None):
    """A JUnit report of (classname, seconds) cases and its GNU time report."""
    directory.mkdir(parents=True, exist_ok=True)
    body = "".join(
        f'<testcase classname="{classname}" name="t{i}" time="{time}"/>'
        for i, (classname, time) in enumerate(cases)
    )
    (directory / f"{name}.xml").write_text(
        f'<testsuites><testsuite name="pytest">{body}</testsuite></testsuites>'
    )
    if wall is not None:
        (directory / f"{name}-resources.txt").write_text(
            "\tCommand being timed: pytest\n"
            f"\tElapsed (wall clock) time (h:mm:ss or m:ss): {wall}\n"
            "\tMaximum resident set size (kbytes): 1000\n"
        )


def test_timings_come_from_each_shards_junit_and_gnu_time_reports(tmp_path):
    files = ["pkg/tests/test_a.py", "pkg/tests/core/test_b.py", "pkg/tests/test_c.py"]
    write_report(
        tmp_path / "rest-python-test-timings-shard-1",
        "rest-python-core-1",
        [
            ("pkg.tests.test_a", 10),
            ("pkg.tests.test_a.TestClass", 5.5),
            ("pkg.tests.core.test_b", 20),
            ("pkg.tests.test_removed", 7),
        ],
        wall="1:02.5",
    )
    write_report(
        tmp_path / "rest-python-test-timings-shard-2",
        "rest-python-remaining",
        [("pkg.tests.core.test_b", 1)],
        wall="1:00:01",
    )
    write_report(tmp_path / "rest-variables-test-timings", "rest-variables", [], "1:10")
    # An earlier attempt's leftover report covers files a later shard ran
    # too: each file counts once, at its longer time, not twice.
    write_report(
        tmp_path / "rest-python-test-timings-shard-6",
        "rest-python-core-3",
        [("pkg.tests.test_a", 12), ("pkg.tests.core.test_b", 30)],
    )
    seconds, overhead, variables = shards.read_timings(tmp_path, files)
    assert seconds == {"pkg/tests/test_a.py": 15.5, "pkg/tests/core/test_b.py": 30}
    # 62.5 - 42.5 and 3601 - 1 seconds outside tests: the median of the two.
    assert overhead == pytest.approx((20 + 3600) / 2)
    assert variables == 70
    assert shards.read_timings(tmp_path / "missing", files) == ({}, None, None)


def test_the_matrix_carries_each_shards_processes_as_json():
    groups = {"a": ["a/test_0.py", "a/test_1.py"], "b": ["b/test 0's.py"]}
    plan = shards.make_plan(groups, min_shards=2)
    entries = shards.matrix(plan)["include"]
    assert [entry["shard"] for entry in entries] == [1, 2]
    assert [entry["variables"] for entry in entries] == [
        shard["variables"] for shard in plan
    ]
    assert [json.loads(entry["processes"]) for entry in entries] == [
        shard["processes"] for shard in plan
    ]


def ci_jobs(workflow):
    jobs = workflow_jobs(workflow)
    calls = [
        name
        for name, config in jobs.items()
        for step in config.get("steps", [])
        if PLANNER_COMMAND in step.get("run", "")
        or "make test-other-python-rest" in step.get("run", "")
    ]
    assert sorted(calls) == ["RestPlan", "RestPython"], (workflow.name, calls)
    return jobs


@pytest.mark.parametrize("workflow", WORKFLOWS, ids=lambda path: path.name)
def test_ci_plans_from_recent_reports_then_runs_and_uploads_each_shard(workflow):
    jobs = ci_jobs(workflow)
    plan_job, shard_job = jobs["RestPlan"], jobs["RestPython"]
    assert plan_job["permissions"] == {"actions": "read", "contents": "read"}
    assert plan_job["outputs"] == {"matrix": "${{ steps.plan.outputs.matrix }}"}
    download = single(plan_job["steps"], lambda step: step.get("id") == "timings")
    plan = single(plan_job["steps"], lambda step: step.get("id") == "plan")
    assert plan_job["steps"].index(download) < plan_job["steps"].index(plan)
    assert download["env"] == {"GH_TOKEN": "${{ github.token }}"}
    assert plan["env"] == {"TIMINGS_SOURCE": "${{ steps.timings.outputs.source }}"}
    assert shlex.split(plan["run"]) == [
        "uv",
        "run",
        "--no-sync",
        *PLANNER_COMMAND.split(),
        "plan",
        "--timings",
        "rest-timings",
        "--source",
        "$TIMINGS_SOURCE",
        "--github-output",
        "$GITHUB_OUTPUT",
        "--summary",
        "$GITHUB_STEP_SUMMARY",
    ]
    assert not any(step.get("continue-on-error") for step in plan_job["steps"])

    assert shard_job["needs"] == ["RestPlan"]
    assert shard_job["strategy"] == {
        "fail-fast": False,
        "matrix": "${{ fromJSON(needs.RestPlan.outputs.matrix) }}",
    }
    assert "${{ matrix.shard }}" in shard_job["name"]
    steps = shard_job["steps"]
    run = single(steps, lambda step: PLANNER_COMMAND in step.get("run", ""))
    assert shlex.split(run["run"]) == [
        "uv",
        "run",
        "--no-sync",
        *PLANNER_COMMAND.split(),
        "run",
        "--report-dir",
        ".",
    ]
    assert run["env"]["REST_PYTHON_PROCESSES"] == "${{ matrix.processes }}"
    assert run["if"] == KEEP_RUNNING_WITH_SYSTEM_CA
    assert_system_ca_precedes(steps, run)
    upload = single(
        steps,
        lambda step: (
            step.get("uses", "").startswith("actions/upload-artifact")
            and "rest-python-*.xml" in step["with"]["path"].split()
        ),
    )
    assert upload["if"] == "always()"
    assert (
        upload["with"]["name"] == "rest-python-test-timings-shard-${{ matrix.shard }}"
    )
    patterns = upload["with"]["path"].split()
    # Every report a planned process writes is uploaded, under a name the
    # next plan downloads and reads.
    reports = [
        f"./rest-python-{name}{suffix}"
        for name in ("core", "core-12", "remaining-heavy")
        for suffix in (".xml", "-resources.txt")
    ]
    for report in reports:
        assert any(fnmatch(os.path.normpath(report), p) for p in patterns), report
    assert fnmatch("rest-python-core-12.xml", "rest-python-*.xml")
    shard_artifact = upload["with"]["name"].replace("${{ matrix.shard }}", "12")
    assert "--pattern 'rest-python-test-timings-*'" in download["run"]
    assert fnmatch(shard_artifact, "rest-python-test-timings-*")
    assert not any(step.get("continue-on-error") for step in steps)
    if workflow.name == "push.yaml":
        for job in (plan_job, shard_job):
            assert " ".join(job["if"].split()) == RELEASE_ONLY
        assert plan_job["needs"] == "ReleaseLock"
    else:
        assert "if" not in shard_job and "if" not in plan_job
        assert "needs" not in plan_job


# The stub lists only the runs the step's status and limit would return,
# serves each run's job list through the step's own jq filter (with the jq
# binary, as `gh --jq` does with its built-in one) and writes the artifacts
# a download returns, by shard number.
STUB_GH = r"""#!/bin/sh
echo "$*" >> "$STUB_CALLS"
lookup() {
  for entry in $2; do
    case "$entry" in "$1="*) echo "${entry#*=}"; return ;; esac
  done
  echo "$3"
}
case "$1 $2" in
  "run list")
    [ "$STUB_LIST" = fail ] && exit 1
    limit=20
    status=""
    previous=""
    for arg in "$@"; do
      case "$previous" in
        --limit) limit=$arg ;;
        --status) status=$arg ;;
      esac
      previous=$arg
    done
    # Every listed run failed at Publish, so none is a success.
    [ "$status" = completed ] || exit 0
    printf '%s\n' $STUB_RUNS | head -n "$limit"
    ;;
  "run download")
    for good in $STUB_GOOD; do
      if [ "$3" = "$good" ]; then
        for shard in $(lookup "$3" "$STUB_ARTIFACTS" 1,2 | tr , ' '); do
          mkdir -p "rest-timings/$3/rest-python-test-timings-shard-$shard"
        done
        case " $STUB_NO_VARIABLES " in
          *" $3 "*) ;;
          *) mkdir -p "rest-timings/$3/rest-variables-test-timings" ;;
        esac
        exit 0
      fi
    done
    mkdir -p "rest-timings/$3/partial"
    exit 1
    ;;
  api\ *)
    run=$(echo "$2" | sed 's#.*/runs/\([0-9]*\)/jobs.*#\1#')
    shards=$(lookup "$run" "$STUB_JOBS" success,success)
    [ "$shards" = fail ] && exit 1
    {
      printf '{"jobs": [{"name": "Publish", "conclusion": "failure"}'
      i=0
      for conclusion in $(echo "$shards" | tr , ' '); do
        i=$((i + 1))
        [ "$conclusion" = null ] || conclusion="\"$conclusion\""
        printf ', {"name": "Full Suite - Rest (Python shard %s)", "conclusion": %s}' "$i" "$conclusion"
      done
      printf ']}\n'
    } | jq -r "$4"
    ;;
esac
"""


@pytest.mark.parametrize("workflow", WORKFLOWS, ids=lambda path: path.name)
@pytest.mark.parametrize(
    "runs, good, listing, source, tried, jobs, artifacts, no_variables",
    [
        # Every run's two Rest shards passed and Publish failed.
        ("101 102", "101 102", "ok", "release run 101", ["101"], "", "", ""),
        ("101 102", "102", "ok", "release run 102", ["101", "102"], "", "", ""),
        ("101 102 103 104", "104", "ok", None, ["101", "102", "103"], "", "", ""),
        ("", "", "ok", None, [], "", "", ""),
        ("101", "101", "fail", None, [], "", "", ""),
        # A run with a Rest shard that did not succeed is never downloaded,
        # and does not count toward the three tries.
        *[
            ("101 102", "101 102", "ok", "release run 102", ["102"], jobs, "", "")
            for jobs in (
                "101=success,failure",
                "101=success,cancelled",
                "101=success,timed_out",
                "101=success,skipped",
                "101=success,null",
                "101=",
                "101=fail",
            )
        ],
        (
            "101 102 103 104 105",
            "105",
            "ok",
            None,
            ["102", "103", "104"],
            "101=failure,success",
            "",
            "",
        ),
        # A download short of a shard's or the variables YAML's reports is
        # dropped for the next run, even when an earlier attempt's report
        # takes the missing one's place.
        (
            "101 102",
            "101 102",
            "ok",
            "release run 102",
            ["101", "102"],
            "",
            "101=1",
            "",
        ),
        (
            "101 102",
            "101 102",
            "ok",
            "release run 102",
            ["101", "102"],
            "",
            "101=1,3",
            "",
        ),
        ("101 102", "101 102", "ok", "release run 102", ["101", "102"], "", "", "101"),
        # An earlier attempt's report beside a complete set does no harm.
        ("101 102", "101 102", "ok", "release run 101", ["101"], "", "101=1,2,5", ""),
        # Three shards need three shard artifacts.
        (
            "101 102",
            "101 102",
            "ok",
            "release run 101",
            ["101"],
            "101=success,success,success",
            "101=1,2,3",
            "",
        ),
        (
            "101 102",
            "101 102",
            "ok",
            "release run 102",
            ["101", "102"],
            "101=success,success,success",
            "",
            "",
        ),
        # Completed runs count, so a release past the 40th push run still
        # plans the shards when every later one has a failed Rest shard.
        (
            " ".join(str(run) for run in range(1, 61)),
            "55",
            "ok",
            "release run 55",
            ["55"],
            " ".join(f"{run}=success,failure" for run in range(1, 55)),
            "",
            "",
        ),
    ],
)
def test_the_timing_download_never_fails_the_plan(
    tmp_path,
    workflow,
    runs,
    good,
    listing,
    source,
    tried,
    jobs,
    artifacts,
    no_variables,
):
    if shutil.which("jq") is None:
        if os.environ.get("CI"):
            pytest.fail("the timing download's stub needs the jq binary")
        pytest.skip("the timing download's stub needs the jq binary")
    download = single(
        workflow_jobs(workflow)["RestPlan"]["steps"],
        lambda step: step.get("id") == "timings",
    )
    assert download["shell"] == "bash"
    stub = tmp_path / "bin" / "gh"
    stub.parent.mkdir()
    stub.write_text(STUB_GH)
    stub.chmod(0o755)
    output = tmp_path / "output.txt"
    calls = tmp_path / "calls.txt"
    calls.touch()
    env = dict(
        os.environ,
        PATH=f"{stub.parent}{os.pathsep}{os.environ['PATH']}",
        GITHUB_OUTPUT=str(output),
        GITHUB_REPOSITORY="PolicyEngine/policyengine-us",
        STUB_CALLS=str(calls),
        STUB_RUNS=runs,
        STUB_GOOD=good,
        STUB_LIST=listing,
        STUB_JOBS=jobs,
        STUB_ARTIFACTS=artifacts,
        STUB_NO_VARIABLES=no_variables,
    )
    result = subprocess.run(
        ["bash", "-e", "-c", download["run"]],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    written = output.read_text() if output.exists() else ""
    assert written == (f"source={source}\n" if source else "")
    downloads = [
        line.split()[2] for line in calls.read_text().splitlines() if "download" in line
    ]
    assert downloads == tried
    # A failed or incomplete download leaves nothing for the plan to read.
    kept = sorted(p.name for p in (tmp_path / "rest-timings").glob("*"))
    assert kept == ([source.split()[-1]] if source else [])
    if not source:
        assert "::warning::No Rest Python timing reports" in result.stdout


@pytest.mark.parametrize("workflow", WORKFLOWS, ids=lambda path: path.name)
def test_variable_yaml_selection_runs_once_on_the_planned_shard(workflow):
    jobs = workflow_jobs(workflow)
    calls = [
        (job, step)
        for job, config in jobs.items()
        for step in config.get("steps", [])
        if "make test-yaml-variables" in step.get("run", "")
    ]
    assert len(calls) == 1, (workflow.name, calls)
    job, step = calls[0]
    # The plan marks exactly one shard (see the plan tests above).
    assert job == "RestPython"
    assert step["if"] == (
        "${{ !cancelled() && steps.system-ca.outcome == 'success' "
        "&& matrix.variables }}"
    )
    assert_system_ca_precedes(jobs[job]["steps"], step)
    assert shlex.split(step["run"]) == [
        "/usr/bin/time",
        "-v",
        "-o",
        "rest-variables-resources.txt",
        "uv",
        "run",
        "--no-sync",
        "make",
        "test-yaml-variables",
    ]
    (command,) = dry_run("test-yaml-variables", prefixes=("python ",))
    assert command == [
        "python",
        "policyengine_us/tests/test_batched.py",
        "policyengine_us/tests/variables",
        "--batches",
        "1",
    ]
    upload = single(
        jobs[job]["steps"],
        lambda candidate: (
            candidate.get("uses", "").startswith("actions/upload-artifact")
            and "rest-variables.xml" in candidate["with"]["path"].split()
        ),
    )
    assert upload["if"] == "${{ always() && matrix.variables }}"
    assert upload["with"]["name"] == "rest-variables-test-timings"
    download = single(
        jobs["RestPlan"]["steps"], lambda candidate: candidate.get("id") == "timings"
    )
    assert "--pattern rest-variables-test-timings" in download["run"]
    junit = [
        arg.removeprefix("--junitxml=")
        for arg in shlex.split(step["env"]["PYTEST_ADDOPTS"])
        if arg.startswith("--junitxml=")
    ]
    assert junit == ["rest-variables.xml"]
    patterns = upload["with"]["path"].split()
    assert all(
        any(fnmatch(report, pattern) for pattern in patterns)
        for report in [junit[0], "rest-variables-resources.txt"]
    )


@pytest.mark.parametrize("workflow", WORKFLOWS, ids=lambda path: path.name)
def test_the_rest_check_aggregates_the_plan_and_shards_without_hiding_failure(
    workflow,
):
    jobs = workflow_jobs(workflow)
    summary = jobs["Rest"]
    assert summary["name"] == "Check Rest Python shards"
    assert summary["needs"] == ["RestPlan", "RestPython"]
    # It runs after a failed plan or shard, but a cancelled run stops it: a
    # job-level always() kept it running after cancellation.
    assert "always()" not in summary["if"]
    assert "strategy" not in summary
    assert not summary.get("continue-on-error", False)
    assert not jobs["RestPlan"].get("continue-on-error", False)
    assert not jobs["RestPython"].get("continue-on-error", False)
    if workflow.name == "push.yaml":
        assert " ".join(summary["if"].split()) == (
            "!cancelled() && (needs.RestPlan.result != 'skipped') && " + RELEASE_ONLY
        )
        assert {"RestPlan", "RestPython", "Rest"} <= set(jobs["Publish"]["needs"])
    else:
        assert summary["if"] == "${{ !cancelled() }}"
    (step,) = summary["steps"]
    assert step["shell"] == "bash"
    assert step["env"] == {
        "PLAN_RESULT": "${{ needs.RestPlan.result }}",
        "PYTHON_RESULT": "${{ needs.RestPython.result }}",
    }
    outcomes = ("success", "failure", "cancelled", "skipped")
    for plan in outcomes:
        for python in outcomes:
            env = dict(os.environ, PLAN_RESULT=plan, PYTHON_RESULT=python)
            result = subprocess.run(
                ["bash", "-e", "-c", step["run"]],
                cwd=REPO,
                env=env,
                capture_output=True,
                text=True,
            )
            assert (result.returncode == 0) == (plan == python == "success"), (
                workflow.name,
                plan,
                python,
                result.stdout + result.stderr,
            )


@pytest.mark.parametrize("workflow", WORKFLOWS, ids=lambda path: path.name)
def test_spm_and_dataset_suites_run_once_in_their_own_jobs_with_reports(workflow):
    # Both suites on the Microsimulation runner took 44-60 minutes in November
    # 2026 and hit its 60-minute timeout on release runs 44389486017 and
    # 44576070741, so the SPM suite has a job of its own. It shares that job
    # with test_microsim.py, in a second process.
    jobs = yaml.safe_load(workflow.read_text())["jobs"]
    reports = []
    artifacts = []
    for target, owner in (
        ("test-spm-and-dataset", "SPM"),
        ("test-microsimulation-compatibility", "Microsimulation"),
    ):
        calls = [
            (job, step)
            for job, config in jobs.items()
            for step in config.get("steps", [])
            if target in step.get("run", "")
        ]
        assert len(calls) == 1, (target, calls)
        job, step = calls[0]
        assert job == owner, (target, job)
        command = shlex.split(step["run"])
        assert command[:3] == ["/usr/bin/time", "-v", "-o"]
        assert command[4:] == ["uv", "run", "--no-sync", "make", target]
        assert not step.get("continue-on-error", False)
        junit = [
            arg.removeprefix("--junitxml=")
            for arg in shlex.split(step["env"]["PYTEST_ADDOPTS"])
            if arg.startswith("--junitxml=")
        ]
        assert len(junit) == 1
        steps = jobs[job]["steps"]
        assert_system_ca_precedes(steps, step)
        (upload,) = [
            candidate
            for candidate in steps
            if candidate.get("uses", "").startswith("actions/upload-artifact")
        ]
        assert upload["if"] == "always()"
        assert steps.index(step) < steps.index(upload)
        patterns = upload["with"]["path"].split()
        assert all(
            any(fnmatch(report, pattern) for pattern in patterns)
            for report in (command[3], *junit)
        )
        if owner == "SPM":
            assert "simulation-dataset.xml" in patterns
        reports.extend([command[3], *junit])
        artifacts.append(upload["with"]["name"])
    assert len(set(reports)) == 4
    assert len(set(artifacts)) == 2
    assert "rest-test-timings" not in artifacts
    if workflow.name == "push.yaml":
        # A release run starts both suites together and publishes after both.
        assert jobs["SPM"]["needs"] == jobs["Microsimulation"]["needs"]
        assert " ".join(jobs["SPM"]["if"].split()) == RELEASE_ONLY
        assert {"Microsimulation", "SPM"} <= set(jobs["Publish"]["needs"])
    else:
        # SPM consumes no Microsimulation output.
        assert "needs" not in jobs["SPM"]
        assert jobs["SPM"]["if"] == "${{ !cancelled() }}"


@pytest.mark.parametrize(
    "group,files",
    [
        (
            "ss-calculator-engine",
            ["policyengine_us/tests/unit/test_ss_calculator_engine.py"],
        ),
        (
            "ss-calculator-differential",
            [
                "policyengine_us/tests/unit/test_ss_calculator_differential.py",
                "policyengine_us/tests/core/test_ss_calculator_reference_invariants.py",
            ],
        ),
        (
            "ss-history-engine",
            ["policyengine_us/tests/unit/test_ss_history_engine.py"],
        ),
        (
            "ss-history-differential",
            ["policyengine_us/tests/unit/test_ss_history_differential.py"],
        ),
    ],
)
def test_calculator_api_files_run_once_in_separate_rest_processes(
    groups, group_files, group, files
):
    assert group_files[group] == files
    for file in files:
        assert [
            owner for owner, owned_files in group_files.items() if file in owned_files
        ] == [group]
        assert all(file not in command for command in dry_run("test-other-python-spm"))
    assert groups[group]["reports"] == [
        f"{REPORT_DIR}/rest-python-{group}.xml",
        f"{REPORT_DIR}/rest-python-{group}-resources.txt",
    ]


def test_groups_run_as_plain_pytest_without_a_report_dir(groups):
    """Locally the same groups run without GNU time, which macOS lacks."""
    plain = dry_run("test-other-python-rest")
    assert [argv[0] for argv in plain] == ["pytest"] * len(groups)
    assert [argv[1:] for argv in plain] == [spec["args"] for spec in groups.values()]


def test_an_inherited_report_dir_does_not_change_the_reference(monkeypatch, groups):
    monkeypatch.setenv("REST_REPORT_DIR", "inherited-reports")
    plain = dry_run("test-other-python-rest")
    assert [argv[1:] for argv in plain] == [spec["args"] for spec in groups.values()]
    assert shards.make_groups() == {
        group: spec["args"] for group, spec in groups.items()
    }


def import_name(file):
    """The module name pytest's default import mode gives a test file: its
    dotted path within its outermost package, or its stem outside one."""
    path = REPO / file
    parts = [path.stem]
    while (path.parent / "__init__.py").exists():
        path = path.parent
        parts.insert(0, path.name)
    return ".".join(parts)


def test_test_files_keep_distinct_import_names(reference):
    """The old single process failed on two test files with one import name
    ("import file mismatch"). Split across groups, both would pass; make
    test-other-python would still fail."""
    by_name = defaultdict(list)
    for file in reference:
        by_name[import_name(file)].append(file)
    clashes = {name: files for name, files in by_name.items() if len(files) > 1}
    assert not clashes, clashes


# Stands in for pytest on PATH: records its arguments, joined with "|" so a
# split argument shows, then exits with the next outcome in STUB_OUTCOMES, or
# kills itself with SIGKILL, as the kernel's out-of-memory killer does, for
# "killed".
STUB_PYTEST = """#!/bin/sh
(IFS='|'; echo "$*") >> "$STUB_CALLS"
n=$(wc -l < "$STUB_CALLS" | tr -d ' ')
outcome=$(echo "$STUB_OUTCOMES" | cut -d ' ' -f "$n")
if [ "$outcome" = killed ]; then kill -9 $$; fi
exit "$outcome"
"""


def stub_environment(tmp_path, outcomes):
    stub = tmp_path / "bin" / "pytest"
    stub.parent.mkdir()
    stub.write_text(STUB_PYTEST)
    stub.chmod(0o755)
    calls = tmp_path / "calls.txt"
    env = {k: v for k, v in os.environ.items() if k not in PARENT_MAKE_VARIABLES}
    env["PATH"] = f"{stub.parent}{os.pathsep}{env['PATH']}"
    env["STUB_CALLS"] = str(calls)
    env["STUB_OUTCOMES"] = " ".join(outcomes)
    return env, calls


@pytest.mark.parametrize("failed_index", [None, 0, 1, 2, 3])
def test_social_security_processes_keep_reports_and_run_after_failures(
    tmp_path, groups, failed_index
):
    """Keep four isolated processes, including both synthetic input files."""
    report_option = "--junitxml=simulation-microsimulation.xml"
    microsimulation_commands = dry_run(
        "test-microsimulation-compatibility", f"PYTEST_ADDOPTS={report_option}"
    )
    assert len(microsimulation_commands) == 2
    input_target = "test-other-python-rest-social-security-inputs"
    input_commands = dry_run(input_target)
    input_groups = [
        groups[name]
        for name in ("social-security-inputs", "social-security-pia-ratio-inputs")
    ]
    assert input_commands == [["pytest", *group["args"]] for group in input_groups]
    commands = [*microsimulation_commands, *input_commands]
    assert len(commands) == 4
    reports = []
    process_files = {}
    for index, command in enumerate(microsimulation_commands):
        args = [report_option, *command[1:]]
        reports.append([a for a in args if a.startswith("--junitxml=")][-1])
        process_files[str(index)] = collected_files(
            [a for a in command[1:] if not a.startswith("--junitxml=")]
        )
    input_files = [
        "policyengine_us/tests/core/test_social_security_inputs.py",
        "policyengine_us/tests/core/test_ss_pia_ratio_inputs.py",
    ]
    for index, (command, file) in enumerate(zip(input_commands, input_files)):
        process_files[f"inputs-{index}"] = collected_files(command[1:])
        assert process_files[f"inputs-{index}"] == [file]
    spm, dataset = dry_run("test-spm-and-dataset", f"PYTEST_ADDOPTS={report_option}")
    assert [spm] == dry_run("test-other-python-spm")
    assert dataset[-1] == "--junitxml=simulation-dataset.xml"
    process_files["dataset"] = collected_files(dataset[1:-1])
    reference = collected_files([str(TESTS / "microsimulation"), *input_files])
    assert partition_problems(reference, process_files) == []
    assert all(
        fnmatch(report.split("=", 1)[1], "simulation-*.xml") for report in reports
    )
    for name, group in zip(
        ("social-security-inputs", "social-security-pia-ratio-inputs"), input_groups
    ):
        (input_report,) = [
            report for report in group["reports"] if report.endswith(".xml")
        ]
        assert input_report == f"{REPORT_DIR}/rest-python-{name}.xml"
        reports.append(f"--junitxml={input_report}")
    assert len(set(reports)) == 4

    outcomes = ["0"] * 4
    if failed_index is not None:
        outcomes[failed_index] = "1"
    env, calls = stub_environment(tmp_path, outcomes)
    env["PYTEST_ADDOPTS"] = report_option
    microsimulation_result = subprocess.run(
        ["make", "--no-print-directory", "test-microsimulation-compatibility"],
        cwd=REPO,
        env=env,
        capture_output=True,
        text=True,
    )
    env.pop("PYTEST_ADDOPTS")
    input_result = subprocess.run(
        ["make", "--no-print-directory", input_target],
        cwd=REPO,
        env=env,
        capture_output=True,
        text=True,
    )
    assert calls.read_text().splitlines() == ["|".join(c[1:]) for c in commands]
    assert (microsimulation_result.returncode != 0) == (failed_index in (0, 1))
    assert (input_result.returncode != 0) == (failed_index in (2, 3))


def scenario_outcomes(scenario, count):
    outcomes = ["0"] * count
    if scenario == "one-fails-one-killed":
        assert count >= 4, "need processes before and after the failures"
        outcomes[1] = "1"
        outcomes[3] = "killed"
    elif scenario == "all-fail":
        outcomes = ["killed"] + ["1"] * (count - 1)
    return outcomes


@pytest.mark.parametrize("scenario", ["one-fails-one-killed", "all-fail", "all-pass"])
def test_every_group_runs_and_any_failure_fails_the_target(tmp_path, groups, scenario):
    outcomes = scenario_outcomes(scenario, len(groups))
    env, calls = stub_environment(tmp_path, outcomes)
    result = subprocess.run(
        ["make", "--no-print-directory", "test-other-python-rest"],
        cwd=REPO,
        env=env,
        capture_output=True,
        text=True,
    )
    # Every group ran, with the arguments the dry runs above check.
    ran = ["|".join(spec["args"]) for spec in groups.values()]
    assert calls.read_text().splitlines() == ran
    failed = [group for group, outcome in zip(groups, outcomes) if outcome != "0"]
    assert (result.returncode != 0) == bool(failed), result.stdout + result.stderr
    if failed:
        # Both input report groups run inside the same existing Make target.
        failed_targets = dict.fromkeys(
            "social-security-inputs"
            if group == "social-security-pia-ratio-inputs"
            else group
            for group in failed
        )
        assert f"Failed Rest Python groups: {' '.join(failed_targets)}" in result.stdout


@pytest.mark.parametrize("scenario", ["one-fails-one-killed", "all-fail", "all-pass"])
def test_every_planned_process_runs_and_any_failure_fails_the_shard(tmp_path, scenario):
    processes = [
        {"name": f"g{i}", "group": f"g{i}", "files": [f"g{i}/test_a.py", "t b.py"]}
        for i in range(5)
    ]
    outcomes = scenario_outcomes(scenario, len(processes))
    env, calls = stub_environment(tmp_path, outcomes)
    env["REST_PYTHON_PROCESSES"] = json.dumps(processes)
    result = subprocess.run(
        [sys.executable, str(PLANNER), "run"],
        cwd=REPO,
        env=env,
        capture_output=True,
        text=True,
    )
    assert calls.read_text().splitlines() == [
        "|".join([*p["files"], "--maxfail=0"]) for p in processes
    ]
    failed = [p["name"] for p, outcome in zip(processes, outcomes) if outcome != "0"]
    assert (result.returncode != 0) == bool(failed), result.stdout + result.stderr
    if failed:
        assert f"Failed Rest Python groups: {' '.join(failed)}" in result.stdout


def test_a_shard_without_processes_fails(tmp_path):
    env, calls = stub_environment(tmp_path, [])
    for value in (None, "", "[]"):
        if value is None:
            env.pop("REST_PYTHON_PROCESSES", None)
        else:
            env["REST_PYTHON_PROCESSES"] = value
        result = subprocess.run(
            [sys.executable, str(PLANNER), "run"],
            cwd=REPO,
            env=env,
            capture_output=True,
            text=True,
        )
        assert result.returncode == 1, (value, result.stdout + result.stderr)
    assert not calls.exists()


def test_each_process_writes_its_own_reports_in_the_report_dir(monkeypatch):
    commands = []
    monkeypatch.setattr(
        shards.subprocess,
        "run",
        lambda command: (
            commands.append(command) or subprocess.CompletedProcess(command, 0)
        ),
    )
    processes = [
        {"name": "core-2", "group": "core", "files": ["core/test_a.py"]},
        {"name": "policy", "group": "policy", "files": ["p/test_b.py", "p/test_c.py"]},
    ]
    assert shards.run_processes(processes, ".") == 0
    assert commands == [
        [
            "/usr/bin/time",
            "-v",
            "-o",
            "./rest-python-core-2-resources.txt",
            "pytest",
            "core/test_a.py",
            "--maxfail=0",
            "--junitxml=./rest-python-core-2.xml",
        ],
        [
            "/usr/bin/time",
            "-v",
            "-o",
            "./rest-python-policy-resources.txt",
            "pytest",
            "p/test_b.py",
            "p/test_c.py",
            "--maxfail=0",
            "--junitxml=./rest-python-policy.xml",
        ],
    ]


def test_conftest_files_cannot_change_which_files_are_collected(old_command):
    """The listing skips conftest.py; that is exact only while no conftest.py
    the Rest groups load defines collection hooks, collect_ignore or plugins."""
    ignored = [
        REPO / arg.removeprefix("--ignore=")
        for arg in old_command
        if arg.startswith("--ignore=")
    ]
    conftests = [REPO / "conftest.py", REPO / "policyengine_us" / "conftest.py"]
    conftests += sorted(TESTS.rglob("conftest.py"))
    found = []
    for conftest in conftests:
        if not conftest.exists() or any(conftest.is_relative_to(p) for p in ignored):
            continue
        for node in ast.parse(conftest.read_text()).body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                names = [node.name]
            elif isinstance(node, ast.Assign):
                names = [t.id for t in node.targets if isinstance(t, ast.Name)]
            elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                names = [node.target.id]
            elif isinstance(node, (ast.Import, ast.ImportFrom)):
                names = [alias.asname or alias.name for alias in node.names]
            else:
                names = []
            found += [
                f"{conftest.relative_to(REPO)}: {name}"
                for name in names
                if name.startswith(("pytest_", "collect_ignore"))
            ]
    assert not found, (
        "These can change which files pytest collects, which the listing in "
        f"this guard does not see; make it load conftest files: {found}"
    )


def write_test_files(root, names):
    for name in names:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("def test_nothing():\n    pass\n")


def test_the_check_reports_a_file_outside_every_group(tmp_path):
    write_test_files(tmp_path, ["a/test_one.py", "b/test_two.py", "new/test_new.py"])
    reference = collected_files(["."], cwd=tmp_path)
    collected = {
        "a": collected_files(["a"], cwd=tmp_path),
        "b": collected_files(["b"], cwd=tmp_path),
    }
    assert partition_problems(reference, collected) == [
        "new/test_new.py is collected by no group"
    ]


def test_the_check_reports_a_file_in_two_groups(tmp_path):
    write_test_files(tmp_path, ["a/test_one.py", "b/test_two.py"])
    reference = collected_files([".", "--ignore=b"], cwd=tmp_path)
    collected = {
        "a": collected_files(["a"], cwd=tmp_path),
        "everything": collected_files(["."], cwd=tmp_path),
    }
    assert partition_problems(reference, collected) == [
        "a/test_one.py is collected by a, everything",
        "b/test_two.py is collected by everything but was not in the old "
        "single process",
    ]
