from policyengine_us.model_api import *


class general_business_credit(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "General business credit"
    documentation = "General business credit from Form 3800"
    reference = "https://uscode.house.gov/us/usc/t26/s38/"
    unit = USD
