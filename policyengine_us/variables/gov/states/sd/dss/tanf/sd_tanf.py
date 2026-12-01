from policyengine_us.model_api import *


class sd_tanf(Variable):
    value_type = float
    entity = SPMUnit
    label = "South Dakota Temporary Assistance for Needy Families (TANF)"
    unit = USD
    definition_period = MONTH
    reference = "https://sdlegislature.gov/Rules/Administrative/67:10:05:02"
    defined_for = "sd_tanf_eligible"

    def formula(spm_unit, period, parameters):
        payment_standard = spm_unit("sd_tanf_payment_standard", period)
        countable_income = spm_unit("sd_tanf_countable_income", period)
        benefit = max_(payment_standard - countable_income, 0)
        return min_(benefit, payment_standard)

    def formula_2009_12_21(spm_unit, period, parameters):
        p = parameters(period).gov.states.sd.dss.tanf
        payment_standard = spm_unit("sd_tanf_payment_standard", period)
        benefit = sd_tanf.formula(spm_unit, period, parameters)
        # Allow one float32 step at the payment standard to preserve exact dollars.
        benefit = np.floor(benefit + np.spacing(payment_standard))
        return where(benefit >= p.minimum_grant, benefit, 0)
