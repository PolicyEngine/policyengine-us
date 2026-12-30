from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nm.hca.nm_works.eligibility.nm_works_benefit_group_member import (
    parents_in_unit,
)
from policyengine_us.variables.gov.states.nm.hca.nm_works.eligibility.nm_works_has_qualifying_caretaker import (
    only_child_at_home,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


class nm_works_earned_income_deduction_person(Variable):
    value_type = float
    entity = Person
    label = "New Mexico Works earned income deduction (person)"
    unit = USD
    definition_period = MONTH
    reference = "https://www.srca.nm.gov/parts/title08/08.102.0520.html"
    defined_for = StateCode.NM

    def formula(person, period, parameters):
        # Per 8.102.520.12(C) NMAC:
        # Flat amount ($125 single-parent, $225 two-parent) + 50% of remainder
        p = parameters(
            period
        ).gov.states.nm.hca.nm_works.income.deductions.work_incentive

        gross_earned = person("nm_works_earned_income_person", period)

        spm_unit = person.spm_unit
        member = person("nm_works_benefit_group_member", period)
        filer = person("is_tax_unit_head_or_spouse", period.this_year)
        member_count = spm_unit.sum(member)

        # A qualifying pupil may also file. In a two-member case a link
        # to the other participant settles which filer is the parent.
        child = person("nm_works_dependent_child_eligible", period)
        first, second = co_resident_parent_indices(person, period.this_year)
        units = spm_unit.reference_entity.members_entity_id
        first_in_case = (first >= 0) & member[first] & (units[first] == units)
        second_in_case = (second >= 0) & member[second] & (units[second] == units)
        linked = first_in_case | second_in_case
        # Filers outside the case don't count, unless a child in the case
        # names two parents in it. One of them can be on the other's return.
        two_parents = spm_unit.any(child & member & first_in_case & second_in_case)
        adult_count = spm_unit.sum(filer & (member | two_parents))
        identified = child & member & (linked | only_child_at_home(person, period))
        single = (member_count == 2) & spm_unit.any(identified)
        pregnancy_only = spm_unit("nm_works_pregnancy_only", period)
        adult_count = where(pregnancy_only, member_count, where(single, 1, adult_count))

        # 8.102.520.12(C)(2)(b) NMAC: "each parent in a two-parent group",
        # whoever of them files a return.
        year = period.this_year
        case_child = child & member
        named = parents_in_unit(person, year, case_child) & member
        children = spm_unit.sum(case_child)
        # Two children can each name one parent. Both adults are the parents of
        # both children if each reports at least that many own children and no
        # child names somebody else.
        reports_all = named & (person("own_children_in_household", year) >= children)
        open_id = (person("parent_1_id", year) == 0) | (
            person("parent_2_id", year) == 0
        )
        shared = (
            (spm_unit.sum(named) == 2)
            & (spm_unit.sum(reports_all) == 2)
            & ~spm_unit.any(case_child & ~open_id)
        )
        adult_count = where(two_parents | shared, max_(adult_count, 2), adult_count)

        # Flat deduction depends on single vs two-parent
        single_parent_flat = p.single_parent.amount
        two_parent_flat = p.two_parent.amount
        disregard_rate = p.rate

        # Head/spouse get $225 in two-parent families, $125 in single-parent
        is_two_parent = adult_count > 1
        flat_amount = where(is_two_parent, two_parent_flat, single_parent_flat)

        # Step 1: Subtract flat amount (not to exceed earnings)
        flat_deduction = min_(flat_amount, gross_earned)
        after_flat = max_(gross_earned - flat_deduction, 0)

        # Step 2: 50% disregard on remainder
        percentage_deduction = after_flat * disregard_rate

        return flat_deduction + percentage_deduction
