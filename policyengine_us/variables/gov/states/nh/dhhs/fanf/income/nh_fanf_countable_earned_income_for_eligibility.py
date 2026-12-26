from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nh.dhhs.fanf.income.nh_fanf_countable_income import (
    fanf_income_sum,
)


class nh_fanf_countable_earned_income_for_eligibility(Variable):
    value_type = float
    entity = SPMUnit
    label = "New Hampshire FANF countable earned income for eligibility determination"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://gc.nh.gov/rules/state_agencies/he-w600.html",
        "https://www.dhhs.nh.gov/fam_htm/html/603_01_earned_income_disregards_eid_fam.htm",
        "https://www.dhhs.nh.gov/fam_htm/html/611_01_computing_eligibility_fam.htm",
    )
    defined_for = StateCode.NH

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable)
        # Preserve fractions through the strict income test and grant floor.
        self.dtype = np.float64

    def formula(spm_unit, period, parameters):
        # Per He-W 654.13(b) and (c), applicants who have not received FANF in
        # any of the previous 6 months use a 20% disregard to determine
        # eligibility. Per He-W 654.13(e)(1) and (2), recipients and applicants
        # who received FANF in that period use 50%.
        p = parameters(period).gov.states.nh.dhhs.fanf.income.earned_income_disregard
        gross_earned = fanf_income_sum(
            spm_unit, period, parameters, "tanf_gross_earned_income"
        )
        # For a family that keeps the earlier rules, only this month's enrollment
        # counts. See nh_fanf_uses_earlier_rules.
        is_recipient = where(
            spm_unit("nh_fanf_uses_earlier_rules", period),
            spm_unit("is_tanf_enrolled", period),
            spm_unit("nh_fanf_current_or_recent_recipient", period),
        )
        disregard_rate = where(is_recipient, p.recipient_rate, p.applicant_rate)
        after_disregard = gross_earned * (1 - disregard_rate)

        # Child care deduction applies to earned income (He-W 654.02(b)(3))
        child_care_deduction = spm_unit("nh_fanf_child_care_deduction", period)
        return max_(after_disregard - child_care_deduction, 0)
