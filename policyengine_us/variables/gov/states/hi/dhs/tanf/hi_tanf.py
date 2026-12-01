from policyengine_us.model_api import *


class hi_tanf(Variable):
    value_type = float
    entity = SPMUnit
    label = "Hawaii TANF benefit amount"
    unit = USD
    definition_period = MONTH
    reference = (
        # HAR § 17-680-7(d)-(e), PDF pages 5-6.
        "https://humanservices.hawaii.gov/wp-content/uploads/2018/09/680.pdf#page=5",
        "https://humanservices.hawaii.gov/wp-content/uploads/2024/12/Hawaii_TANF_State_Plan_Signed_Certified-Eff_20231001.pdf#page=22",
    )
    defined_for = "hi_tanf_eligible"

    def formula(spm_unit, period, parameters):
        maximum_benefit = spm_unit("hi_tanf_maximum_benefit", period)
        countable_income = spm_unit("hi_tanf_countable_income", period)

        benefit = max_(maximum_benefit - countable_income, 0)
        capped_benefit = min_(benefit, maximum_benefit)
        payment = np.floor(np.round(capped_benefit, 2))
        minimum_payment = parameters(period).gov.states.hi.dhs.tanf.minimum_payment
        return where(payment >= minimum_payment, payment, 0)
