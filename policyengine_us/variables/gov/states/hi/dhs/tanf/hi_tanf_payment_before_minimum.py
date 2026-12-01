from policyengine_us.model_api import *


class hi_tanf_payment_before_minimum(Variable):
    value_type = float
    entity = SPMUnit
    label = "Hawaii TANF payment before the minimum payment test"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://humanservices.hawaii.gov/wp-content/uploads/2018/09/680.pdf#page=5"
    )
    defined_for = "hi_tanf_eligible"

    def formula(spm_unit, period, parameters):
        maximum = spm_unit("hi_tanf_maximum_benefit", period).astype(np.float64)
        income = spm_unit("hi_tanf_countable_income", period)
        return np.floor(min_(max_(maximum - income, 0), maximum))
