from policyengine_us.model_api import *


class modeled_state_unemployment_compensation(Variable):
    value_type = float
    entity = Person
    label = "modeled state unemployment compensation"
    unit = USD
    documentation = (
        "Unemployment compensation computed from the modeled state "
        "unemployment insurance programs. Each program counts from the "
        "first year its implementation is verified. The state models share "
        "these modeling choices. Each person's inputs describe one claim "
        "whose benefit year the calendar year covers, starting from the full "
        "maximum benefit amount, so a balance or waiting week carried across "
        "January 1 is not modeled. Parameters are read on January 1, so a "
        "mid-year change, such as a July 1 maximum, applies from the next "
        "calendar year unless the state's own documentation dates it "
        "otherwise. The weekly earnings input describes a representative "
        "claimed week and applies only to partial benefits. The state of "
        "residence stands in for the state that pays the claim, so "
        "interstate claims are not modeled. Extended benefits, emergency "
        "waivers and special classes of workers are not modeled."
    )
    definition_period = YEAR
    adds = "gov.states.household.modeled_state_unemployment_compensation"
