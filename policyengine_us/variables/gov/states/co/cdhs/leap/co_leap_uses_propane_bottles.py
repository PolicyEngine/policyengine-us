from policyengine_us.model_api import *


class co_leap_uses_propane_bottles(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    label = "Heats with propane bottles for Colorado LEAP"
    documentation = "Whether the household's primary propane heat comes from propane bottles, small containers that hold less than 100 gallons. Colorado prints separate Propane Bottles flat rates and heat-in-rent amounts."
    defined_for = StateCode.CO
    # 9 CCR 2503-7 section 3.750.1 (Propane Bottles definition), PDF page 40.
    reference = (
        "https://drive.google.com/file/d/1Mi5cX6cmtm9u0hX1GkMFpg7M-bIzjg3J/view#page=40"
    )
