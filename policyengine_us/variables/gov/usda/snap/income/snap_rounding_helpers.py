from policyengine_us.model_api import *


def round_to_snap_dollar(amount):
    """Round a monthly SNAP amount to whole dollars.

    7 CFR 273.10(e)(1)(ii)(A): "Round down each income and allotment calculation
    that ends in 1 through 49 cents and round up each calculation that ends in
    50 through 99 cents". States may elect their TANF rounding procedure instead
    (273.10(e)(1)(ii)(B)); the model uses this procedure for every state.

    The rule counts whole cents, so the amount is rounded to cents first. That
    also absorbs single-precision error on an exact 50 cents. A loss rounds by
    its size, as an amount does.
    """
    cents = np.round(amount, 2)
    return np.sign(cents) * np.floor(np.abs(cents) + 0.5)


def add_in_snap_dollars(entity, period, variables):
    """Add monthly amounts, rounding each one to whole dollars first."""
    total = np.zeros(entity.count)
    for variable in variables:
        total = total + round_to_snap_dollar(add(entity, period, [variable]))
    return total
