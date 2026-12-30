import numpy as np
import pytest

from policyengine_us import Simulation

CYCLE = "de_tanf_earned_income_disregard_month"


def situation(*wages):
    data = {"people": {}, "spm_units": {}, "households": {}}
    for i, wage in enumerate(wages):
        parent, child = f"parent_{i}", f"child_{i}"
        data["people"][parent] = {
            "age": {2025: 35, 2026: 36},
            "employment_income_before_lsr": {2026: 12 * wage},
        }
        data["people"][child] = {"age": {2025: 9, 2026: 10}}
        data["spm_units"][f"family_{i}"] = {
            "members": [parent, child],
            "receives_tanf": {2026: True},
        }
        data["households"][f"home_{i}"] = {
            "members": [parent, child],
            "state_code": {2025: "DE", 2026: "DE"},
        }
    return data


# DSSM 4004.2 and 4008. Need = 75% of $21,640 / 12 = $1,352.50.
# Drop cents from half the gap, capped at $270 ($324 from October).
# At $1,210, month 13 leaves $1,120 countable, so $116 x 12 = $1,392.
# Starting at 1 gives four capped grants and eight at ($1,352.50 - $1,090)
# / 2 rounded down, or 4 x $270 + 8 x $131 = $2,128.
# At $1,800, ($1,800 - $90 - $30) x 2/3 = $1,120. Starting at 3
# leaves two grants of $116, then countable wages exceed need.
@pytest.mark.parametrize(
    "wage, period, month, expected",
    [
        (1_210, "2026-01", 13, 1_392),
        (1_210, "2026", 13, 1_392),
        (1_210, "2026", 1, 2_128),
        (1_800, "2026", 3, 232),
        (1_380, "2026-01", 13, 372),  # ($1,352.50 - $1,290) / 2 -> $31 x 12.
    ],
)
def test_record_added_after_build(wage, period, month, expected):
    simulation = Simulation(situation=situation(wage))
    simulation.set_input(CYCLE, period, np.array([month, 0]))
    assert simulation.calculate("de_tanf", 2026).tolist() == [expected]


@pytest.mark.parametrize(
    "records, expected",
    [([13, 0, 0, 0], [1_392, 2_128]), ([0, 0, 13, 0], [2_128, 1_392])],
)
def test_one_late_record_only_affects_its_family(records, expected):
    simulation = Simulation(situation=situation(1_210, 1_210))
    simulation.set_input(CYCLE, "2026-01", np.array(records))
    assert simulation.calculate("de_tanf", 2026).tolist() == expected


def test_household_record_takes_priority_over_possible_padding():
    data = situation(1_800, 1_210)
    data["people"]["parent_0"][CYCLE] = {"2026-01": 1}
    simulation = Simulation(situation=data)
    simulation.set_input(CYCLE, "2026-01", np.array([1, 0, 13, 0]))
    # The first family gets 4 x $116. The second gets $2,128 because its
    # stored 13 could be padding. Entering 13 in that household's own row
    # settles it and gives the manual's $1,392.
    assert simulation.calculate("de_tanf", 2026).tolist() == [464, 2_128]


def test_record_supplied_by_axis():
    data = situation(1_210)
    data["axes"] = [
        [dict(name=CYCLE, period="2026-01", index=0, min=1, max=13, count=2)]
    ]
    simulation = Simulation(situation=data)
    assert simulation.calculate("de_tanf", 2026).tolist() == [2_128, 1_392]
