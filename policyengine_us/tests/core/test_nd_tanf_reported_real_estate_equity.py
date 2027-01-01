"""Corrections and branches of North Dakota TANF's yearly real estate report.

YAML cases enter each input once, so they can't replace an input or use a
branch. The policy amounts are in nd_tanf_resources_eligible_april_2026.yaml.
"""

import pytest

from policyengine_us import Simulation

REPORT = "nd_tanf_reported_real_estate_equity"
APRIL = "2026-04"


def _simulation(report=None, lot=6_000):
    """A parent and child with $10,000 in the bank and no income.

    The April 2026 limit for two is $15,000 and the grant is $739.
    """
    unit = {"members": ["parent", "child"]}
    if report is not None:
        unit[REPORT] = {2026: report}
    return Simulation(
        situation={
            "people": {
                "parent": {"age": {2026: 30}, "bank_account_assets": {2026: 10_000}},
                "child": {"age": {2026: 8}},
            },
            "spm_units": {"unit": unit},
            "households": {
                "household": {
                    "members": ["parent", "child"],
                    "state_code": {2026: "ND"},
                    "household_other_real_estate_equity": {2026: lot},
                }
            },
        }
    )


def _grant(simulation, month=APRIL):
    return float(simulation.calculate("nd_tanf", month)[0])


@pytest.mark.parametrize(
    "first, corrected, grant",
    [
        (6_000, 0, 739),  # $10,000 + $0 <= $15,000
        (0, 6_000, 0),  # $10,000 + $6,000 > $15,000
    ],
)
def test_corrected_yearly_report_replaces_the_first(first, corrected, grant):
    simulation = _simulation(first)
    simulation.set_input(REPORT, 2026, [corrected])
    assert _grant(simulation) == grant
    assert _grant(simulation, "2026-12") == grant


def test_report_on_a_branch_matches_a_fresh_run():
    # With no lot in the household total, no report means $0 of equity.
    base = _simulation(lot=0)
    assert _grant(base) == _grant(_simulation(lot=0)) == 739

    reported = base.get_branch("reported")
    reported.set_input(REPORT, 2026, [6_000])
    unreported = base.get_branch("unreported")
    assert _grant(reported) == _grant(_simulation(6_000, lot=0)) == 0
    assert _grant(unreported) == 739
    assert _grant(base) == 739


def test_correction_on_a_branch_replaces_the_inherited_report():
    base = _simulation(6_000)
    assert _grant(base) == 0
    corrected = base.get_branch("corrected")
    corrected.set_input(REPORT, 2026, [0])
    assert _grant(corrected) == 739
    assert _grant(base) == 0
