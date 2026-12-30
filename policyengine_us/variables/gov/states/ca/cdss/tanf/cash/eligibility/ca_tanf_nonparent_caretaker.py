from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ca.cdss.tanf.cash.eligibility.ca_tanf_has_other_adult import (
    parent_roles,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    possible_parent,
)


class ca_tanf_nonparent_caretaker(Variable):
    value_type = bool
    entity = Person
    label = "Adult in a CalWORKs unit whose children's parents live elsewhere"
    documentation = (
        "True for each adult if the entries show that no child in the unit has a "
        "parent at home. They show it if every child names two different parents who "
        "live elsewhere, or if is_grandparent_raising_grandchild marks an adult and "
        "no adult reports a child whom no parent id names. Without such an entry, a "
        "lone adult counts as the parent."
    )
    definition_period = YEAR
    defined_for = StateCode.CA
    # PDF pages 3-5, 19
    reference = "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/23EAS.pdf#page=3"

    def formula(person, period, parameters):
        unit = person.spm_unit
        child, _, _, _ = parent_roles(person, period, parameters)
        first = person("parent_1_id", period)
        second = person("parent_2_id", period)
        home_first, home_second = co_resident_parent_indices(person, period)
        parent_at_home = child & ((home_first >= 0) | (home_second >= 0))
        both_named = (first != 0) & (second != 0) & (first != second)
        shown = ~unit.any(child & ~both_named)
        marked = unit.any(
            ~child & person("is_grandparent_raising_grandchild", period)
        ) & ~unit.any(~child & possible_parent(person, period))
        has_parent = unit.any(
            parent_at_home | person("ca_tanf_parent_or_spouse", period)
        )
        return ~child & unit.any(child) & ~has_parent & (shown | marked)
