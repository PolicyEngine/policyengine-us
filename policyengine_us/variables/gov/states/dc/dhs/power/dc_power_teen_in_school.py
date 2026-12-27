from policyengine_us.model_api import *


class dc_power_teen_in_school(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "DC POWER teen is enrolled in high school or a GED program"
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.72a#(a)(3)(B)"
    )
