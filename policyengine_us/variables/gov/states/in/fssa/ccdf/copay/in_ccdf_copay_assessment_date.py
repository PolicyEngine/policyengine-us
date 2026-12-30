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
        "model inputs from the assessment month. Omit it to assess the copay "
        "using the current month's inputs."
    )
    default_value = date.max
    reference = (
        "https://www.in.gov/fssa/carefinder/files/CCDF-Policy-Manual.pdf#page=44"
    )
