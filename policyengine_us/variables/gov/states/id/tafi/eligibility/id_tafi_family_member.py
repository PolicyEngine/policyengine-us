from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.id.tafi.eligibility.id_tafi_age import (
    age_in_tafi_month,
)
from policyengine_us.variables.gov.states.id.tafi.eligibility.id_tafi_caretaker_status import (
    has_tafi_caretaker,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    has_parent_ids,
    household_member_indices,
    is_parent_of_child_in_spm_unit,
    linked_child_count,
    possible_parent,
)


def _dependent_child(spm_unit, period, age_limit):
    age = age_in_tafi_month(spm_unit.members, period)
    caretaker = has_tafi_caretaker(spm_unit.members, period, age, age_limit)
    return (age >= 0) & (age < age_limit) & caretaker


def _pregnant_and_medically_unable_to_work(spm_unit, period):
    pregnant = spm_unit.members("is_pregnant", period.this_year)
    medically_unable = spm_unit.members("id_tafi_medically_unable_to_work", period)
    return pregnant & medically_unable


# Imputation only. A wider age gap suggests a different generation.
MAX_PARENT_AGE_DIFFERENCE = 16


def _entered_dependent(person, year):
    # Tax roles worked out from ages can change with another home's entries,
    # so only an entry shows that somebody is a dependent.
    role = person("tax_unit_role_input", year)
    dependent = role == role.possible_values.DEPENDENT
    if has_input_for_period(person.simulation, "is_tax_unit_dependent", year):
        dependent = dependent | person("is_tax_unit_dependent", year)
    return dependent


def _is_relative(person, year, other):
    """Whether the entered ids make somebody the other's parent, child or sibling."""
    first = person("parent_1_id", year)
    second = person("parent_2_id", year)
    ids = person("person_id", year)
    related = (ids != 0) & ((ids == first[other]) | (ids == second[other]))
    for link in (first, second):
        related |= (link != 0) & (
            (link == ids[other]) | (link == first[other]) | (link == second[other])
        )
    return related


def _married_couple(person, year, age):
    """Entered couples, and those guessed from ages only if they are likely.

    Without entered marital units the model pairs the two oldest adults of a
    tax unit, who can be a parent and a grandparent, or siblings.
    """
    marital = person.marital_unit
    units = person.spm_unit.reference_entity.members_entity_id
    couple = (marital.nb_persons() == 2) & (marital.min(units) == marital.max(units))
    guessed = marital("is_couple_inferred_from_ages", year)
    if not (couple & guessed).any():
        return couple
    row = np.arange(person.count)
    other = where(couple, marital.sum(row) - row, row).astype(int)
    dependent = _entered_dependent(person, year)
    likely = (
        (marital.max(age) - marital.min(age) < MAX_PARENT_AGE_DIFFERENCE)
        & ~_is_relative(person, year, other)
        & ~dependent
        & ~dependent[other]
    )
    return couple & (~guessed | likely)


def _presumed_parent(person, year, age, age_limit, unresolved, named):
    candidate = (
        (age >= age_limit)
        & ~_entered_dependent(person, year)
        & ~person("claimed_as_dependent_on_another_return", year)
    )
    ids = person("person_id", year)
    units = person.spm_unit.reference_entity.members_entity_id
    presumed = np.zeros(person.count, dtype=bool)
    for child in household_member_indices(person):
        parent = named[child]
        # Exclude the named parent, their parents, children and siblings.
        related = (ids == ids[parent]) | _is_relative(person, year, parent)
        presumed |= (
            (child >= 0)
            & unresolved[child]
            & (units == units[child])
            & ~related
            & (age - age[child] >= PARENT_AGE_GAP)
            & (abs(age - age[parent]) < MAX_PARENT_AGE_DIFFERENCE)
        )
    return candidate & presumed


def _may_be_sibling(person, year, age, children, first, second):
    """Whether somebody may be the brother or sister of one of the children.

    A shared parent id shows it. Somebody without parent ids counts, too, if a
    named parent of the child is old enough to be the parent.
    """
    units = person.spm_unit.reference_entity.members_entity_id
    links = (person("parent_1_id", year), person("parent_2_id", year))
    no_ids = ~has_parent_ids(person, year)
    sibling = np.zeros(person.count, dtype=bool)
    for child in household_member_indices(person):
        here = (child >= 0) & children[child] & (units == units[child])
        for own in links:
            for of_child in links:
                sibling |= here & (own != 0) & (own == of_child[child])
        for parents in (first, second):
            parent = parents[child]
            old_enough = (parent >= 0) & (age[parent] - age >= PARENT_AGE_GAP)
            sibling |= here & no_ids & old_enough
    return sibling


def _family_members(
    person,
    period,
    children,
    pregnancy,
    age_limit,
    *,
    presume_parent=True,
    siblings=False,
):
    # Section 101. Keep the full applying unit if any qualifying child
    # could depend on a caretaker relative instead of a resident parent.
    first, second = co_resident_parent_indices(person, period.this_year)
    units = person.spm_unit.reference_entity.members_entity_id
    linked = ((first >= 0) & (units[first] == units)) | (
        (second >= 0) & (units[second] == units)
    )
    resolved = person.spm_unit.any(children) & ~person.spm_unit.any(children & ~linked)
    parent = is_parent_of_child_in_spm_unit(person, period.this_year, children)
    # A child who names one parent may live with the other one, too.
    year = period.this_year
    one_id = (person("parent_1_id", year) != 0) ^ (person("parent_2_id", year) != 0)
    if presume_parent:
        reported = possible_parent(person, year)
    else:
        # For the AABD bar, a parent mark alone is insufficient.
        reported = person("own_children_in_household", year) > linked_child_count(
            person, year
        )
    parent |= person.spm_unit.any(children & one_id) & reported
    age = age_in_tafi_month(person, period)
    married = _married_couple(person, year, age)
    if presume_parent:
        named = max_(first, second)
        unresolved = children & one_id & linked & ~married[named]
        if unresolved.any():
            presumed = _presumed_parent(person, year, age, age_limit, unresolved, named)
            # Only a candidate's own report can displace the other candidates.
            parent |= presumed & ~person.spm_unit.any(presumed & reported)
    minor = age < age_limit
    mandatory = parent | minor | pregnancy
    if siblings:
        mandatory |= _may_be_sibling(person, year, age, children, first, second)
    spouse = married & person.marital_unit.any(mandatory)
    return ~resolved | mandatory | spouse


def archived_qualifiers(spm_unit, period, p):
    child = _dependent_child(spm_unit, period, p.dependent_child_age_limit)
    person = spm_unit.members
    married = (person.marital_unit.nb_persons() == 2) | person(
        "id_tafi_child_has_married", period
    )
    receives_ssi = spm_unit.members("ssi", period) > 0
    qualifying_child = child & ~married & ~receives_ssi

    months_until_due = spm_unit.members("id_tafi_months_until_due", period)
    has_other_children = person("id_tafi_has_other_children", period)
    qualifying_pregnancy = (
        _pregnant_and_medically_unable_to_work(spm_unit, period)
        & (months_until_due >= 0)
        & (months_until_due <= p.pregnancy_months_before_due)
        & ~has_other_children
    )
    return qualifying_child, qualifying_pregnancy


def current_qualifiers(spm_unit, period, p):
    child = _dependent_child(spm_unit, period, p.dependent_child_age_limit)
    pregnancy_month = spm_unit.members("current_pregnancy_month", period)
    qualifying_pregnancy = _pregnant_and_medically_unable_to_work(spm_unit, period) & (
        pregnancy_month >= p.third_trimester_start_month
    )
    return child, qualifying_pregnancy


def _applying_family(person, period, p, qualifiers, *, siblings=False):
    child, pregnancy = qualifiers
    child_only = person("id_tafi_child_only_recipient", period)
    included = child_only | ~person.spm_unit.any(child_only)
    foster = person("id_tafi_receives_foster_care_payment", period)
    return _family_members(
        person,
        period,
        included & ~foster & child,
        pregnancy,
        p.dependent_child_age_limit,
        siblings=siblings,
    )


class id_tafi_family_member(Variable):
    value_type = bool
    entity = Person
    label = "Member of the Idaho TAFI family"
    definition_period = MONTH
    defined_for = StateCode.ID
    # Before the parent-link rules, the entire unit counts.
    default_value = True
    reference = (
        "https://adminrules.idaho.gov/rules/2021%20Archive/16/160308.pdf#page=10",
        "https://adminrules.idaho.gov/rules/2025%20Archive/16/160308.pdf#page=10",
        "https://adminrules.idaho.gov/rules/current/16/160308.pdf#page=3",
    )

    def formula_2021_07_01(person, period, parameters):
        p = parameters(period).gov.states.id.tafi.eligibility
        qualifiers = archived_qualifiers(person.spm_unit.reference_entity, period, p)
        # § 125.01: "A dependent child’s brother or sister, including half (1/2)
        # siblings, living in the same home as the dependent child will be
        # included in the household."
        return _applying_family(person, period, p, qualifiers, siblings=True)

    def formula_2026_07_01(person, period, parameters):
        p = parameters(period).gov.states.id.tafi.eligibility
        qualifiers = current_qualifiers(person.spm_unit.reference_entity, period, p)
        return _applying_family(person, period, p, qualifiers)
