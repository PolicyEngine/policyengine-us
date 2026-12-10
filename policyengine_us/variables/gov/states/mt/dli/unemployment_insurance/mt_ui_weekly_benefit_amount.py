from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mt.dli.unemployment_insurance._exact import (
    cent_range,
    decimal_fraction,
    joint_wage_extrema,
)


class mt_ui_weekly_benefit_amount(Variable):
    """Montana weekly benefit amount under MCA 39-51-2201. Returns zero when
    the quarterly wage inputs cannot all describe one base period (see the
    formula), so no benefit is paid on an impossible wage record. The minimum
    and maximum read on January 1 are the amounts set the previous July 1
    (see mt_ui for who that affects).
    """

    value_type = float
    entity = Person
    label = "Montana UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = "mt_ui_monetarily_eligible"
    reference = (
        "https://mca.legmt.gov/bills/mca/title_0390/chapter_0510/part_0220/section_0010/0390-0510-0220-0010.html",
        "https://uid.dli.mt.gov/_files/js/benefits-estimator-calculator.js",
        "https://leg.mt.gov/content/Committees/Administration/audit/2021-22/Meetings/June-2022/DOLI%20power%20point.pdf#page=20",
    )

    def formula(person, period, parameters):
        # MCA 39-51-2201(1): the weekly benefit amount is 1% of base period
        # wages or 1.9% of wages in the 2 highest quarters, rounded down to a
        # whole dollar and held between the minimum and maximum. The statute
        # does not say which computation governs; DLI's benefits estimator
        # and its 2022 presentation to the Legislative Audit Committee take
        # the greater of the two, so this does too.
        # Candidate: us-mt:ui-weekly-benefit-amount-greater-computation
        p = parameters(period).gov.states.mt.dli.unemployment_insurance.wba
        base_period_wages = person("mt_ui_base_period_wages", period)
        high_quarter_wages = person("mt_ui_high_quarter_wages", period)
        second_high_quarter_wages = person("mt_ui_second_high_quarter_wages", period)
        # Recover whole cents from the float32 inputs and compute in integers.
        # Floating-point sums and products can land on either side of a whole
        # dollar: 1.9% x ($9,000 + $8,315.79) is $329.00001, but float32
        # inputs floor it to $328. Whole cents times exact decimal rates give
        # the exact amount. Each wage is a range of whole cents (see _exact),
        # and each computation uses its largest value from a feasible tuple.
        base_low, base_high = cent_range(base_period_wages)
        high_low, high_high = cent_range(high_quarter_wages)
        second_low, second_high = cent_range(second_high_quarter_wages)
        (
            consistent_quarters,
            favorable_base,
            favorable_top_two,
            _,
            _,
        ) = joint_wage_extrema(
            (base_low, base_high),
            (high_low, high_high),
            (second_low, second_high),
        )
        bpw_rate = decimal_fraction(p.bpw_rate)
        two_high_quarters_rate = decimal_fraction(p.two_high_quarters_rate)
        # Candidate: us-mt:ui-weekly-benefit-amount-rounding
        # Integer floor division rounds each computation down to the nearest
        # lower full dollar; the greater of the floors is the floor of the
        # greater.
        bpw_amount = (favorable_base * bpw_rate.numerator) // (
            bpw_rate.denominator * 100
        )
        two_high_quarters_amount = (
            favorable_top_two * two_high_quarters_rate.numerator
        ) // (two_high_quarters_rate.denominator * 100)
        rounded_amount = max_(bpw_amount, two_high_quarters_amount).astype(float)
        bounded_amount = min_(max_(rounded_amount, p.min_amount), p.max_amount)
        # The second quarter can be no larger than the high quarter, and the
        # other two quarters can each be no larger than the second, so a
        # consistent record has 0 <= second <= high and high + second <= base
        # period <= high + 3 x second. A zero second quarter fits a claim with
        # wages in one quarter only (base period = high quarter). A record
        # fails only when no cents within the float32 ranges satisfy a
        # condition.
        return where(consistent_quarters, bounded_amount, 0)
