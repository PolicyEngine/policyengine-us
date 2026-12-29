from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ny.otda.safety_net_assistance.ny_safety_net_assistance_replaces_family_assistance import (
    reports_safety_net_assistance,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    household_member_indices,
    is_parent_of_any,
)


def _outside_child_case(person, period, child):
    unit = person.spm_unit
    named = reports_safety_net_assistance(person, period)
    candidate = (
        named
        & ~child
        & (unit.sum(named) == 1)
        & unit.any(child)
        & ~person.tax_unit.any(child)
        & (person("own_children_in_household", period) == 0)
    )
    if not np.any(candidate):
        return candidate

    # Unknown or duplicate identities cannot rule out a parent. The absent
    # parent's ID must also be supplied, even though it resolves to no row.
    ids = person("person_id", period)
    matches = np.zeros(person.count, dtype=int)
    for member in household_member_indices(person):
        matches += (member >= 0) & (ids[member] == ids)
    ambiguous = person.household.any((ids == 0) | (matches != 1))

    first = person("parent_1_id", period)
    second = person("parent_2_id", period)
    complete = (
        (first != 0)
        & (second != 0)
        & (first != second)
        & (first != ids)
        & (second != ids)
    )
    units = unit.reference_entity.members_entity_id
    resident = np.zeros(person.count, dtype=bool)
    for parent in co_resident_parent_indices(person, period):
        resident |= (parent >= 0) & ~child[parent] & (units[parent] == units)
    return candidate & ~ambiguous & ~unit.any(child & ~(complete & resident))


class ny_safety_net_assistance_parent_or_caretaker(Variable):
    value_type = bool
    entity = Person
    label = "Parent or caretaker for New York Safety Net Assistance"
    definition_period = YEAR
    defined_for = StateCode.NY
    reference = (
        "https://www.nysenate.gov/legislation/laws/SOS/158",
        "https://www.nysenate.gov/legislation/laws/SOS/349",
    )

    def formula(person, period, parameters):
        child = person("age", period) < 18
        head = person("is_tax_unit_head", period)
        spouse = person("is_tax_unit_spouse", period)
        marital_unit = person.marital_unit.reference_entity.members_entity_id
        married_to_head = marital_unit == person.tax_unit.max(
            where(head, marital_unit, -1)
        )
        caretaker = person.tax_unit.any(child) & (head | (spouse & married_to_head))
        dependent = person("is_tax_unit_dependent", period)
        pregnant = person("is_pregnant", period)
        # Pregnancy can qualify the beneficiary herself without displacing
        # another family's grant. A linked parent or caretaker still counts.
        pregnant = pregnant & ~_outside_child_case(person, period, child)
        return ~dependent & (
            pregnant | caretaker | is_parent_of_any(person, period, child)
        )
