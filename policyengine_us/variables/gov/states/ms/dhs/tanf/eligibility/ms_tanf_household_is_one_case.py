from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
)


class ms_tanf_household_is_one_case(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Household is clearly one Mississippi TANF case"
    definition_period = MONTH
    defined_for = StateCode.MS
    documentation = (
        "Whether the entered facts show parents living only with their own "
        "minor children, all in one TANF case. Only then can the household's "
        "real estate equity stand in for the case's; otherwise none counts "
        "without a report. This is an estimate, not a finding about who is in "
        "the case or owns the property. Without parent ids or own-child "
        "counts, a married couple or single adult less than 50 years older "
        "than every child is taken for the parents. That wrongly includes an "
        "aunt, uncle, older sibling, younger grandparent or stepparent. To "
        "show the relationship, set the child's parent_1_id or parent_2_id to "
        "the actual parent, using an id nobody in the home has for an absent "
        "one, and leave out a stepparent. For a stepparent, "
        "own_children_in_household of 0 beside the parent's count also works, "
        "as does is_grandparent_raising_grandchild for a grandparent. "
        "Or report ms_tanf_reported_real_estate_equity."
    )
    # PDF pages 99, 112, 159, 192-193, 402-403, 421, 428, 472
    reference = "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=99"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ms.dhs.tanf
        year = period.this_year
        person = spm_unit.members
        household = person.household
        age = person("age", year)
        adult = age >= p.minor_child_age_limit
        adults = household.sum(adult)
        children = household.sum(~adult)

        # One SPM unit and, except for the unmarried parents below, one tax
        # unit fill the household, and none of their members live elsewhere.
        def shares_one(group, other):
            other_id = other.reference_entity.members_entity_id
            return group.min(other_id) == group.max(other_id)

        one_home = (
            shares_one(household, person.spm_unit)
            & shares_one(person.spm_unit, household)
            & shares_one(person.tax_unit, household)
        )
        one_tax_unit = shares_one(household, person.tax_unit)
        # Another adult, such as an adult child, may own the property. A minor
        # spouse isn't the head's child.
        only_couple = household.all(adult == person("is_tax_unit_head_or_spouse", year))

        # The case leaves out a person on SSI (PDF pp. 421, 472). TANF's
        # immigration rule and foster care can leave people out too, and an
        # unrelated child isn't the adults' own.
        in_case = (
            (person("ssi", period) == 0)
            & ~person("receives_ssi", period)
            & person("is_citizen_or_legal_immigrant", year)
            & ~person("is_in_foster_care", period)
            & person("is_related_to_head_or_spouse", year)
        )

        # Parent ids settle who the parents are: each child names an adult
        # here, and some child names every adult, so no stepparent is left. An
        # id for an adult's own absent parent says nothing about the children.
        first, second = co_resident_parent_indices(person, period)
        parents_named = ((first >= 0) & adult[first]) * 1 + (
            (second >= 0) & adult[second]
        )
        fewest_named = household.min(where(adult, 2, parents_named))
        most_named = household.max(where(adult, 0, parents_named))
        own_children = person("own_children_in_household", year)
        has_counts = household.any(own_children > 0)
        # A count for one adult and none for another suggests a stepparent.
        childless_adult = has_counts & household.any(adult & (own_children == 0))
        linked = (fewest_named >= 1) & (most_named == adults) & ~childless_adult
        has_links = household.any(
            where(adult, (first >= 0) | (second >= 0), has_parent_ids(person, year))
        )

        # Without ids, two adults must be married, and each one's count must
        # cover all the children. Without counts, each must be less than 50
        # years older than every child. The gap imputes a relationship, as in
        # mo_tanf_is_parent_of_dependent_child. It isn't law.
        spouses = household.max(where(adult, person.marital_unit.sum(adult), 0))
        married_or_single = spouses == adults
        counts_cover = household.all(~adult | (own_children == children))
        youngest_child = household.min(where(adult, np.inf, age))
        close_in_age = household.all(~adult | (age - youngest_child < 50))
        presumed = (
            married_or_single
            & ~household.any(person("is_grandparent_raising_grandchild", year))
            & where(has_counts, counts_cover, close_in_age)
        )

        # Unmarried parents can file separately if every child names both.
        unmarried_parents = linked & (fewest_named == 2) & ~married_or_single
        one_case = where(
            one_tax_unit,
            only_couple & where(has_links, linked, presumed),
            unmarried_parents,
        )
        return spm_unit.all(
            one_home & (adults > 0) & (children > 0) & household.all(in_case) & one_case
        )
