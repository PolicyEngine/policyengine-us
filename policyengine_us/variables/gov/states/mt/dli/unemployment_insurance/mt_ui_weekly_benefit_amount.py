from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mt.dli.unemployment_insurance._exact import (
    decimal_fraction,
    nearest_cents,
    rounding_bound_cents,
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
        # Read one tuple of nearest whole cents and apply the consistency gate.
        base_cents = nearest_cents(base_period_wages)
        high_cents = nearest_cents(high_quarter_wages)
        second_cents = nearest_cents(second_high_quarter_wages)
        base_error = rounding_bound_cents(base_period_wages)
        high_error = rounding_bound_cents(high_quarter_wages)
        second_error = rounding_bound_cents(second_high_quarter_wages)
        consistent_quarters = (
            (second_cents >= 0)
            & (second_cents - high_cents <= np.floor(second_error + high_error))
            & (
                high_cents + second_cents - base_cents
                <= np.floor(high_error + second_error + base_error)
            )
            & (
                base_cents - high_cents - 3 * second_cents
                <= np.floor(base_error + high_error + 3 * second_error)
            )
            & (high_cents >= 1)
        )
        bpw_rate = decimal_fraction(p.bpw_rate)
        two_high_quarters_rate = decimal_fraction(p.two_high_quarters_rate)
        # Candidate: us-mt:ui-weekly-benefit-amount-rounding
        # Integer floor division rounds each computation down to the nearest
        # lower full dollar; the greater of the floors is the floor of the
        # greater.
        bpw_amount = (base_cents * bpw_rate.numerator) // (bpw_rate.denominator * 100)
        two_high_quarters_amount = (
            (high_cents + second_cents) * two_high_quarters_rate.numerator
        ) // (two_high_quarters_rate.denominator * 100)
        rounded_amount = max_(bpw_amount, two_high_quarters_amount).astype(float)
        bounded_amount = min_(max_(rounded_amount, p.min_amount), p.max_amount)
        # The second quarter can be no larger than the high quarter, and the
        # other two quarters can each be no larger than the second, so a
        # consistent record has 0 <= second <= high and high + second <= base
        # period <= high + 3 x second. A zero second quarter fits a claim with
        # wages in one quarter only (base period = high quarter). A record
        # fails when it misses those identities by more than the float32
        # cent-reading tolerance.
        return where(consistent_quarters, bounded_amount, 0)
