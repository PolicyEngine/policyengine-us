from policyengine_us.model_api import *


class dc_gac_workers_compensation_lump_sum(Variable):
    value_type = float
    entity = Person
    label = (
        "DC GAC child's nonrecurring workers' compensation included in annual payments"
    )
    definition_period = YEAR
    reference = "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.05#(4)"
    unit = USD
    documentation = "Enter the nonrecurring portion of workers_compensation. Include any retained settlement in cash assets as applicable."
    defined_for = "dc_gac_eligible_child"
