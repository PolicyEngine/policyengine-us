from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    linked_child_count,
    possible_parent,
)


class wa_wccc_custodian_not_counted(Variable):
    value_type = bool
    entity = Person
    label = "Grandparent or spouse excluded from Washington WCCC family size and income"
    documentation = (
        "Enter is_grandparent_raising_grandchild for a grandparent raising a "
        "child in place of the parents. The grandparent and spouse still "
        "need an approved activity."
    )
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = "https://app.leg.wa.gov/wac/default.aspx?cite=110-15-0015"

    def formula_2024_10_01(person, period, parameters):
        year = period.this_year
        unit = person.spm_unit
        adult = person("age", year) >= 18
        child = person("wa_wccc_eligible_child", period)
        raising = person("is_grandparent_raising_grandchild", year) & adult & ~child
        if not raising.any():
            return raising

        unit_id = unit.reference_entity.members_entity_id
        parent_here = person.filled_array(False)
        for index in co_resident_parent_indices(person, year):
            parent_here |= (index >= 0) & (unit_id[index] == unit_id)

        filer = person("is_tax_unit_head_or_spouse", year)
        spouse = adult & (
            person.marital_unit.any(raising)
            | (filer & person.tax_unit.any(filer & raising))
        )
        custodian = raising | spouse
        own_child = possible_parent(person, year) | (
            linked_child_count(person, year, ~adult) > 0
        )
        # Keep mixed families together under subsection (2). Another adult
        # could be a parent even when the child has no parent IDs.
        children_only = (
            unit.any(child)
            & ~unit.any(~adult & parent_here)
            & ~unit.any(adult & ~child & ~custodian)
            & ~unit.any(custodian & own_child)
        )
        return custodian & children_only
