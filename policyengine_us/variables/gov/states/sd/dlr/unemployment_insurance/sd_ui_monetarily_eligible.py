from policyengine_us.model_api import *


class sd_ui_monetarily_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Monetarily eligible for South Dakota UI"
    definition_period = YEAR
    defined_for = StateCode.SD
    reference = "https://sdlegislature.gov/api/Statutes/Statute/61-6-4"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.sd.dlr.unemployment_insurance
        high_quarter_wages = person("sd_ui_high_quarter_wages", period)
        base_period_wages = person("sd_ui_base_period_wages", period)
        quarters = person("sd_ui_quarters_with_wages", period)
        wba = person("sd_ui_weekly_benefit_amount", period)
        wages_outside_high_quarter = max_(base_period_wages - high_quarter_wages, 0)
        return (
            (high_quarter_wages >= p.eligibility.min_high_quarter_wages)
            & (
                wages_outside_high_quarter
                >= p.eligibility.outside_high_quarter_wba_multiplier * wba
            )
            & (quarters >= p.eligibility.min_quarters_with_wages)
        )
