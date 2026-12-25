"""SNAP standard utility allowances after each state's last published amount."""

from pathlib import Path

import pytest
import yaml

from policyengine_us.system import system

FOLDER = Path(__file__).parents[4] / (
    "parameters/gov/usda/snap/income/deductions/utility/standard"
)
SNAP = system.parameters.gov.usda.snap
STANDARD = SNAP.income.deductions.utility.standard


def leaves(content, node, path=()):
    """Each allowance's path, encoded values and loaded parameter."""
    for key, value in content.items():
        if key in ("description", "metadata"):
            continue
        child = node.children[str(key)]
        if hasattr(child, "children"):
            yield from leaves(value, child, (*path, str(key)))
        else:
            encoded = {
                str(date): entry["value"] if isinstance(entry, dict) else entry
                for date, entry in value.items()
            }
            yield "/".join((*path, str(key))), encoded, child


def allowances():
    for file, node in (
        ("main.yaml", STANDARD.main),
        ("by_household_size/amount.yaml", STANDARD.by_household_size.amount),
    ):
        content = yaml.safe_load((FOLDER / file).read_text())
        for path, encoded, parameter in leaves(content, node):
            yield pytest.param(encoded, parameter, id=f"{file}:{path}")


@pytest.mark.parametrize("encoded, parameter", allowances())
def test_published_amounts_stay_and_later_years_grow(encoded, parameter):
    for date, amount in encoded.items():
        assert parameter(date) == amount
    last = max(encoded)
    # Every allowance has an amount for fiscal year 2026, so growth never fills
    # in a year that a state has published.
    assert last >= "2025-10-01"
    assert parameter("2026-09-30") == encoded[max(d for d in encoded if d < "2026-10")]
    for year in range(2026, 2036):
        date = f"{year}-10-01"
        if date <= last:
            continue
        grown = encoded[last] * SNAP.uprating(date) / SNAP.uprating(last)
        assert parameter(date) == int(parameter(date))
        assert abs(parameter(date) - grown) <= 0.5


@pytest.mark.parametrize(
    "region, date, amount",
    [
        # California: CDSS ACIN I-40-26, page 3. The 2028 amount grows from
        # $686; growing from the earlier $663 would give $721.
        ("CA", "2026-09-30", 663),
        ("CA", "2026-10-01", 686),
        ("CA", "2028-10-01", 720),
        # Wisconsin: DHS Operations Memos 25-13 and 26-30.
        ("WI", "2026-04-30", 553),
        ("WI", "2026-05-01", 870),
        ("WI", "2026-09-30", 870),
        # Wisconsin: DHS Operations Memo 26-32, page 3. Growing from $870
        # would give $901.
        ("WI", "2026-10-01", 930),
    ],
)
def test_amounts_that_change_off_the_usual_date(region, date, amount):
    assert STANDARD.main.children[region](date) == amount


@pytest.mark.parametrize(
    "region, before, after",
    [
        # Maryland Action Transmittals 26-05, page 4, and 27-06, page 5.
        ("MD", 572, 592),
        # Oregon Transmittal OEP-PT-26-033, page 3.
        ("OR", 515, 533),
        # Pennsylvania SNAP Handbook, chapter 560, Appendix A.
        ("PA", 857, 887),
    ],
)
def test_growth_method_matches_amounts_states_published_for_fy2027(
    region, before, after
):
    # The file has both amounts, so this checks the method alone.
    parameter = STANDARD.main.children[region]
    assert parameter("2025-10-01") == before
    assert parameter("2026-10-01") == after
    growth = SNAP.uprating("2026-10-01") / SNAP.uprating("2025-10-01")
    assert round(before * growth) == after


def test_north_carolina_limited_allowance_agrees_across_both_files():
    """limited/main.yaml repeats North Carolina's one-person amount."""
    limited = SNAP.income.deductions.utility.limited
    one = limited.by_household_size.amount.children["NC"].children["1"]
    # limited/main.yaml has $331 for October 2022, where the by-size file has
    # $339. The model reads only the by-size file for North Carolina.
    for year in range(2023, 2027):
        date = f"{year}-10-01"
        assert limited.main.children["NC"](date) == one(date)


def test_household_size_states_agree_across_both_files():
    """main.yaml repeats the one-person amount of the by-size states."""
    for region in STANDARD.by_household_size.states("2028-10-01"):
        one = STANDARD.by_household_size.amount.children[region].children["1"]
        for year in range(2025, 2036):
            date = f"{year}-10-01"
            assert STANDARD.main.children[region](date) == one(date)
