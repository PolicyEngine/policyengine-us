from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.cash.income._clear_case import (
    income_is_in_case,
)
from policyengine_us.variables.gov.states.ca.cdss.tanf.cash.eligibility.ca_tanf_has_other_adult import (
    parent_roles,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    household_member_indices,
    linked_child_count,
)


def is_parent_of_half_sibling(person, year, child):
    """Whether a child shared with another parent puts a person into the case.

    MPP 82-820.332 includes the parents of an eligible half-sibling. The shared
    child has to be eligible. Every other child at home has to name the person
    or, with both ids entered, a parent who shares such a child with the person.
    """
    first, second = co_resident_parent_indices(person, year)
    result = np.zeros(person.count, dtype=bool)
    if not np.any((first >= 0) & (second >= 0)):
        return result
    complete = (person("parent_1_id", year) != 0) & (person("parent_2_id", year) != 0)
    eligible = (
        child
        & person("ca_tanf_is_assistance_unit_member", year)
        & person("ca_tanf_immigration_status_eligible_person", year)
    )
    for adult in household_member_indices(person):
        names = (adult >= 0) & ((first == adult) | (second == adult))
        other = where(first == adult, second, first)
        shared = eligible & names & (other >= 0)
        partner = np.zeros(person.count, dtype=bool)
        partner[other[shared]] = True
        names_partner = ((first >= 0) & partner[first]) | (
            (second >= 0) & partner[second]
        )
        left_out = child & ~names & ~(complete & names_partner)
        counts = person.household.any(shared) & ~person.household.any(left_out)
        result[adult[(adult >= 0) & counts]] = True
    return result


def income_counts(person, year, parameters):
    """Whether the entries show that a person's income counts for CalWORKs.

    MPP 82-820.33 puts a child's parent into the case. So the income counts for
    a parent whom every child at home names, on any tax return, for the named
    parent of a half-sibling, and in a clear case for each parent and parent's
    spouse. Without a child, the case is the pregnant person (MPP 82-820.24).
    """
    child = parent_roles(person, year, parameters)[0]
    children = person.household.sum(child)
    named = (linked_child_count(person, year, child) == children) | (
        is_parent_of_half_sibling(person, year, child)
    )
    named = named & (person.spm_unit.sum(child) == children)
    parent = person("ca_tanf_parent_or_spouse", year)
    clear = parent & income_is_in_case(person, year, child)
    return where(person.spm_unit.any(child), named | clear, person("is_pregnant", year))
