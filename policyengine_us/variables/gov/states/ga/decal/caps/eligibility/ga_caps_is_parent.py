from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    is_parent_of_any,
)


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
        # reports a child of their own (is_parent) on the tax return that carries
        # the child. So a grandparent or other relative who files alone isn't a
        # parent (5.3.2 and Multi-Generational Households, B). An unmarried parent
        # who files apart from the child needs the child's parent ids to count.
        # Without ids, a relative who reports a child of their own and claims the
        # family's child on their return counts as that child's parent.
        parent = is_parent_of_any(person, year, family_child)
        # The Definitions make a parent "a parent by blood, marriage, or adoption",
        # so the spouse on a parent's return is a parent too. The parent must be
        # the filer or spouse on that return, so a grandparent who claims a minor
        # parent doesn't count as that parent's spouse.
        head_or_spouse = person("is_tax_unit_head_or_spouse", year)
        parent_by_marriage = head_or_spouse & person.tax_unit.any(
            parent & head_or_spouse
        )
        # An explicit is_parent input in another household can leave this
        # family's flags false. A child who names a parent at home still
        # needs no stand-in on the return (minor parents, 5.4.3).
        reports_a_child = person.spm_unit.any(person("is_parent", year))
        first, second = co_resident_parent_indices(person, year)
        unnamed = family_child & (first < 0) & (second < 0)
        stand_in = head_or_spouse & person.tax_unit.any(unnamed) & ~reports_a_child
        return parent | parent_by_marriage | stand_in
