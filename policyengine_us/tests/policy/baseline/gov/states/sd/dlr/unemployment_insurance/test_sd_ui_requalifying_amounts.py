"""South Dakota's later-benefit-year claims use exactly the numbers in SDCL chapter 61-6.

The YAML cases check pay and work just below and at each threshold. A multiple or a rate
that is off by a tiny fraction would show there only for very high pay, or not at all, so
this compares the parameters with the law's numbers directly.
"""

from policyengine_us.system import system


def test_sd_ui_requalifying_amounts_equal_the_law():
    p = system.parameters.gov.states.sd.dlr.unemployment_insurance
    for parameter, law in (
        (p.eligibility.requalifying_wba_multiple, 4),  # § 61-6-36
        (p.wba.divisor, 26),  # § 61-6-2
        (p.eligibility.min_high_quarter_wages, 728),  # § 61-6-4
        (p.eligibility.outside_high_quarter_wba_multiplier, 20),  # § 61-6-4
        (p.partial.disregard, 25),  # § 61-6-5
        (p.partial.reduction_rate, 0.75),  # § 61-6-5
        (p.mba.base_period_wages_share, 1 / 3),  # § 61-6-8
        (p.mba.max_weeks, 26),  # § 61-6-8
    ):
        assert {entry.value for entry in parameter.values_list} == {law}, parameter.name
