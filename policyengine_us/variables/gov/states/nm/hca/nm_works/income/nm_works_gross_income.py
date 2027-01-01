from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period


def source_cents(amount):
    """Undo float32 storage only when the nearest cent round-trips."""
    cents = amount.astype(np.float64) * 100
    nearest = np.rint(cents)
    return where((nearest / 100).astype(amount.dtype) == amount, nearest, cents)


def annual_gross_cents(spm_unit, period, parameters):
    # 8.102.500.8(B) NMAC. Keep cents until after the published-limit test.
    person = spm_unit.members
    sources = parameters(period).gov.hhs.tanf.cash.income.sources
    year = period.this_year

    def annual_sources(names, monthly_name):
        if has_input_for_period(person.simulation, monthly_name, period):
            return source_cents(person(monthly_name, period)) * MONTHS_IN_YEAR
        if has_input_for_period(person.simulation, monthly_name, year):
            return source_cents(person(monthly_name, year))
        total = np.zeros(person.count, dtype=np.float64)
        for name in names:
            total += source_cents(person(name, year))
        return total

    earned = annual_sources(sources.earned, "tanf_gross_earned_income")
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
    unearned = annual_sources(sources.unearned, "tanf_gross_unearned_income")
    member = person("nm_works_eligible_group_member", period)
    return spm_unit.sum(where(member, earned + unearned, 0))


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
        return spm_unit.sum(where(member, income, 0))
