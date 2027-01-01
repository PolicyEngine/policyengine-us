from policyengine_us.model_api import *


class self_employment_income(Variable):
    value_type = float
    entity = Person
    label = "Self-employment net profit or loss after business costs"
    unit = USD
    documentation = "Self-employment non-farm income."
    definition_period = YEAR
    adds = [
        "self_employment_income_before_lsr",
        "self_employment_income_behavioral_response",
    ]
    reference = "https://uscode.house.gov/us/usc/t26/s1402/#a"
