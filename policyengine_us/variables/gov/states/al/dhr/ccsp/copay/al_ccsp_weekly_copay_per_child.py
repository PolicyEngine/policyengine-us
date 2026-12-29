from policyengine_us.model_api import *


class al_ccsp_weekly_copay_per_child(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Alabama CCSP weekly per-child parental fee"
    definition_period = MONTH
    defined_for = StateCode.AL
    reference = "https://dhr.alabama.gov/wp-content/uploads/2024/01/Child-Care-Fact-Sheet-2024.pdf"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.al.dhr.ccsp.copay
        # Floor income at 0 so self-employment / farm losses land in the
        # $0 copay band.
        monthly_income = max_(spm_unit("al_ccsp_countable_income", period), 0)
        monthly_fpg = spm_unit("al_ccsp_fpg", period)
        # The fact sheets print whole dollars, and each band starts a dollar
        # above the last one's top. For two people, page 1 of the January 2024
        # sheet prints $0-1643 and then $1644-1808. So the cents of the income
        # don't count: $1,643.99 is still in the first band. Round to cents
        # before dropping them so floating-point noise can't take a dollar off.
        whole_dollar_income = np.floor(np.round(monthly_income, 2))
        # Each top is the nearest dollar of its share of the guideline. Each
        # threshold sits 0.0001 above the share it follows, so round it to a
        # whole percent. Round the top to cents first so floating-point noise
        # can't move a tie.
        scale = p.fee_by_fpl
        fee = np.full_like(monthly_income, scale.amounts[0])
        for threshold, amount in zip(scale.thresholds[1:], scale.amounts[1:]):
            share = round(threshold, 2)
            band_top = np.floor(np.round(monthly_fpg * share, 2) + 0.5)
            fee = where(whole_dollar_income > band_top, amount, fee)
        copay_waived = spm_unit("al_ccsp_copay_waived", period)
        return where(copay_waived, 0, fee)
