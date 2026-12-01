from policyengine_us.model_api import *


class nh_fanf_current_or_recent_recipient(Variable):
    value_type = bool
    entity = SPMUnit
    label = "New Hampshire FANF current or recent recipient"
    definition_period = MONTH
    reference = "https://gc.nh.gov/rules/state_agencies/he-w600.html"
    defined_for = StateCode.NH

    def formula(spm_unit, period, parameters):
        return spm_unit("is_tanf_enrolled", period)

    def formula_2016_09_20(spm_unit, period, parameters):
        months = parameters(period).gov.states.nh.dhhs.fanf.prior_receipt_months
        received = spm_unit("is_tanf_enrolled", period)
        for n in range(1, months + 1):
            received = received | spm_unit(
                "is_tanf_enrolled", period.offset(-n, "month")
            )
        return received
