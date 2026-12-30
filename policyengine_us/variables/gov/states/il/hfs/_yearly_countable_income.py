"""Annual cents for Illinois medical income limits and premium bands."""

import numpy as np

from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    entered_values,
    reported,
)
from policyengine_us.variables.gov.states.il.dhs.aabd.income.earned.il_aabd_earned_income_after_exemption_person import (
    apply_earnings_schedule,
)


MONTH_TO_YEAR_CENTS = 1_200
HBWD_TABLE_START = (2022, 4, 1)


def hbwd_input_cents(population, name, month, calculated, *, project=False):
    """Override only answered rows, including explicit zeros."""
    supplied = reported(population, name, month)
    if not supplied.any():
        return calculated
    stored = population(name, month).astype(np.float64)
    cents = np.rint(stored * 100) * 12
    # Core divides year entries by twelve. Recover their annual cents
    # without rounding the monthly share to a whole cent first.
    annual = entered_values(population, name, month.this_year)
    if annual is None:
        # Flat inputs have no row metadata. A monthly cent amount round-trips
        # through Core's float32 storage, but a fractional share may not.
        yearly = (cents / MONTH_TO_YEAR_CENTS).astype(np.float32) != stored
    else:
        yearly = np.array([value is not None for value in annual])
    cents = np.where(yearly, np.rint(stored * MONTH_TO_YEAR_CENTS), cents)
    if project:
        supplied = population.project(supplied)
        cents = population.project(cents)
    return np.where(supplied, cents, calculated)


def use_entered_amount(calculated, stored):
    # One cent a month identifies an input at a later stage. Never apply
    # this distance to an eligibility or premium threshold.
    return np.where(np.abs(stored - calculated) >= 12, stored, calculated)


def yearly_countable_income(person, period, parameters, *, senior):
    """Return earnings and other income in annual cents, retaining half cents."""
    year = period.this_year
    month = period.first_month
    il = parameters(period).gov.states.il
    aabd = il.dhs.aabd.income
    exemption = aabd.exemption
    sources = aabd.sources if senior else il.hfs.hbwd.eligibility.income.sources

    def source_cents(name):
        return np.rint(person(name, year).astype(np.float64) * 100)

    def monthly(name):
        return person(name, month).astype(np.float64) * MONTH_TO_YEAR_CENTS

    earned = {name: source_cents(name) for name in sources.earned}
    total_earned = sum(earned.values())
    gross = use_entered_amount(total_earned, monthly("il_aabd_gross_earned_income"))
    profits = sum(
        value for name, value in earned.items() if name != "employment_income"
    )
    remaining, expenses = apply_earnings_schedule(
        gross,
        profits,
        np.rint(monthly("il_aabd_expense_exemption_person")),
        np.rint(monthly("il_aabd_child_care_expense_exemption")),
        person("is_blind", period) if senior else False,
        exemption,
        factor=MONTH_TO_YEAR_CENTS,
    )
    receipts = {
        name: np.maximum(source_cents(name), 0)
        for name in sources.unearned
        if name != "ssi"
    }
    other = sum(receipts.values())
    support = receipts["alimony_income"]
    flat = exemption.flat * MONTH_TO_YEAR_CENTS

    if senior:
        stored = monthly("il_aabd_gross_unearned_income") - monthly("ssi")
        other = use_entered_amount(other, stored)
        deduction = np.minimum(np.maximum(other - support, 0), flat)
        wages = np.maximum(remaining - (flat - deduction) - expenses, 0)
        return wages, np.maximum(other - deduction, 0)

    disabled = person("il_hbwd_disability_eligible", period)
    hbwd_gross = use_entered_amount(
        total_earned, monthly("il_hbwd_gross_earned_income")
    )
    wages = np.where(disabled, np.maximum(remaining - flat - expenses, 0), hbwd_gross)
    wages = hbwd_input_cents(person, "il_hbwd_countable_earned_income", month, wages)
    other = use_entered_amount(other, monthly("il_hbwd_countable_unearned_income"))
    unused = np.where(disabled & (hbwd_gross > 0), np.maximum(flat - remaining, 0), 0)
    return wages, other - np.minimum(unused, np.maximum(other - support, 0))
