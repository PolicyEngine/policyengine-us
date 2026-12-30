from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.tx.tanf.income.earned.tx_tanf_earned_income_after_disregard_person import (
    income_after_disregard,
)


def annual_cents(monthly):
    """Twelve times a monthly amount, in cents.

    The amounts keep 64-bit, so a yearly amount to the cent comes back as a whole
    number, which can equal a limit.
    """
    return np.round(monthly.astype(np.float64) * MONTHS_IN_YEAR * 100, 6)


def part_a_income(p, wages, care, unearned):
    """Three times a new applicant's income for Part A of the recognizable needs test.

    A-1425.2 and Form H1101, step 4: `wages` after the work expense, less 1/3, less
    dependent `care`, plus `unearned` income, all in cents a year. Three times a third
    of whole cents is whole.
    """
    fraction = p.disregards.part_a_applicant_fraction
    kept = 2 if abs(fraction - 1 / 3) <= 0.000001 else 3 * (1 - fraction)
    return max_(kept * wages - 3 * care, 0) + 3 * unearned


def ordinary_countable_income(spm_unit, period, parameters, earned, other, support):
    """Countable income in 64-bit with the ordinary deductions, from each person's
    monthly wages, `other` unearned income and child `support`."""
    person = spm_unit.members
    p = parameters(period).gov.states.tx.tanf.income
    after_disregard = income_after_disregard(person, period, parameters, earned)
    care = spm_unit("tx_tanf_dependent_care_deduction", period)
    support_deduction = min_(spm_unit.sum(support), p.deductions.child_support)
    return np.round(
        max_(spm_unit.sum(after_disregard) - care, 0)
        + max_(spm_unit.sum(other + support) - support_deduction, 0),
        10,
    )


def stored_countable_income(spm_unit, period, parameters):
    """Countable income from monthly amounts in 32-bit, with the ordinary deductions.

    A twelfth of a yearly amount loses a fraction of a cent in 32-bit, which decides
    whether income of exactly a limit is below it. tx_tanf_countable_income doesn't lose
    it. A home with tx_tanf_has_unsettled_income keeps its result at the limit from
    these amounts, because the entries don't show whether it is over the limit by law.
    """
    person = spm_unit.members
    p = parameters(period).gov.states.tx.tanf.income
    earned = add(person, period, p.sources.earned).astype(np.float32)
    if period.start.date >= date(2026, 10, 1):
        # From October 2026, a recipient's wages were read to the cent.
        yearly = np.round(earned.astype(np.float64) * MONTHS_IN_YEAR, 2)
        to_the_cent = yearly.astype(np.float32) / MONTHS_IN_YEAR == earned
        is_recipient = person.spm_unit("tx_tanf_is_continuing_recipient", period)
        earned = where(is_recipient & to_the_cent, yearly / MONTHS_IN_YEAR, earned)
    after_disregard = income_after_disregard(person, period, parameters, earned)
    care = spm_unit("tx_tanf_dependent_care_deduction", period)
    costs = spm_unit("childcare_expenses", period)
    costs = costs + add(spm_unit, period, ["care_expenses"])
    care = where(np.abs(costs - care) < 0.001, costs, care).astype(np.float32)
    earned = max_(spm_unit.sum(after_disregard.astype(np.float32)) - care, 0)

    unearned = add(person, period, p.sources.unearned).astype(np.float32)
    support = add(spm_unit, period, ["child_support_received"])
    support_deduction = min_(support, p.deductions.child_support).astype(np.float32)
    unearned = max_(spm_unit.sum(unearned) - support_deduction, 0)
    return earned.astype(np.float32) + unearned.astype(np.float32)
