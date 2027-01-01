from policyengine_us.model_api import *


class disability_benefits_from_employer_funds(Variable):
    value_type = float
    entity = Person
    label = "Disability benefits paid from the employer's own funds"
    unit = USD
    documentation = (
        "Enter the part of disability_benefits that the employer pays from "
        "its own funds. Exclude payments from an insurance company here. "
        "Keep the full amount in disability_benefits. Only Iowa's Family "
        "Investment Program currently uses this breakdown."
    )
    definition_period = YEAR
    uprating = "calibration.gov.irs.soi.employment_income_per_capita"
