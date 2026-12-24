"""Read dollar inputs of state unemployment insurance formulas in whole cents.

Wages, earnings and benefits are paid in whole cents. PolicyEngine Core stores
them in single precision, so $6,376.47 is held as $6,376.47021484375. A
percentage of the stored number can land just over or just under a whole dollar
that the law's own arithmetic does not reach, and a formula that then drops the
cents is a dollar off.

whole_cents reads each amount as the nearest whole cent, in double precision.
Every whole-cent amount below $131,072 comes back exactly. Above that, single
precision no longer tells every cent apart.

An amount can also hold a real fraction of a cent, because Core grows a dollar
input with incomes when a later year has no value of its own. That amount is an
estimate of wages that would be paid in whole cents, so it is read as its
nearest cent too. A result right at a whole dollar can move by $1 either way.
"""

import numpy as np


def whole_cents(amount):
    """Return dollar amounts as whole cents, in float64."""
    return np.round(np.asarray(amount).astype(np.float64) * 100)
