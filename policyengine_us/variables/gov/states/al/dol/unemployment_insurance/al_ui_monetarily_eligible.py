from policyengine_us.model_api import *


class al_ui_monetarily_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Meets Alabama UI monetary eligibility rules"
    definition_period = YEAR
    defined_for = StateCode.AL
    reference = "https://alaleg.gov/code-of-alabama?section=25-4-77"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.al.dol.unemployment_insurance.eligibility
        return (
            person("al_ui_base_period_wages", period)
            >= p.base_period_high_quarter_multiple
            * person("al_ui_high_quarter_wages", period)
        ) & (person("al_ui_weekly_benefit_amount", period) > 0)
