"""Per-subdir batching must not pack more reform combos than one subprocess holds.

The batcher's per-subdir mode gives each proposal folder its own subprocess.
A folder whose distinct reform combos exceed MAX_BATCH_COMBO_WEIGHT must be
packed by combo weight instead: policyengine-core caches one full system per
combo for the life of the subprocess, and congress/tlaib (weight 8.25) peaked
at 15.0 GB on the 16 GB CI runner at main, leaving no headroom; a branch run
of the same batch produced no output for 39 minutes before CI killed it.
"""

import importlib.util
import sys
from functools import cache
from pathlib import Path

import yaml
import pytest

BATCHER = Path(__file__).resolve().parents[1] / "test_batched.py"
SPEC = importlib.util.spec_from_file_location("test_batched", BATCHER)
batched = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(batched)


def _write_cases(path: Path, reforms: list) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    cases = [
        {
            "name": f"{path.stem} {reform}",
            "period": 2026,
            "reforms": reform,
            "input": {"people": {"person": {"age": 30}}},
            "output": {"age": 30},
        }
        for reform in reforms
    ]
    path.write_text(yaml.safe_dump(cases))


def test_light_subdir_stays_one_batch(tmp_path):
    _write_cases(tmp_path / "light" / "a.yaml", ["reform_1"])
    _write_cases(tmp_path / "light" / "b.yaml", ["reform_1", "reform_2"])
    assert batched.subdir_batches(tmp_path / "light") == [[str(tmp_path / "light")]]


def test_heavy_subdir_is_packed_by_combo_weight(tmp_path):
    heavy = tmp_path / "heavy"
    _write_cases(heavy / "a.yaml", ["r1", "r2", "r3", "r4"])
    _write_cases(heavy / "b.yaml", ["r5", "r6"])
    _write_cases(heavy / "nested" / "c.yaml", ["r7"])
    _write_cases(heavy / "nested" / "d.yaml", ["r7", "r8"])
    batches = batched.subdir_batches(heavy)
    assert batches == [
        [str(heavy / "a.yaml")],
        [
            str(heavy / "b.yaml"),
            str(heavy / "nested" / "c.yaml"),
            str(heavy / "nested" / "d.yaml"),
        ],
    ]
    for batch in batches:
        combos: set = set()
        for file in batch:
            combos |= set(batched.file_reform_combos(Path(file)))
        assert batched.combo_weight(frozenset(combos)) <= batched.MAX_BATCH_COMBO_WEIGHT


def test_per_subdir_mode_splits_only_heavy_folders(tmp_path):
    _write_cases(tmp_path / "light" / "a.yaml", ["r1"])
    _write_cases(tmp_path / "heavy" / "a.yaml", ["r1", "r2", "r3", "r4"])
    _write_cases(tmp_path / "heavy" / "b.yaml", ["r5", "r6"])
    _write_cases(tmp_path / "root.yaml", ["r9"])
    batches = batched.split_into_batches(tmp_path, 2, mode="per-subdir")
    assert batches == [
        [str(tmp_path / "heavy" / "a.yaml")],
        [str(tmp_path / "heavy" / "b.yaml")],
        [str(tmp_path / "light")],
        [str(tmp_path / "root.yaml")],
    ]


def test_heavy_subdir_keeps_yml_files(tmp_path):
    heavy = tmp_path / "heavy"
    _write_cases(heavy / "a.yaml", ["r1", "r2", "r3", "r4"])
    _write_cases(heavy / "b.yaml", ["r5", "r6"])
    _write_cases(heavy / "nested" / "must_run.yml", ["r7"])
    batches = batched.subdir_batches(heavy)
    files = [file for batch in batches for file in batch]
    assert files == [
        str(heavy / "a.yaml"),
        str(heavy / "b.yaml"),
        str(heavy / "nested" / "must_run.yml"),
    ]


@pytest.mark.parametrize("mode", ["per-file", "per-subdir", "auto"])
def test_explicit_batches_keep_both_yaml_extensions(tmp_path, mode):
    _write_cases(tmp_path / "a.yaml", ["r1"])
    _write_cases(tmp_path / "b.yml", ["r2"])
    batches = batched.split_into_batches(tmp_path, 2, mode=mode)
    assert sorted(file for batch in batches for file in batch) == [
        str(tmp_path / "a.yaml"),
        str(tmp_path / "b.yml"),
    ]
    assert batched.count_yaml_files(tmp_path) == 2


@pytest.mark.parametrize(
    "relative",
    ["policy/contrib", "contrib/states", "reform", "gov/states", "arbitrary"],
)
def test_auto_path_routes_keep_root_yml_files(tmp_path, relative):
    root = tmp_path / relative
    _write_cases(root / "a.yaml", ["r1"])
    _write_cases(root / "b.yml", ["r2"])
    batches = batched.split_into_batches(root, 2)
    assert sorted(file for batch in batches for file in batch) == [
        str(root / "a.yaml"),
        str(root / "b.yml"),
    ]


def test_exclusion_preserves_yml_outside_excluded_directory(tmp_path):
    _write_cases(tmp_path / "exclude_me" / "a.yml", ["r1"])
    _write_cases(tmp_path / "b.yml", ["r2"])
    assert batched.split_into_batches(tmp_path, 2, exclude=["exclude_me"]) == [
        [str(tmp_path / "b.yml")]
    ]


def _shards(root, batches, count):
    return [batched.shard_batches(root, batches, i, count) for i in range(1, count + 1)]


def test_state_minutes_name_existing_folders():
    for name, minutes in batched.STATE_MINUTES.items():
        assert (batched.BASELINE_STATES / name).is_dir(), name
        assert minutes > 0, name


def test_state_shards_cover_every_batch_once_in_order(monkeypatch):
    # Name the folder as CI does, from the repository root.
    monkeypatch.chdir(BATCHER.parents[2])
    root = Path("policyengine_us/tests/policy/baseline/gov/states")
    # Reading all 6,000 files takes a minute or more, and only decides how many
    # batches a folder has. The next test covers a folder with several.
    monkeypatch.setattr(batched, "file_reform_combos", lambda file: frozenset())
    monkeypatch.setattr(batched, "count_yaml_files", cache(batched.count_yaml_files))
    batches = batched.split_into_batches(root, 2, mode="per-subdir")
    plans = {n: _shards(root, batches, n) for n in range(1, 9)}

    iterdir = Path.iterdir
    monkeypatch.setattr(
        Path, "iterdir", lambda p: iter(sorted(iterdir(p), reverse=True))
    )
    reversed_batches = batched.split_into_batches(root, 2, mode="per-subdir")
    for n, shards in plans.items():
        assert sorted(batch for shard in shards for batch in shard) == sorted(batches)
        for shard in shards:
            assert shard == [batch for batch in batches if batch in shard]
        assert _shards(root, reversed_batches, n) == shards

    loads = [sum(batched.state_batch_minutes(root, shard)) for shard in plans[5]]
    assert max(loads) <= 1.1 * sum(loads) / 5, loads


def test_state_shards_split_folder_time_and_estimate_new_files(tmp_path, monkeypatch):
    monkeypatch.setattr(batched, "BASELINE_STATES", tmp_path)
    # The three measured folders take 4, 1 and 10 minutes per file.
    monkeypatch.setattr(
        batched, "STATE_MINUTES", {"aa": 12, "bb": 1, "cc": 10, "gone": 90}
    )
    _write_cases(tmp_path / "aa/a.yaml", ["r1", "r2", "r3", "r4"])
    _write_cases(tmp_path / "aa/b.yaml", ["r5", "r6"])
    _write_cases(tmp_path / "aa/nested/c.yml", ["r7"])
    for name in (
        "bb/a.yaml",
        "cc/a.yaml",
        "new/a.yaml",
        "new/b.yml",
        "a.yaml",
        "b.yml",
    ):
        _write_cases(tmp_path / name, ["r1"])
    batches = batched.split_into_batches(tmp_path, 2, mode="per-subdir")
    assert batched.state_batch_minutes(tmp_path, batches) == [4, 8, 1, 10, 8, 8]
    first, second, small, big, new, loose = batches
    assert _shards(tmp_path, batches, 2) == [[small, big, loose], [first, second, new]]
    # Equal times go in batch order, and the last shard has nothing to run.
    assert _shards(tmp_path, batches, 7) == [
        [big],
        [second],
        [new],
        [loose],
        [first],
        [small],
        [],
    ]


@pytest.mark.parametrize("relative", ["policy/contrib/states", "gov/states", "other"])
def test_other_paths_keep_the_stride(tmp_path, relative):
    batches = [[str(i)] for i in range(10)]
    assert _shards(tmp_path / relative, batches, 3) == [batches[i::3] for i in range(3)]


def test_the_state_folder_under_another_name_is_one_batch(tmp_path, monkeypatch):
    monkeypatch.setattr(batched, "BASELINE_STATES", tmp_path)
    _write_cases(tmp_path / "ca/a.yaml", ["r1"])
    # A relative root: the batcher also looks for words in the folder's name.
    monkeypatch.chdir(tmp_path)
    root = Path("ca/..")
    batches = batched.split_into_batches(root, 1)
    assert batches == [[str(root)]]
    assert _shards(root, batches, 2) == [batches, []]


@pytest.mark.parametrize("failing", (None, "bb"))
# By time, bb runs in the second shard. By position it runs in the third.
@pytest.mark.parametrize("states, bb_exits", ((True, [0, 1, 0]), (False, [0, 0, 1])))
def test_the_command_runs_every_file_in_one_shard(
    tmp_path, monkeypatch, states, bb_exits, failing
):
    if states:
        monkeypatch.setattr(batched, "BASELINE_STATES", tmp_path)
    _write_cases(tmp_path / "aa/a.yaml", ["r1", "r2", "r3", "r4"])
    _write_cases(tmp_path / "aa/b.yaml", ["r5", "r6"])
    for name in ("bb/a.yaml", "ca/a.yaml", "ca/b.yml", "new/a.yaml", "loose.yaml"):
        _write_cases(tmp_path / name, ["r1"])
    ran = []

    def run_batch(paths, *args, **kwargs):
        for path in map(Path, paths):
            ran.extend(batched.yaml_files(path) if path.is_dir() else [path])
        status = "failed" if Path(paths[0]).name == failing else "passed"
        return {"status": status, "elapsed": 0.0}

    monkeypatch.setattr(batched, "run_batch", run_batch)
    monkeypatch.delenv(batched.WORKERS_ENV, raising=False)
    monkeypatch.chdir(BATCHER.parents[2])
    exits = []
    for shard in ("1/3", "2/3", "3/3"):
        command = [str(BATCHER), str(tmp_path), "--mode", "per-subdir"]
        monkeypatch.setattr(sys, "argv", [*command, "--shard", shard])
        with pytest.raises(SystemExit) as stopped:
            batched.main()
        exits.append(stopped.value.code)
    assert sorted(ran) == batched.yaml_files(tmp_path)
    assert exits == (bb_exits if failing else [0, 0, 0])
