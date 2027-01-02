"""North Dakota's later-benefit-year claims use exactly the numbers in N.D.C.C. ch. 52-06.

The YAML cases check pay and work just below and at each threshold. A multiple or a rate
that is off by a tiny fraction would show there only for very high pay, or not at all, so
this compares the parameters with the law's numbers directly.
"""

from policyengine_us.system import system


def values(parameter):
    return {entry.value for entry in parameter.values_list}


def test_nd_ui_requalifying_amounts_equal_the_law():
    p = system.parameters.gov.states.nd.jsnd.unemployment_insurance
    for parameter, law in (
        (p.eligibility.requalifying_wba_multiple, 10),  # § 52-06-04(2)
        (p.eligibility.quarters, 2),  # § 52-06-04(2)
        (p.eligibility.high_quarter_multiplier, 1.5),  # § 52-06-04(2)
        (p.wba.divisor, 65),  # § 52-06-04(1)(b)
        (p.wba.min_amount, 43),  # § 52-06-04(1)(b)
        (p.partial.disregard_rate, 0.6),  # § 52-06-06
        (p.waiting_weeks, 1),  # § 52-06-01(4)
    ):
        assert values(parameter) == {law}, parameter.name


def test_nd_ui_weeks_equal_the_law():
    # § 52-06-05: the ratio of base-period to highest-quarter wages, and the weeks.
    p = system.parameters.gov.states.nd.jsnd.unemployment_insurance.duration
    law = (
        (1.5, 12),
        (2.3, 14),
        (2.45, 16),
        (2.6, 18),
        (2.75, 20),
        (2.9, 22),
        (3.05, 24),
        (3.2, 26),
    )
    brackets = p.ratio_thresholds.brackets
    assert len(brackets) == len(law)
    for bracket, (ratio, weeks) in zip(brackets, law):
        assert values(bracket.threshold) == {ratio}
        assert values(bracket.amount) == {weeks}
