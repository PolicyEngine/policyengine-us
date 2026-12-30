from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.cash.income._clear_case import (
    PARENT_AGE_GAP,
    income_is_in_case,
)
from policyengine_us.variables.gov.hhs.tanf.cash.income._farm_and_partnership_profit import (
    farm_and_partnership_profit,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    is_parent_of_child_in_spm_unit,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.gov.states.tn.dhs.ff._assistance_unit import (
    adult_parent,
    is_dependent_child,
    outside_relative,
    receives_ssi,
    unnamed_parent,
)


def income_sources(person, period, parameters):
    # 1240-01-50-.13(7)-(8). A sanctioned parent's income remains available.
    member = person("tn_ff_is_assistance_unit_member", period)
    child = is_dependent_child(person, period, parameters)
    parent = adult_parent(person, period, child)
    status = person("is_citizen_or_legal_immigrant", period.this_year)
    ssi = receives_ssi(person, period)
    penalized = (parent | unnamed_parent(person, period, child, parent)) & ~member
    full = member | (penalized & status & ~ssi)
    relative = outside_relative(person, period, child, parent, parameters)
    deem = ~member & ~child & ~ssi & ~relative & ~status
    return full, deem, child


def is_clear_member(person, year):
    """Count only minors, the head and the spouse. Others keep the earlier result.

    If the spouse could be a grown child, the whole home keeps the earlier result.
    """
    age = person("age", year)
    head = person("is_tax_unit_head", year)
    spouse = person("is_tax_unit_spouse", year)
    home = person.spm_unit
    head_age = home.max(where(head, age, 0))
    possible_child = spouse & (age <= head_age - PARENT_AGE_GAP)
    return ((age < 18) | head | spouse) & ~home.any(possible_child)


def entered_total(person, name, period):
    """Whether this person's own total for the month was entered, above zero."""
    return reported(person, name, period) & (person(name, period) > 0)


def gross_earnings(person, period):
    # Rule 1240-01-50-.10(1): profits "from self-employment enterprise,
    # including farming, carried on either alone or jointly".
    year = period.this_year
    profit = farm_and_partnership_profit(person, year)
    if np.any(profit > 0):
        entered = entered_total(person, "tanf_gross_earned_income", period)
        profit = where(is_clear_member(person, year) & ~entered, profit, 0)
    return person("tanf_gross_earned_income", period) + profit / MONTHS_IN_YEAR


def gross_unearned(person, period):
    year = period.this_year
    # Rule 1240-01-50-.18(2)(a)1: the rent of farm land isn't earned income.
    rent = max_(person("farm_rent_income", year), 0)
    if np.any(rent > 0):
        counts = income_is_in_case(person, year) & is_clear_member(person, year)
        rent = where(
            counts & ~entered_total(person, "tanf_gross_unearned_income", period),
            rent,
            0,
        )
    return person("tanf_gross_unearned_income", period) + rent / MONTHS_IN_YEAR


def group_earnings(spm_unit, period, parameters, *, net=False):
    person = spm_unit.members
    full, _, child = income_sources(person, period, parameters)
    if net:
        # Rule .16(1)(b)1 disregards student wages only after the gross test.
        year = period.this_year
        student = person("is_full_time_student", year) | person(
            "is_in_secondary_school", year
        )
        parent = is_parent_of_child_in_spm_unit(person, year, child)
        full = full & ~(child & student & ~parent)
    return spm_unit.sum(where(full, gross_earnings(person, period), 0))


def group_unearned_income(spm_unit, period, parameters):
    person = spm_unit.members
    full, deem, child = income_sources(person, period, parameters)

    earned = gross_earnings(person, period)
    unearned = gross_unearned(person, period)
    # Support belongs to the children even when paid to an excluded adult.
    support = person("child_support_received", period)
    direct = spm_unit.sum(where(full, unearned, where(child, 0, support)))

    p = parameters(period).gov.states.tn.dhs.ff
    expense = p.income.deductions.deeming_work_expense
    available = spm_unit.sum(
        where(deem, max_(earned - expense, 0) + unearned - support, 0)
    )
    dependents = child & ~full
    size = spm_unit.sum(deem | dependents).astype(int)
    capped = min_(max_(size, 1), p.payment.max_family_size)
    allowance = p.payment.consolidated_need_standard[capped]
    deemed = max_(available - allowance, 0)
    return direct + deemed
