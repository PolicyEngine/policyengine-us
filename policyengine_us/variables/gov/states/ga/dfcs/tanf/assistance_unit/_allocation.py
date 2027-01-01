import numpy as np

from policyengine_us.variables.gov.states.ga.dfcs.tanf.benefit_standards._standard_for_size import (
    ga_tanf_standard_for_size,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    unlinked_parent,
)


def ga_tanf_allocation(spm_unit, period, parameters, income):
    """Section 1635 limits each allocation to the responsible member's income."""
    p = parameters(period).gov.states.ga.dfcs.tanf.financial_standards
    person = spm_unit.members
    member = person("ga_tanf_is_assistance_unit_member", period)
    child = person("ga_tanf_is_child", period)
    receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
    # Sections 1626 and 1630, step 10, require a deficit.
    deficit = person.spm_unit("ga_tanf_responsibility_budget_balance", period) < 0
    excluded = ~member & ~receives_ssi & deficit
    unit = spm_unit.members_entity_id

    marriage = person.marital_unit
    couple = (marriage.nb_persons() == 2) & (marriage.min(unit) == marriage.max(unit))
    spouse = excluded & ~child & couple & marriage.any(member)
    count = (member & marriage.any(spouse)).astype(int)

    eligible_child = excluded & child & person("ga_tanf_child_age_eligible", period)
    year = period.this_year
    linked = has_parent_ids(person, year)
    first, second = co_resident_parent_indices(person, year)
    rows = np.arange(person.count)

    # A parent can be a tax dependent. Use the reported child count only
    # when one parent and one child in the household remain unmatched.
    unmatched_parent = unlinked_parent(person, year)
    unmatched_child = child & ~linked
    candidate = person.household.max(np.where(unmatched_parent, rows, -1)).astype(int)
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    match = (
        unmatched_child
        & (person.household.sum(unmatched_child) == 1)
        & (person.household.sum(unmatched_parent) == 1)
        & (candidate != rows)
        & (person("own_children_in_household", year)[candidate] > 0)
        & (tax_unit[candidate] == tax_unit)
        & (unit[candidate] == unit)
    )
    parents = (np.where(match, candidate, first), second)

    # An explicit ID still takes precedence when the parent lives elsewhere.
    covered = spouse
    for parent, role in zip(parents, ("is_tax_unit_head", "is_tax_unit_spouse")):
        proxy = person.tax_unit.max(np.where(person(role, year), rows, -1))
        payer = np.where(linked | match, parent, proxy).astype(int)
        supported = (
            eligible_child & (payer >= 0) & member[payer] & (unit[payer] == unit)
        )
        count = count + np.bincount(payer[supported], minlength=person.count)
        covered = covered | supported

    # Steps 3, 8 and 13 use each payer's available income at that stage.
    # Both parents can contribute for a shared child, whose needs count once.
    individual_limit = ga_tanf_standard_for_size(
        p.standard_of_need, p.max_table_size, count
    )
    available = spm_unit.sum(np.minimum(np.maximum(income, 0), individual_limit))
    # Separate payers with different obligations each have their own limit.
    recipients = spm_unit.sum(covered)
    shared = spm_unit.sum(count) > recipients
    combined_limit = ga_tanf_standard_for_size(
        p.standard_of_need, p.max_table_size, recipients
    )
    return np.where(shared, np.minimum(available, combined_limit), available)
