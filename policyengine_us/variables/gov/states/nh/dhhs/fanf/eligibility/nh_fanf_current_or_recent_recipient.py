from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR


class nh_fanf_current_or_recent_recipient(Variable):
    value_type = bool
    entity = SPMUnit
    label = "New Hampshire FANF current or recent recipient"
    definition_period = MONTH
    reference = "https://gc.nh.gov/rules/state_agencies/he-w600.html"
    defined_for = StateCode.NH

    def formula(spm_unit, period, parameters):
        # He-W 654.13(e)(1)-(2) and 656.06(a)(1): a family that receives FANF, or
        # received it "in any one of the previous 6 months".
        received = spm_unit("is_tanf_enrolled", period)
        if period.start.year < FIRST_MODELED_YEAR:
            # prior_receipt_months has no value for these years.
            return received
        p = parameters(period).gov.states.nh.dhhs.fanf
        for months_ago in range(1, int(p.prior_receipt_months) + 1):
            month = period.offset(-months_ago, MONTH)
            received = received | spm_unit("is_tanf_enrolled", month)
            # If another family in the run enters is_tanf_enrolled for the
            # month, this family's reads false, so read its reported receipt
            # too. Skip a month without such an entry: an earlier report
            # carries forward, even past the end of the family's enrollment.
            if has_input_for_period(spm_unit.simulation, "receives_tanf", month):
                received = received | spm_unit("receives_tanf", month)
        return received
