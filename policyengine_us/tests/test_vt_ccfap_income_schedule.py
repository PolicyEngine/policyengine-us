"""Vermont's March 22, 2026 CCFAP income schedule, a cent on both sides of each row.

The Child Development Division prints the most gross income a month for each
weekly family share (https://dcf.vermont.gov/benefits/ccfap/income-guidelines).
Income at a printed level takes that row's share, and one more cent takes the
next row's. A cent above the last row ends eligibility. 33 V.S.A. 3512(a)(2)
sets two levels at an exact share of the poverty guideline, which governs where
the printed dollar rounds below it: no co-payment through 175 percent, and
eligibility through 575 percent.
"""

import pytest

from policyengine_us import Simulation

YEAR, MONTH = 2026, "2026-06"
SHARES = [0, *range(50, 426, 25)]
# Monthly dollars from 175 to 575 percent of the guideline, in steps of 25. The
# schedule's 150 percent row has the same $0 share as its 175 percent row.
# fmt: off
PRINTED = {
    3: [3984, 4553, 5123, 5692, 6261, 6830, 7399, 7968, 8538, 9107, 9676, 10245,
        10814, 11383, 11953, 12522, 13091],
    4: [4813, 5500, 6188, 6875, 7563, 8250, 8938, 9625, 10313, 11000, 11688, 12375,
        13063, 13750, 14438, 15125, 15813],
    5: [5641, 6447, 7253, 8058, 8864, 9670, 10476, 11282, 12088, 12893, 13699, 14505,
        15311, 16117, 16923, 17728, 18534],
    6: [6469, 7393, 8318, 9242, 10166, 11090, 12014, 12938, 13863, 14787, 15711,
        16635, 17559, 18483, 19408, 20332, 21256],
}
# fmt: on
# Yearly cents at exactly 175 and 575 percent of the 2026 guideline for 3 to 6
# people: $27,320, $33,000, $38,680 and $44,360.
EXACT = {
    3: (4_781_000, 15_709_000),
    4: (5_775_000, 18_975_000),
    5: (6_769_000, 22_241_000),
    6: (7_763_000, 25_507_000),
}


def simulate(families):
    """Families of (size, yearly cents of each earner), side by side."""
    people, units = {}, {}
    for number, (size, earners) in enumerate(families):
        members = [f"person_{number}_{i}" for i in range(size)]
        units[f"unit_{number}"] = members
        for i, name in enumerate(members):
            people[name] = {"age": {YEAR: 35 if i < 2 else 4}}
            if i < len(earners):
                people[name]["employment_income"] = {YEAR: earners[i] / 100}
    simulation = Simulation(
        situation={
            "people": people,
            "spm_units": {name: {"members": m} for name, m in units.items()},
            "households": {
                name: {"members": m, "state_code": {YEAR: "VT"}}
                for name, m in units.items()
            },
        }
    )
    shares = simulation.calculate("vt_ccfap_family_share", MONTH) * 12 / 52
    return shares, simulation.calculate("vt_ccfap_income_eligible", MONTH)


@pytest.mark.parametrize("earners", [1, 2])
@pytest.mark.parametrize("size", PRINTED)
def test_each_row_ends_at_its_printed_level(size, earners):
    levels = [level * 12 * 100 for level in PRINTED[size]]
    levels[0] = max(levels[0], EXACT[size][0])
    levels[-1] = max(levels[-1], EXACT[size][1])
    families, expected = [], []
    for row, level in enumerate(levels):
        for cents in (-1, 0, 1):
            income = level + cents
            # Two unequal earners, each small enough for a 32-bit input to keep
            # its cents.
            first = income if earners == 1 else income // 2 + 123_437
            families.append((size, [first, income - first][:earners]))
            above = cents > 0
            is_last = row == len(levels) - 1
            expected.append(
                (SHARES[row if is_last else row + above], not (above and is_last))
            )
    shares, eligible = simulate(families)
    assert [
        (round(float(share)), bool(flag)) for share, flag in zip(shares, eligible)
    ] == expected


def test_smaller_and_larger_families_read_the_columns_for_three_and_six():
    # $60,000 is in the $75 row for 3 or less. $111,440 is in the $125 row for 6
    # or more. $97,510 is 175 percent of the guideline for eight people.
    families = [
        (2, [6_000_000]),
        (3, [6_000_000]),
        (6, [11_144_000]),
        (8, [11_144_000]),
        (8, [9_751_000]),
        (8, [9_751_100]),
    ]
    shares, _ = simulate(families)
    assert [round(float(share)) for share in shares] == [75, 75, 125, 125, 0, 75]
