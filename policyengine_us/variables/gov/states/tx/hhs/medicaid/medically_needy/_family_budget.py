"""Whose income and resources count under 1 TAC §§ 366.1113(b) and 366.843."""

import numpy as np

from policyengine_us.model_api import MONTHS_IN_YEAR
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.hhs.medicaid.income._claiming_tax_unit import (
    medicaid_claiming_tax_unit_value,
)
from policyengine_us.variables.gov.hhs.medicaid.income._medicaid_parents import (
    medicaid_parent_indices,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    household_member_indices,
    has_parent_ids,
    unlinked_parent,
)
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_in_parent_household import (
    household_spouse_rule,
)


def tx_medically_needy_budget(person, period, values, parameters):
    """Count the applicant, their spouse and a child's MAGI-household parents.

    A sibling can increase family size without contributing income or assets.
    A child using the non-filer rules counts co-resident parents, including
    a linked parent on another return. A dependent on the tax route takes
    the claiming parent's and stepparent's amounts from the claiming unit.
    """
    year = period.this_year
    first, second = medicaid_parent_indices(person, year)
    is_spouse = household_spouse_rule(person, year, first, second)
    spouse = np.full(person.count, -1, dtype=int)
    for member in household_member_indices(person):
        spouse = np.where((member >= 0) & is_spouse(member), member, spouse)
    spouse_amount = np.where(spouse >= 0, values[spouse], 0)
    linked = np.where(first >= 0, values[first], 0) + np.where(
        second >= 0, values[second], 0
    )
    # Follow the national family proxy where the child has no parent ids.
    parent = unlinked_parent(person, year)
    unlinked = person.family.sum(parent * values) - parent * values
    unlinked = unlinked - np.where((spouse >= 0) & parent[spouse], spouse_amount, 0)
    resident_parents = np.where(has_parent_ids(person, year), linked, unlinked)

    # Include a co-resident spouse filing separately, once.
    filer = person("is_tax_unit_head_or_spouse", year)
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    separate_spouse = (spouse >= 0) & (tax_unit != tax_unit[spouse])
    filer_amount = person.tax_unit.sum(
        filer * (values + np.where(separate_spouse, spouse_amount, 0))
    )
    claiming_parents = np.where(
        person("medicaid_has_known_claiming_tax_unit", year),
        medicaid_claiming_tax_unit_value(person, year, filer_amount),
        filer_amount,
    )
    non_filer = person("medicaid_uses_non_filer_rules", year)
    dependent = person("medicaid_is_tax_dependent", year)
    parents = np.where(
        non_filer, resident_parents, np.where(dependent, claiming_parents, 0)
    )
    p = parameters(period).gov.hhs.medicaid.household
    child = person("age_in_month", period) < p.child_age_limit.non_student
    return values + spouse_amount + np.where(child, parents, 0)


def tx_monthly_guideline(person, period, parameters, size, rate=0):
    """C-131 rounds each standard and additional person up before the disregard."""
    tx = parameters(period).gov.states.tx.hhs.medicaid
    p = tx.medically_needy.income_limit
    shared = tx.parent.income_limit
    listed = np.minimum(size, shared.max_household_size).astype(int)
    extra = size - listed
    group = person.household("state_group_str", period.this_year)
    lag = period.start.month < p.guideline_update_month
    base = fpg(listed, group, period, parameters, year_lag=lag)
    next_size = fpg(listed + 1, group, period, parameters, year_lag=lag)

    def ceiling(factor):
        return np.ceil(np.round(base * factor / MONTHS_IN_YEAR, 6)) + extra * np.ceil(
            np.round((next_size - base) * factor / MONTHS_IN_YEAR, 6)
        )

    return ceiling(rate), ceiling(1) * shared.fpl_disregard
