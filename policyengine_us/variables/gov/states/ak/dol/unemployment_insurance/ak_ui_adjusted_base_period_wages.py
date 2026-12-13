from policyengine_us.model_api import *


class ak_ui_adjusted_base_period_wages(Variable):
    value_type = float
    entity = Person
    label = "Alaska UI adjusted base-period wages"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.AK
    reference = ("https://www.akleg.gov/basis/statutes.asp#23.20.350",)

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ak.dol.unemployment_insurance.eligibility
        wages = person("ak_ui_base_period_wages", period)
        high = person("ak_ui_high_quarter_wages", period)
        concentrated = high >= p.high_quarter_concentration * wages
        outside_high = (wages - high) * p.concentrated_wage_multiplier
        return where(concentrated, outside_high, wages)
