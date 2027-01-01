import numpy as np

from policyengine_us.model_api import MONTHS_IN_YEAR, has_input_for_period
from policyengine_us.variables.gov.hhs.tanf.cash.income._clear_case import (
    PARENT_AGE_GAP,
)
from policyengine_us.variables.gov.hhs.tanf.cash.income._farm_and_partnership_profit import (
    farm_and_partnership_profit,
)
from policyengine_us.variables.gov.hhs.tanf.cash.income._military_pension import (
    counted_military_pension,
)
from policyengine_us.variables.gov.states.hi.dhs.tanf._entries import has_entry
from policyengine_us.variables.gov.states.ks.dcf.tanf.ks_tanf_is_monthly_assistance_unit_member import (
    income_counts,
)

# Work in annual cents until the final division. Restore the cents of each
# yearly input before adding sources or applying percentage disregards.
ANNUAL_CENTS_PER_MONTHLY_DOLLAR = 100 * MONTHS_IN_YEAR


def annual_cents(person, name, period):
    return np.rint(person(name, period.this_year).astype(np.float64) * 100)


def entered_cents(entity, name, period):
    return entity(name, period).astype(np.float64) * ANNUAL_CENTS_PER_MONTHLY_DOLLAR


# Only minor children, the head and a clear spouse qualify.
# Everyone else keeps the earlier result.
def is_clear_member(person, year):
    """Whether the entries show that a person is in the home's cash aid case."""
    age = person("age", year)
    head = person("is_tax_unit_head", year)
    spouse = person("is_tax_unit_spouse", year)
    # The model can take a grown child on the return for the head's
    # spouse. Then the entries don't show who is in the case.
    home = person.spm_unit
    head_age = home.max(np.where(head, age, 0))
    maybe_grown_child = spouse & (age <= head_age - PARENT_AGE_GAP)
    member = (age < 18) | head | spouse
    return member & ~home.any(maybe_grown_child)


def support_cents(person, period):
    # Keep the annual cent calculation when no allocation is requested.
    if not np.any(person("child_support_for_beneficiary", period.this_year) > 0):
        return annual_cents(person, "child_support_received", period)
    # Recover annual cents from this month's allocation for both the
    # eligibility test and the removal of assigned support from the grant.
    return np.rint(entered_cents(person, "tanf_child_support_income", period))


def gross_cents(person, period, parameters, kind):
    name = f"tanf_gross_{kind}_income"
    # Core stores zero for people without an entry once somebody enters the month.
    entered = has_entry(person, name, period)
    direct = 0
    if entered.any():
        direct = entered_cents(person, name, period)
    if entered.all():
        return direct
    sources = parameters(period).gov.hhs.tanf.cash.income.sources
    # Before July 2010 there is no source list to fill in missing totals.
    if entered.any() and kind not in sources:
        return direct
    total = np.zeros(person.count, dtype=np.float64)
    for source in sources[kind]:
        if source == "child_support_received":
            total += support_cents(person, period)
        else:
            total += annual_cents(person, source, period)
    if kind == "earned":
        profit = farm_and_partnership_profit(person, period.this_year)
        # Count only minors, the head and spouse. Others keep the earlier result.
        if np.any(profit):
            profit = np.where(is_clear_member(person, period.this_year), profit, 0)
        total += np.rint(profit.astype(np.float64) * 100)
    if kind == "unearned":
        pension = counted_military_pension(person, period)
        if np.any(pension > 0):
            pension = np.where(is_clear_member(person, period.this_year), pension, 0)
            total += np.rint(pension.astype(np.float64) * 100)
    return np.where(entered, direct, total)


def earned_cents(spm_unit, period, parameters):
    person = spm_unit.members
    counted = income_counts(person, period) & ~person(
        "ks_tanf_child_earned_income_exempt", period
    )
    wages = gross_cents(person, period, parameters, "earned")
    name = "ks_tanf_earned_income_after_deductions"
    if has_input_for_period(person.simulation, name, period):
        after = entered_cents(person, name, period)
    else:
        p = parameters(period).gov.states.ks.dcf.tanf.income.earned_income_disregard
        excess = np.maximum(wages - p.flat * ANNUAL_CENTS_PER_MONTHLY_DOLLAR, 0)
        after = excess * (100 - 100 * p.rate) / 100
    care = annual_cents(spm_unit, "childcare_expenses", period)
    member = person("ks_tanf_is_monthly_assistance_unit_member", period)
    care += spm_unit.sum(annual_cents(person, "care_expenses", period) * member)
    # KEESM 6510 and 6520 allow deductions only against members' wages.
    net = np.maximum(spm_unit.sum(after * counted * member) - care, 0)
    return net + spm_unit.sum(wages * counted * ~member)


def unearned_cents(spm_unit, period, parameters):
    person = spm_unit.members
    return spm_unit.sum(
        gross_cents(person, period, parameters, "unearned")
        * income_counts(person, period)
    )


def countable_cents(spm_unit, period, parameters):
    # Respect directly supplied monthly totals. Otherwise avoid passing
    # intermediate results through the model's float32 monthly holders.
    name = "ks_tanf_countable_income"
    if has_input_for_period(spm_unit.simulation, name, period):
        return entered_cents(spm_unit, name, period)
    total = np.zeros(spm_unit.count, dtype=np.float64)
    for name, calculate in (
        ("ks_tanf_countable_earned_income", earned_cents),
        ("ks_tanf_countable_unearned_income", unearned_cents),
    ):
        if has_input_for_period(spm_unit.simulation, name, period):
            total += entered_cents(spm_unit, name, period)
        else:
            total += calculate(spm_unit, period, parameters)
    return total
