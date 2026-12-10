from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mt.dli.unemployment_insurance._exact import (
    cent_range,
    decimal_fraction,
)


class mt_ui_monetarily_eligible(Variable):
    """Montana monetary eligibility under MCA 39-51-2105. The average annual
    wage read on January 1 is the one set the previous July 1 (see mt_ui for
    who that affects)."""

    value_type = bool
    entity = Person
    label = "Monetarily eligible for Montana Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.MT
    reference = (
        "https://mca.legmt.gov/bills/mca/title_0390/chapter_0510/part_0210/section_0050/0390-0510-0210-0050.html",
        "https://mca.legmt.gov/bills/mca/title_0390/chapter_0510/part_0220/section_0010/0390-0510-0220-0010.html",
    )

    def formula(person, period, parameters):
        # MCA 39-51-2105: base period wages must be (1) at least 1 1/2 times
        # high quarter wages and at least 7% of the average annual wage, or
        # (2) at least 50% of the average annual wage.
        p = parameters(period).gov.states.mt.dli.unemployment_insurance
        # Candidate: us-mt:ui-unpaid-base-period-wages
        # The base period wages input holds wages paid, as 39-51-2105 reads.
        base_period_wages = person("mt_ui_base_period_wages", period)
        high_quarter_wages = person("mt_ui_high_quarter_wages", period)
        # Compare whole cents against exact decimal fractions, so each test is
        # an exact integer cross-product; a float32 product can miss a boundary
        # by a fraction of a cent ($4,500.03 against 1.5 x $3,000.02). Each
        # wage is the range of cents float32 cannot tell apart (see _exact).
        base_low, base_high = cent_range(base_period_wages)
        high_low, high_high = cent_range(high_quarter_wages)
        multiplier = decimal_fraction(p.eligibility.bpw_to_hqw_multiplier)
        # The 7% and 50% floors in cents.
        aaw_cents = decimal_fraction(p.average_annual_wage) * 100
        minimum_floor = decimal_fraction(p.eligibility.min_bpw_aaw_share) * aaw_cents
        alternative_floor = (
            decimal_fraction(p.eligibility.alternative_bpw_aaw_share) * aaw_cents
        )
        # The high quarter is one of the base period's four quarters, so a
        # consistent wage record has 0 < high quarter <= base period <= 4 x
        # high quarter. Both tests require it. A record fails only when no
        # cents within the float32 ranges satisfy a condition.
        valid_wages = (
            (high_high > 0) & (high_low <= base_high) & (base_low <= 4 * high_high)
        )
        # Within the float32 ranges, each test takes the amounts that favor
        # the claimant: the most base period wages and the least high quarter
        # wages.
        meets_high_quarter_test = (
            base_high * multiplier.denominator >= multiplier.numerator * high_low
        )
        # Candidate: us-mt:ui-qualifying-wage-threshold-rounding
        # The 7% and 50% floors are exact, with no rounding to whole dollars.
        meets_minimum_wages = (
            base_high * minimum_floor.denominator >= minimum_floor.numerator
        )
        meets_alternative_test = (
            base_high * alternative_floor.denominator >= alternative_floor.numerator
        )
        return valid_wages & (
            (meets_high_quarter_test & meets_minimum_wages) | meets_alternative_test
        )
