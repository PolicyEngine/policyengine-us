from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    household_member_indices,
    is_parent_of_child_in_spm_unit,
    linked_child_count,
    possible_parent,
)


def parent_of_dependent(person, period, children):
    year = period.this_year
    parent = is_parent_of_child_in_spm_unit(person, year, children)
    unmatched = person("own_children_in_household", year) > linked_child_count(
        person, year
    )
    if not np.any(unmatched & ~parent):
        return parent

    # A count covers only co-residents. An absent parent's ID can leave
    # room for a resident parent, but the count could mean a grown child
    # or someone in a different assistance unit instead.
    first = person("parent_1_id", year)
    second = person("parent_2_id", year)
    open_slot = (first == 0) | (second == 0) | (first == second)
    age = person("age_in_month", period)
    unit = person.spm_unit.reference_entity.members_entity_id
    linked_first, linked_second = co_resident_parent_indices(person, year)
    index = np.arange(person.count)
    dependent = np.zeros(person.count, dtype=bool)
    other = np.zeros(person.count, dtype=bool)
    for member in household_member_indices(person):
        possible = (
            (member >= 0)
            & open_slot[member]
            & (age >= age[member] + PARENT_AGE_GAP)
            & (linked_first[member] != index)
            & (linked_second[member] != index)
        )
        in_unit = children[member] & (unit[member] == unit)
        dependent |= possible & in_unit
        other |= possible & ~in_unit
    return parent | (unmatched & dependent & ~other)


class ma_tafdc_assistance_unit_member(Variable):
    value_type = bool
    entity = Person
    label = "Member of the Massachusetts TAFDC assistance unit"
    definition_period = MONTH
    defined_for = StateCode.MA
    documentation = (
        "An unrelated child stays outside the unit unless the child is a "
        "parent or pregnant. The model can still count other adults, such as a "
        "grandparent or an unrelated adult. 106 CMR 704.305(A)(1) does not list "
        "them. It lists the dependent child, the child's parent and the "
        "child's siblings who are themselves dependent children."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-305",
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-330",
    )

    def formula(person, period, parameters):
        # Pregnancy eligibility does not extend the ordinary child age limits.
        p = parameters(period).gov.states.ma.dta.tcap.tafdc.eligibility.age_limit
        student = person("is_in_secondary_school", period.this_year)
        age = person("age_in_month", period)
        child = age < where(student, p.student_dependent, p.dependent)
        related = person("is_tafdc_related_to_head_or_spouse", period.this_year)
        # Another family's is_parent input can leave this one false, so the
        # person's own children count too.
        year = period.this_year
        linked_children = linked_child_count(person, year)
        parent = possible_parent(person, year) | (linked_children > 0)
        # 106 CMR 704.305(A)(4): a pregnant applicant is the unit.
        pregnant = person("is_pregnant", period.this_year)
        # 704.305(A)(1) includes siblings only while dependent. The separate
        # teen-parent unit rules already handle relatives in those homes.
        first, second = co_resident_parent_indices(person, year)
        unit = person.spm_unit.reference_entity.members_entity_id
        linked = ((first >= 0) & (unit[first] == unit)) | (
            (second >= 0) & (unit[second] == unit)
        )
        # A complete household count identifies every other person, including
        # adoptees and children on the same return, regardless of age gap.
        own = person("own_children_in_household", year)
        complete = (own > 0) & (own == person.household.nb_persons() - 1)
        known_child = person.household.sum(complete) > complete
        # Spouses or parents on one return can each account for everyone
        # except each other. Compare group IDs within this household only.
        matching = (own > 0) & (own == person.household.nb_persons() - 2)
        tax_unit = person.tax_unit.reference_entity.members_entity_id
        marriage = person.marital_unit.reference_entity.members_entity_id
        shared_return = tax_unit == person.household.max(where(matching, tax_unit, -1))
        spouses = (person.marital_unit.nb_persons() == 2) & (
            marriage == person.household.max(where(matching, marriage, -1))
        )
        pair = (person.household.sum(matching) == 2) & (
            (person.household.sum(matching & shared_return) == 2)
            | (person.household.sum(matching & spouses) == 2)
        )
        known_child = known_child | (pair & ~matching)
        # With a partial count, a separate return is evidence only when an older
        # parent reports more children than are on that parent's return.
        extra_child = own > max_(person.tax_unit.sum(child & related), linked_children)
        parent_age = person.spm_unit.max(where(extra_child, age, 0))
        separate = (
            related
            & (person.tax_unit.nb_persons() == 1)
            & (parent_age >= age + PARENT_AGE_GAP)
        )
        teen_unit = person.spm_unit.any(
            person("ma_tafdc_teen_parent_living_with_parents", year)
        )
        # An unmatched count cannot identify which of several filers it means.
        dependent_parent = parent_of_dependent(person, period, child & related)
        candidate = separate & ~child & ~dependent_parent & ~pregnant & ~linked
        inferred = candidate & (person.spm_unit.sum(candidate) == 1)
        settled = (age >= p.student_dependent) | reported(
            person, "is_in_secondary_school", year
        )
        grown_child = ~child & settled & (linked | known_child | inferred) & ~teen_unit
        # A return can identify a possible parent when the dependent has
        # no link in the unit and room for another parent.
        id_1 = person("parent_1_id", year)
        id_2 = person("parent_2_id", year)
        open_slot = (id_1 == 0) | (id_2 == 0) | (id_1 == id_2)
        unplaced = (
            child
            & related
            & person("is_tax_unit_dependent", year)
            & ~linked
            & open_slot
        )
        claims = (
            person("is_tax_unit_head", year)
            & person.tax_unit.any(unplaced)
            & ~known_child
        )
        kept = dependent_parent | claims
        # An age-based pairing could be a parent and a grown child.
        kept = kept | (
            (person.marital_unit.nb_persons() == 2)
            & ~person.marital_unit("is_couple_inferred_from_ages", year)
            & person.marital_unit.any(kept)
            & ~known_child
        )
        parent = where(grown_child, kept, parent)
        return ((~child | related) & ~grown_child) | parent | pregnant
