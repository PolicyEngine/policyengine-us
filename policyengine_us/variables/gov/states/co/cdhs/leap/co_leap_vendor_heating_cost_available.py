from policyengine_us.model_api import *


class co_leap_vendor_heating_cost_available(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    default_value = True
    label = (
        "Approved vendor provides actual prior-season heating costs for Colorado LEAP"
    )
    documentation = "Whether an approved LEAP vendor provides the household's actual heating costs for the prior November-April season. When it does not (a non-approved vendor, or no valid prior-season costs), Colorado uses the flat rate for the dwelling and fuel type."
    defined_for = StateCode.CO
    reference = (
        # 9 CCR 2503-7 section 3.750.1 (EHHC definition), PDF page 39;
        # section 3.758.47 Step A.2, PDF page 78
        "https://drive.google.com/file/d/1Mi5cX6cmtm9u0hX1GkMFpg7M-bIzjg3J/view#page=39",
        "https://liheapch.acf.gov/docs/2027/state-plans/CO_Plan_2027.pdf#page=9",
    )
