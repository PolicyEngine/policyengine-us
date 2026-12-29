from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
    has_parent_ids,
)


def adult_candidates(person, year, child):
    return (
        (person("age", year) >= 18)
        & ~child
        & ~person("is_grandparent_raising_grandchild", year)
    )


class sd_tanf_parent_of_dependent_child(Variable):
    value_type = bool
    entity = Person
    label = "Parent of a South Dakota TANF dependent child in the SPM unit"
    documentation = (
        "Enter parent_1_id and parent_2_id for each child, using person IDs "
        "or distinct IDs for absent parents. A sole adult can also report "
        "own_children_in_household. Without links, a sole tax head claiming "
        "the children may be inferred from age. This is a modeling assumption."
    )
    definition_period = MONTH
    reference = (
        "https://sdlegislature.gov/api/Rules/67%3A10%3A01%3A01.html",
        "https://sdlegislature.gov/api/Rules/67%3A10%3A01%3A04.html",
    )
    defined_for = StateCode.SD

    def formula(person, period, parameters):
        year = period.this_year
        child = person("sd_tanf_dependent_child", period)
        unit = person.spm_unit
        adult = adult_candidates(person, year, child)
        multiple = unit.sum(adult) > 1
        units = unit.reference_entity.members_entity_id
        linked = np.zeros(person.count, dtype=bool)
        first, second = co_resident_parent_indices(person, year)
        for index in (first, second):
            local = child & (index >= 0) & (units[index] == units)
            linked[index[local]] = True

        # Only a reported couple in this unit establishes a stepparent.
        # A named parent can also be raising a grandchild.
        marital = person.marital_unit
        reported_couple = ~marital("is_couple_inferred_from_ages", year)
        rows = np.arange(person.count)
        stepparent = np.zeros(person.count, dtype=bool)
        for other in group_member_indices(marital):
            related = (
                (first == other)
                | (second == other)
                | (first[other] == rows)
                | (second[other] == rows)
            )
            stepparent |= (
                reported_couple
                & (other >= 0)
                & (other != rows)
                & (units[other] == units)
                & linked[other]
                & ~related
            )

        reported = (person("own_children_in_household", year) > 0) & (
            unit.sum(child) > child.astype(int)
        )
        age = person("age", year)
        youngest = unit.min(where(child, age, np.inf))
        oldest = unit.max(where(child, age, -np.inf))
        tax_units = person.tax_unit.reference_entity.members_entity_id
        # All children must be dependents on this adult's own return.
        inferred = (
            adult
            & person("is_tax_unit_head", year)
            & ~unit.any(child & ~person("is_tax_unit_dependent", year))
            & (unit.min(where(child, tax_units, np.inf)) == tax_units)
            & (unit.max(where(child, tax_units, -np.inf)) == tax_units)
            & (age - youngest >= 12)
            & (age - oldest <= 50)
            & ~unit.any(child & has_parent_ids(person, year))
            & ~unit.any(reported & (adult | child))
        )
        return (
            linked | stepparent | ((adult | child) & ~multiple & (reported | inferred))
        )
