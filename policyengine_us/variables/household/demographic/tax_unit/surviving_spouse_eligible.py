from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
    linked_child_count,
    tax_unit_parent_indices,
)


def relationship_to_head(person, period):
    """Who parent ids show to be the tax unit head's child or another relative.

    The first array marks the head's children: people whose ids name the head.
    The second marks the head's brothers, sisters, nieces, nephews and
    grandchildren. Naming other parents alone puts no one in the second: an id
    of 0 is unknown, and two ids can leave out a step parent.
    """
    ids = [person("parent_1_id", period), person("parent_2_id", period)]
    parents = [
        *co_resident_parent_indices(person, period),
        *tax_unit_parent_indices(person, period),
    ]
    own_row = np.arange(person.count)
    is_head = person("is_tax_unit_head", period)
    head = person.tax_unit.max(where(is_head, own_row, -1)).astype(int)

    def child_of_head(row):
        return np.any([parent[row] == head for parent in parents], axis=0)

    def sibling_of_head(row):
        return np.any(
            [(one[row] != 0) & (one[row] == two[head]) for one in ids for two in ids],
            axis=0,
        )

    # A sibling shares a parent with the head. A grandchild's parent is the
    # head's child, and a niece's or nephew's parent is the head's sibling.
    other_relative = sibling_of_head(own_row)
    for parent in parents:
        other_relative = other_relative | (
            (parent >= 0) & (child_of_head(parent) | sibling_of_head(parent))
        )
    heads_child = (head >= 0) & child_of_head(own_row)
    return heads_child, (head >= 0) & other_relative & ~heads_child


def shares_marital_unit_with_spouse(person, period):
    """Whether the other person in a marital unit of two can be the spouse.

    A caller who leaves marital units out puts everyone in one, so a unit of
    two can be a parent and child. The other person isn't the spouse when they
    are a dependent in the same tax unit or when their ids name the person.
    """
    own_row = np.arange(person.count)
    is_dependent = person("is_tax_unit_dependent", period)
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    parents = [
        *co_resident_parent_indices(person, period),
        *tax_unit_parent_indices(person, period),
    ]
    spouse = person.marital_unit.nb_persons() == 2
    for other in group_member_indices(person.marital_unit):
        dependent = is_dependent[other] & (tax_unit[other] == tax_unit)
        child = np.any([parent[other] == own_row for parent in parents], axis=0)
        ruled_out = (other >= 0) & (other != own_row) & (dependent | child)
        spouse = spouse & ~ruled_out
    return spouse


class surviving_spouse_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    definition_period = YEAR
    label = "Qualifies for surviving spouse filing status"
    documentation = """
    IRC 2(a)(1)(B) requires a dependent who is the filer's son, stepson,
    daughter or stepdaughter and lives in the filer's home. It sets aside
    three rules of IRC 152: the gross income test, the bar on dependents who
    file a joint return, and the rule that a dependent has no dependents.

    A child counts in either of two ways:

    1. They are a child dependent in the tax unit (is_child_dependent), and
       no parent ID shows that they are the filer's brother, sister, niece,
       nephew or grandchild. The model can see a niece, nephew or grandchild
       only when that child's parent is in the household or the tax unit.
       Without IDs it can't tell a child from a sibling, so give a sibling
       the same parent ID as the filer.
    2. A parent ID names the filer and parent_provides_over_half_of_support
       is true. The child's income and joint return don't matter. The child
       can be a dependent in the filer's tax unit, or live with the filer and
       have their own tax unit. A dependent in someone else's tax unit
       doesn't count.

    Set eitc_child_lived_with_taxpayer_more_than_half_year to false for a
    dependent who lives elsewhere.

    The formula doesn't check when the spouse died. Set is_surviving_spouse
    to true here only for a death in one of the two years before the tax
    year. The model assumes that the filer keeps up the home.
    """
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/2#a",
        "https://www.irs.gov/pub/irs-prior/p501--2025.pdf#page=11",
    )

    def formula(tax_unit, period, parameters):
        # The surviving spouse filing status should only apply to surviving spouse heads
        # who maintain a household for at least one dependent
        person = tax_unit.members
        is_head = person("is_tax_unit_head", period)
        is_surviving_spouse = person("is_surviving_spouse", period)
        surviving_spouse_head = tax_unit.any(is_head & is_surviving_spouse)

        is_dependent = person("is_tax_unit_dependent", period)
        heads_child, other_relative = relationship_to_head(person, period)
        # A supported child counts whatever their income or joint return.
        # Candidate: us:surviving-spouse-child-gross-income-test
        supported = person("parent_provides_over_half_of_support", period)
        child_in_unit = (
            is_dependent
            & person("eitc_child_lived_with_taxpayer_more_than_half_year", period)
            & (
                (person("is_child_dependent", period) & ~other_relative)
                | (heads_child & supported)
            )
        )
        # A child with their own return. A dependent in another tax unit is
        # claimed there, for example by the other parent (IRC 152(e)).
        child_with_own_return = is_head & (
            linked_child_count(person, period, supported & ~is_dependent) > 0
        )
        has_child = tax_unit.any(child_in_unit | child_with_own_return)

        # IRC 2(a)(2)(A). A new spouse can be in another tax unit.
        married = tax_unit("tax_unit_married", period) | tax_unit.any(
            is_head & shares_marital_unit_with_spouse(person, period)
        )
        return surviving_spouse_head & has_child & ~married
