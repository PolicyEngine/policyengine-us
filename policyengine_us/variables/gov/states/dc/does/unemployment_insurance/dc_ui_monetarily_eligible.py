from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_wage_records import (
    reaches_multiple,
    whole_cents,
)


class dc_ui_monetarily_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Monetarily eligible for District of Columbia Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.DC
    reference = "https://code.dccouncil.gov/us/dc/council/code/sections/51-107"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.dc.does.unemployment_insurance
        high_quarter_wages = person("dc_ui_high_quarter_wages", period)
        base_period_wages = person("dc_ui_base_period_wages", period)
        quarters = person("dc_ui_quarters_with_wages", period)
        # § 51-107(c)(2) excludes high-quarter wages above those necessary
        # for the maximum WBA when applying the 1.5-times test.
        high_quarter_for_test = min_(
            high_quarter_wages, p.wba.max_amount * p.wba.divisor
        )
        meets_multiplier_with_tolerance = reaches_multiple(
            whole_cents(base_period_wages) + p.eligibility.multiplier_tolerance * 100,
            p.eligibility.base_period_wages_multiplier,
            whole_cents(high_quarter_for_test),
        )
        return (
            (high_quarter_wages >= p.eligibility.min_high_quarter_wages)
            & (base_period_wages >= p.eligibility.min_base_period_wages)
            & (quarters >= p.eligibility.min_quarters_with_wages)
            & meets_multiplier_with_tolerance
        )
