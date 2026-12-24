from policyengine_us.model_api import *


class meets_ssi_disability_criteria(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    documentation = (
        "Indicates whether a person meets the Supplemental Security Income "
        "disability criteria before the substantial gainful activity screen"
    )
    label = "Meets SSI disability criteria"
    reference = "https://uscode.house.gov/us/usc/t42/s1382c/#a-3-A"
