from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    linked_child_count,
)


def adult_candidates(person, year, child):
    return (
        (person("age", year) >= 18)
        & ~child
        & ~person("is_grandparent_raising_grandchild", year)
    )


def grandparent_may_be_parent(spm_unit, period):
    """Whether a grandparent raising a grandchild may be another child's parent.

    own_children_in_household doesn't say which child is the grandparent's own. It
    can be one whose ids leave a parent open, unless the unit has one child only.
    """
    year = period.this_year
    person = spm_unit.members
    child = person("sd_tanf_dependent_child", period)
    blank = (person("parent_1_id", year) == 0) | (person("parent_2_id", year) == 0)
    own = person("own_children_in_household", year) > linked_child_count(person, year)
    return (
        spm_unit.any(person("is_grandparent_raising_grandchild", year) & own)
        & spm_unit.any(child & blank)
        & (spm_unit.sum(child) > 1)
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
        for index in co_resident_parent_indices(person, year):
            local = child & (index >= 0) & (units[index] == units)
            linked[index[local]] = True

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
        return linked | ((adult | child) & ~multiple & (reported | inferred))
