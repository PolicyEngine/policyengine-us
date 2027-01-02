from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
    has_parent_ids,
    linked_child_count,
    possible_parent,
)


def filers_may_stand_in(person, year, head_or_spouse, can_stand_in, ruled_out):
    # A "no" bars the filers only if all give it, none is raising a
    # grandchild and another adult at home could be the child's parent.
    possible_adult = person("is_adult", year) & ~ruled_out
    other_adult = person.spm_unit.sum(possible_adult) > person.tax_unit.sum(
        possible_adult & head_or_spouse
    )
    return person.tax_unit.any(can_stand_in) | ~other_adult


class ga_caps_is_parent(Variable):
    value_type = bool
    entity = Person
    label = "Parent of a child in the Georgia CAPS family unit"
    definition_period = MONTH
    defined_for = StateCode.GA
    reference = (
        # PDF pages 12-13, 27-28
        "https://caps.decal.ga.gov/assets/downloads/CAPS/0-CAPS_Policy-Manual.pdf#page=12",
    )

    def formula(person, period, parameters):
        year = period.this_year
        # The family's own children. A child in DFCS custody forms a family unit of
        # one (CAPS/00-5, 5.4.1), so that child makes no one in the family a parent.
        family_child = person("ga_caps_eligible_child", period) & ~person(
            "is_in_foster_care", period
        )
        # A family child with parent_1_id or parent_2_id belongs to the co-resident
        # people those ids name. A family child without ids belongs to a person who
        # reports a child of their own on the tax return that carries
        # the child. So a grandparent or other relative who files alone isn't a
        # parent (5.3.2 and Multi-Generational Households, B). An unmarried parent
        # who files apart from the child needs the child's parent ids to count.
        # Without ids, a relative who reports a child of their own and claims the
        # family's child on their return counts as that child's parent.
        # An is_parent input in another home can mask the formula here.
        # possible_parent also checks the person's own child count.
        unlinked = possible_parent(person, year)
        no_ids = family_child & ~has_parent_ids(person, year)
        parent = (linked_child_count(person, year, family_child) > 0) | (
            unlinked & person.tax_unit.any(no_ids)
        )
        # The Definitions make a parent "a parent by blood, marriage, or adoption;
        # a legal guardian; or other person standing in loco parentis".
        # The spouse on a parent's return is a parent too. The parent must be
        # the filer or spouse on that return, so a grandparent who claims a minor
        # parent doesn't count as that parent's spouse.
        head_or_spouse = person("is_tax_unit_head_or_spouse", year)
        parent_by_marriage = head_or_spouse & person.tax_unit.any(
            parent & head_or_spouse
        )
        # Where no one in the SPM unit reports a child of their own, the filer or
        # spouse on a return that carries one of the family's children stands in.
        linked = linked_child_count(person, year) > 0
        reports_a_child = person.spm_unit.any(linked | unlinked)
        # A blank on a joint return or in another home can also store 0 or False.
        own_children = person("own_children_in_household", year)
        no_children = reported(person, "own_children_in_household", year) & (
            own_children == 0
        )
        not_parent = reported(person, "is_parent", year) & ~person("is_parent", year)
        custody = person("is_grandparent_raising_grandchild", year)
        raises_grandchild = person.tax_unit.any(head_or_spouse & custody)
        can_stand_in = head_or_spouse & (
            raises_grandchild | (~no_children & ~not_parent)
        )
        may_stand_in = filers_may_stand_in(
            person, year, head_or_spouse, can_stand_in, no_children | not_parent
        )
        stand_in = (
            head_or_spouse
            & may_stand_in
            & person.tax_unit.any(family_child)
            & ~reports_a_child
        )
        # When the only named parent files separately, a claimant cannot
        # stand in if is_parent identifies a parent at home, unless a filer
        # raises the grandchild. An explicit flag in another home can mask
        # is_parent, leaving the fallback below in place.
        first_id = person("parent_1_id", year)
        second_id = person("parent_2_id", year)
        one_id = (first_id != 0) ^ (second_id != 0)
        # §§5.4 and 5.4.3. Check each child's return for a parent,
        # grown child or sibling of the named parent. Neither that filer
        # nor a joint filer can stand in unless the grandparent has custody.
        first, second = co_resident_parent_indices(person, year)
        named = np.maximum(first, second)
        relative = np.zeros(person.count, dtype=bool)
        for filer in group_member_indices(person.tax_unit):
            candidate = (filer >= 0) & head_or_spouse[filer] & ~custody[filer]
            grandparent = (first[named] == filer) | (second[named] == filer)
            grown_child = (first[filer] == named) | (second[filer] == named)
            # A shared parent can live elsewhere, so compare nonzero IDs.
            sibling = (first_id[filer] != 0) & (
                (first_id[filer] == first_id[named])
                | (first_id[filer] == second_id[named])
            )
            sibling |= (second_id[filer] != 0) & (
                (second_id[filer] == first_id[named])
                | (second_id[filer] == second_id[named])
            )
            relative |= candidate & (named >= 0) & (grandparent | grown_child | sibling)
        reported_child = unlinked | (own_children > 0)
        stand_in |= (
            can_stand_in
            & person.tax_unit.any(family_child & one_id & ~relative)
            & ~person.tax_unit.any(parent)
            & person.spm_unit.any(parent)
            & (raises_grandchild | ~person.spm_unit.any(person("is_parent", year)))
            & ~person.spm_unit.any(reported_child)
        )
        return parent | parent_by_marriage | stand_in
