from policyengine_us.model_api import *


class il_tanf_investment_sale_profit(Variable):
    value_type = float
    entity = Person
    label = "Illinois TANF profit from investment sales"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.IL
    reference = "https://www.dhs.state.il.us/page.aspx?item=15294"

    def formula(person, period, parameters):
        return max_(person("capital_gains", period), 0)
