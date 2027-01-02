from policyengine_us.model_api import *
from policyengine_us.tools.marital_units import couples_by_household
from policyengine_us.variables.gov.states.ak.dpa.atap.ak_atap_assistance_unit_size import (
    _unit_roles,
)
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    household_member_indices,
    linked_child_count,
    possible_parent,
)


class ak_atap_outside_grown_child(Variable):
    value_type = bool
    entity = Person
    label = "Grown child outside the Alaska ATAP assistance unit"
    documentation = (
        "Under 7 AAC 45.325(c) and 45.335, exclude a grown dependent or a "
        "grown child linked to a parent in the unit unless they are a spouse "
        "or could be a parent. A shared parent identifies siblings even "
        "when their ages are far apart. Use parent_1_id and parent_2_id to identify "
        "parents, or own_children_in_household to report parenthood. Enter "
        "this variable directly when the relationships are unclear, including "
        "true for another resident without legal or financial responsibility "
        "and false for a grown child who hands their income to the unit, "
        "because 45.325(c) counts direct cash contributions."
    )
    definition_period = MONTH
    reference = (
        "https://www.akleg.gov/basis/aac.asp?media=print&secStart=7.45.325&secEnd=7.45.325",
        "https://www.akleg.gov/basis/aac.asp?media=print&secStart=7.45.335&secEnd=7.45.335",
    )
    defined_for = StateCode.AK

    def formula(person, period, parameters):
        year = period.this_year
        limit = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        # Count the sibling's income while they are still under the limit.
        age = each_age_in_month(person, period)
        secondary = person("is_in_secondary_school", year)
        child = age < where(secondary, limit.student, limit.non_student)

        unit = person.spm_unit
        unit_id = unit.reference_entity.members_entity_id
        names_parent = person.filled_array(False)
        parents = co_resident_parent_indices(person, year)
        for index in parents:
            local = (index >= 0) & (unit_id[index] == unit_id)
            names_parent |= local
        # A count establishes siblings only when it covers every other
        # resident. A smaller count leaves their identities uncertain.
        own = person("own_children_in_household", year)
        covers_all = (own >= 2) & (own == person.household.nb_persons() - 1)
        counted = person.household.any(covers_all) & ~covers_all
        sibling = person.filled_array(False)
        # A shared parent need not live here. Compare both slots within
        # the family before using the age gap to infer responsibility.
        first = person("parent_1_id", year)
        second = person("parent_2_id", year)
        for index in household_member_indices(person):
            local_child = (index >= 0) & (unit_id[index] == unit_id) & child[index]
            sibling |= local_child & counted & counted[index]
            for parent_id in (first, second):
                same = (parent_id == first[index]) | (parent_id == second[index])
                sibling |= local_child & (parent_id != 0) & same
        grown = ~child & (person("is_tax_unit_dependent", year) | names_parent)

        # A spouse's or parent's income counts under 7 AAC 45.325(b).
        couple = person.marital_unit
        married = person("is_tax_unit_spouse", year) | (
            (couple.nb_persons() > 1) & ~couple("is_couple_inferred_from_ages", year)
        )
        # Another household's tax roles can hide a spouse. Recover each
        # couple separately, keeping age-only guesses off the tax unit head.
        couples = couples_by_household(person.simulation)
        if couples is not None:
            rows, from_ages = couples
            copies = person.count // len(rows)
            guessed_head = np.tile(from_ages, copies) & person("is_tax_unit_head", year)
            married = married | (np.tile(rows >= 0, copies) & ~guessed_head)

        parent = possible_parent(person, year) | (linked_child_count(person, year) > 0)

        # Keep possible parents when either of a child's parents is unknown.
        open_slot = (first == 0) | (second == 0)
        youngest = unit.min(where(child & open_slot, age, np.inf))
        # An explicitly excluded pupil can be more than twelve years
        # older than a sibling. Only direct contributions count (45.325(c)).
        _, _, _, excluded_pupil = _unit_roles(unit.reference_entity, period, parameters)
        outside = excluded_pupil | (
            grown & (sibling | (age - youngest < PARENT_AGE_GAP))
        )
        return outside & ~married & ~parent
