from policyengine_us.model_api import *


class in_ccdf_copay_assessment_date(Variable):
    value_type = date
    entity = SPMUnit
    definition_period = MONTH
    label = "Date of the latest Indiana CCDF copayment assessment"
    documentation = (
        "Supply the latest date the agency assessed the copay, including "
        "at redetermination or after approving a reduction. Enter the date "
        "for each month covered by that assessment. The calculation uses the "
        "assessment month's income and in_ccdf_program_year and that year's "
        "state_code and spm_unit_size. If the prior Indiana household record "
        "is missing, enter the authorized monthly in_ccdf_copay_at_assessment "
        "for each affected month. Omit the date to use current monthly facts."
    )
    default_value = date.max
    reference = (
        "https://www.in.gov/fssa/carefinder/files/CCDF-Policy-Manual.pdf#page=44"
    )
