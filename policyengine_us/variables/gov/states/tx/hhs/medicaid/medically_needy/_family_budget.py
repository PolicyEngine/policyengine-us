"""Whose income and resources count under 1 TAC §§ 366.1113(b) and 366.843."""

import numpy as np

from policyengine_us.variables.gov.hhs.medicaid.income._claiming_tax_unit import (
    medicaid_claiming_tax_unit_value,
)
from policyengine_us.variables.gov.hhs.medicaid.income._medicaid_parents import (
    medicaid_established_spouse_indices,
    medicaid_parent_indices,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
    unlinked_parent,
)


def tx_medically_needy_budget(person, year, values):
    """Count the applicant, their spouse and a child's MAGI-household parents.

    A sibling can increase family size without contributing income or assets.
    A child using the non-filer rules counts co-resident parents, including
    a linked parent on another return. A dependent on the tax route takes
    the claiming parent's and stepparent's amounts from the claiming unit.
    """
    spouse = medicaid_established_spouse_indices(person, year)
    spouse_amount = np.where(spouse >= 0, values[spouse], 0)
    first, second = medicaid_parent_indices(person, year)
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
    child = person("medicaid_non_filer_child_age_eligible", year)
    return values + spouse_amount + np.where(child, parents, 0)
