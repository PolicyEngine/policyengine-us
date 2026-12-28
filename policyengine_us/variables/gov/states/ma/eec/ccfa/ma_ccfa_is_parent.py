from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_or_carry_over
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
    linked_child_count,
    unlinked_parent,
)

# A modeling choice, not a rule: a filer at least this many years older or younger
# than a child's known parent is taken for a grandparent or a grown child of that
# parent, not for the child's other parent.
OTHER_PARENT_AGE_GAP = 15


def has_own_entry(person, name, year):
    """Whether each person has an entry of their own for a yearly input.

    Core fills in the people whom a household's entries leave out, so only the
    entries tell a blank from an entered 0. A data file has no such entries:
    there every row counts as entered.
    """
    simulation = person.simulation
    if not (
        has_input_for_period(simulation, name, year)
        or has_input_or_carry_over(simulation, name, year)
    ):
        return person.filled_array(False)
    situation = getattr(simulation, "situation_input", None) or getattr(
        simulation, "_ltss_builder_input", None
    )
    rows = (situation or {}).get("people")
    if not rows or person.count % len(rows):
        return person.filled_array(True)
    years = []
    for row in rows.values():
        entry = (row or {}).get(name)
        if not isinstance(entry, dict):
            entry = {year: entry}
        years.append(
            {to_period(k).start.year for k, v in entry.items() if v is not None}
        )
    # An entry for an earlier year carries forward until a later one replaces it.
    known = [y for entered in years for y in entered if y <= year.start.year]
    if not known:
        return person.filled_array(True)
    latest = max(known)
    return np.resize([latest in entered for entered in years], person.count)


def says_not_a_parent(person, year):
    """Whether a person's own child count or parent status rules them out.

    The website enters a count of 0 for everybody who leaves it blank. So a 0 is an
    answer only if somebody in the home has a positive count or no entry at all.
    """
    count = person("own_children_in_household", year)
    entered = has_own_entry(person, "own_children_in_household", year)
    answered = person.household.any((count > 0) | ~entered)
    denied = has_own_entry(person, "is_parent", year) & ~person("is_parent", year)
    return (entered & answered) | denied


def is_relative_by_ids(person, year, others):
    """Whether parent ids make a person a child, parent or sibling of ``others``."""
    ids = (person("parent_1_id", year), person("parent_2_id", year))
    relative = person.filled_array(False)
    if not any(np.any(parent_id != 0) for parent_id in ids):
        return relative
    person_id = person("person_id", year)
    own_index = np.arange(person.count)
    for member in group_member_indices(person.spm_unit):
        other = (member >= 0) & (member != own_index) & others[member]
        for own in ids:
            named = [person_id[member], *(theirs[member] for theirs in ids)]
            shared = np.any([own == value for value in named], axis=0)
            relative |= other & (own != 0) & shared
        for theirs in ids:
            relative |= other & (theirs[member] != 0) & (theirs[member] == person_id)
    return relative


def may_be_other_parent(person, year, child, identified):
    """Whether a filer may be the other parent of a child with one known parent.

    An id of 0 means that this parent isn't known. An id that names nobody in the
    home means that the other parent lives elsewhere.
    """
    unit = person.spm_unit
    open_child = child
    both_known = True
    for name, row in zip(
        ("parent_1_id", "parent_2_id"), co_resident_parent_indices(person, year)
    ):
        named = person(name, year) != 0
        open_child = open_child & ~(named & (row < 0))
        both_known = both_known & named
    one_known = unit.sum(identified) == 1
    age = person("age", year)
    known_age = unit.sum(where(identified, age, 0))
    return (
        one_known
        & ~identified
        & unit.any(open_child & ~both_known)
        & (np.abs(age - known_age) < OTHER_PARENT_AGE_GAP)
        & ~says_not_a_parent(person, year)
        & ~is_relative_by_ids(person, year, child | identified)
    )


class ma_ccfa_is_parent(Variable):
    value_type = bool
    entity = Person
    label = "Massachusetts CCFA parent of an applying child"
    definition_period = YEAR
    defined_for = StateCode.MA
    documentation = (
        "606 CMR 10.02 and 10.04. Count parents of dependent children, "
        "their spouses and tax filers claiming a child. Without parent IDs, "
        "child counts or reported parent status, every nondependent head "
        "or spouse counts, including another adult filing alone. With one "
        "known parent, another adult filing alone still counts if they alone "
        "may be the other parent: they have no child count, the child has no "
        "second parent ID, and they are within 15 years of the known parent's "
        "age. If several adults may be, none of them counts. For a roommate or "
        "a partner who isn't a parent, enter own_children_in_household as 0, "
        "and enter the parent's own count too: if everybody in the home has 0, "
        "the model reads each 0 as a blank. "
        "A grandparent known only by a child count still counts as a parent."
    )
    reference = (
        # PDF pages 4-5, 13
        "https://www.mass.gov/doc/child-care-financial-assistance-regulations-606-cmr-1000/download#page=4",
        "https://www.mass.gov/doc/eecs-financial-assistance-policy-guide-february-1-2022/download#page=22",
        # PDF pages 19, 22
        "https://www.mass.gov/doc/eec-ccfa-2026-04-income-eligible-consolidated-policies-may-6-2026/download#page=19",
    )

    def formula(person, period, parameters):
        dependent = person("is_tax_unit_dependent", period)
        child = dependent & person("is_child", period)
        parent = (linked_child_count(person, period, child) > 0) | unlinked_parent(
            person, period
        )
        # An is_parent input in another household can mask this child count.
        parent |= person("own_children_in_household", period) > linked_child_count(
            person, period
        )
        filer = person("is_tax_unit_head_or_spouse", period) & ~dependent
        caregiver = parent | (filer & person.tax_unit.any(child))

        # A spouse can file separately but must live in the same SPM unit.
        marital_unit = person.marital_unit
        unit_id = person.spm_unit.reference_entity.members_entity_id
        couple = (marital_unit.nb_persons() == 2) & (
            marital_unit.min(unit_id) == marital_unit.max(unit_id)
        )
        spouse = couple & ~dependent & marital_unit.any(caregiver & ~dependent)
        identified = caregiver | spouse
        # Somebody with a spouse of their own here isn't the known parent's partner.
        files_alone = filer & ~couple & (person.tax_unit.sum(filer) == 1)
        possible = files_alone & may_be_other_parent(person, period, child, identified)
        # A child has at most one other parent, and no entry says which of several.
        other = possible & (person.spm_unit.sum(possible) == 1)
        return where(person.spm_unit.any(parent), identified | other, filer)
