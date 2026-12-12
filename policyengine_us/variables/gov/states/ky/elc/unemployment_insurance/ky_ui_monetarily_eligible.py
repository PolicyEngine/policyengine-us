from policyengine_us.model_api import *


class ky_ui_monetarily_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Monetarily eligible for Kentucky Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.KY
    reference = "https://apps.legislature.ky.gov/law/statutes/statute.aspx?id=56868"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ky.elc.unemployment_insurance.eligibility
        high = person("ky_ui_high_quarter_wages", period)
        total = person("ky_ui_base_period_wages", period)
        last_two = person("ky_ui_last_two_quarters_wages", period)
        wba = person("ky_ui_weekly_benefit_amount", period)
        return (
            (high >= p.high_quarter_minimum)
            & (total >= p.base_period_to_high_quarter_multiplier * high)
            & (total - high >= p.outside_high_quarter_minimum)
            & (last_two >= p.last_two_quarters_wba_multiplier * wba)
        )
