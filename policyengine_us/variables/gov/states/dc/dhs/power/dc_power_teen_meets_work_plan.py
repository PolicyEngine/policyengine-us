from policyengine_us.model_api import *


class dc_power_teen_meets_work_plan(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = (
        "DC POWER teen meets the work requirements of an individual responsibility plan"
    )
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.72a#(a)(3)(C)"
    )
