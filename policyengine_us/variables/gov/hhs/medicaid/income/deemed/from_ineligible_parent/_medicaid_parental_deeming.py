from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_is_married,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.status._ssi_parental_deeming_child import (
    _ssi_parental_deeming_child,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.status.is_ssi_ineligible_parent import (
    _ssi_ineligible_parent,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    household_member_indices,
    is_parent_of_any,
    unlinked_parent,
)


def medicaid_deeming_age(person, period, state):
    """Age before this month's birthday for Missouri and Virginia deeming."""
    year = period.this_year
    age = person("age", year)
    # MHABD 0805.020.05 and M0530.002 keep deeming through the
    # attainment month. Virginia counts the day before the birthday.
    # With no birth month the annual age still stands for the year.
    birth_month = person("social_security_birth_month", year)
    day_one = person("social_security_birth_day", year) == 1
    attainment = birth_month - ((state == "VA") & day_one)
    return age - (period.start.month <= attainment)


def medicaid_parental_deeming_children(person, period, state):
    """Identify children for both the income and spenddown budgets."""
    year = period.this_year
    children = _ssi_parental_deeming_child(person, year)
    missouri = state == "MO"
    age = medicaid_deeming_age(person, period, state)
    if np.any(missouri):
        # MHABD 0805.020.05 excludes a married child living with their spouse.
        missouri_children = (age < 18) & ~_ssi_is_married(
            person, year, co_resident=True
        )
        children = where(missouri, missouri_children, children)
    # M0530.002(B) uses age 21 for ABD deeming.
    children = where(state == "VA", age < 21, children)
    return (
        children
        & person("is_ssi_aged_blind_disabled", year)
        & person("is_medicaid_immigration_status_eligible", year)
    )


def medicaid_parental_deeming_parents(person, period, parameters, state, children):
    """Identify parents for both the income and spenddown budgets."""
    year = period.this_year
    virginia = state == "VA"
    missouri = state == "MO"
    ineligible_parent = person("is_ssi_ineligible_parent", year)
    if (
        np.any(missouri & children)
        and annual_input(person, period, "is_ssi_ineligible_parent") is None
    ):
        state_parents = _ssi_ineligible_parent(
            person, year, parameters, missouri & children
        )
        ineligible_parent = where(missouri, state_parents, ineligible_parent)
    if np.any(missouri):
        # MHABD 0805.020.15 uses natural or adoptive parents.
        ineligible_parent = ineligible_parent & (
            ~missouri | is_parent_of_any(person, year, missouri & children)
        )

    if np.any(virginia):
        # M0530.300(B) uses co-resident parents ineligible for Medicaid.
        related = is_parent_of_any(person, year, virginia & children)
        va_parents = related & ~person("va_medicaid_parent_eligible", year)
        ineligible_parent = where(virginia, va_parents, ineligible_parent)
    return ineligible_parent


def va_deeming_parent_rows(person, period, parents, children):
    """Resolve Virginia's co-resident parents once for each child's budget."""
    year = period.this_year
    first, second = co_resident_parent_indices(person, year)
    first = where(children & (first >= 0) & parents[first], first, -1)
    second = where(children & (second >= 0) & parents[second], second, -1)
    unlinked = children & ~has_parent_ids(person, year)
    if np.any(unlinked):
        # Without IDs require both a shared household and a shared return.
        # The unlinked-parent proxy cannot resolve more than two candidates.
        possible = parents & unlinked_parent(person, year)
        tax_unit = person.tax_unit.reference_entity.members_entity_id
        own_row = np.arange(person.count)
        count = np.zeros(person.count, dtype=int)
        for member in household_member_indices(person):
            matches = (
                unlinked
                & (member >= 0)
                & (member != own_row)
                & possible[member]
                & (tax_unit[member] == tax_unit)
            )
            count += matches
            first = where(matches & (count == 1), member, first)
            second = where(matches & (count == 2), member, second)
        first = where(count > 2, -1, first)
        second = where(count > 2, -1, second)
    # The order of the parents' IDs must not affect the sharing group.
    return np.sort(np.column_stack((first, second)), axis=1)


def va_parent_total(rows, amounts):
    return np.sum(where(rows >= 0, amounts[rows], 0), axis=1)


def va_deeming_child_count(rows, children):
    """Count children with the same set of responsible parents."""
    result = np.zeros(len(rows), dtype=int)
    if not np.any(children):
        return result
    _, pair, counts = np.unique(
        rows[children], axis=0, return_inverse=True, return_counts=True
    )
    result[children] = counts[pair]
    return result


def va_child_allocation_total(
    person, child_rows, sib_rows, allocations, va_children, va_siblings
):
    """Sum allocations of VA siblings who share a resolved deeming parent."""
    total = np.zeros(person.count)
    if not (np.any(va_children) and np.any(va_siblings)):
        return total
    c0, c1 = child_rows[:, 0], child_rows[:, 1]
    s0, s1 = sib_rows[:, 0], sib_rows[:, 1]
    for member in household_member_indices(person):
        valid = (member >= 0) & va_children
        safe = np.maximum(member, 0)
        is_sib = valid & va_siblings[safe]
        ms0, ms1 = s0[safe], s1[safe]
        shares_parent = ((ms0 >= 0) & ((ms0 == c0) | (ms0 == c1))) | (
            (ms1 >= 0) & ((ms1 == c0) | (ms1 == c1))
        )
        total = total + where(is_sib & shares_parent, allocations[safe], 0)
    return total
