from policyengine_us.model_api import *


class ga_tanf_passes_trial_budget(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Passes the Georgia TANF standard-of-need trial budget or is enrolled"
    definition_period = MONTH
    default_value = True
    reference = "https://pamms.dhs.ga.gov/dfcs/_exports/tanf-policy-manual.pdf#page=279"
    defined_for = StateCode.GA

    def formula_2023_05_01(spm_unit, period, parameters):
        earned = add(spm_unit, period, ["ga_tanf_gross_earned_income"])
        unearned = add(spm_unit, period, ["ga_tanf_gross_unearned_income"])
        care_deduction = spm_unit("ga_tanf_childcare_deduction", period)
        trial_income = max_(earned - care_deduction, 0) + unearned
        standard_of_need = spm_unit("ga_tanf_standard_of_need", period)
        is_enrolled = spm_unit("is_tanf_enrolled", period)
        return is_enrolled | (trial_income < standard_of_need)
