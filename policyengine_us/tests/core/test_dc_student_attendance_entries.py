"""Full-time attendance that is supplied after a D.C. household is built."""

import numpy as np
import pytest

from policyengine_us import Simulation

YEAR = "2026"
MONTH = "2026-06"


def _simulation(axes=None):
    situation = {
        "people": {
            "caretaker": {"age": {YEAR: 45}},
            "student": {
                "age": {YEAR: 18},
                "is_in_secondary_school": {YEAR: True},
                "is_tax_unit_dependent": {YEAR: True},
            },
        },
        "tax_units": {"return": {"members": ["caretaker", "student"]}},
        "spm_units": {"family": {"members": ["caretaker", "student"]}},
        "households": {
            "home": {
                "members": ["caretaker", "student"],
                "state_code": {YEAR: "DC"},
            }
        },
    }
    if axes:
        situation["axes"] = axes
    return Simulation(situation=situation)


@pytest.mark.parametrize("full_time", [False, True])
def test_attendance_set_after_construction(full_time):
    simulation = _simulation()
    simulation.set_input("is_full_time_student", YEAR, np.array([False, full_time]))
    assert simulation.calculate("dc_pap_eligible_child", MONTH)[1] == full_time


def test_attendance_varied_only_by_a_chart():
    axis = {
        "name": "is_full_time_student",
        "index": 1,
        "min": 0,
        "max": 1,
        "count": 2,
        "period": YEAR,
    }
    simulation = _simulation([[axis]])
    result = simulation.calculate("dc_pap_eligible_child", MONTH)
    assert result.reshape(2, 2)[:, 1].tolist() == [False, True]


def test_attendance_without_an_entry():
    assert _simulation().calculate("dc_pap_eligible_child", MONTH)[1]
