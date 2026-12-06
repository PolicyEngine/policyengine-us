from policyengine_us.model_api import *


class military_retirement_pay_survivors_is_armed_forces(Variable):
    value_type = bool
    entity = Person
    label = "Military retirement survivor annuity is from the armed forces"
    definition_period = YEAR
    default_value = True
    documentation = (
        "Classifies a person's military retirement survivor annuity. Set it "
        "to false for an annuity from the National Oceanic and Atmospheric "
        "Administration or Public Health Service commissioned corps."
    )
    reference = ("https://uscode.house.gov/us/usc/t10/s101/",)
