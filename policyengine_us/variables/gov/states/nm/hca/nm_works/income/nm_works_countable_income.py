from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nm.hca.nm_works.income.nm_works_gross_income import (
    annual_earned_cents,
    annual_sources,
    source_cents,
)
from policyengine_us.variables.gov.hhs.tanf.cash.income._military_pension import (
    counted_military_pension,
)
from policyengine_us.variables.gov.states.nm.hca.nm_works.eligibility.nm_works_eligible_group_member import (
    ineligible_noncitizen,
    support_through_noncitizen,
)


def deemed_income_fraction(spm_unit, period, parameters):
    # 8.102.520.13(B) to (D) NMAC, the same text since November 15, 2007.
    person = spm_unit.members
    ineligible = ineligible_noncitizen(person, period, parameters)
    p = parameters(period).gov.states.nm.hca.nm_works.income.deductions
    scale = 100 * MONTHS_IN_YEAR
    earned = annual_earned_cents(person, period, parameters)
    # nm_works_countable_unearned_income counts the child support.
    sources = parameters(period).gov.hhs.tanf.cash.income.sources
    unearned = annual_sources(
        person, period, sources.unearned, "tanf_gross_unearned_income"
    )
    support = support_through_noncitizen(person, period, parameters)
    unearned = unearned - source_cents(support) * MONTHS_IN_YEAR
    unearned = unearned + source_cents(counted_military_pension(person, period))
    income = max_(earned - p.work_incentive.non_member.amount * scale, 0) + unearned
    total = spm_unit.sum(where(ineligible, income, 0))
    members = spm_unit.sum(person("nm_works_eligible_group_member", period))
    return total * members, max_(members + spm_unit.sum(ineligible), 1)


class nm_works_countable_income(Variable):
    value_type = float
    dtype = np.float64
    entity = SPMUnit
    label = "New Mexico Works countable income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/new-mexico/N-M-Admin-Code-SS-8.102.520.12",
        "https://www.law.cornell.edu/regulations/new-mexico/N-M-Admin-Code-SS-8.102.520.13",
    )
    defined_for = StateCode.NM

    def formula(spm_unit, period, parameters):
        # 8.102.620.9(B)(4) NMAC drops cents only after combining income.
        # Recover annual half-cents from the 50% disregard only if they
        # reproduce the monthly value exactly, preserving finer inputs.
        scale = 100 * MONTHS_IN_YEAR
        earned = spm_unit("nm_works_countable_earned_income", period)
        half_cents = np.rint(earned * scale * 2) / 2
        wages = where(half_cents / scale == earned, half_cents, earned * scale)
        unearned = spm_unit("nm_works_countable_unearned_income", period)
        cents = np.rint(unearned * scale)
        other = where(cents / scale == unearned, cents, unearned * scale)
        share, people = deemed_income_fraction(spm_unit, period, parameters)
        return ((wages + other) * people + share) / (scale * people)


def floor_nm_works_countable_income(income):
    return np.floor(income)
