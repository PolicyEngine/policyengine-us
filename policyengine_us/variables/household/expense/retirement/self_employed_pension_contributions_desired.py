from policyengine_us.model_api import *


class self_employed_pension_contributions_desired(Variable):
    value_type = float
    entity = Person
    label = "Desired self-employed pension contributions"
    unit = USD
    documentation = (
        "Requested deductible self-employed plan contributions before statutory "
        "limits, including pretax deferrals and employer contributions. Exclude "
        "designated Roth deferrals."
    )
    definition_period = YEAR
    uprating = "calibration.gov.irs.soi.self_employment_income_per_capita"
