from decimal import Decimal

import numpy as np

from policyengine_us.model_api import add


def exact_dollar_amounts(amounts):
    """Read the decimal values represented by Core's stored earnings inputs."""
    # Widening a float32 directly preserves its binary storage error. Read each
    # value's shortest round-trip decimal before doing any threshold arithmetic.
    return np.fromiter(
        (Decimal(str(amount)) for amount in np.asarray(amounts, dtype=np.float32)),
        dtype=object,
        count=amounts.size,
    )


def exact_earned_sources(person, period, sources):
    total = np.zeros(person.count, dtype=object)
    for source in sources:
        total = total + exact_dollar_amounts(add(person, period, [source]))
    return total


def wage_limited_pretax_premiums(person, period):
    wages = np.maximum(person("employment_income", period), 0)
    premiums = np.maximum(person("pre_tax_health_insurance_premiums", period), 0)
    return exact_dollar_amounts(np.minimum(wages, premiums))
