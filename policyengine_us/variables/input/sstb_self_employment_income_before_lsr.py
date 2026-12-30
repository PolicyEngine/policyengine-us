from policyengine_us.model_api import *


class sstb_self_employment_income_before_lsr(Variable):
    value_type = float
    dtype = np.float64
    entity = Person
    label = "SSTB self-employment income before labor supply responses"
    unit = USD
    documentation = (
        "SSTB self-employment non-farm income before labor supply responses."
    )
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t26/s1402/#a",
        "https://uscode.house.gov/us/usc/t26/s199A/#d-2",
    )
    uprating = "calibration.gov.irs.soi.self_employment_income"
