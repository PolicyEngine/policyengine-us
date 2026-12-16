from policyengine_us.model_api import *


class id_ui_weekly_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Idaho UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.ID
    reference = "https://legislature.idaho.gov/statutesrules/idstat/Title72/T72CH13/SECT72-1367/"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.id.dol.unemployment_insurance.wba
        high_quarter_wages = person("id_ui_high_quarter_wages", period)
        return min_(
            max_(np.floor(high_quarter_wages / p.divisor), p.minimum), p.maximum
        )
