from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_wage_records import (
    reaches_multiple,
    whole_cents,
)


class nd_ui_monetarily_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Monetarily eligible for North Dakota Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.ND
    reference = (
        # PDF pages 7-8
        "https://ndlegis.gov/cencode/t52c06.pdf#page=7",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nd.jsnd.unemployment_insurance
        base_wages = person("nd_ui_base_period_wages", period)
        high_quarter = person("nd_ui_high_quarter_wages", period)
        quarters = person("nd_ui_quarters_with_wages", period)
        wba = person("nd_ui_weekly_benefit_amount", period)
        raw_wba = np.floor(
            (
                high_quarter
                + person("nd_ui_second_high_quarter_wages", period)
                + person("nd_ui_third_high_quarter_wages", period) / 2
            )
            / p.wba.divisor
        )
        meets_multiplier = reaches_multiple(
            whole_cents(base_wages),
            p.eligibility.high_quarter_multiplier,
            whole_cents(high_quarter),
        )
        return (
            (quarters >= p.eligibility.quarters)
            & meets_multiplier
            & (raw_wba >= p.wba.min_amount)
            & (wba > 0)
        )
