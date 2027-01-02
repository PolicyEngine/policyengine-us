from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_claim_wages import claim_wages
from policyengine_us.variables.gov.states.mt.dli.unemployment_insurance._benefit_year_start import (
    read_at_claim_start,
)
from policyengine_us.variables.gov.states.mt.dli.unemployment_insurance._exact import (
    decimal_fraction,
    nearest_cents,
    wage_record_checks,
)


class mt_ui_weekly_benefit_amount(Variable):
    documentation = """
    Montana weekly benefit amount under MCA 39-51-2201, for a claimant who
    meets the base-period wage tests. Failing only the 39-51-2107 test for a
    later benefit year, which multiplies this amount, does not change it; mt_ui
    is then zero. Returns zero when the quarterly wage inputs cannot all describe
    one base period (see mt_ui_second_high_quarter_wages), so no benefit is
    paid on an impossible wage record. The minimum and maximum are those in
    force on the first day of the claim's benefit year, which
    unemployment_insurance_benefit_year_start_day gives (see mt_ui).
    """

    value_type = float
    entity = Person
    label = "Montana UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = "mt_ui_meets_base_period_test"
    reference = (
        "https://mca.legmt.gov/bills/mca/title_0390/chapter_0510/part_0220/section_0010/0390-0510-0220-0010.html",
        "https://uid.dli.mt.gov/_files/js/benefits-estimator-calculator.js",
        "https://leg.mt.gov/content/Committees/Administration/audit/2021-22/Meetings/June-2022/DOLI%20power%20point.pdf#page=20",
        "https://mca.legmt.gov/bills/mca/title_0390/chapter_0510/part_0210/section_0070/0390-0510-0210-0070.html",
    )

    def formula(person, period, parameters):
        # MCA 39-51-2201(1): the weekly benefit amount is 1% of base period
        # wages or 1.9% of wages in the 2 highest quarters, rounded down to a
        # whole dollar and held between the minimum and maximum. The statute
        # does not say which computation governs; DLI's benefits estimator
        # and its 2022 presentation to the Legislative Audit Committee take
        # the greater of the two, so this does too.
        p = parameters(period).gov.states.mt.dli.unemployment_insurance.wba
        base_period_wages = claim_wages(person)("mt_ui_base_period_wages", period)
        high_quarter_wages = claim_wages(person)("mt_ui_high_quarter_wages", period)
        second_high_quarter_wages = claim_wages(person)(
            "mt_ui_second_high_quarter_wages", period
        )
        # Read one tuple of nearest whole cents and apply the consistency gate.
        # The amount needs both top quarters, so the gate reads all three
        # inputs even when the second quarter is zero.
        base_cents = nearest_cents(base_period_wages)
        high_cents = nearest_cents(high_quarter_wages)
        second_cents = nearest_cents(second_high_quarter_wages)
        consistent_quarters, _ = wage_record_checks(
            base_period_wages, high_quarter_wages, second_high_quarter_wages
        )
        bpw_rate = decimal_fraction(p.bpw_rate)
        two_high_quarters_rate = decimal_fraction(p.two_high_quarters_rate)
        # Integer floor division rounds each computation down to the nearest
        # lower full dollar; the greater of the floors is the floor of the
        # greater.
        bpw_amount = (base_cents * bpw_rate.numerator) // (bpw_rate.denominator * 100)
        two_high_quarters_amount = (
            (high_cents + second_cents) * two_high_quarters_rate.numerator
        ) // (two_high_quarters_rate.denominator * 100)
        rounded_amount = max_(bpw_amount, two_high_quarters_amount).astype(float)

        # MCA 39-51-2201(3): each July's limits go to a "benefit year commencing on
        # or after July 1", so a claim keeps those of the day its year began.
        def bounded_amount_on(q):
            limits = q.gov.states.mt.dli.unemployment_insurance.wba
            return min_(max_(rounded_amount, limits.min_amount), limits.max_amount)

        bounded_amount = read_at_claim_start(
            person, period, parameters, bounded_amount_on
        )
        # The second quarter can be no larger than the high quarter, and the
        # other two quarters can each be no larger than the second, so a
        # consistent record has 0 <= second <= high and high + second <= base
        # period <= high + 3 x second. A zero second quarter fits a claim with
        # wages in one quarter only (base period = high quarter). A record
        # fails when it misses those identities by more than the float32
        # cent-reading tolerance.
        return where(consistent_quarters, bounded_amount, 0)
