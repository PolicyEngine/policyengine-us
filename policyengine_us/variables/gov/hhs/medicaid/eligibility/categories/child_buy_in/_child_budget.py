"""Monthly family budgets for the Family Opportunity Act categories."""

import numpy as np
from policyengine_us.model_api import MONTHS_IN_YEAR, has_input_for_period
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.hhs.medicaid.income._medicaid_parents import (
    medicaid_parent_indices,
    medicaid_established_spouse_indices,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    household_member_indices,
    unlinked_parent,
)


def guidelines(size, p, period, parameters):
    lag = "fpl_month" in p and period.start.month < p.fpl_month
    return fpg(size, "CONTIGUOUS_US", period, parameters, year_lag=lag) / MONTHS_IN_YEAR


def family_budget(person, period, parameters, *, count_members):
    """Use linked relatives, with a nuclear-family default without parent ids."""
    year = period.this_year
    p = parameters(period).gov.hhs.medicaid.eligibility.categories.child_buy_in
    states = person.household("state_code_str", year)
    age = person("monthly_age", period)
    excluded = person("medicaid_child_buy_in_income_excluded", period)
    if count_members:
        result = person.family.nb_persons()
        if np.any(states == "CO"):
            result = np.where(
                states == "CO", person("medicaid_household_size", year), result
            )
    else:
        amount = np.maximum(person("ssi_earned_income", period), 0) + np.maximum(
            person("ssi_unearned_income", period), 0
        )
        result = person.family.sum(amount)
    # ND's Medicaid unit and Iowa's final net budget can be supplied directly.
    if not np.isin(states, ["LA", "TX", "IA"]).any():
        return result
    row = np.arange(person.count)
    family = person.family.reference_entity.members_entity_id
    linked = has_parent_ids(person, year)
    fallback_parent = unlinked_parent(person, year) | (
        (age >= p.age_limit)
        & ~person("is_tax_unit_dependent", year)
        & ~person("is_parent", year)
    )
    # Siblings can share an absent parent. Only a co-resident parent
    # contributes their own income to the budget.
    id1 = person("parent_1_id", year)
    id2 = person("parent_2_id", year)
    natural = co_resident_parent_indices(person, year)
    step = medicaid_parent_indices(person, year)
    spouse = medicaid_established_spouse_indices(person, year)
    for code in ("LA", "TX", "IA"):
        if not np.any(states == code):
            continue
        first, second = natural if code == "LA" else step
        sibling_age = age < p.age_limit
        if code == "TX":
            # 1 TAC 361.111(c)(2) includes the birthday month itself.
            attending = person("medicaid_child_buy_in_sibling_attendance", period)
            cutoff = np.where(attending, p.TX.student_age, p.TX.sibling_age)
            sibling_age = age < cutoff
            if has_input_for_period(
                person.simulation, "monthly_age", period.last_month
            ):
                previous = person("monthly_age", period.last_month)
                sibling_age |= (age == cutoff) & (previous == cutoff - 1)
            if not count_members:
                single = guidelines(np.ones(person.count), p.TX, period, parameters)
                disregard = (
                    single * p.TX.income_limit / p.TX.counted_share + p.TX.exclusion
                )
                sibling_income = np.maximum(amount - disregard, 0)
        if code == "IA":
            sibling_age &= spouse < 0
        total = np.ones(person.count, dtype=int) if count_members else amount.copy()
        for member in household_member_indices(person):
            other = (member >= 0) & (member != row)
            same_family = family == family[member]
            parent = np.where(
                linked,
                (member == first) | (member == second),
                same_family & fallback_parent[member],
            )
            shared = (
                (first >= 0) & ((first == first[member]) | (first == second[member]))
            ) | (
                (second >= 0) & ((second == first[member]) | (second == second[member]))
            )
            shared |= ((id1 != 0) & ((id1 == id1[member]) | (id1 == id2[member]))) | (
                (id2 != 0) & ((id2 == id1[member]) | (id2 == id2[member]))
            )
            sibling = (
                sibling_age[member]
                & ~parent
                & np.where(
                    linked | linked[member],
                    shared,
                    same_family & ~fallback_parent[member],
                )
            )
            relative = other & (parent | sibling)
            if code == "IA":
                # 441 IAC 75.6(7)(d)(1) also counts the applicant's spouse
                # and either spouse's children. Count each relative once.
                child = (first[member] == row) | (second[member] == row)
                spouses_child = (spouse >= 0) & (
                    (first[member] == spouse) | (second[member] == spouse)
                )
                relative |= other & ((member == spouse) | child | spouses_child)
            if code == "IA" or (code == "TX" and not count_members):
                relative &= ~excluded[member]
            if count_members:
                total = total + relative
            else:
                value = (
                    np.where(sibling, sibling_income[member], amount[member])
                    if code == "TX"
                    else amount[member]
                )
                total = total + np.where(relative, value, 0)
        result = np.where(states == code, total, result)
    return result
