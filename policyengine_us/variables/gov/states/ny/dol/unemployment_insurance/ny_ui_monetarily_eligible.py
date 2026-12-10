from policyengine_us.model_api import *


class ny_ui_monetarily_eligible(Variable):
    """Whether a claimant meets the N.Y. Labor Law § 527(1)(d) remuneration tests."""

    value_type = bool
    entity = Person
    label = "New York UI monetary eligibility"
    definition_period = YEAR
    defined_for = StateCode.NY
    reference = (
        "https://www.nysenate.gov/legislation/laws/LAB/527",
        "https://dol.ny.gov/services/ui/pfg/mdl/calculation",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ny.dol.unemployment_insurance
        high = person("ny_ui_high_quarter_wages", period)
        base = person("ny_ui_base_period_wages", period)
        quarters = person("ny_ui_quarters_with_wages", period)
        # Section 527 caps the high quarter used for the 1.5-times test at
        # 22 times the maximum benefit rate.
        high_cap = 22 * p.wba.max_amount
        tested_high = min_(high, high_cap)
        # Remuneration above the cap is not counted in either side: this is
        # equivalent to requiring other-quarter remuneration of half the cap.
        tested_base = base - max_(high - high_cap, 0)
        return (
            (quarters >= p.eligibility.min_quarters)
            & (high >= p.eligibility.high_quarter_minimum)
            & (tested_base >= p.eligibility.base_period_multiple * tested_high)
        )
