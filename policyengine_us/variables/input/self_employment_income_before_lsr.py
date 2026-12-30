from policyengine_us.model_api import *


class self_employment_income_before_lsr(Variable):
    value_type = float
    dtype = np.float64
    entity = Person
    label = "self-employment income before labor supply responses"
    unit = USD
    definition_period = YEAR
    reference = "https://uscode.house.gov/us/usc/t26/s1402/#a"
    uprating = "calibration.gov.irs.soi.self_employment_income"
