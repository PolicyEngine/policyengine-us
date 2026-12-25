from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mt.dli.unemployment_insurance._exact import (
    decimal_fraction,
    nearest_cents,
    wage_record_fits,
)


class mt_ui_meets_base_period_test(Variable):
    documentation = """
    Montana's base-period wage tests (MCA 39-51-2105): base period wages of at
    least 1 1/2 times high quarter wages and at least 7% of the average annual
    wage, or of at least 50% of the average annual wage. The average annual
    wage read on January 1 is the one set the previous July 1 (see mt_ui for
    who that affects).

    The formula also rejects wage inputs that no real four-quarter base period
    could produce (see mt_ui_high_quarter_wages and
    mt_ui_second_high_quarter_wages). That is an input-consistency check, not a
    statutory test.
    """

    value_type = bool
    entity = Person
    label = "Meets the Montana UI base-period wage tests"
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
        # The base period wages input holds wages paid, as 39-51-2105 reads.
        base_period_wages = person("mt_ui_base_period_wages", period)
        high_quarter_wages = person("mt_ui_high_quarter_wages", period)
        # Read one tuple of nearest whole cents. The consistency inequalities
        # allow exactly the error that float32 reading can introduce; a
        # person with no second-quarter wages is checked on B and H alone.
        base_cents = nearest_cents(base_period_wages)
        high_cents = nearest_cents(high_quarter_wages)
        valid_wages = wage_record_fits(
            base_period_wages,
            high_quarter_wages,
            person("mt_ui_second_high_quarter_wages", period),
        )
        multiplier = decimal_fraction(p.eligibility.bpw_to_hqw_multiplier)
        # The 7% and 50% floors in cents.
        aaw_cents = decimal_fraction(p.average_annual_wage) * 100
        minimum_floor = decimal_fraction(p.eligibility.min_bpw_aaw_share) * aaw_cents
        alternative_floor = (
            decimal_fraction(p.eligibility.alternative_bpw_aaw_share) * aaw_cents
        )
        # The high quarter is one of the base period's four quarters, so a
        # consistent wage record has 0 < high quarter <= base period <= 4 x
        # high quarter. Both tests require it; the tolerance admits only the
        # error introduced by reading the stored float32 amounts to cents.
        meets_high_quarter_test = (
            base_cents * multiplier.denominator >= multiplier.numerator * high_cents
        )
        # The 7% and 50% floors are exact, with no rounding to whole dollars.
        meets_minimum_wages = (
            base_cents * minimum_floor.denominator >= minimum_floor.numerator
        )
        meets_alternative_test = (
            base_cents * alternative_floor.denominator >= alternative_floor.numerator
        )
        return valid_wages & (
            (meets_high_quarter_test & meets_minimum_wages) | meets_alternative_test
        )
