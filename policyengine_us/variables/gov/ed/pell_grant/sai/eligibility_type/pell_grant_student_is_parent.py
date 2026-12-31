from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    group_member_indices,
    tax_unit_parent_indices,
)
from policyengine_us.variables.household.demographic.person.is_irs_qualifying_child import (
    fails_child_relationship_test,
)


def recorded_parents_rule_out_filers(person, period):
    """Whether a person's parent IDs show that no unnamed filer is their parent.

    One recorded parent leaves the other one open, and that can be a filer.
    Two recorded parents settle it, and so does a parent whom the person has
    in common with a filer on their return, because that makes them siblings.
    """
    parent_1 = person("parent_1_id", period)
    parent_2 = person("parent_2_id", period)
    ruled_out = (parent_1 != 0) & (parent_2 != 0) & (parent_1 != parent_2)
    dependent = person("is_tax_unit_dependent", period)
    for member in group_member_indices(person.tax_unit):
        filer = (member >= 0) & ~dependent[member]
        for filers_parent in (parent_1[member], parent_2[member]):
            ruled_out |= (
                filer
                & (filers_parent != 0)
                & ((filers_parent == parent_1) | (filers_parent == parent_2))
            )
    return ruled_out


class pell_grant_student_is_parent(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Independent student is a parent for Pell Grant income limits"
    documentation = """
    A filer counts as a parent through is_parent, a parent link on the
    return, or a younger dependent whose relationship permits parenthood.
    If your child lives elsewhere on someone else's return, enter is_parent
    as true. At $45,000 in 2026 this can give the $740 minimum instead of $0.

    HEAD_OF_HOUSEHOLD meets the filing condition, but 20 USC §1070a(a)(2)(D)
    also requires the student to be a parent. Under 26 USC §2(b)(1)(A)(i),
    a parent can qualify as head of household even when a parent in another
    home claims the child. A student supporting a younger sibling can have
    the same filing status and one-person return.

    For a child living with the student, set the child's parent_1_id or
    parent_2_id to the student's person_id, even across tax returns. Without
    parent IDs, enter own_children_in_household or is_parent for the student.
    Filing status alone cannot establish that relationship.
    """
    reference = (
        "https://uscode.house.gov/us/usc/t20/s1070a/#a-2-D",
        "https://uscode.house.gov/us/usc/t20/s1070a/#b-1-C",
        "https://uscode.house.gov/us/usc/t26/s2/#b-1-A-i",
    )

    def formula(person, period, parameters):
        dependent = person("is_tax_unit_dependent", period)
        # What the household records comes first. The statute asks whether the
        # student "is a parent", so it doesn't matter who claims the child.
        # is_parent reads parent IDs within the household, so also read those of
        # people on the student's return who live elsewhere.
        named = np.concatenate(tax_unit_parent_indices(person, period))
        named_parent = np.bincount(named[named >= 0], minlength=person.count) > 0
        recorded_parent = person("is_parent", period) | named_parent
        # Ages only fill the gap for dependents whose parent IDs leave open whether
        # a filer is their parent. Leave out those recorded as a filer's parent or
        # grandparent, or as unrelated.
        unresolved = (
            dependent
            & ~fails_child_relationship_test(person, period)
            & ~recorded_parents_rule_out_filers(person, period)
        )
        # The statute gives no age limit for the child, so any of them who is
        # younger than the older filer counts as a child.
        age = person("age", period)
        older_filer_age = person.tax_unit.max(where(dependent, -np.inf, age))
        presumed_child = unresolved & (age < older_filer_age)

        return ~dependent & (recorded_parent | person.tax_unit.any(presumed_child))
