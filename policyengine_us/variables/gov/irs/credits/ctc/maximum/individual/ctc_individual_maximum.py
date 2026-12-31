from policyengine_us.model_api import *


class ctc_individual_maximum(Variable):
    value_type = float
    entity = Person
    label = "CTC individual amount maximum"
    unit = USD
    documentation = "The Child Tax Credit entitlement in respect of this person."
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t26/s24/#a",
        "https://uscode.house.gov/us/usc/t26/s24/#h",
        "https://uscode.house.gov/us/usc/t26/s24/#i",
    )
    adds = ["ctc_child_individual_maximum", "ctc_adult_individual_maximum"]
