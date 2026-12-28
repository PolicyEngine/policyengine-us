from policyengine_us.model_api import *


class medicaid(Variable):
    value_type = float
    entity = Person
    label = "Medicaid"
    unit = USD
    definition_period = YEAR
    reference = "https://uscode.house.gov/us/usc/t42/s1396a/"
    adds = ["medicaid_cost"]
