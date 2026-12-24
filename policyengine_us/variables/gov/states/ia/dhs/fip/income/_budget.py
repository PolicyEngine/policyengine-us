from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.dhs.fip._schedule import fip_standard


def divert(earned, unearned, needs):
    """Take ``needs`` out of earned income first, then unearned income."""
    from_earned = min_(max_(earned, 0), needs)
    from_unearned = min_(max_(unearned, 0), needs - from_earned)
    return earned - from_earned, unearned - from_unearned


def budget_income(spm_unit, period, p, schedule):
    """Earned and unearned income left for the unit after every diversion.

    Earned income is net of the 20% deduction and before the 58% work
    disregard. ``schedule`` is the standard of need for the applicant net test
    and the payment standard for the grant.
    """
    person = spm_unit.members
    role = person("ia_fip_caretaker_role", period)
    r = role.possible_values
    receives_ssi = person("ia_fip_excluded_for_ssi", period)
    barred = (
        ~person("ia_fip_immigration_status_eligible_person", period) & ~receives_ssi
    )
    parent = (role == r.PARENT) & ~receives_ssi
    stepparent = (role == r.STEPPARENT) & ~receives_ssi
    counted = person("ia_fip_income_included", period) | stepparent
    earned = (
        counted
        * person("ia_fip_nonexempt_earned_income_person", period)
        * (1 - p.income.earned_income_deduction)
    )
    unearned = counted * person("ia_fip_nonexempt_unearned_income_person", period)

    def added_need(size, people):
        return fip_standard(size + people, p.max_unit_size, schedule) - fip_standard(
            size, p.max_unit_size, schedule
        )

    # A barred parent keeps the amount the parent would add to the schedule. A
    # stepparent outside the grant keeps one person's standard of need.
    size = spm_unit("ia_fip_eligible_group_size", period)
    barred_parent = parent & barred
    own_needs = select(
        [barred_parent, stepparent],
        [
            person.spm_unit.project(added_need(size, 1)),
            fip_standard(np.ones(person.count), p.max_unit_size, p.need_standard),
        ],
        default=0,
    )
    earned, unearned = divert(earned, unearned, own_needs)

    # Parents then divert income to the unmet needs of their barred children.
    barred_child = person("ia_fip_child_has_caretaker", period) & barred
    child_income = spm_unit.sum(
        barred_child
        * (
            person("ia_fip_nonexempt_earned_income_person", period)
            + person("ia_fip_nonexempt_unearned_income_person", period)
        )
    )
    child_needs = added_need(
        size + spm_unit.sum(barred_parent), spm_unit.sum(barred_child)
    )
    parent_earned, parent_unearned = divert(
        spm_unit.sum(parent * earned),
        spm_unit.sum(parent * unearned),
        max_(child_needs - child_income, 0),
    )
    return (
        spm_unit.sum(~parent * earned) + parent_earned,
        spm_unit.sum(~parent * unearned) + parent_unearned,
    )
