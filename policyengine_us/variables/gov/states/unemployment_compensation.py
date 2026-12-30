from policyengine_us.model_api import *


class unemployment_compensation(Variable):
    value_type = float
    dtype = np.float64
    entity = Person
    label = "unemployment compensation"
    unit = USD
    documentation = (
        "Income from unemployment compensation programs, less any of the "
        "year's compensation repaid in the same year."
    )
    definition_period = YEAR
    # 2024 Pub. 525, Repayment of unemployment compensation.
    reference = "https://www.irs.gov/pub/irs-prior/p525--2024.pdf#page=30"
    uprating = "calibration.gov.irs.soi.unemployment_compensation"
