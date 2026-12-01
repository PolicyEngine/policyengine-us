from decimal import Decimal

import numpy as np


def exact_dollar_amounts(amounts):
    """Read the decimal values represented by Core's stored earnings inputs."""
    # Widening a float32 directly preserves its binary storage error. Read each
    # value's shortest round-trip decimal before doing any threshold arithmetic.
    return np.fromiter(
        (Decimal(str(amount)) for amount in amounts), dtype=object, count=amounts.size
    )


def exact_earned_sources(person, period, sources):
    return sum(
        (exact_dollar_amounts(person(name, period)) for name in sources),
        start=np.zeros(person.count, dtype=object),
    )


def wage_limited_pretax_premiums(person, period):
    wages = np.maximum(person("employment_income", period), 0)
    premiums = np.maximum(person("pre_tax_health_insurance_premiums", period), 0)
    return exact_dollar_amounts(np.minimum(wages, premiums))
