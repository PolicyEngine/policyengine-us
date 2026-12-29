from policyengine_us.model_api import *


class il_tanf_farm_profit(Variable):
    value_type = float
    entity = Person
    label = "Illinois TANF profit from active farming"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.IL
    reference = (
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-112.145",  # (a)
        "https://www.dhs.state.il.us/page.aspx?item=15193",  # PM 08-01-01-a
    )

    def formula(person, period, parameters):
        # PM 08-01-01-a: expenses above gross earnings do not equal "a loss of
        # earned income", so a farm loss offsets no wages.
        return max_(person("farm_operations_income", period), 0)
