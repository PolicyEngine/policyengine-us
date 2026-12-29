from policyengine_us.model_api import *


class dc_tanf_work_sanction(Variable):
    value_type = bool
    entity = SPMUnit
    label = "DC TANF work sanction in effect"
    documentation = (
        "Whether DC has imposed a work sanction on the family for this month. "
        "Paid hours alone do not capture job search, training or community service."
    )
    definition_period = MONTH
    defined_for = StateCode.DC
    default_value = False
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.19d",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.19f",
    )
