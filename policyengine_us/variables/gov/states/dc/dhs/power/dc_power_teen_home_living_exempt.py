from policyengine_us.model_api import *


class dc_power_teen_home_living_exempt(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "DC POWER teen has a certified exemption from home-living requirements"
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.72a#(a)(3)(A)"
    )
