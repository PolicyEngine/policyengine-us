from policyengine_us.model_api import *


class nh_fanf_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "New Hampshire FANF income eligible"
    definition_period = MONTH
    reference = (
        "https://gc.nh.gov/rsa/html/xii/167/167-77-g.htm",
        "https://gc.nh.gov/rsa/html/xii/167/167-79.htm",
        "https://gc.nh.gov/rules/state_agencies/he-w600.html",
        "https://www.dhhs.nh.gov/fam_htm/html/611_01_computing_eligibility_fam.htm",
    )
    defined_for = StateCode.NH

    def formula(spm_unit, period, parameters):
        countable_income = spm_unit("nh_fanf_countable_income_for_eligibility", period)
        payment_standard = spm_unit("nh_fanf_payment_standard", period)
        # RSA 167:79 III(e) and FAM 611.01: net income must be less than
        # the payment standard.
        rounded_income = np.round(countable_income.astype(np.float64), 2)
        rounded_standard = np.round(payment_standard.astype(np.float64), 2)
        return rounded_income < rounded_standard
