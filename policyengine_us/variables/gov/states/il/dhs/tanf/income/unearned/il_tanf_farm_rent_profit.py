from policyengine_us.model_api import *


class il_tanf_farm_rent_profit(Variable):
    value_type = float
    entity = Person
    label = "Illinois TANF profit from farm rent"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.IL
    reference = (
        "https://www.dhs.state.il.us/page.aspx?item=15297",  # PM 08-01-07-h
        "https://www.dhs.state.il.us/page.aspx?item=15195",  # PM 08-01-01-b
        "https://www.dhs.state.il.us/page.aspx?item=15196",  # WAG 08-01-01-b
    )

    def formula(person, period, parameters):
        # WAG 08-01-01-b: "There is no income available for the month expenses
        # exceed gross rental income", so a loss offsets no other income.
        return max_(person("farm_rent_income", period), 0)
