from policyengine_us.model_api import *


class nh_fanf(Variable):
    value_type = float
    entity = SPMUnit
    label = "New Hampshire Financial Assistance to Needy Families"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://gc.nh.gov/rsa/html/xii/167/167-77-g.htm",
        "https://gc.nh.gov/rules/state_agencies/he-w600.html",
        "https://www.dhhs.nh.gov/sr_htm/html/sr_97-03_dated_02_97.htm",
    )
    defined_for = "nh_fanf_eligible"

    def formula(spm_unit, period, parameters):
        payment_standard = spm_unit("nh_fanf_payment_standard", period)
        countable_income = spm_unit("nh_fanf_countable_income", period)
        benefit = max_(payment_standard - countable_income, 0)
        return min_(benefit, payment_standard)

    def formula_2021_12_17(spm_unit, period, parameters):
        p = parameters(period).gov.states.nh.dhhs.fanf
        benefit = nh_fanf.formula(spm_unit, period, parameters)
        payment_standard = spm_unit("nh_fanf_payment_standard", period)
        # Correct up to one float32 step at the scale of the payment
        # standard before flooring, so exact dollar grants survive subtraction.
        benefit = benefit.astype(np.float64) + np.spacing(payment_standard)
        grant = np.floor(benefit / p.grant_rounding_step) * p.grant_rounding_step
        return where(grant >= p.minimum_grant, grant, 0)
