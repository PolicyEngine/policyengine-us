from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ms.dhs.tanf.ms_tanf_is_family_member import (
    MINIMUM_YEARS_OLDER_THAN_CHILD,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
)


def is_paid_child_support(person, period):
    """Whether child support is entered on a relative or on a child's parent."""
    return (person("child_support_received", period) > 0) & (
        person("is_related_to_head_or_spouse", period.this_year)
        | person("ms_tanf_is_family_member", period)
    )


def whom_child_support_can_be_for(person, period, in_case):
    """For whom child support entered on each person can be, by the entries.

    Three answers for each person: whether it is entered on the child it is for,
    whether it can be for somebody else in the case, and whether it can be for
    somebody else outside it.

    It can be for a child of any age whose parent ids name the person, or for that
    child's own child. If somebody's ids name nobody here, it can be for them, too:
    for a child under 18 whom an adult raises, and for anyone without a spouse who
    is at least 12 years younger. It is entered on the child if the person is under
    18, or has ids that name a parent here, and it can't be for another child under
    18.
    """
    year = period.this_year
    age = person("age", year)
    dependent = person("is_tax_unit_dependent", year)
    under_18 = person("ms_tanf_meets_child_age_limit", period)
    spouse = person("ssi_co_resident_spouse_index", year)
    first, second = co_resident_parent_indices(person, year)
    names_no_parent = (first < 0) & (second < 0)
    payee = np.flatnonzero(is_paid_child_support(person, period))

    def is_old_enough(child):
        return age[payee] - age[child] >= MINIMUM_YEARS_OLDER_THAN_CHILD

    def can_be_own_child(child):
        return (
            (first[child] == payee)
            | (second[child] == payee)
            | (names_no_parent[child] & (spouse[child] < 0) & is_old_enough(child))
        )

    for_child, for_case, for_others = np.zeros((3, person.count), dtype=bool)
    for member in group_member_indices(person.spm_unit):
        other = member[payee]
        possible = can_be_own_child(other) | (
            # An adult can raise somebody else's child.
            ~under_18[payee]
            & under_18[other]
            & names_no_parent[other]
            & (~dependent[payee] | is_old_enough(other))
        )
        for parent in (first[other], second[other]):
            possible |= (parent >= 0) & (parent != payee) & can_be_own_child(parent)
        possible &= (other >= 0) & (other != payee)
        for_child[payee] |= possible & under_18[other]
        for_case[payee] |= possible & in_case[other]
        for_others[payee] |= possible & ~in_case[other]
    is_entered_on_child = (under_18 | ~names_no_parent) & ~for_child
    return is_entered_on_child, for_case, for_others
