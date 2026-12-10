from policyengine_us.model_api import *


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
        two_high_quarters_wages = high_quarter_wages + second_high_quarter_wages
        # Multiply in float64. The wage inputs are float32, and a float32
        # product can land just below a whole dollar (0.019 x 25,000 comes
        # out as 474.99997), which no rounding at six decimals can restore.
        unrounded_amount = max_(
            base_period_wages.astype(float) * p.bpw_rate,
            two_high_quarters_wages.astype(float) * p.two_high_quarters_rate,
        )
        # Candidate: us-mt:ui-weekly-benefit-amount-rounding
        # Round to six decimals before flooring so float64 noise in an exact
        # product (for example 0.019 x 21,000 = 399) cannot drop a whole
        # dollar.
        rounded_amount = np.floor(np.round(unrounded_amount, 6))
        bounded_amount = min_(max_(rounded_amount, p.min_amount), p.max_amount)
        # The second quarter can be no larger than the high quarter, and the
        # other two quarters can each be no larger than the second, so a
        # consistent record has 0 <= second <= high and high + second <= base
        # period <= high + 3 x second. A zero second quarter fits a claim with
        # wages in one quarter only (base period = high quarter).
        base_cents = np.round(base_period_wages.astype(np.float64) * 100)
        high_cents = np.round(high_quarter_wages.astype(np.float64) * 100)
        second_cents = np.round(second_high_quarter_wages.astype(np.float64) * 100)
        consistent_quarters = (
            (second_cents >= 0)
            & (second_cents <= high_cents)
            & (high_cents + second_cents <= base_cents)
            & (base_cents <= high_cents + 3 * second_cents)
        )
        return where(consistent_quarters, bounded_amount, 0)
