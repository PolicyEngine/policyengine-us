from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.dhs.fip._schedule import fip_standard


def divert(earned, unearned, needs):
    """Take ``needs`` out of earned income first, then unearned income."""
    from_earned = min_(max_(earned, 0), needs)
    from_unearned = min_(max_(unearned, 0), needs - from_earned)
    return earned - from_earned, unearned - from_unearned


def stepparent_income(person, period, p):
    """What a stepparent outside the grant has left after their own needs.

    Those needs are one person's standard of need. Earned income is net of the
    20% deduction and before the 58% work disregard. Everyone else has zero.
    """
    role = person("ia_fip_caretaker_role", period)
    counted = (role == role.possible_values.STEPPARENT) & ~person(
        "ia_fip_excluded_for_ssi", period
    )
    earned = person("ia_fip_nonexempt_earned_income_person", period)
    return divert(
        counted * earned * (1 - p.income.earned_income_deduction),
        counted * person("ia_fip_nonexempt_unearned_income_person", period),
        fip_standard(np.ones(person.count), p.max_unit_size, p.need_standard),
    )


def budget_income(spm_unit, period, p, schedule):
    """Earned and unearned income left for the unit after every diversion.

    Earned income is net of the 20% deduction and before the 58% work
    disregard. ``schedule`` is the standard of need for the applicant net test
    and the payment standard for the grant.
    """
    person = spm_unit.members
    role = person("ia_fip_caretaker_role", period)
    parent = role == role.possible_values.PARENT
    barred = ~person("ia_fip_immigration_status_eligible_person", period) & ~person(
        "ia_fip_excluded_for_ssi", period
    )
    size = spm_unit("ia_fip_eligible_group_size", period)

    def added_need(people):
        """What the schedule adds when this many people join the eligible group."""
        return fip_standard(size + people, p.max_unit_size, schedule) - fip_standard(
            size, p.max_unit_size, schedule
        )

    # A parent whom immigration status keeps out retains their own added need.
    one_more = person.spm_unit.project(added_need(1))
    gross_earned = person("ia_fip_nonexempt_earned_income_person", period)
    gross_unearned = person("ia_fip_nonexempt_unearned_income_person", period)
    counted = person("ia_fip_income_included", period)
    earned, unearned = divert(
        counted * gross_earned * (1 - p.income.earned_income_deduction),
        counted * gross_unearned,
        parent * barred * one_more,
    )

    # Parents then divert income to the unmet needs of their barred children. A
    # child's own income meets only that child's needs.
    child_income = gross_earned + gross_unearned
    needy_child = (
        person("ia_fip_child_has_caretaker", period)
        & barred
        & (child_income < one_more)
    )
    unmet_needs = added_need(spm_unit.sum(needy_child)) - spm_unit.sum(
        needy_child * child_income
    )
    parent_earned, parent_unearned = divert(
        spm_unit.sum(parent * earned),
        spm_unit.sum(parent * unearned),
        max_(unmet_needs, 0),
    )
    step_earned, step_unearned = stepparent_income(person, period, p)
    return (
        spm_unit.sum(~parent * earned + step_earned) + parent_earned,
        spm_unit.sum(~parent * unearned + step_unearned) + parent_unearned,
    )
