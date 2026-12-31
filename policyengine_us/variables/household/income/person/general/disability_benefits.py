from policyengine_us.model_api import *


class disability_benefits(Variable):
    value_type = float
    entity = Person
    label = "disability benefits"
    unit = USD
    documentation = (
        "Disability benefits from employment (not Social Security), except for "
        "worker's compensation. Includes both the taxable and the tax-exempt part; "
        "see taxable_disability_benefits and tax_exempt_disability_benefits. "
        "Enter each payment once: a disability pension that is already in a "
        "pension input doesn't go here too, because programs add the inputs up."
    )
    definition_period = YEAR
    uprating = "calibration.gov.irs.soi.employment_income_per_capita"
