from policyengine_us.model_api import *


class ia_ui_monetarily_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Iowa UI monetary eligibility"
    definition_period = YEAR
    defined_for = StateCode.IA
    reference = ("https://www.legis.iowa.gov/docs/code/2026/96.4.pdf",)

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ia.iwd.unemployment_insurance.eligibility
        high = person("ia_ui_high_quarter_wages", period)
        second = person("ia_ui_second_high_quarter_wages", period)
        base = person("ia_ui_base_period_wages", period)
        quarters = person("ia_ui_quarters_with_wages", period)
        return (
            (quarters >= p.min_quarters)
            & (high >= p.high_quarter_minimum)
            & (second >= p.other_quarter_minimum)
            & (base >= p.base_period_high_quarter_multiplier * high)
        )
