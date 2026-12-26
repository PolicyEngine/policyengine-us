import numpy as np

from policyengine_us.model_api import MONTHS_IN_YEAR, max_, min_, where
from policyengine_us.variables.gov.states.mn.dcyf.mfip.income._child_support_paid import (
    deduct_from_payers,
)


def yearly_sum(person, sources, period):
    """Each source's stored yearly amount in 64-bit to the nearest cent, added up."""
    total = 0
    for source in sources:
        amount = person(source, period.this_year).astype(np.float64)
        total = total + np.round(amount, 2)
    return total


def twelve_months(population, variable, period):
    """Twelve times a month's amount in 64-bit, to the nearest cent."""
    monthly = population(variable, period).astype(np.float64)
    return np.round(monthly * MONTHS_IN_YEAR, 2)


def yearly_countable_income(spm_unit, period, parameters):
    """Twelve times mn_mfip_countable_income_for_eligibility, exact to the cent.

    A twelfth of a yearly amount, stored in 32-bit, can land on the wrong side of
    the family wage level. This repeats the same steps on yearly amounts.
    """
    person = spm_unit.members
    p = parameters(period)
    p_mfip = p.gov.states.mn.dcyf.mfip.income
    disregard = p_mfip.earned_income_disregard

    earnings = yearly_sum(person, p.gov.hhs.tanf.cash.income.sources.earned, period)
    exempt = person("mn_mfip_has_exempt_student_earnings", period)
    earnings = where(exempt, 0, earnings)
    flat_amount = disregard.flat_amount * MONTHS_IN_YEAR
    after_flat = earnings - min_(max_(earnings, 0), flat_amount)
    dependent_care = twelve_months(spm_unit, "mn_mfip_dependent_care_deduction", period)
    earned = max_(
        (max_(spm_unit.sum(after_flat), 0) - dependent_care) * (1 - disregard.rate), 0
    )

    unearned = yearly_sum(person, p_mfip.sources.unearned, period)
    rsdi_exclusion = twelve_months(person, "mn_mfip_rsdi_income_exclusion", period)
    support_exclusion = twelve_months(
        spm_unit, "mn_mfip_child_support_income_exclusion", period
    )
    earned, unearned = deduct_from_payers(
        spm_unit,
        twelve_months(person, "mn_mfip_child_support_expense", period),
        max_(after_flat, 0) * (1 - disregard.rate),
        unearned
        - yearly_sum(person, ["child_support_received"], period)
        - rsdi_exclusion,
        earned,
        spm_unit.sum(unearned - rsdi_exclusion) - support_exclusion,
    )
    return earned + unearned
