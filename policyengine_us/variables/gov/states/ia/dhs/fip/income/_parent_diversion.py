from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.dhs.fip._schedule import fip_standard


def parent_diversion(spm_unit, period, p, schedule):
    """Household totals diverted from excluded parents' own earnings and other income."""
    person = spm_unit.members
    role = person("ia_fip_caretaker_role", period)
    excluded_parent = (
        (role == role.possible_values.PARENT)
        & ~person("ia_fip_immigration_status_eligible_person", period)
        & ~person("ia_fip_excluded_for_ssi", period)
    )
    size = spm_unit("ia_fip_eligible_group_size", period)
    additional_need = fip_standard(size + 1, p.max_unit_size, schedule) - fip_standard(
        size, p.max_unit_size, schedule
    )
    limit = where(excluded_parent, person.spm_unit.project(additional_need), 0)
    earned = person("ia_fip_nonexempt_earned_income_person", period) * (
        1 - p.income.earned_income_deduction
    )
    unearned = person("ia_fip_nonexempt_unearned_income_person", period)
    earned_diversion = min_(max_(earned, 0), limit)
    unearned_diversion = min_(max_(unearned, 0), limit - earned_diversion)
    return spm_unit.sum(earned_diversion), spm_unit.sum(unearned_diversion)
