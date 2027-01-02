from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nc.ncdhhs.tanf.nc_tanf_excluded_non_parent_adult import (
    may_be_unnamed_parent,
)
from policyengine_us.variables.gov.states.nc.ncdhhs.tanf.nc_tanf_non_parent_caretaker import (
    established_stepparent,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    household_member_indices,
    linked_child_count,
    is_parent_of_child_in_spm_unit,
)


class nc_tanf_countable_railroad_benefits(Variable):
    value_type = float
    entity = Person
    label = "North Carolina Work First countable railroad retirement benefits"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.NC
    reference = (
        # PDF pages 1-2, 15, 18, 48
        "https://policies.ncdhhs.gov/wp-content/uploads/wf-114_1-2-2024.pdf#page=1",
    )

    def formula(person, period, parameters):
        # WF-114 section XVI: an ongoing case's lump sum is a resource, not
        # income. A new case's counts only in its application month, which an
        # annual amount can't show, so it is left out too
        # (PolicyEngine/policyengine-us#11287).
        recurring = person("railroad_benefits_excluding_lump_sums", period)
        # WF-114 page 1 counts unearned income "actually received". It adds a
        # withheld Medicare premium back for Social Security and doesn't say
        # for railroad annuities, so the premium stays out.
        withheld = person("railroad_benefits_medicare_premium_withheld", period)
        countable = max_(recurring - max_(withheld, 0), 0)
        # WF-114 section I counts the income of children and their parents,
        # "biological, adoptive, step", and not a non-parent caretaker's.
        age_limit = parameters(period).gov.states.nc.ncdhhs.tanf.eligibility.age_limit
        child = (person("age", period) < age_limit) | person(
            "nc_tanf_pupil_of_18", period
        )
        parent = is_parent_of_child_in_spm_unit(person, period, child)
        parent = parent | established_stepparent(person, period, child)
        # WF-114, effective January 1, 2024, section I.
        if period.start >= (2024, 1, 1):
            missing, _ = missing_second_parent(person, period, child)
            parent = parent | missing
        parent_or_spouse = person.marital_unit.any(parent) & ~person(
            "nc_tanf_non_parent_caretaker", period
        )
        # A parent needs parent ids, is_parent or own_children_in_household. With
        # none of them, the inputs can't tell a parent from a caretaker, and the
        # adult's benefits stay out. A unit without a child is ineligible.
        counted = child | parent_or_spouse | ~person.spm_unit.any(child)
        return where(counted, countable, 0)


def missing_second_parent(person, period, child):
    """Return parents required by open IDs and adults ruled out by the counts."""
    spare = person("own_children_in_household", period) - linked_child_count(
        person, period
    )
    adult = ~child & (spare > 0)
    if not np.any(adult):
        return adult, adult

    age = person("age", period)
    first, second = co_resident_parent_indices(person, period)
    blank_first = person("parent_1_id", period) == 0
    blank_second = person("parent_2_id", period) == 0
    partial = child & (blank_first ^ blank_second)
    units = person.spm_unit.reference_entity.members_entity_id
    own = np.arange(person.count)
    possible = np.zeros(person.count, dtype=int)
    alternatives = np.zeros(person.count, dtype=int)
    couple = person.marital_unit.reference_entity.members_entity_id
    inferred = person.marital_unit("is_couple_inferred_from_ages", period)
    explained = np.zeros(person.count, dtype=int)
    # The count covers the whole household, including grown children and
    # children in other units. Already linked children used up their count.
    for member in household_member_indices(person):
        # The reported count can require a child in this unit even when
        # the gap is too small to infer the relationship from age alone.
        in_unit = partial[member] & (units[member] == units)
        spouse_child = (
            adult
            & (member >= 0)
            & (member != own)
            & (first[member] != own)
            & (second[member] != own)
            & ~(child[member] & (units[member] == units))
            & (
                ((first[member] >= 0) & (couple[first[member]] == couple))
                | ((second[member] >= 0) & (couple[second[member]] == couple))
            )
        )
        explained += spouse_child
        candidate = (
            adult
            & ~spouse_child
            & (member >= 0)
            & ((couple[member] != couple) | inferred)
            & (in_unit | (age >= age[member] + PARENT_AGE_GAP))
            & (blank_first[member] | blank_second[member])
            & (first[member] != own)
            & (second[member] != own)
        )
        possible += candidate
        alternatives += candidate & ~in_unit

    spare = spare - explained
    # WF-114 I includes both parent and stepparent. Their counts can
    # overlap, so reserve the larger count once per couple in this unit.
    required = where(adult & (spare <= possible), max_(spare - alternatives, 0), 0)
    together = ~inferred & (
        person.marital_unit.min(units) == person.marital_unit.max(units)
    )
    first_member = own == person.marital_unit.min(own)
    shared = where(first_member, person.marital_unit.max(required), 0)
    slots = person.spm_unit.sum(where(together, shared, required))
    openings = person.spm_unit.sum(partial)
    consistent = slots <= openings
    # An impossible count or evidence of another relationship cannot
    # establish parenthood. Keep the shared rule for two blank ids.
    parent = (
        (required > 0)
        & consistent
        & may_be_unnamed_parent(person, period, child)
        & ~person.marital_unit.any(person("is_grandparent_raising_grandchild", period))
    )
    # WF-114 I and III use the same family for income and need. When a
    # spouse's linked child exhausts the count, neither the couple nor
    # their grown child belongs in a niece's child-only payment.
    explained_couple = person.marital_unit.any(adult & (spare <= 0))
    grown = ((first >= 0) & explained_couple[first]) | (
        (second >= 0) & explained_couple[second]
    )
    # A separate adult cannot fill a slot already needed by a parent.
    filled = (slots == openings) & ~person.spm_unit.any((required > 0) & ~parent)
    resolved = (openings > 0) & ~person.spm_unit.any(child & blank_first & blank_second)
    return parent, resolved & (explained_couple | grown | filled)
