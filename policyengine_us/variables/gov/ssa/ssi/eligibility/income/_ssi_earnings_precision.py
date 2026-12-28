from decimal import Decimal

import numpy as np

from policyengine_us.model_api import add
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)


def exact_dollar_amounts(amounts):
    """Read the decimal values represented by Core's stored earnings inputs."""
    # Widening a float32 directly preserves its binary storage error. Read each
    # value's shortest round-trip decimal before doing any threshold arithmetic.
    return np.fromiter(
        (Decimal(str(amount)) for amount in np.asarray(amounts, dtype=np.float32)),
        dtype=object,
        count=amounts.size,
    )


def exact_wages(person, period):
    supplied = annual_input(person, period, "employment_income")
    if supplied is not None:
        return exact_dollar_amounts(supplied)
    # Sum the components of employment_income in whole cents before Core
    # stores their sum as float32. The stored sum can cross the SGA limit.
    cents = np.zeros(person.count, dtype=np.float64)
    for name in (
        "employment_income_before_lsr",
        "employment_income_behavioral_response",
        "employer_payroll_tax_fixed_employer_cost_change",
    ):
        cents += np.rint(np.asarray(person(name, period), dtype=np.float64) * 100)
    return np.fromiter(
        (Decimal(int(value)) / 100 for value in cents), dtype=object, count=person.count
    )


def exact_earned_sources(person, period, sources):
    total = np.zeros(person.count, dtype=object)
    for source in sources:
        if source == "employment_income":
            total = total + exact_wages(person, period)
        else:
            total = total + exact_dollar_amounts(add(person, period, [source]))
    return total


def wage_limited_pretax_premiums(person, period):
    wages = np.maximum(exact_wages(person, period), 0)
    premiums = np.maximum(person("pre_tax_health_insurance_premiums", period), 0)
    return np.minimum(wages, exact_dollar_amounts(premiums))
