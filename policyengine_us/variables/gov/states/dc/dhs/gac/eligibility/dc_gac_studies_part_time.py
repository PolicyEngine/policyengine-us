from policyengine_us.model_api import *


class dc_gac_studies_part_time(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Studies part time in secondary school or equivalent training for DC GAC"
    documentation = (
        "Enter true for a part-time secondary pupil or trainee. "
        "Leave this out for a full-time pupil or trainee."
    )
    reference = "https://code.dccouncil.gov/us/dc/council/code/sections/4-201.01#(5A)"
