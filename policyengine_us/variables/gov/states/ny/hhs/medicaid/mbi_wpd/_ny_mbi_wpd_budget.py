from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    household_member_indices,
)


def basic_disability(person, period):
    # A worker can meet the disability standard above substantial gainful activity.
    return (
        person("meets_ssi_disability_criteria", period.this_year)
        | person("is_blind", period.this_year)
        | (person("social_security_disability", period) > 0)
    )


def ssi_related(person, period):
    return (
        basic_disability(person, period)
        | person("ny_mbi_wpd_medically_improved", period)
        | person("is_ssi_aged", period.this_year)
    )


def monthly_limit(person, period, parameters, size, rate):
    group = person.household("state_group_str", period)
    annual = fpg(size, group, period, parameters) * rate
    return np.ceil(np.round(annual / MONTHS_IN_YEAR, 2))


def net_income(earned, unearned, exclusions, impairment=0, blind=0):
    # MRG B-3 and B-4. New York rounds the half *deduction* up to the
    # next dollar, including in the parents' budget under C-2.
    general_left = max_(exclusions.general - unearned, 0)
    after_general = max_(unearned - exclusions.general, 0)
    balance = max_(earned - general_left - exclusions.earned - impairment, 0)
    deduction = np.ceil(balance * exclusions.earned_share)
    return after_general + max_(balance - deduction - blind, 0)


def allocate(earned, unearned, allowance):
    # Satisfy child allocations out of unearned income first.
    earned = max_(earned - max_(allowance - unearned, 0), 0)
    return earned, max_(unearned - allowance, 0)


def child_allocations(person, period):
    # Count children of either spouse. For a child without parent links
    # use the parents' tax units, including spouses who file separately.
    amount = person("ny_mbi_wpd_child_allocation", period)
    if not amount.any():
        return 0
    year = period.this_year
    spouse = _ssi_spouse_index(person, year)
    member = np.arange(person.count)
    first, second = co_resident_parent_indices(person, year)
    linked = has_parent_ids(person, year)
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    spouse_unit = where(spouse >= 0, tax_unit[np.maximum(spouse, 0)], -1)
    total = np.zeros(person.count)
    for child in household_member_indices(person):
        index = np.maximum(child, 0)
        named = (first[index] == member) | (second[index] == member)
        partner = (spouse >= 0) & ((first[index] == spouse) | (second[index] == spouse))
        same_unit = (tax_unit[index] == tax_unit) | (tax_unit[index] == spouse_unit)
        counts = (child >= 0) & where(linked[index], named | partner, same_unit)
        total = total + where(counts, amount[index], 0)
    return total


def spouse_income(person, period):
    # MRG B-1 and B-2. Do not use SSI's FBR difference for the NY test.
    year = period.this_year
    spouse = _ssi_spouse_index(person, year)
    index = np.maximum(spouse, 0)
    available = (spouse >= 0) & ~person("receives_ssi", period)[index]
    related = ssi_related(person, period)[index]
    threshold = person("ny_mbi_wpd_allocation_standard", period)
    allowance = where(
        related,
        0,
        child_allocations(person, period)
        + max_(person("child_support_expense", period)[index], 0),
    )
    earned, unearned = allocate(
        person("ny_mbi_wpd_earned_income", period)[index],
        person("ssi_unearned_income", period)[index],
        allowance,
    )
    couple = available & (related | (earned + unearned >= threshold))
    return couple, index, where(couple, earned, 0), where(couple, unearned, 0)
