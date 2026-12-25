import numpy as np

from policyengine_us.tools.general import has_input_for_period


def csr_income(tax_unit, period):
    """Return nonnegative household income for the CSR dollar comparisons."""
    magi = np.maximum(tax_unit("aca_magi", period), 0).astype(np.float64)
    # Keep a caller's MAGI as supplied, including sub-cent amounts.
    if has_input_for_period(tax_unit.simulation, "aca_magi", period):
        return magi
    # Adding cent-denominated components in float32 can leave a sub-cent
    # residual (e.g. $39,125.00390625 for $39,125). Recover cents in
    # float64 before comparing. Never round the FPL cutoffs.
    return np.round(magi, 2)
