"""An entered result of SNAP's time limit stands for its own person only."""

import pytest

from policyengine_us import Simulation

YEAR = "2026"
MONTH = "2026-01"


# The entry can be for the month or for the year, as text or as a number.
@pytest.mark.parametrize("when", [MONTH, YEAR, int(YEAR)])
@pytest.mark.parametrize("answer", [False, True])
def test_entered_time_limit_result_stands_for_its_person(answer, when):
    people = {
        "parent_1": {
            "age": {YEAR: 43},
            "meets_snap_abawd_work_requirements": {when: answer},
        },
        "child_1": {"age": {YEAR: 15}},
        "parent_2": {"age": {YEAR: 43}},
        "child_2": {"age": {YEAR: 15}},
    }

    def homes(**entries):
        return {
            f"home_{number}": {
                "members": [f"parent_{number}", f"child_{number}"],
                **entries,
            }
            for number in (1, 2)
        }

    situation = {
        "people": people,
        "tax_units": homes(),
        "spm_units": homes(),
        "marital_units": {name: {"members": [name]} for name in people},
        "households": homes(state_code={YEAR: "AR"}),
    }
    meets = Simulation(situation=situation).calculate(
        "meets_snap_work_requirements_person", MONTH
    )
    # Both parents get cash aid beside a child of 15 and don't work.
    assert meets[[0, 2]].tolist() == [answer, True]
