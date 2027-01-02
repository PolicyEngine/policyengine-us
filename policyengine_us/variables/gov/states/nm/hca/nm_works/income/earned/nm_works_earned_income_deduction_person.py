from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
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
    PARENT_AGE_GAP,
    co_resident_parent_indices,
)


def unmarried_parents(person, period, member, has_own_parent):
    """Count two parents when both adults report own children and must share one."""
    year = period.this_year
    unit = person.spm_unit
    adult = each_age_in_month(person, period) >= 18
    returns = person.tax_unit.reference_entity.members_entity_id
    homes = person.household.reference_entity.members_entity_id
    candidate = (
        unit.all(member)
        & (unit.sum(adult) == 2)
        & unit.any(~adult)
        & (unit.min(returns) == unit.max(returns))
        & (unit.min(homes) == unit.max(homes))
    )
    if not np.any(candidate):
        return candidate
    ages = each_age_in_month(person, period)
    counts = where(adult, person("own_children_in_household", year), 0)
    gap = unit.max(where(adult, ages, -np.inf)) - unit.min(where(adult, ages, np.inf))
    shared_child = (
        (unit.min(where(adult, counts, np.inf)) > 0)
        & (unit.sum(counts) > unit.sum(~adult))
        & (gap < PARENT_AGE_GAP)
        & (person.household.nb_persons() == unit.nb_persons())
    )
    named = (person("parent_1_id", year) != 0) | (person("parent_2_id", year) != 0)
    # Keep the single-parent amount when the other adult could be a grown
    # child, a grandparent or a partner who is not the parent.
    role = person("tax_unit_role_input", year)
    dependent = (
        (
            reported(person, "is_tax_unit_dependent", year)
            & person("is_tax_unit_dependent", year)
        )
        | (role == role.possible_values.DEPENDENT)
        | person("claimed_as_dependent_on_another_return", year)
        | person("is_qualifying_child_dependent", year)
    )
    no_children = reported(person, "own_children_in_household", year) & (
        person("own_children_in_household", year) == 0
    )
    not_parent = reported(person, "is_parent", year) & ~person("is_parent", year)
    excluded = (
        has_own_parent
        | dependent
        | no_children
        | not_parent
        | person.family("is_married", year)
        | ~person("is_citizen_or_legal_immigrant", year)
    )
    return candidate & shared_child & ~unit.any((~adult & named) | (adult & excluded))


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
        child = member & person("nm_works_dependent_child_eligible", period)
        counted = child & only_child_at_home(person, period)
        parent = member & (
            parents_in_unit(person, year, child) | (~counted & spm_unit.any(counted))
        )
        first, second = co_resident_parent_indices(person, year)
        units = spm_unit.reference_entity.members_entity_id
        has_own_parent = ((first >= 0) & member[first] & (units[first] == units)) | (
            (second >= 0) & member[second] & (units[second] == units)
        )
        # A pupil may file, and one parent may be on the other's return. So
        # count the parents if everybody else in the case is an eligible child
        # and no parent lives there with their own parent. Otherwise count filers.
        open_role = member & where(parent, has_own_parent, ~child)
        settled = spm_unit.any(parent) & ~spm_unit.any(open_role)
        filers = spm_unit.sum(member & person("is_tax_unit_head_or_spouse", year))
        adult_count = where(settled, spm_unit.sum(parent), filers)
        if np.any(adult_count == 1):
            pair = unmarried_parents(person, period, member, has_own_parent)
            adult_count = where((adult_count == 1) & pair, 2, adult_count)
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
