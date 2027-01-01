from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nm.hca.nm_works.eligibility.nm_works_benefit_group_member import (
    parents_in_unit,
)
from policyengine_us.variables.gov.states.nm.hca.nm_works.eligibility.nm_works_has_qualifying_caretaker import (
    only_child_at_home,
)
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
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
        year = period.this_year
        member = person("nm_works_benefit_group_member", period)
        # The dependent child eligibility formula starts in July 2024.
        if period.start < (2024, 7, 1):
            child = member & (each_age_in_month(person, period) < 18)
        else:
            child = member & person("nm_works_dependent_child_eligible", period)
        counted = child & only_child_at_home(person, period)
        parent = member & (
            parents_in_unit(person, year, child) | (~counted & spm_unit.any(counted))
        )
        first, second = co_resident_parent_indices(person, year)
        units = spm_unit.reference_entity.members_entity_id
        first_in_case = (first >= 0) & member[first] & (units[first] == units)
        second_in_case = (second >= 0) & member[second] & (units[second] == units)
        has_own_parent = first_in_case | second_in_case
        # A pupil may file, and one parent may be on the other's return. So
        # count the parents if everybody else in the case is an eligible child
        # and no parent lives there with their own parent. Otherwise count filers.
        open_role = member & where(parent, has_own_parent, ~child)
        settled = spm_unit.any(parent) & ~spm_unit.any(open_role)
        if period.start < (2024, 7, 1):
            # Keep the filer count unless one child identifies both parents
            # and neither parent is undocumented.
            status = person("immigration_status", year)
            undocumented = status == status.possible_values.UNDOCUMENTED
            settled = settled & spm_unit.any(
                child
                & first_in_case
                & second_in_case
                & ~undocumented[first]
                & ~undocumented[second]
            )
        filers = spm_unit.sum(member & person("is_tax_unit_head_or_spouse", year))
        adult_count = where(settled, spm_unit.sum(parent), filers)
        pregnancy_only = spm_unit("nm_works_pregnancy_only", period)
        adult_count = where(pregnancy_only, spm_unit.sum(member), adult_count)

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
