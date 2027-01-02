from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


class nh_fanf_current_or_recent_recipient(Variable):
    value_type = bool
    entity = SPMUnit
    label = "New Hampshire FANF current or recent recipient"
    definition_period = MONTH
    reference = "https://gc.nh.gov/rules/state_agencies/he-w600.html"
    defined_for = StateCode.NH

    def formula(spm_unit, period, parameters):
        # Current He-W 654.13(b), (e) and 656.06(a)(1). Earlier years were not checked.
        months = parameters(period).gov.states.nh.dhhs.fanf.prior_receipt_months
        name = "is_tanf_enrolled"
        received = np.zeros(spm_unit.count, dtype=bool)
        for n in range(months + 1):
            month = period.offset(-n, "month")
            # set_input can supply true after the situation was built.
            # A stored false may just fill a blank beside another family.
            received |= spm_unit(name, month) | (
                ~reported(spm_unit, name, month) & spm_unit("receives_tanf", month)
            )
        return received
