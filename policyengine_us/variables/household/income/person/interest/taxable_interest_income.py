from policyengine_us.model_api import *


class taxable_interest_income(Variable):
    value_type = float
    dtype = np.float64
    entity = Person
    label = "taxable interest income"
    unit = USD
    definition_period = YEAR
    uprating = "calibration.gov.irs.soi.taxable_interest_income"
