from policyengine_us.model_api import *


class hi_tanf(Variable):
    value_type = float
    entity = SPMUnit
    label = "Hawaii TANF benefit amount"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://humanservices.hawaii.gov/wp-content/uploads/2018/09/680.pdf#page=5",
        "https://humanservices.hawaii.gov/wp-content/uploads/2024/12/Hawaii_TANF_State_Plan_Signed_Certified-Eff_20231001.pdf#page=22",
    )
    defined_for = "hi_tanf_eligible"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.hi.dhs.tanf
        standard = spm_unit("hi_tanf_payment_standard", period)
        countable_income = spm_unit("hi_tanf_countable_income", period)
        payment = np.floor(min_(standard - countable_income, standard))
        return where(payment >= p.minimum_payment, payment, 0)
