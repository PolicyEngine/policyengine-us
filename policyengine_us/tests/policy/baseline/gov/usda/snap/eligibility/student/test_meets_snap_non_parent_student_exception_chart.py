"""On a chart over incomes, each person's Arkansas cash aid answer still counts.

The engine repeats the home for each point of the chart and adds the point's
number to each person's name.
"""

import pytest

from policyengine_us import Simulation

YEAR = 2025
POINTS = 3


def home(aunt_is_member, year):
    def person(age, person_id, member, **more):
        entries = {"age": age, "person_id": person_id, "ar_tea_unit_member": member}
        return {name: {year: value} for name, value in {**entries, **more}.items()}

    everybody = ["grandmother", "child", "aunt"]
    return {
        "people": {
            "grandmother": person(57, 1, not aunt_is_member),
            "child": person(13, 2, True, parent_1_id=8, parent_2_id=9),
            "aunt": person(
                29, 3, aunt_is_member, parent_1_id=1, is_full_time_college_student=True
            ),
        },
        "tax_units": {
            "family": {"members": ["grandmother", "child"]},
            "student": {"members": ["aunt"]},
        },
        "marital_units": {name: {"members": [name]} for name in everybody},
        "spm_units": {"family": {"members": everybody}},
        "households": {"home": {"members": everybody, "state_code": {year: "AR"}}},
    }


# The year can be entered as a number or as text.
@pytest.mark.parametrize("year", [YEAR, str(YEAR)])
@pytest.mark.parametrize(
    "aunt_is_member, snap",
    # 768 x 9 + 785 x 3 and 536 x 9 + 546 x 3, as in the YAML case without a chart.
    [(True, 9_267), (False, 6_462)],
)
def test_chart_finds_each_entered_member(aunt_is_member, snap, year):
    situation = home(aunt_is_member, year)
    wages = {"name": "employment_income", "period": YEAR, "count": POINTS}
    situation["axes"] = [[{**wages, "min": 0, "max": 1_200}]]
    simulation = Simulation(situation=situation)
    exception = simulation.calculate(
        "meets_snap_non_parent_student_exception", f"{YEAR}-01"
    )
    assert exception.tolist() == [False, False, aunt_is_member] * POINTS
    assert simulation.calculate("snap", YEAR)[0] == pytest.approx(snap)
