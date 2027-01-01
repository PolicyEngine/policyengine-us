import numpy as np

from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.gov.states.wi.dcf.works._applicants import reported_false
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    has_parent_ids,
    household_member_indices,
)


def established_parent_indices(person, period):
    """Rows of each person's co-resident biological or adoptive parents.

    The shared parent ids also name stepparents, so each slot has a Missouri
    input that rules its parent out. A slot without such a parent is -1.
    """
    year = period.this_year
    first, second = co_resident_parent_indices(person, year)
    return (
        np.where(person("mo_tanf_parent_1_is_biological_or_adoptive", year), first, -1),
        np.where(
            person("mo_tanf_parent_2_is_biological_or_adoptive", year), second, -1
        ),
    )


def parents_of(person, period, children, group=None):
    """Whether each person is an established parent of one of ``children``.

    ``group`` limits this to parents in the same group as the child, given
    as one group number per person.
    """
    parents = np.zeros(person.count, dtype=bool)
    for parent in established_parent_indices(person, period):
        relevant = children & (parent >= 0)
        if group is not None:
            relevant = relevant & (group[parent] == group)
        parents[parent[relevant]] = True
    return parents


def non_parent_caretaker(person, period, dependent_child):
    """Respect a personal denial when no presumed parent remains on the return."""
    year = period.this_year
    marked = person("mo_tanf_is_non_parent_caretaker", year)
    flag = "mo_tanf_is_parent_of_dependent_child"
    # Core fills unanswered rows with false when anyone answers.
    answered_no = reported(person, flag, year) & ~person(flag, year)
    adult = person("is_tax_unit_head_or_spouse", year) & ~person(
        "is_tax_unit_dependent", year
    )
    # With a possible parent, the other spouse could be a stepparent
    # whose income cannot be deemed without the child's parent ids.
    presumed_parent = person.tax_unit.any(adult & ~marked & ~answered_no)
    case_child = dependent_child & person("mo_tanf_immigration_status_eligible", period)
    unknown = person.tax_unit.any(case_child & ~has_parent_ids(person, year))
    # 13 CSR 40-2.300(5)(D) asks for no parent "in the home".
    # A parent on another return in the same home also counts.
    parent = person(flag, year) & ~marked
    separate_parent = person.household.sum(parent) > person.tax_unit.sum(parent)
    return marked | (
        adult & answered_no & unknown & ~presumed_parent & ~separate_parent
    )


def tax_unit_parent(person, period, dependent_child, case_child):
    """The annual parent flag, for a parent of a case child in their tax unit.

    The flag covers every dependent child in the home. A case child is a
    dependent child who meets the immigration rules. When all case children
    in the person's tax unit have known ids, and the person is named only by
    other children, the flag says nothing about the case children here.
    """
    flag = person("mo_tanf_is_parent_of_dependent_child", period.this_year)
    tax_unit_id = person.tax_unit.reference_entity.members_entity_id
    only_of_others = parents_of(person, period, dependent_child) & ~parents_of(
        person, period, case_child, tax_unit_id
    )
    unknown_child = case_child & ~has_parent_ids(person, period.this_year)
    return flag & ~(only_of_others & ~person.tax_unit.any(unknown_child))


def parents_by_count(person, period, case_child):
    """Find unmarried parents on another return whose count covers everybody at home who could be their child."""
    year = period.this_year
    nobody = np.zeros(person.count, dtype=bool)
    own = person("own_children_in_household", year)
    # First full month under 13 CSR 40-2.300(5)(C), effective April 30, 2016.
    if period.start < (2016, 5, 1) or not np.any(own > 0):
        return nobody

    age = person("age", year)
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    spm_unit = person.spm_unit.reference_entity.members_entity_id
    # Two IDs settle parentage even when a parent lives elsewhere.
    open_child = (
        case_child
        & ((person("parent_1_id", year) == 0) | (person("parent_2_id", year) == 0))
        & person("mo_tanf_parent_1_is_biological_or_adoptive", year)
        & person("mo_tanf_parent_2_is_biological_or_adoptive", year)
    )
    first, second = co_resident_parent_indices(person, year)
    row = np.arange(person.count)

    def count_includes(children, own_return):
        # A named child can explain a count even below the usual age gap.
        included = np.zeros(person.count, dtype=int)
        others = np.zeros(person.count, dtype=int)
        for member in household_member_indices(person):
            at_home = member >= 0
            younger = at_home & (age - age[member] >= PARENT_AGE_GAP)
            named = at_home & ((first[member] == row) | (second[member] == row))
            same_return = tax_unit[member] == tax_unit
            in_scope = (
                same_return
                if own_return
                else ~same_return & (spm_unit[member] == spm_unit)
            )
            child = younger & in_scope & children[member]
            included += child
            others += (younger | named) & ~child
        if own_return:
            return (included > 0) & (own > others)
        # If a parent of only some children makes the family financially
        # ineligible, the other children and their parent can apply without
        # that parent (DSS Manual 0210.005.05).
        return (included > 0) & (own >= others + included)

    # Without evidence on the child's return the filer could be a relative
    # such as a grandparent or uncle.
    filer = count_includes(open_child, True) | parents_of(
        person, period, case_child, tax_unit
    )
    filer = filer & ~person("mo_tanf_is_non_parent_caretaker", year)
    unmarried = person.marital_unit.nb_persons() < 2
    # An entry for one person sets everybody without one to false, so only
    # the person's own answer rules a parent out.
    ruled_out = reported_false(person, "mo_tanf_is_parent_of_dependent_child", year)
    return (
        unmarried
        & ~ruled_out
        & count_includes(open_child & person.tax_unit.any(filer), False)
    )
