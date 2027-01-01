from policyengine_core.periods import instant

from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
    linked_child_count,
    possible_parent,
)


def named_parents(person, period):
    """Adults whom an eligible child names, and children with such a parent."""
    year = period.this_year
    unit_id = person.spm_unit.reference_entity.members_entity_id
    adult = person("age", year) >= 18
    child = person("wa_wccc_eligible_child", period)
    parent = person.filled_array(False)
    has_parent = person.filled_array(False)
    for index in co_resident_parent_indices(person, year):
        local = child & (index >= 0) & (unit_id[index] == unit_id) & adult[index]
        has_parent |= local
        parent[index[local]] = True
    return parent, has_parent


class wa_wccc_is_outside_family(Variable):
    value_type = bool
    entity = Person
    label = "Outside the Washington WCCC family"
    documentation = (
        "The child's parent_1_id and parent_2_id identify parents. The adults' "
        "parent IDs identify grandparents and siblings of parents. Marital "
        "units identify spouses even when they file separately."
    )
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = "https://app.leg.wa.gov/wac/default.aspx?cite=110-15-0015"

    def formula_2021_10_01(person, period, parameters):
        return links_show_outside_family(person, period)


def outside_family(person, period):
    # Core fills unreported rows with false when anyone supplies a value
    # (PolicyEngine/policyengine-core#810). Preserve explicit false entries.
    name = "wa_wccc_is_outside_family"
    outside = person(name, period)
    entered = reported(person, name, period)
    if not entered.any() or entered.all() or period.start < instant("2021-10-01"):
        return outside
    return where(entered, outside, links_show_outside_family(person, period))


def links_show_outside_family(person, period):
    year = period.this_year
    unit = person.spm_unit
    unit_id = unit.reference_entity.members_entity_id
    adult = person("age", year) >= 18
    child = person("wa_wccc_eligible_child", period)
    parent, has_parent = named_parents(person, period)

    # Identify a named parent's own parent and grown children.
    relative = person.filled_array(False)
    grown_child = person.filled_array(False)
    shared_child = child.copy()
    named_by_child = person.filled_array(False)
    for index in co_resident_parent_indices(person, year):
        local = (index >= 0) & (unit_id[index] == unit_id)
        named_by_child[index[local & child]] = True
        shared_child &= local & parent[index]
        relative[index[local & parent]] = True
        grown_child |= local & parent[index]
    # Siblings can name the same parent even outside the household.
    ids = [person("parent_1_id", year), person("parent_2_id", year)]
    for member in group_member_indices(unit):
        other = (member >= 0) & parent[member]
        for own in ids:
            for theirs in ids:
                relative |= other & (own != 0) & (own == theirs[member])

    # Keep spouses. Ages alone can pair a parent with a relative.
    head_or_spouse = person("is_tax_unit_head_or_spouse", year)
    partner = person.marital_unit.any(parent) | (
        head_or_spouse & person.tax_unit.any(head_or_spouse & parent)
    )
    partner &= ~relative

    # WAC 110-15-0015(1). Do not combine separate applicants' children
    # into one family by dropping their common relative.
    count = unit.sum(parent)
    partners = (person.marital_unit.sum(parent) == 2) | (
        person.tax_unit.sum(parent & head_or_spouse) == 2
    )
    one_family = (count == 1) | (
        (count == 2) & unit.any(shared_child | (parent & partners))
    )
    # An unlinked minor could be the relative's own child. A teen whom
    # the child in care names as a parent already belongs to the family.
    unlinked = ~adult & ~named_by_child & (ids[0] == 0) & (ids[1] == 0)

    # An unrelated adult could be a second parent unless every eligible
    # child names both parents.
    both_named = ~unit.any(child & ((ids[0] == 0) | (ids[1] == 0)))
    other_adult = adult & ~child & ~parent & ~partner
    has_own_child = possible_parent(person, year) | (
        linked_child_count(person, year, ~adult) > 0
    )
    leaves = other_adult & ~grown_child & ~has_own_child & (relative | both_named)

    # Removing only some other adults can lower the size limit while
    # retaining another adult's income. Keep the unit intact if uncertain.
    return (
        leaves
        & one_family
        & ~unit.any(unlinked)
        & unit.any(child)
        & ~unit.any(child & ~has_parent)
        & ~unit.any(other_adult & ~leaves)
    )
