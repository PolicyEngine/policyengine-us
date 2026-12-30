"""D.C.'s later-benefit-year claims use exactly the numbers in D.C. Code § 51-107.

The YAML cases check pay and wages just below and at each threshold. A multiple that is
off by a tiny fraction would show there only for some amounts, so this compares the
parameters with the law's numbers directly.
"""

from policyengine_us.system import system


def test_dc_ui_requalifying_amounts_equal_the_law():
    p = system.parameters.gov.states.dc.does.unemployment_insurance
    for parameter, law in (
        (p.eligibility.requalifying_wba_multiple, 10),
        (p.eligibility.base_period_wages_multiplier, 1.5),
        (p.eligibility.multiplier_tolerance, 70),
        (p.eligibility.small_shortfall_limit, 35),
        (p.eligibility.small_shortfall_reduction, 1),
        (p.eligibility.large_shortfall_reduction, 2),
        (p.wba.divisor, 26),
        (p.mba.weeks, 26),
        (p.partial.earnings_reduction_rate, 0.66),
        (p.partial.addition_before_reduction, 50),
    ):
        assert {entry.value for entry in parameter.values_list} == {law}, parameter.name
