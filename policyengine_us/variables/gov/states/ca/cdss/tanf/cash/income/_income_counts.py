from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.cash.income._clear_case import (
    income_is_in_case,
)
from policyengine_us.variables.gov.states.ca.cdss.tanf.cash.eligibility.ca_tanf_has_other_adult import (
    parent_roles,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
)


def income_counts(person, year, parameters):
    """Whether the entries show that a person's income counts for CalWORKs.

    MPP 82-820.33 puts a child's parent into the case. So the income counts for
    a parent whom every child at home names, on any tax return, and in a clear
    case for each parent and parent's spouse. Without a child, the case is the
    pregnant person (MPP 82-820.24).
    """
    child = parent_roles(person, year, parameters)[0]
    children = person.household.sum(child)
    named = (linked_child_count(person, year, child) == children) & (
        person.spm_unit.sum(child) == children
    )
    parent = person("ca_tanf_parent_or_spouse", year)
    clear = parent & income_is_in_case(person, year, child)
    return where(person.spm_unit.any(child), named | clear, person("is_pregnant", year))
