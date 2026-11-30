from policyengine_us.model_api import *


class ny_tanf(Variable):
    value_type = float
    entity = SPMUnit
    label = "New York TANF"
    unit = USD
    definition_period = MONTH
    defined_for = "ny_tanf_eligible"
    reference = "https://www.nysenate.gov/legislation/laws/SOS/131-A"

    def formula(spm_unit, period, parameters):
        need_standard = spm_unit("ny_tanf_need_standard", period)
        income = spm_unit("ny_tanf_countable_income", period)
        benefit = max_(need_standard - income, 0)
        return min_(benefit, need_standard)

    def formula_2012_10_01(spm_unit, period, parameters):
        minimum_payment = parameters(period).gov.states.ny.otda.tanf.minimum_payment
        benefit = ny_tanf.formula(spm_unit, period, parameters)
        need_standard = spm_unit("ny_tanf_need_standard", period)
        # Allow for float32 error when subtracting income from the need standard.
        rounded_benefit = np.floor(benefit + np.spacing(need_standard))
        return where(rounded_benefit >= minimum_payment, rounded_benefit, 0)
