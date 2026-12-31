from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ga.decal.caps.income._countable_income import (
    monthly_countable_income,
)


class ga_caps_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Georgia CAPS countable income"
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.GA
    reference = "https://caps.decal.ga.gov/assets/downloads/CAPS/0-CAPS_Policy-Manual.pdf#page=49"

    formula = monthly_countable_income
