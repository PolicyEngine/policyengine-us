from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    household_member_indices,
)


def _presumed_caretaker(person, period):
    linked_child = (person("co_resident_parent_1_index", period) >= 0) | (
        person("co_resident_parent_2_index", period) >= 0
    )
    presumed = person("is_tax_unit_head_or_spouse", period) & ~person(
        "is_child", period
    )
    return presumed & ~linked_child


def _own_child_by_count(person, period):
    """Whether a parent's own child count covers everybody who could be a child."""
    age = person("age", period)
    own = person("own_children_in_household", period)
    units = person.spm_unit.reference_entity.members_entity_id
    first, second = co_resident_parent_indices(person, period)
    row = np.arange(person.count)
    possible = np.zeros(person.count, dtype=int)
    for member in household_member_indices(person):
        # Somebody whose parent ID names this person is a child at any age.
        named = (first[member] == row) | (second[member] == row)
        young = age - age[member] >= PARENT_AGE_GAP
        possible += (member >= 0) & (young | named)
    counts_all = (own > 0) & (own >= possible)
    child = np.zeros(person.count, dtype=bool)
    for member in household_member_indices(person):
        child |= (
            (member >= 0)
            & counts_all[member]
            & (units[member] == units)
            & (age[member] - age >= PARENT_AGE_GAP)
        )
    return child


class ne_adc_caretaker(Variable):
    value_type = bool
    entity = Person
    label = "Nebraska ADC parent or presumed caretaker"
    definition_period = YEAR
    reference = "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/title-pdfs/Title_468.pdf/223"
    defined_for = StateCode.NE

    def formula(person, period, parameters):
        return person("is_parent", period) | _presumed_caretaker(person, period)

    def formula_2023_01_01(person, period, parameters):
        # 468 NAC 2-007.01, 007.02 and 007.10. A grown sibling may
        # still be a parent in their own right.
        return person("is_parent", period) | (
            _presumed_caretaker(person, period) & ~_own_child_by_count(person, period)
        )
