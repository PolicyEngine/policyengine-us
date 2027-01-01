from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.cash.income._clear_case import (
    PARENT_AGE_GAP,
)
from policyengine_us.variables.gov.states.ca.cdss.tanf.cash.eligibility.ca_tanf_has_other_adult import (
    parent_roles,
)
from policyengine_us.variables.gov.states.ca.cdss.tanf.cash.eligibility.ca_tanf_is_assistance_unit_member import (
    receives_ssi_or_ssp,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    household_member_indices,
    linked_child_count,
)


def _income_is_in_case(person, year, child):
    """Whether a person's income surely belongs to the one cash aid case in the home.

    It is false for somebody on SSI. It is also false for everybody in a home
    without a child, with two tax returns, with a person besides the head and
    spouse who is old enough to be a child's parent, or with a grandparent who
    raises a grandchild. Somebody there may be outside the case. ``child`` marks
    the people whom the program takes for children.
    """
    # `person.spm_unit` gives each person the value of the home.
    home = person.spm_unit
    age = person("age", year)
    youngest = home.min(where(child, age, np.inf))
    one_return = home.sum(person("is_tax_unit_head", year)) == 1
    possible_parent = ~person("is_tax_unit_head_or_spouse", year) & (
        age >= youngest + PARENT_AGE_GAP
    )
    raises_grandchild = person("is_grandparent_raising_grandchild", year)
    receives_ssi = (person("ssi", year) > 0) | (add(person, year, ["receives_ssi"]) > 0)
    return (
        home.any(child)
        & one_return
        & ~home.any(possible_parent)
        & ~home.any(raises_grandchild)
        & ~receives_ssi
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
    # Of the children, the unit leaves out only those on SSI or its supplement. Don't
    # read the membership variable: a nonparent caretaker's depends on this income.
    eligible = (
        child
        & ~receives_ssi_or_ssp(person, year)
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
    spouse. MPP 44-133.1 also counts it for a nonparent caretaker who joins the case
    (MPP 82-828.21). Membership leaves out one who doesn't. Without a child, the
    case is the pregnant person (MPP 82-820.24).
    """
    child = parent_roles(person, year, parameters)[0]
    children = person.household.sum(child)
    named = (linked_child_count(person, year, child) == children) | (
        is_parent_of_half_sibling(person, year, child)
    )
    named = named & (person.spm_unit.sum(child) == children)
    parent = person("ca_tanf_parent_or_spouse", year)
    clear = parent & _income_is_in_case(person, year, child)
    caretaker = person("ca_tanf_nonparent_caretaker", year)
    return where(
        person.spm_unit.any(child),
        named | clear | caretaker,
        person("is_pregnant", year),
    )
