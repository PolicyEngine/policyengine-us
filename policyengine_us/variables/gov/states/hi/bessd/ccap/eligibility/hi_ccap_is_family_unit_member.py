from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.hi.bessd.ccap.eligibility.hi_ccap_is_dependent_parent import (
    remaining_own_children,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    is_parent_of_child_in_spm_unit,
    linked_child_count,
)


class hi_ccap_is_family_unit_member(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    defined_for = StateCode.HI
    label = "Member of the Hawaii CCAP family unit"
    documentation = (
        "Caretakers and children under 18. The family size counts these people, "
        "and from September 2021 only their income counts. Name both parents "
        "in parent_1_id and parent_2_id, also one who lives elsewhere. Adults "
        "can report all their own children in the home, including grown ones, "
        "in own_children_in_household. A grown child who names both parents "
        "counts only for those two. An unnamed dependent counts only if "
        "the remaining count covers every minor in the unit with an empty "
        "parent entry and all children in care are theirs. Naming both "
        "parents settles which children belong to each adult. "
        "If no parent information is entered for a single filer's child, "
        "another adult filing alone stays in the family as a possible second "
        "parent. From September 2021 this presumption excludes adults who "
        "name a caretaker in the unit as their parent and adults whom a "
        "caretaker names as a parent, with the husband or wife in that "
        "parent's marital unit. It also excludes adults who name the same "
        "parent in the unit as a caretaker does, with their husband or wife, "
        "unless one of the two reports a child whom no parent id names or is "
        "entered as a grandparent raising a grandchild. "
        "An adult whom a caretaker names "
        "stays if another adult is a dependent on the caretaker's return, "
        "or if the named adult is entered as a grandparent raising a "
        "grandchild. Everyone counts in "
        "homes without minors. To override the "
        "result, enter a value for each person in the home. A lone false "
        "or all false leaves the calculated family in place. To exclude an "
        "aunt from activity and hours, mark the parent and child true and "
        "the aunt false. From September 2021, with exactly one person listed, "
        "if an unlisted minor in care names that person and another parent "
        "in the unit, both parents and all minors in the unit naming either "
        "parent count, even without care hours."
    )
    reference = (
        "https://humanservices.hawaii.gov/bessd/files/2021/09/CHAPTER-17-798.3-Child-Care-Payments.pdf#page=9",
        "https://humanservices.hawaii.gov/bessd/files/2021/09/CHAPTER-17-798.3-Child-Care-Payments.pdf#page=24",
    )

    def formula(person, period, parameters):
        return calculated_family(person, period, parameters)


def calculated_family(person, period, parameters):
    # HAR 17-798.3-2. A head or spouse stands in for a caretaker.
    p = parameters(period).gov.states.hi.bessd.ccap.age
    spm_unit = person.spm_unit
    age = person("age", period)
    child = age < p.protective_child_limit
    filer = person("is_tax_unit_head_or_spouse", period) & ~child
    # A child's parent ids name a parent. Without ids, a filer with own
    # children in the home may be one.
    linked = (linked_child_count(person, period, child) > 0) | (
        filer & is_parent_of_child_in_spm_unit(person, period, child)
    )
    # The website fills blank parent slots with zero. A child naming
    # this adult already makes them linked above, so only an unlinked
    # adult needs a child with a free slot in the same SPM unit.
    open_slot = (person("parent_1_id", period) == 0) | (
        person("parent_2_id", period) == 0
    )
    remaining = remaining_own_children(person, period, child)
    linked = linked | (filer & (remaining > 0) & spm_unit.any(child & open_slot))
    linked = linked | person("hi_ccap_is_dependent_parent", period)
    caretaker = linked | (filer & person.tax_unit.any(child))
    # A caretaker's spouse who files apart is a parent or stepparent.
    caretaker = caretaker | (filer & person.marital_unit.any(caretaker))
    # Any other filer may be the second parent, unless the entries name
    # the parents or the home already has two caretakers.
    settled = spm_unit.any(linked) | (spm_unit.sum(caretaker & ~child) >= 2)
    possible_parent = filer & ~settled
    if period.start.year >= 2021:
        possible_parent &= ~names_parent_in_unit(person, period, caretaker)
        # A caretaker's own parent is most often the child's grandparent.
        possible_parent &= ~named_as_parent_in_unit(person, period, caretaker, child)
        # A caretaker's brother or sister isn't the child's second parent.
        possible_parent &= ~siblings_in_unit(person, period, caretaker, child)
    # A home without a child has no family unit to narrow.
    return child | caretaker | possible_parent | ~spm_unit.any(child)


def names_parent_in_unit(person, year, candidates):
    """Whether either parent is among the candidates in this SPM unit."""
    unit = person.spm_unit.reference_entity.members_entity_id
    first, second = co_resident_parent_indices(person, year)
    return ((first >= 0) & (unit[first] == unit) & candidates[first]) | (
        (second >= 0) & (unit[second] == unit) & candidates[second]
    )


def parents_of_candidates(person, year, candidates, child):
    """Adults in this SPM unit whom one of its candidates names as a parent.

    A candidate whose tax unit has an adult besides the head and spouse
    doesn't count, because that adult may be the child's other parent.
    """
    unit = person.spm_unit.reference_entity.members_entity_id
    dependent = ~child & ~person("is_tax_unit_head_or_spouse", year)
    candidates = candidates & ~child & ~person.tax_unit.any(dependent)
    first, second = co_resident_parent_indices(person, year)
    named = np.zeros(person.count, dtype=bool)
    for parent in (first, second):
        local = candidates & (parent >= 0) & (unit[parent] == unit)
        named[parent[local]] = True
    return named


def siblings_in_unit(person, year, candidates, child):
    """Adults who name the same parent as a candidate, and their spouses.

    The result leaves out a couple in which somebody may be the child's parent or
    raises a grandchild.
    """
    parents = parents_of_candidates(person, year, candidates, child)
    sibling = names_parent_in_unit(person, year, parents)
    guessed = person.marital_unit("is_couple_inferred_from_ages", year)
    couple = person.marital_unit
    unnamed = person("own_children_in_household", year) > linked_child_count(
        person, year
    )
    stays = unnamed | person("is_grandparent_raising_grandchild", year)
    return (sibling | (couple.any(sibling) & ~guessed)) & ~couple.any(stays)


def named_as_parent_in_unit(person, year, candidates, child):
    """Adults whom a candidate in this SPM unit names as a parent, and their spouses.

    The result leaves out a grandparent who raises the grandchild and so is a
    caretaker.
    """
    named = parents_of_candidates(person, year, candidates, child)
    raising = person("is_grandparent_raising_grandchild", year)
    named &= ~raising
    # The husband or wife of a caretaker's parent is a grandparent or a
    # step-grandparent too. Ages alone don't show a marriage.
    guessed = person.marital_unit("is_couple_inferred_from_ages", year)
    return named | (person.marital_unit.any(named) & ~guessed & ~raising)


def family_entered(person, year):
    """Whether the home entered its family.

    When one home does, Core stores false for every home that doesn't. A
    family is never empty, so a home with only false entered nothing.
    """
    return has_input_for_period(
        person.simulation, "hi_ccap_is_family_unit_member", year
    ) & person.spm_unit.any(person("hi_ccap_is_family_unit_member", year))


def family_members(person, year, parameters):
    """The family a home entered, or else the calculated one."""
    member = person("hi_ccap_is_family_unit_member", year)
    if not has_input_for_period(
        person.simulation, "hi_ccap_is_family_unit_member", year
    ):
        return member
    calculated = calculated_family(person, year, parameters)
    family = where(family_entered(person, year), member, calculated)
    # The annual size first feeds Exhibit II in September 2021.
    if year.start.year < 2021:
        return family

    # HAR 17-798.3-2. A single listed parent cannot exclude the other
    # resident parent and their child in care from the same family.
    first, second = co_resident_parent_indices(person, year)
    unit = person.spm_unit.reference_entity.members_entity_id
    limit = parameters(year).gov.states.hi.bessd.ccap.age.protective_child_limit
    omitted = (
        (person("age", year) < limit)
        & (person("childcare_hours_per_week", year) > 0)
        & ~member
        & (person.spm_unit.sum(member) == 1)
        & (first >= 0)
        & (second >= 0)
        & (unit[first] == unit)
        & (unit[second] == unit)
        & (member[first] | member[second])
    )
    # Only the children triggering the correction establish parent pairs.
    parents = linked_child_count(person, year, omitted) > 0
    children = (person("age", year) < limit) & names_parent_in_unit(
        person, year, parents
    )
    return family | parents | children
