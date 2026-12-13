from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


def uses_due_month_couple_budget(spm_unit, period):
    due = spm_unit.members("de_tanf_due_month_pregnant", period)
    return (
        (spm_unit.sum(due) == 1)
        & (spm_unit("spm_unit_size", period) == 2)
        & ~spm_unit("de_tanf_dependent_child_eligible", period)
        & spm_unit("de_tanf_unborn_child_father_in_unit", period)
    )


def need_for_family_size(spm_unit, period, parameters, size):
    state_group = spm_unit.household("state_group_str", period.this_year)
    guideline = fpg(size, state_group, period.this_year, parameters)
    income = parameters(period).gov.states.de.dhss.tanf.income
    return guideline * income.standard_of_need / MONTHS_IN_YEAR


def mother_countable_income(spm_unit, period, parameters):
    p = parameters(period).gov.states.de.dhss.tanf.income.deductions
    person = spm_unit.members
    due = person("de_tanf_due_month_pregnant", period)
    earned = spm_unit.sum(
        due * person("de_tanf_countable_earned_income_person", period)
    )
    care = spm_unit("de_tanf_dependent_care_deduction", period)
    child_support = person("child_support_received", period)
    unearned = max_(
        person("tanf_gross_unearned_income", period)
        - min_(child_support, p.child_support),
        0,
    )
    return max_(earned - care, 0) + spm_unit.sum(due * unearned)
