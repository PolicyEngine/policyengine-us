from policyengine_us.model_api import *


class id_ui_monetarily_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Monetarily eligible for Idaho Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.ID
    reference = "https://legislature.idaho.gov/statutesrules/idstat/Title72/T72CH13/SECT72-1367/"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.id.dol.unemployment_insurance.eligibility
        high_quarter_wages = person("id_ui_high_quarter_wages", period)
        base_period_wages = person("id_ui_base_period_wages", period)
        return (high_quarter_wages >= p.minimum_high_quarter_wages) & (
            base_period_wages
            >= p.base_period_high_quarter_multiplier * high_quarter_wages
        )
