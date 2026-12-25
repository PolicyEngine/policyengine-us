from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nh.dhhs.fanf.income.nh_fanf_countable_income import (
    fanf_total_income,
)


class nh_fanf_countable_income_for_eligibility(Variable):
    value_type = float
    entity = SPMUnit
    label = "New Hampshire FANF countable income for eligibility determination"
    unit = USD
    definition_period = MONTH
    # Keep omitted entries numerically zero but distinct from an entered zero.
    default_value = -0.0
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
        earned = spm_unit("nh_fanf_countable_earned_income_for_eligibility", period)
        return fanf_total_income(spm_unit, period, parameters, earned)
