from policyengine_us.model_api import *


def _whole_units(value, scale):
    # Rescale to whole units (cents, basis points) in float64 and round, so
    # float32 inputs such as 4,500.03 recover their exact cents. Rates are
    # held in basis points, so a rate finer than 0.01% would be rounded; every
    # baseline rate is exact.
    return np.round(np.asarray(value, dtype=np.float64) * scale).astype(np.int64)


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
        # Compare whole cents against basis-point shares so each test is an
        # exact integer cross-product; a float32 product can miss a boundary
        # by a fraction of a cent ($4,500.03 against 1.5 x $3,000.02).
        base_cents = _whole_units(base_period_wages, 100)
        high_cents = _whole_units(high_quarter_wages, 100)
        aaw_cents = _whole_units(p.average_annual_wage, 100)
        multiplier_bp = _whole_units(p.eligibility.bpw_to_hqw_multiplier, 10_000)
        min_share_bp = _whole_units(p.eligibility.min_bpw_aaw_share, 10_000)
        alternative_share_bp = _whole_units(
            p.eligibility.alternative_bpw_aaw_share, 10_000
        )
        # The high quarter is one of the base period's four quarters, so a
        # consistent wage record has 0 < high quarter <= base period <= 4 x
        # high quarter. Both tests require it.
        valid_wages = (
            (high_cents > 0)
            & (high_cents <= base_cents)
            & (base_cents <= 4 * high_cents)
        )
        # 1 1/2 times: 2 x base cents >= 3 x high cents, scaled to basis points.
        meets_high_quarter_test = base_cents * 10_000 >= multiplier_bp * high_cents
        # Candidate: us-mt:ui-qualifying-wage-threshold-rounding
        # The 7% and 50% floors are exact, with no rounding to whole dollars.
        meets_minimum_wages = base_cents * 10_000 >= min_share_bp * aaw_cents
        meets_alternative_test = base_cents * 10_000 >= alternative_share_bp * aaw_cents
        return valid_wages & (
            (meets_high_quarter_test & meets_minimum_wages) | meets_alternative_test
        )
