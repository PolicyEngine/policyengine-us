from policyengine_us.model_api import *


class sstb_self_employment_profit(Variable):
    value_type = float
    entity = Person
    label = "Profit from a specified service business"
    unit = USD
    definition_period = YEAR
    documentation = (
        "This amount includes specified service business profit and excludes losses."
    )

    def formula(person, period, parameters):
        return max_(person("sstb_self_employment_income", period), 0)
