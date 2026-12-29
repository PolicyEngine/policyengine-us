"""Monthly pay provenance across Core chart expansion and later writes."""

import numpy as np
import pytest

from policyengine_us import Simulation


PAY = "ut_ccap_employment_pay"
PROFIT = "ut_ccap_self_employment_profit"
MONTH = "2026-10"


def _families(source, names):
    situation = {"people": {}, "spm_units": {}, "households": {}}
    for name in names:
        members = [name, name + "_child"]
        worker = {
            "age": {2026: 30},
            "own_children_in_household": {2026: 1},
            "weekly_hours_worked_before_lsr": {2026: 40 if source == PAY else 21},
        }
        if source == PAY:
            worker.update(
                employment_income={2026: 30_000}, ut_ccap_employment_hours={MONTH: 173}
            )
        else:
            worker.update(
                self_employment_income={2026: 10_000},
                ut_ccap_self_employment_hours={
                    "2026-07": 93,
                    "2026-08": 93,
                    "2026-09": 90,
                },
                ut_ccap_self_employment_profit={"2026-07": 700, "2026-09": 700},
            )
        situation["people"][name] = worker
        situation["people"][members[1]] = {
            "age": {2026: 3},
            "childcare_days_per_week": {2026: 5},
            "childcare_hours_per_day": {2026: 8},
            "ut_ccap_provider_type": {MONTH: "LICENSED_CENTER"},
        }
        situation["spm_units"][name] = {
            "members": members,
            "spm_unit_pre_subsidy_childcare_expenses": {2026: 12_000},
            "meets_ccdf_activity_test": {2026: False},
        }
        situation["households"][name] = {"members": members, "state_code": {2026: "UT"}}
    return situation


@pytest.mark.parametrize(
    "source,month,award,minimum",
    [(PAY, MONTH, 857, 1254.25), (PROFIT, "2026-08", 900, 601)],
)
@pytest.mark.parametrize(
    "names", [("worker",), ("worker", "neighbor"), ("neighbor", "worker")]
)
def test_monthly_axis(source, month, award, minimum, names):
    # 173 * 7.25 = 1254.25. For the owner, 276 * 7.25 - 2 * 700 = 601.
    situation = _families(source, names)
    situation["axes"] = [
        [
            dict(
                name=source,
                period=month,
                index=2 * names.index("worker"),
                min=0,
                max=minimum,
                count=2,
            )
        ]
    ]
    sim = Simulation(situation=situation)
    expected = [0 if name == "worker" else award for name in names]
    np.testing.assert_array_equal(
        sim.calculate("ut_ccap", MONTH), expected + [award] * len(names)
    )


@pytest.mark.parametrize(
    "source,month,award", [(PAY, MONTH, 857), (PROFIT, "2026-08", 900)]
)
def test_later_monthly_array(source, month, award):
    sim = Simulation(situation=_families(source, ("worker", "neighbor")))
    branch = sim.get_branch("unpaid")
    branch.set_input(source, month, np.zeros(4))
    np.testing.assert_array_equal(branch.calculate("ut_ccap", MONTH), [0, 0])
    np.testing.assert_array_equal(sim.calculate("ut_ccap", MONTH), [award, award])
