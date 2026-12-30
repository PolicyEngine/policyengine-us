from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.id.dhw.iccp.eligibility.id_iccp_family_size import (
    iccp_family_member,
)


class id_iccp_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    definition_period = MONTH
    label = "Idaho Child Care Program countable income"
    defined_for = StateCode.ID
    # PDF pages 7-9
    reference = "https://adminrules.idaho.gov/rules/current/16/160612.pdf#page=7"

    def formula(spm_unit, period, parameters):
        income = iccp_income(spm_unit, period, parameters)
        if period.start >= (2025, 7, 1):
            return income / MONTHS_IN_YEAR
        return income


def stored_dollars(amount):
    """Recover cents when they round-trip to the stored value."""
    dollars = amount.astype(np.float64)
    cents = np.round(dollars, 2)
    return where(cents.astype(amount.dtype) == amount, cents, dollars)


def iccp_income(spm_unit, period, parameters):
    """Compute annual dollars from July 2025, retaining earlier monthly rules."""
    p = parameters(period).gov.states.id.dhw.iccp
    person = spm_unit.members
    age = person("age", period.this_year)
    # IDAPA 16.06.12.072.01 excludes a dependent child's earnings unless
    # the child is a parent seeking or receiving child care benefits. We
    # don't track the "seeking or receiving benefits" condition at the
    # moment, so we count earnings for any parent under 18.
    is_parent = person("is_parent", period.this_year)
    child_earnings_counted = (age >= p.income.child_earnings_age_threshold) | is_parent

    # IDAPA 16.06.12.075.03.b.i disallows self-employment net losses, so we
    # floor self-employment income at zero per person before it can offset
    # other earnings.
    def sources(names):
        if period.start < (2025, 7, 1):
            return add(person, period, names)
        total = np.zeros(person.count, dtype=np.float64)
        for name in names:
            # SSI is the only monthly source in the ICCP lists.
            if name == "ssi":
                total += stored_dollars(person(name, period)) * MONTHS_IN_YEAR
            else:
                total += stored_dollars(person(name, period.this_year))
        return total

    self_employment_per_person = sources(p.income.self_employment_sources)
    self_employment_floored = max_(self_employment_per_person, 0)
    earned_per_person = (
        sources(p.income.earned_sources)
        - self_employment_per_person
        + self_employment_floored
    )
    # IDAPA 16.06.12.072.13 excludes licensed foster parents' income when
    # determining eligibility for a foster child, and counts it for their
    # own children. Care hours stand in for the application, so exclude the
    # income when every eligible child with care hours is a foster child.
    eligible_child = person("id_iccp_eligible_child", period)
    in_foster_care = person("is_in_foster_care", period)
    in_care = person("childcare_hours_per_week", period.this_year) > 0
    applicant_child = eligible_child & in_care
    foster_only = spm_unit.any(applicant_child & in_foster_care) & ~spm_unit.any(
        applicant_child & ~in_foster_care
    )
    # A child in foster care or eligible for care isn't the foster parent.
    foster_parent = (
        person("is_licensed_foster_parent", period) & ~in_foster_care & ~eligible_child
    )
    member = iccp_family_member(person, period, parameters)
    count_income = member & ~(spm_unit.project(foster_only) & foster_parent)
    count_earnings = child_earnings_counted & count_income
    earned_income = spm_unit.sum(where(count_earnings, earned_per_person, 0))
    # IDAPA 16.06.12.075.03.a deducts a standard 50% of gross
    # self-employment income as an expense allowance. We don't track
    # per-person self-employment expenses at the moment, so the
    # actual-expense alternative in 075.03.b is not modeled.
    gross_self_employment_income = spm_unit.sum(
        where(count_earnings, self_employment_floored, 0)
    )
    self_employment_deduction = (
        gross_self_employment_income * p.income.self_employment_deduction_rate
    )
    # Aggregate each source across the unit before adding sources to
    # preserve precision at the income limit.
    if period.start < (2025, 7, 1):
        unearned_by_source = [
            spm_unit.sum(where(count_income, person(source, period), 0))
            for source in p.income.unearned_sources
        ]
        unearned_income = sum(unearned_by_source)
    else:
        unearned_income = spm_unit.sum(
            where(count_income, sources(p.income.unearned_sources), 0)
        )
    # IDAPA 16.06.12.073 child support deduction: we don't track the
    # legal-obligation-vs-actual-paid distinction (lesser of obligation or
    # actual) nor the gating to child support recipients at the moment.
    # A licensed foster parent's payments stay deducted when their income
    # is left out. Section 073 doesn't tie the deduction to the payer's
    # income. This is our reading; we know of no published ruling on it.
    deductions = spm_unit.sum(where(member, sources(p.income.deductions), 0))
    return max_(
        earned_income - self_employment_deduction + unearned_income - deductions,
        0,
    )
