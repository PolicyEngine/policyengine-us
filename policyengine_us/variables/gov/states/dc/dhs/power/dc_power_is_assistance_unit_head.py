from policyengine_us.model_api import *


class dc_power_is_assistance_unit_head(Variable):
    value_type = int
    default_value = -1
    set_input = set_input_dispatch_by_period
    documentation = "-1 = unknown, 0 = no, 1 = yes."
    entity = Person
    definition_period = MONTH
    label = "Heads the DC POWER assistance unit"
    reference = "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.72a#(a)"
