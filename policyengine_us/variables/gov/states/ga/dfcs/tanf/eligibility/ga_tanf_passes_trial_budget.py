from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ga.dfcs.tanf.income._rounding import (
    drop_fractional_cents,
)
from policyengine_us.variables.gov.states.ga.dfcs.tanf.income._spouse_allocation import (
    spousal_allocation,
)


class ga_tanf_passes_trial_budget(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Passes the Georgia TANF standard-of-need trial budget or is enrolled"
    definition_period = MONTH
    default_value = True
    reference = "https://pamms.dhs.ga.gov/dfcs/_exports/tanf-policy-manual.pdf#page=279"
    defined_for = StateCode.GA

    def formula_2023_05_01(spm_unit, period, parameters):
        person = spm_unit.members
        earned = person("ga_tanf_gross_earned_income", period)
        unearned = person("ga_tanf_gross_unearned_income", period)
        excluded = person("is_ga_tanf_allocable_spouse", period)
        responsible = person.marital_unit.any(excluded) & ~excluded
        work_expense = parameters(
            period
        ).gov.states.ga.dfcs.tanf.income.deductions.work_expense
        # Section 1635 allows the work deduction in the responsible spouse’s trial budget.
        trial_earned = where(
            responsible, max_(drop_fractional_cents(earned, work_expense), 0), earned
        )
        care = spm_unit("ga_tanf_childcare_deduction", period)
        allocation = spousal_allocation(
            spm_unit, period, parameters, trial_earned, unearned, care
        )
        trial_income = (
            max_(spm_unit.sum(trial_earned) - care, 0)
            + spm_unit.sum(unearned)
            - allocation
        )
        standard_of_need = spm_unit("ga_tanf_standard_of_need", period)
        is_enrolled = spm_unit("is_tanf_enrolled", period)
        return is_enrolled | (np.rint(trial_income * 100) < standard_of_need * 100)
