"""Aggregate TANF amounts in whole cents or half cents before comparing limits."""

import numpy as np


def cents(amount):
    # Keep integer values in float64, the type used by population sums.
    # Sources must preserve annual cents on input, before any aggregation.
    return np.rint(np.asarray(amount, dtype=np.float64) * 100)


def half_cents(amount):
    return np.rint(np.asarray(amount, dtype=np.float64) * 200)


def family_cents(unit, period, source):
    return unit.sum(cents(unit.members(source, period)))
