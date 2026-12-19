import pytest
from numpy.testing import assert_array_equal

from policyengine_us import Simulation

YEAR = "2026"
MONTH = "2026-01"
PAYMENT = "ne_child_care_subsidy"
ATTENDANCE = "childcare_attending_days_per_month"
ATTENDANCE_REPORTED = "ne_child_care_subsidy_attendance_reported"
CHARGE = "pre_subsidy_childcare_expenses"
CHARGE_REPORTED = "ne_child_care_subsidy_charge_reported"


@pytest.mark.parametrize("mask_first", [True, False], ids=["mask-first", "mask-last"])
@pytest.mark.parametrize(
    "variable, values, report, mask, payments",
    [
        (CHARGE, [0, 120], CHARGE_REPORTED, [False, True], [100, 10]),
        (ATTENDANCE, [1, 0], ATTENDANCE_REPORTED, [True, False], [39, 100]),
    ],
    ids=["charge", "attendance"],
)
def test_flat_reporting_masks_in_either_order(
    mask_first, variable, values, report, mask, payments
):
    inputs = {
        "age": {YEAR: [4, 4]},
        "state_code": {YEAR: ["NE", "NE"]},
        "childcare_hours_per_day": {YEAR: [8, 8]},
        "ne_child_care_subsidy_location": {MONTH: ["RURAL", "RURAL"]},
        "ne_child_care_subsidy_provider_type": {MONTH: ["CENTER", "CENTER"]},
        "ne_child_care_subsidy_eligible": {MONTH: [True, True]},
        "ne_child_care_subsidy_family_fee": {MONTH: [0, 0]},
        "spm_unit_pre_subsidy_childcare_expenses": {YEAR: [1_200, 1_200]},
    }
    tracked_inputs = [(variable, {YEAR: values}), (report, {YEAR: mask})]
    if mask_first:
        tracked_inputs.reverse()
    simulation = Simulation(situation={**inputs, **dict(tracked_inputs)})

    payment = simulation.calculate(PAYMENT, MONTH)
    assert_array_equal(
        simulation.calculate(report, YEAR), mask, err_msg=f"Observed payments {payment}"
    )
    assert_array_equal(payment, payments)


@pytest.mark.parametrize("group_type", [list, tuple])
@pytest.mark.parametrize(
    "variable, maximum, mask, payments",
    [
        ("employment_income", 100, [False, False, False, False], [200, 200]),
        (ATTENDANCE, 1, [True, False, True, False], [100, 139]),
    ],
    ids=["unrelated", "attendance"],
)
def test_axis_groups_accept_lists_and_tuples(
    group_type, variable, maximum, mask, payments
):
    children = ["varied", "omitted"]
    simulation = Simulation(
        situation={
            "people": {
                child: {
                    "age": {YEAR: 4},
                    "childcare_hours_per_day": {YEAR: 8},
                    "ne_child_care_subsidy_provider_type": {MONTH: "CENTER"},
                }
                for child in children
            },
            "spm_units": {
                "unit": {
                    "members": children,
                    "spm_unit_pre_subsidy_childcare_expenses": {YEAR: 2_400},
                    "ne_child_care_subsidy_eligible": {MONTH: True},
                    "ne_child_care_subsidy_family_fee": {MONTH: 0},
                }
            },
            "households": {
                "home": {
                    "members": children,
                    "state_code": {YEAR: "NE"},
                    "ne_child_care_subsidy_location": {MONTH: "RURAL"},
                }
            },
            "axes": [
                group_type(
                    [
                        {
                            "name": variable,
                            "count": 2,
                            "min": 0,
                            "max": maximum,
                            "period": YEAR,
                        }
                    ]
                )
            ],
        }
    )

    assert_array_equal(simulation.calculate(variable, YEAR), [0, 0, maximum, 0])
    assert_array_equal(simulation.calculate(ATTENDANCE_REPORTED, YEAR), mask)
    assert_array_equal(simulation.calculate(PAYMENT, MONTH), payments)
