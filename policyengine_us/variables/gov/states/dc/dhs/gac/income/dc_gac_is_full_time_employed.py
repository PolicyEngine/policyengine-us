from policyengine_us.model_api import *


class dc_gac_is_full_time_employed(Variable):
    value_type = bool
    entity = Person
    label = "DC GAC child works full-time"
    definition_period = MONTH
    reference = "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.05a#(f)"
    documentation = "Full-time employment status for the month. Supply the child's actual job status when known."
    defined_for = "dc_gac_eligible_child"
