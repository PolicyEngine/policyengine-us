from policyengine_us.model_api import *


class in_ccdf_program_year(Variable):
    value_type = int
    entity = SPMUnit
    definition_period = MONTH
    label = "Indiana CCDF year on the program"
    documentation = (
        "Supply the program year at copay assessment. Years 1 through 3 share "
        "a fee tier. Year 10 and later share the last tier."
    )
    default_value = 1
    defined_for = StateCode.IN
    reference = "https://www.in.gov/fssa/carefinder/files/CCDFSlidingFeeSchedule_withCopays_2026.pdf#page=1"
