from policyengine_us.model_api import *


class ok_tanf_subsidized_employment_wages(Variable):
    value_type = float
    entity = Person
    label = "Oklahoma TANF Subsidized Employment Program wages"
    unit = USD
    definition_period = MONTH
    documentation = (
        "From July 2020, identify pay already included in earnings. For a "
        "program-only job enter gross program wages. For mixed earnings enter "
        "only the program portion remaining after the single work expense. "
        "Leave blank or enter zero if that allocation is unknown."
    )
    reference = "https://oklahoma.gov/content/dam/ok/en/omma/content/rulemaking-process/rules/Register_Volume-42_Issue-20.pdf#page=565"
    defined_for = StateCode.OK
