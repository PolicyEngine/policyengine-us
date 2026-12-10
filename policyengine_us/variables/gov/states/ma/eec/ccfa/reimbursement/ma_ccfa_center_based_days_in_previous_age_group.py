from policyengine_us.model_api import *


class ma_ccfa_center_based_days_in_previous_age_group(Variable):
    value_type = int
    entity = Person
    label = "Massachusetts CCFA paid center-based days in the previous infant or toddler placement"
    documentation = (
        "Paid days through the age-up date in the existing placement during "
        "the month a child moves into the toddler or preschool age band."
    )
    unit = "days"
    definition_period = MONTH
    defined_for = StateCode.MA
    reference = "https://www.mass.gov/doc/aging-up-of-placements-0/download#page=3"
