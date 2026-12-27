from policyengine_us.model_api import *


class msp_state_cost(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Medicare Savings Program state cost"
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t42/s1396b/",
        "https://uscode.house.gov/us/usc/t42/s1396d/#b",
        "https://uscode.house.gov/us/usc/t42/s1396u-3/#d",
    )
    documentation = "State share of limited-benefit Medicare Savings Program cost."

    def formula(person, period, parameters):
        return max_(
            person("msp_cost", period) - person("msp_federal_cost", period),
            0,
        )
