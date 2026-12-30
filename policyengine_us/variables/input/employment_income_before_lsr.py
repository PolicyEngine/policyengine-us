from policyengine_us.model_api import *


class employment_income_before_lsr(Variable):
    value_type = float
    dtype = np.float64
    entity = Person
    label = "employment income before labor supply responses"
    documentation = (
        "For income tax, leave out pay excluded from gross income that has "
        "no separate input, such as combat-zone pay (IRC 112) and a minister's "
        "housing allowance (IRC 107(2)). Payroll taxes and benefit programs "
        "also use this amount and may count that pay."
    )
    unit = USD
    definition_period = YEAR
    reference = "https://uscode.house.gov/us/usc/t26/s3401/#a"
    uprating = "calibration.gov.irs.soi.employment_income"
