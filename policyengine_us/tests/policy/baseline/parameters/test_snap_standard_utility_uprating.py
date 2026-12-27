"""SNAP utility allowances after each state's last published amount."""

from pathlib import Path

import pytest
import yaml

from policyengine_us.system import system

FOLDER = Path(__file__).parents[4] / (
    "parameters/gov/usda/snap/income/deductions/utility"
)
SNAP = system.parameters.gov.usda.snap
UTILITY = SNAP.income.deductions.utility
STANDARD = UTILITY.standard
LIMITED_BY_SIZE = UTILITY.limited.by_household_size.amount
SINGLE_BY_SIZE = UTILITY.single.by_household_size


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
        ("standard/main.yaml", STANDARD.main),
        (
            "standard/by_household_size/amount.yaml",
            STANDARD.by_household_size.amount,
        ),
        ("limited/main.yaml", UTILITY.limited.main),
        ("single/electricity.yaml", UTILITY.single.electricity),
        ("single/gas_and_fuel.yaml", UTILITY.single.gas_and_fuel),
        ("single/phone.yaml", UTILITY.single.phone),
        ("single/sewage.yaml", UTILITY.single.sewage),
        ("single/trash.yaml", UTILITY.single.trash),
        ("single/water.yaml", UTILITY.single.water),
        ("limited/by_household_size/amount.yaml", LIMITED_BY_SIZE),
        (
            "single/by_household_size/electricity.yaml",
            SINGLE_BY_SIZE.electricity,
        ),
        (
            "single/by_household_size/gas_and_fuel.yaml",
            SINGLE_BY_SIZE.gas_and_fuel,
        ),
        ("single/by_household_size/water.yaml", SINGLE_BY_SIZE.water),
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


# Amounts by household size, worked by hand from the June CPI-U index: 322.561
# for fiscal 2026, 333.952 for fiscal 2027 and 342.578 for fiscal 2028.
@pytest.mark.parametrize(
    "node, region, size, fy2026, fy2027, fy2028",
    [
        # Arizona's $208 for fiscal 2027 is published and stored.
        # 208 * 342.578 / 333.952 = 213.37.
        (LIMITED_BY_SIZE, "AZ", 5, 201, 208, 213),
        # 518 * 333.952 / 322.561 = 536.29; 518 * 342.578 / 322.561 = 550.15.
        # From the published 536: 536 * 342.578 / 333.952 = 549.84.
        (LIMITED_BY_SIZE, "NC", 4, 518, 536, 550),
        # 162 * 333.952 / 322.561 = 167.72; 162 * 342.578 / 322.561 = 172.05.
        (LIMITED_BY_SIZE, "TN", 4, 162, 168, 172),
        # 376 * 333.952 / 322.561 = 389.28; 376 * 342.578 / 322.561 = 399.33.
        (SINGLE_BY_SIZE.electricity, "HI", 3, 376, 389, 399),
        (SINGLE_BY_SIZE.gas_and_fuel, "HI", 3, 376, 389, 399),
        # 83 * 333.952 / 322.561 = 85.93; 83 * 342.578 / 322.561 = 88.15.
        (SINGLE_BY_SIZE.water, "HI", 3, 83, 86, 88),
        # 193 * 333.952 / 322.561 = 199.82; 193 * 342.578 / 322.561 = 204.98.
        (SINGLE_BY_SIZE.electricity, "GU", 1, 193, 200, 205),
        # 37 * 333.952 / 322.561 = 38.31; 37 * 342.578 / 322.561 = 39.30.
        (SINGLE_BY_SIZE.gas_and_fuel, "GU", 1, 37, 38, 39),
        # 39 * 333.952 / 322.561 = 40.38; 39 * 342.578 / 322.561 = 41.42.
        (SINGLE_BY_SIZE.water, "GU", 1, 39, 40, 41),
    ],
)
def test_amounts_by_household_size_grow(node, region, size, fy2026, fy2027, fy2028):
    amount = node.children[region].children[str(size)]
    assert amount("2026-09-30") == fy2026
    assert amount("2026-10-01") == fy2027
    assert amount("2027-09-30") == fy2027
    assert amount("2027-10-01") == fy2028


@pytest.mark.parametrize(
    "size, before, after",
    [
        (1, 392, 406),
        (2, 431, 446),
        (3, 474, 491),
        (4, 518, 536),
        (5, 564, 584),
        (10, 564, 584),
    ],
)
def test_growth_method_matches_north_carolina_limited_amounts_for_fy2027(
    size, before, after
):
    # North Carolina FNS 360, Change #04-2026, page 1. The growth is worked out
    # here, so this checks the method whether or not the file has the amounts.
    parameter = LIMITED_BY_SIZE.children["NC"].children[str(size)]
    assert parameter("2025-10-01") == before
    assert parameter("2026-10-01") == after
    growth = SNAP.uprating("2026-10-01") / SNAP.uprating("2025-10-01")
    assert round(before * growth) == after


@pytest.mark.parametrize(
    "date, amount",
    [
        ("2022-09-30", 77),
        # Income Maintenance Manual, chapter 4, Appendix B, pages 243 and 244.
        ("2022-10-01", 74),
        ("2023-10-01", 79),
        ("2024-10-01", 86),
        ("2025-10-01", 88),
        ("2026-09-30", 88),
        ("2026-10-01", 91),
    ],
)
def test_west_virginia_phone_amount_is_its_one_utility_standard(date, amount):
    assert UTILITY.single.phone.children["WV"](date) == amount
    # West Virginia publishes the same standard for each utility.
    for utility in ("electricity", "gas_and_fuel", "water", "sewage", "trash"):
        other = UTILITY.single.children[utility].children["WV"](date)
        assert other == amount
