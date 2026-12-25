from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.dhs.fip._family import (
    names_parent,
    sum_of_own_children,
)
from policyengine_us.variables.gov.states.ia.dhs.fip._schedule import fip_standard
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
)


def divert(earned, unearned, needs):
    """Take ``needs`` out of earned income first, then unearned income."""
    from_earned = min_(max_(earned, 0), needs)
    from_unearned = min_(max_(unearned, 0), needs - from_earned)
    return earned - from_earned, unearned - from_unearned


def deemed_stepparent(person, period):
    """A stepparent outside the grant who lives with the FIP parent."""
    role = person("ia_fip_caretaker_role", period)
    r = role.possible_values
    return (
        (role == r.STEPPARENT)
        & person.spm_unit.any(role == r.PARENT)
        & ~person("ia_fip_excluded_for_ssi", period)
    )


def stepparent_budget(person, period, p):
    """What the needs of a stepparent's own unit leave of the stepparent's income.

    The unit is the stepparent and the tax dependents outside the grant whose
    parent ids name the stepparent, and its needs follow the standard of need.
    A dependent's own income meets only that dependent's needs.

    Returns earned income (net of the 20% deduction and before the 58% work
    disregard), unearned income, and the needs of children shared with the FIP
    parent that the stepparent's income doesn't meet. Other people have zero.
    """
    stepparent = deemed_stepparent(person, period)
    role = person("ia_fip_caretaker_role", period)
    gross_earned = person("ia_fip_nonexempt_earned_income_person", period)
    gross_unearned = person("ia_fip_nonexempt_unearned_income_person", period)
    income = gross_earned + gross_unearned

    def unit_needs(dependent):
        people = 1 + sum_of_own_children(person, period, dependent)
        own_income = sum_of_own_children(person, period, dependent * income)
        return fip_standard(people, p.max_unit_size, p.need_standard) - own_income

    alone, with_another = [
        fip_standard(np.full(person.count, people), p.max_unit_size, p.need_standard)
        for people in (1, 2)
    ]
    dependent = (
        ~person("is_tax_unit_head_or_spouse", period.this_year)
        & ~person("ia_fip_group_member", period)
        & ~person("ia_fip_excluded_for_ssi", period)
        & (income < with_another - alone)
    )
    shared = names_parent(person, period, role == role.possible_values.PARENT)
    needs = unit_needs(dependent)
    shared_needs = needs - unit_needs(dependent & ~shared)

    earned = stepparent * gross_earned * (1 - p.income.earned_income_deduction)
    unearned = stepparent * gross_unearned
    unmet_needs = max_(needs - earned - unearned, 0)
    return (
        *divert(earned, unearned, needs),
        stepparent * min_(unmet_needs, max_(shared_needs, 0)),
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

    # Parents then divert income to the unmet needs of their own barred children.
    # A child's income meets only that child's needs. A child shared with a
    # stepparent belongs to the stepparent's unit, whose income comes first.
    # NOTE: the income of an unmarried partner who shares the barred child isn't
    # tested. Rule 441-41.27(4)"a" allows this diversion only within FIP limits.
    step_earned, step_unearned, step_unmet = stepparent_budget(person, period, p)
    barred_child = person("ia_fip_child_has_caretaker", period) & barred
    child_income = gross_earned + gross_unearned
    needy_child = (
        barred_child
        & ~names_parent(person, period, deemed_stepparent(person, period))
        & (child_income < one_more)
    )
    unmet_needs = max_(
        added_need(spm_unit.sum(needy_child))
        - spm_unit.sum(needy_child * child_income),
        0,
    ) + spm_unit.sum(step_unmet)
    unlinked = ~has_parent_ids(person, period.this_year)
    diverts = parent & (
        (sum_of_own_children(person, period, barred_child) > 0)
        | person.spm_unit.any(barred_child & unlinked)
    )
    parent_earned, parent_unearned = divert(
        spm_unit.sum(diverts * earned), spm_unit.sum(diverts * unearned), unmet_needs
    )
    return (
        spm_unit.sum(~diverts * earned + step_earned) + parent_earned,
        spm_unit.sum(~diverts * unearned + step_unearned) + parent_unearned,
    )
