"""Check the import-time recursion limit and a deep formula chain (#12317)."""

import json
import math
import subprocess
import sys
from pathlib import Path

import pytest
from hypothesis import example, given, strategies as st


@given(recorded=st.integers(1_000, 20_000), current=st.integers(1_000, 20_000))
@example(recorded=1_000, current=1_000)
@example(recorded=20_000, current=3_000)
@example(recorded=1_000, current=5_000)
def test_recursion_limit_floor(recorded, current):
    from policyengine_us import _ensure_recursion_limit

    saved = sys.getrecursionlimit()
    try:
        sys.setrecursionlimit(current)
        _ensure_recursion_limit(recorded)
        assert sys.getrecursionlimit() == max(3_000, recorded, current)
    finally:
        sys.setrecursionlimit(saved)


# Start a fresh interpreter so pytest's own imports cannot mask a regression.
_IMPORT = """
import sys
from importlib import metadata
from pathlib import Path

try:
    jedi = metadata.version("jedi")
except metadata.PackageNotFoundError:
    jedi = "absent"

sys.setrecursionlimit(int(sys.argv[1]))
print("jedi", jedi, "before", sys.getrecursionlimit(), flush=True)
import policyengine_us

print("after", sys.getrecursionlimit(), flush=True)
assert Path(policyengine_us.__file__).resolve() == Path.cwd() / "policyengine_us/__init__.py"
"""

_WORKER = """
import json
import threading

# Three made-up households from #12317.
YEAR = 2027
situation = {
    "people": {
        "idaho_adult": {"age": {YEAR: 40}, "employment_income": {YEAR: 30_000}},
        "pension_client": {"age": {YEAR: 70}, "social_security_retirement": {YEAR: 6_000}},
        "pension_spouse": {"age": {YEAR: 55}, "employment_income": {YEAR: 3_000}},
        "parent": {"age": {YEAR: 30}, "employment_income": {YEAR: 20_000}},
        "child": {"age": {YEAR: 5}, "is_tax_unit_dependent": {YEAR: True}},
    },
    "tax_units": {
        "idaho_unit": {"members": ["idaho_adult"]},
        "pension_unit": {"members": ["pension_client", "pension_spouse"]},
        "parent_unit": {"members": ["parent", "child"]},
    },
    "spm_units": {
        "idaho_spm": {"members": ["idaho_adult"]},
        "pension_spm": {"members": ["pension_client", "pension_spouse"]},
        "parent_spm": {"members": ["parent", "child"]},
    },
    "families": {
        "idaho_family": {"members": ["idaho_adult"]},
        "pension_family": {"members": ["pension_client", "pension_spouse"]},
        "parent_family": {"members": ["parent", "child"]},
    },
    "marital_units": {
        "idaho_marital": {"members": ["idaho_adult"]},
        "pension_marital": {"members": ["pension_client", "pension_spouse"]},
        "parent_marital": {"members": ["parent"]},
        "child_marital": {"members": ["child"]},
    },
    "households": {
        "idaho": {"members": ["idaho_adult"], "state_code": {YEAR: "ID"}},
        "pension": {"members": ["pension_client", "pension_spouse"], "state_code": {YEAR: "CO"}},
        "parent": {"members": ["parent", "child"], "state_code": {YEAR: "CO"}},
    },
}

outcome = []

def calculate():
    try:
        sim = policyengine_us.Simulation(situation=situation)
        outcome.append(sim.calculate("household_tax", YEAR).tolist())
    except BaseException as exc:
        outcome.append(exc)

worker = threading.Thread(target=calculate)
worker.start()
worker.join()
result, = outcome
if isinstance(result, BaseException):
    print(type(result).__name__, str(result).partition("\\n")[0])
    sys.exit(1)
print(json.dumps(result, allow_nan=False))
"""


def _run_import(initial, expected, script=""):
    result = subprocess.run(
        [sys.executable, "-c", _IMPORT + script, str(initial)],
        cwd=Path(__file__).resolve().parents[3],
        capture_output=True,
        text=True,
        timeout=240,
    )
    print(result.stdout, result.stderr)
    assert result.returncode == 0, f"child exit {result.returncode}"
    lines = result.stdout.splitlines()
    assert f"after {expected}" in lines
    return lines


@pytest.mark.parametrize("initial, expected", [(1_000, 3_000), (20_000, 20_000)])
def test_import_recursion_limit(initial, expected):
    _run_import(initial, expected)


def test_household_tax_in_worker_thread():
    lines = _run_import(1_000, 3_000, _WORKER)
    values = json.loads(lines[-1])
    assert len(values) == 3
    assert all(math.isfinite(value) for value in values)
