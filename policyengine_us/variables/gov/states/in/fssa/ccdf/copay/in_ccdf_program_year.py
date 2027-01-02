from policyengine_us.model_api import *


class in_ccdf_program_year(Variable):
    value_type = int
    entity = SPMUnit
    definition_period = MONTH
    label = "Indiana CCDF year on the program"
    documentation = (
        "Supply the program year at copay assessment. Years 1 through 3 share "
        "the default tier. Year 10 and later share the last tier. For a held "
        "fee, enter in_ccdf_copay_assessment_date each covered month and "
        "supply the tier and income for the assessment month, plus state_code "
        "and spm_unit_size for that year. If the prior Indiana record is "
        "missing, enter the authorized monthly in_ccdf_copay_at_assessment "
        "for each affected month."
    )
    default_value = 1
    defined_for = StateCode.IN
    reference = "https://www.in.gov/fssa/carefinder/files/CCDFSlidingFeeSchedule_withCopays_2026.pdf#page=1"
