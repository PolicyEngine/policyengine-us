from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    possible_parent,
)


def _parents_of_grown_children_only(person, period):
    """Parents whom no child under 18 can have.

    Each child under 18 must name a parent in the unit. The person must be a
    parent of such a parent, or every child must name two parents. Somebody
    with an own count that the ids don't explain can be a child's parent.
    A parent by marriage who lives in the home also counts (45 CFR 98.2,
    R986-200-205(1)), so the spouse of a named parent stays when the two
    share a marital unit. A couple that lived apart isn't told apart yet.
    """
    unit = person.spm_unit
    units = unit.reference_entity.members_entity_id
    child = person("is_child", period)
    first_id = person("parent_1_id", period)
    second_id = person("parent_2_id", period)
    both_named = (first_id != 0) & (second_id != 0) & (first_id != second_id)
    rows = co_resident_parent_indices(person, period)
    named = np.zeros(person.count, dtype=bool)
    has_parent = np.zeros(person.count, dtype=bool)
    for index in rows:
        local = child & (index >= 0) & (units[index] == units)
        named[index[local]] = True
        has_parent |= local
    couple = person("is_tax_unit_head_or_spouse", period)
    returns = person.tax_unit.reference_entity.members_entity_id
    grandparent = np.zeros(person.count, dtype=bool)
    paired_with_own_child = np.zeros(person.count, dtype=bool)
    for index in rows:
        local = named & ~child & (index >= 0) & (units[index] == units)
        grandparent[index[local]] = True
        # A return without a married couple can pair a parent with a grown child.
        local = local & couple & (returns[index] == returns)
        paired_with_own_child[index[local]] = True
    spouse = couple & person.marital_unit.any(named & couple) & ~paired_with_own_child
    settled = unit.any(child) & ~unit.any(child & ~has_parent)
    ruled_out = grandparent | ~unit.any(child & ~both_named)
    return settled & ruled_out & ~named & ~spouse & ~possible_parent(person, period)


class ut_ccap_is_client(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Utah CCAP client"
    defined_for = StateCode.UT
    reference = (
        "https://www.law.cornell.edu/regulations/utah/Utah-Admin-Code-R986-700-702",
        "https://www.law.cornell.edu/regulations/utah/Utah-Admin-Code-R986-700-710",
    )

    def formula(person, period, parameters):
        # Under R986-700-710(4)(a), both resident parents of a child under
        # 18 are clients, even across tax returns. Keep a parent when the
        # entries leave open whether they parent a minor in the unit.
        # When no parent is present, the tax head or spouse stands in for
        # the specified relative or guardian caring for the child
        # (R986-700-702(2) and R986-700-710(4)(b)).
        is_parent = person("is_parent", period)
        is_head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        # person.spm_unit.sum already broadcasts the unit total back to
        # each member, so no explicit projection is needed.
        no_parent_present = person.spm_unit.sum(is_parent) == 0
        is_client = is_parent & ~_parents_of_grown_children_only(person, period)
        return is_client | (no_parent_present & is_head_or_spouse)
