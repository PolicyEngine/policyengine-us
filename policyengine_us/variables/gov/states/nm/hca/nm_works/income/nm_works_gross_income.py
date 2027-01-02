from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.hhs.tanf.cash.income._clear_case import (
    PARENT_AGE_GAP,
)
from policyengine_us.variables.gov.hhs.tanf.cash.income._military_pension import (
    counted_military_pension,
)


def source_cents(amount):
    """Undo float32 storage only when the nearest cent round-trips."""
    cents = amount.astype(np.float64) * 100
    nearest = np.rint(cents)
    return where((nearest / 100).astype(amount.dtype) == amount, nearest, cents)


def annual_sources(person, period, names, monthly_name):
    year = period.this_year
    if has_input_for_period(person.simulation, monthly_name, period):
        return source_cents(person(monthly_name, period)) * MONTHS_IN_YEAR
    if has_input_for_period(person.simulation, monthly_name, year):
        return source_cents(person(monthly_name, year))
    total = np.zeros(person.count, dtype=np.float64)
    for name in names:
        total += source_cents(person(name, year))
    return total


def annual_earned_cents(person, period, parameters):
    year = period.this_year
    sources = parameters(period).gov.hhs.tanf.cash.income.sources
    earned = annual_sources(person, period, sources.earned, "tanf_gross_earned_income")
    # Preserve direct NM amounts and the exclusion for non-payee children.
    nm_name = "nm_works_earned_income_person"
    nm_earned = person(nm_name, period)
    if has_input_for_period(person.simulation, nm_name, period):
        earned = source_cents(nm_earned) * MONTHS_IN_YEAR
    elif has_input_for_period(person.simulation, nm_name, year):
        earned = source_cents(person(nm_name, year))
    else:
        earned = where(
            nm_earned == person("tanf_gross_earned_income", period),
            earned,
            source_cents(nm_earned) * MONTHS_IN_YEAR,
        )
    return earned


def annual_gross_cents(spm_unit, period, parameters):
    # 8.102.500.8(B) NMAC. Keep cents until after the published-limit test.
    person = spm_unit.members
    year = period.this_year
    sources = parameters(period).gov.hhs.tanf.cash.income.sources
    earned = annual_earned_cents(person, period, parameters)
    unearned = annual_sources(
        person, period, sources.unearned, "tanf_gross_unearned_income"
    )
    pension = counted_military_pension(person, period)
    if np.any(pension > 0):
        pension = where(is_clear_member(person, year), pension, 0)
    unearned = unearned + source_cents(pension)
    member = person("nm_works_eligible_group_member", period)
    return spm_unit.sum(where(member, earned + unearned, 0))


def is_clear_member(person, year):
    """Include minors, the head and spouse. Others keep the earlier result.

    If the spouse could be a grown child, the whole home keeps that result.
    """
    age = person("age", year)
    head = person("is_tax_unit_head", year)
    spouse = person("is_tax_unit_spouse", year)
    home = person.spm_unit
    head_age = home.max(where(head, age, 0))
    maybe_grown_child = spouse & (age <= head_age - PARENT_AGE_GAP)
    member = (age < 18) | head | spouse
    return member & ~home.any(maybe_grown_child)


class nm_works_gross_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "New Mexico Works gross income"
    unit = USD
    definition_period = MONTH
    reference = "https://www.srca.nm.gov/parts/title08/08.102.0520.html"
    defined_for = StateCode.NM

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.nm.hca.nm_works.income.gross_limit
        size = spm_unit("spm_unit_size", period.this_year)
        if np.any(p.amount.calc(max_(size, 1)) > 0):
            return annual_gross_cents(spm_unit, period, parameters) / (
                100 * MONTHS_IN_YEAR
            )
        person = spm_unit.members
        member = person("nm_works_eligible_group_member", period)
        income = add(
            person,
            period,
            ["nm_works_earned_income_person", "tanf_gross_unearned_income"],
        )
        pension = counted_military_pension(person, period) / MONTHS_IN_YEAR
        if np.any(pension > 0):
            pension = where(is_clear_member(person, period.this_year), pension, 0)
        return spm_unit.sum(where(member, income + pension, 0))
